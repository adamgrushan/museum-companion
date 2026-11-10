import AVFoundation
import FluidAudio
import NaturalLanguage
import Observation

/// Step 6: speak the narration through the headphones.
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

    private(set) var isSpeaking = false
    /// From `narrate(_:)` being called to the first audio actually playing.
    private(set) var timeToFirstAudio: Duration?
    private(set) var voiceState: VoiceState = .preparing
    /// Everything received for the current narration so far, for the result card.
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

    @ObservationIgnored private var speakTask: Task<Void, Never>?
    /// Bumped on every stop so audio callbacks from an earlier narration are ignored.
    @ObservationIgnored private var generation = 0
    @ObservationIgnored private var buffersPlaying = 0
    @ObservationIgnored private var generationFinished = false
    @ObservationIgnored private var requestedAt: ContinuousClock.Instant?
    /// The last narration's sentences, so Play again doesn't regenerate it.
    @ObservationIgnored private var lastSentences: [String] = []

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

    /// Speak sentences as they arrive.
    func narrate(_ sentences: AsyncStream<String>) {
        stop()
        timeToFirstAudio = nil
        requestedAt = .now
        spokenText = ""
        lastSentences = []
        activateAudioSession()

        let current = generation
        generationFinished = false
        let useKokoro = voiceState == .ready
        speakTask = Task { [weak self] in
            for await sentence in sentences {
                guard let self, !Task.isCancelled, current == self.generation else { return }
                self.lastSentences.append(sentence)
                self.spokenText += (self.spokenText.isEmpty ? "" : " ") + sentence
                if useKokoro {
                    await self.speak(sentence, generation: current)
                } else {
                    self.speakWithSystemVoice(sentence)
                }
            }
            self?.finishedGenerating(generation: current)
        }
    }

    func replay() {
        let sentences = lastSentences
        guard !sentences.isEmpty else { return }
        narrate(AsyncStream { continuation in
            sentences.forEach { continuation.yield($0) }
            continuation.finish()
        })
    }

    func stop() {
        speakTask?.cancel()
        speakTask = nil
        generation += 1
        buffersPlaying = 0
        player.stop()
        systemSynthesizer.stopSpeaking(at: .immediate)
        isSpeaking = false
    }

    /// Stop and forget the last narration, ready for the next scan.
    func reset() {
        stop()
        timeToFirstAudio = nil
        spokenText = ""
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
        if !isSpeaking {
            isSpeaking = true
            if timeToFirstAudio == nil, let requestedAt { timeToFirstAudio = .now - requestedAt }
        }
    }

    private func bufferPlayed(generation current: Int) {
        guard current == generation else { return }
        buffersPlaying -= 1
        if generationFinished, buffersPlaying <= 0 { isSpeaking = false }
    }

    private func finishedGenerating(generation current: Int) {
        guard current == generation else { return }
        generationFinished = true
        if buffersPlaying <= 0 { isSpeaking = false }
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
            isSpeaking = true
            if timeToFirstAudio == nil, let requestedAt { timeToFirstAudio = startedAt - requestedAt }
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        Task { @MainActor in isSpeaking = false }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        Task { @MainActor in isSpeaking = false }
    }
}
