import AVFoundation
import FluidAudio
import NaturalLanguage
import Observation

/// Step 6: the narration, as text and, when asked (Play, or Play Narration Automatically), read
/// aloud through the headphones.
///
/// The voice is Kokoro-82M (`af_heart`), generated on device by FluidAudio's Core ML runtime.
/// It speaks a stream of sentences (from `Storyteller`): each sentence is voiced as soon as it
/// arrives, while the previous one is still playing, so speech starts with the first sentence
/// (the title) even while the rest of the narration is still being written.
///
/// Until Kokoro has downloaded and warmed up (the first launch needs a network connection), or
/// if it fails, the system voice reads instead.
@MainActor @Observable
final class Narrator: NSObject {
    enum VoiceState: Equatable {
        case preparing
        case ready
        case unavailable(String)
    }

    static let kokoroVoice = "af_heart"

    /// Reading aloud (or about to: from Play until the voice catches up with the text).
    private(set) var isSpeaking = false
    /// From reading aloud being asked for to the first audio actually playing.
    private(set) var timeToFirstAudio: Duration?
    private(set) var voiceState: VoiceState = .preparing
    /// Everything received for the current narration so far, shown as text whether or not it's read aloud.
    private(set) var spokenText = ""

    /// Which voice the next narration will use, for the debug overlay.
    var voiceLabel: String {
        switch voiceState {
        case .ready: "Kokoro \(Self.kokoroVoice)"
        case .preparing: "Apple voice (Kokoro loading…)"
        case .unavailable: "Apple voice (Kokoro unavailable)"
        }
    }

    @ObservationIgnored private let kokoro = KokoroAneManager(defaultVoice: Narrator.kokoroVoice, version: .v3)
    @ObservationIgnored private let engine = AVAudioEngine()
    @ObservationIgnored private let player = AVAudioPlayerNode()
    @ObservationIgnored private let format = AVAudioFormat(standardFormatWithSampleRate: 24_000, channels: 1)!
    @ObservationIgnored private let systemSynthesizer = AVSpeechSynthesizer()

    /// Receives the narration's sentences; runs until the text is done, whether or not it's read aloud.
    @ObservationIgnored private var textTask: Task<Void, Never>?
    /// Hands sentences to the voice one after another while reading aloud.
    @ObservationIgnored private var voiceTask: Task<Void, Never>?
    /// Bumped by every new narration, so sentences from an earlier one are ignored.
    @ObservationIgnored private var textGeneration = 0
    /// Bumped on every stop, so audio callbacks from earlier reading are ignored.
    @ObservationIgnored private var generation = 0
    @ObservationIgnored private var buffersPlaying = 0
    /// The whole narration has arrived.
    @ObservationIgnored private var textFinished = true
    @ObservationIgnored private var requestedAt: ContinuousClock.Instant?
    /// The narration's sentences so far, kept so Play doesn't write them again.
    @ObservationIgnored private var sentences: [String] = []
    /// How many sentences have gone to the voice: reading continues from here as more arrive.
    @ObservationIgnored private var voicedCount = 0
    @ObservationIgnored private var readsAloud = false
    @ObservationIgnored private var usesKokoro = false

    override init() {
        super.init()
        engine.attach(player)
        engine.connect(player, to: engine.mainMixerNode, format: format)
        systemSynthesizer.delegate = self
    }

    /// Download (first launch only), load and warm up the voice. The first synthesis after
    /// loading is several times slower than the rest, so it's spent on a throwaway sentence.
    func prepare() async {
        do {
            try await kokoro.initialize(preloadVoices: [Self.kokoroVoice])
            _ = try await kokoro.synthesizeDetailed(text: "Hello.", voice: Self.kokoroVoice)
            voiceState = .ready
        } catch {
            voiceState = .unavailable(error.localizedDescription)
        }
    }

    /// Show sentences as they arrive and, `aloud` (Play Narration Automatically), read each one as
    /// soon as it arrives.
    func narrate(_ stream: AsyncStream<String>, aloud: Bool) {
        reset()
        textFinished = false
        let current = textGeneration
        textTask = Task { [weak self] in
            for await sentence in stream {
                guard let self, !Task.isCancelled, current == self.textGeneration else { return }
                self.sentences.append(sentence)
                self.spokenText += (self.spokenText.isEmpty ? "" : " ") + sentence
                self.voicePending()
            }
            guard let self, current == self.textGeneration else { return }
            self.textFinished = true
            self.finishIfDone()
        }
        if aloud { play() }
    }

    /// Read the narration aloud from the start: what's arrived, then the rest as it arrives.
    func play() {
        guard !sentences.isEmpty || !textFinished else { return }
        stop()
        timeToFirstAudio = nil
        requestedAt = .now
        voicedCount = 0
        readsAloud = true
        usesKokoro = voiceState == .ready
        isSpeaking = true
        activateAudioSession()
        voicePending()
    }

    /// Stop reading aloud. The text keeps arriving.
    func stop() {
        readsAloud = false
        voiceTask?.cancel()
        voiceTask = nil
        generation += 1
        buffersPlaying = 0
        player.stop()
        systemSynthesizer.stopSpeaking(at: .immediate)
        isSpeaking = false
    }

    /// Stop and forget the narration, ready for the next scan.
    func reset() {
        stop()
        textTask?.cancel()
        textTask = nil
        textGeneration += 1
        textFinished = true
        sentences = []
        voicedCount = 0
        timeToFirstAudio = nil
        spokenText = ""
    }

    /// While reading aloud, hands the sentences not yet read to the voice, one after another.
    private func voicePending() {
        guard readsAloud, voiceTask == nil, voicedCount < sentences.count else { return }
        let current = generation
        voiceTask = Task { [weak self] in
            while let self, current == self.generation, self.voicedCount < self.sentences.count {
                let sentence = self.sentences[self.voicedCount]
                self.voicedCount += 1
                if self.usesKokoro {
                    await self.speak(sentence, generation: current)
                } else {
                    self.speakWithSystemVoice(sentence)
                }
            }
            guard let self, current == self.generation else { return }
            self.voiceTask = nil
            self.finishIfDone()
        }
    }

    /// Reading aloud is over once every sentence has arrived and been heard.
    private func finishIfDone() {
        guard readsAloud, textFinished, voiceTask == nil, voicedCount >= sentences.count,
              buffersPlaying <= 0, !systemSynthesizer.isSpeaking else { return }
        isSpeaking = false
    }

    // MARK: Kokoro

    private func speak(_ sentence: String, generation current: Int) async {
        guard let result = try? await kokoro.synthesizeDetailed(text: sentence, voice: Self.kokoroVoice),
              current == generation, !Task.isCancelled,
              let buffer = makeBuffer(result.samples) else { return }

        if !engine.isRunning {
            do { try engine.start() } catch { return }
        }
        buffersPlaying += 1
        player.scheduleBuffer(buffer, completionCallbackType: .dataPlayedBack) { [weak self] _ in
            Task { @MainActor in self?.bufferPlayed(generation: current) }
        }
        if !player.isPlaying {
            player.play()
        }
        if timeToFirstAudio == nil, let requestedAt { timeToFirstAudio = .now - requestedAt }
    }

    private func bufferPlayed(generation current: Int) {
        guard current == generation else { return }
        buffersPlaying -= 1
        finishIfDone()
    }

    private func makeBuffer(_ samples: [Float]) -> AVAudioPCMBuffer? {
        guard !samples.isEmpty,
              let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(samples.count)),
              let channel = buffer.floatChannelData?[0] else { return nil }
        buffer.frameLength = AVAudioFrameCount(samples.count)
        samples.withUnsafeBufferPointer { channel.update(from: $0.baseAddress!, count: samples.count) }
        return buffer
    }

    // MARK: System voice (fallback)

    private func activateAudioSession() {
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? session.setActive(true)
    }

    private func speakWithSystemVoice(_ script: String) {
        let utterance = AVSpeechUtterance(string: script)
        utterance.voice = Self.preferredSystemVoice()
        utterance.prefersAssistiveTechnologySettings = false
        systemSynthesizer.speak(utterance)
    }

    /// Highest-quality English voice installed (premium > enhanced > default), never a novelty voice.
    private static func preferredSystemVoice() -> AVSpeechSynthesisVoice? {
        let english = AVSpeechSynthesisVoice.speechVoices().filter {
            $0.language.hasPrefix("en") && !$0.voiceTraits.contains(.isNoveltyVoice)
        }
        return english.max { lhs, rhs in
            if lhs.quality != rhs.quality { return lhs.quality.rawValue < rhs.quality.rawValue }
            return lhs.language != "en-US" && rhs.language == "en-US"
        } ?? AVSpeechSynthesisVoice(language: "en-US")
    }
}

extension Narrator: AVSpeechSynthesizerDelegate {
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance) {
        let startedAt = ContinuousClock.now
        Task { @MainActor in
            if timeToFirstAudio == nil, let requestedAt { timeToFirstAudio = startedAt - requestedAt }
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        Task { @MainActor in finishIfDone() }
    }
}
