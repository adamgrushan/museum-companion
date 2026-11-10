// Mac prototype for the app's narration: FluidAudio Kokoro (v3, af_heart) speaking the
// Sunflowers narration one sentence at a time, timing load, first sentence and the rest.
// Also renders the same text with Phonon 31m for comparison.
//
// Usage: swift run -c release KokoroProbe <script.txt> <output dir>
import FluidAudio
import Foundation
import NaturalLanguage

func ms(_ d: Duration) -> Int { Int(Double(d.components.seconds) * 1000 + Double(d.components.attoseconds) / 1e15) }

func sentences(_ text: String) -> [String] {
    let tokenizer = NLTokenizer(unit: .sentence)
    tokenizer.string = text
    return tokenizer.tokens(for: text.startIndex..<text.endIndex)
        .map { text[$0].trimmingCharacters(in: .whitespacesAndNewlines) }
        .filter { !$0.isEmpty }
}

@main
struct Probe {
    static func main() async throws {
        let text = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
        let out = URL(fileURLWithPath: CommandLine.arguments[2])
        let parts = sentences(text)
        print("\(parts.count) sentences")

        // Kokoro v3, af_heart
        var start = ContinuousClock.now
        let kokoro = KokoroAneManager(defaultVoice: "af_heart", version: .v3)
        try await kokoro.initialize(preloadVoices: ["af_heart"])
        print("kokoro initialize (download/compile on first run): \(ms(.now - start)) ms")

        for pass in ["cold", "warm"] {
            var all: [Float] = []
            var times: [Int] = []
            for sentence in parts {
                start = .now
                let result = try await kokoro.synthesizeDetailed(text: sentence, voice: "af_heart")
                times.append(ms(.now - start))
                all += result.samples
            }
            let seconds = Double(all.count) / 24000
            print("kokoro \(pass): first sentence \(times[0]) ms, next \(times.dropFirst().prefix(4).map(String.init).joined(separator: "/")) ms, total \(times.reduce(0, +)) ms for \(String(format: "%.1f", seconds)) s of audio")
            if pass == "warm" {
                try AudioWAV.data(from: all, sampleRate: 24000).write(to: out.appending(path: "fluidaudio-kokoro-af_heart.wav"))
            }
        }

        // Phonon 31m, for comparison
        start = .now
        let phonon = PocketTtsSmallManager(model: .phonon31m)
        try await phonon.initialize()
        print("phonon initialize: \(ms(.now - start)) ms")
        var all: [Float] = []
        var times: [Int] = []
        for sentence in parts {
            start = .now
            all += try await phonon.synthesizeSamples(text: sentence, voice: "en_us_Zoey")
            times.append(ms(.now - start))
        }
        print("phonon: first sentence \(times[0]) ms, total \(times.reduce(0, +)) ms for \(String(format: "%.1f", Double(all.count) / 24000)) s of audio")
        try AudioWAV.data(from: all, sampleRate: 24000).write(to: out.appending(path: "fluidaudio-phonon-zoey.wav"))
    }
}
