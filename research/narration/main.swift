// Runs the app's narration code (MuseumCompanion/Narration) on this Mac for chosen artworks:
// museum texts + web research → Foundation Models writer → sentences, with timings, the sources
// used, the writer's plan and the full text.
//
// Build: research/narration/build.sh
// Run:   bin/narration_probe [--single-pass] <pack folder> <objectNumber>...
//
// The pack folder is an extracted museum pack: a staged build from tools/packs/build_pack.py
// (build/packs/<museum-id>/<version>/pack) or a pack.aar extracted with `aa extract`. Artworks are
// named by object number ("SK-C-5") or by their app ID ("rijksmuseum/SK-C-5").
import Foundation

func ms(_ d: Duration) -> Int { Int(Double(d.components.seconds) * 1000 + Double(d.components.attoseconds) / 1e15) }

@main
struct Probe {
    @MainActor
    static func main() async throws {
        var args = Array(CommandLine.arguments.dropFirst())
        let singlePass = args.first == "--single-pass"
        if singlePass { args.removeFirst() }
        guard !args.isEmpty else {
            print("usage: narration_probe [--single-pass] <pack folder> <objectNumber>...")
            exit(2)
        }
        // Read and checked exactly as the app reads an installed museum.
        let artworks = try MuseumPack.load(from: URL(fileURLWithPath: args[0], isDirectory: true)).artworks
        let writer = FoundationModelsWriter(planFirst: !singlePass)
        let storyteller = Storyteller(writer: writer)
        let warm = ContinuousClock.now
        await storyteller.prewarm()
        print("writer: \(writer.name), available: \(writer.isAvailable), prewarm \(ms(.now - warm)) ms\n")

        for id in args.dropFirst() {
            guard let artwork = artworks.first(where: { $0.objectNumber == id || $0.id == id }) else { print("no \(id)"); continue }
            print("=== \(artwork.title) — \(artwork.creatorInfo ?? "") [\(id)]")
            let info = await storyteller.gatherer.gather(for: artwork)
            let fitted = FoundationModelsWriter.fitted(info.sources, to: writer.maxSourceCharacters)
            print("    sources (\(fitted.reduce(0) { $0 + $1.text.count }) chars in the prompt):")
            for source in info.sources {
                let used = fitted.first { $0.name == source.name }?.text.count ?? 0
                print("      - \(source.name): \(source.text.count) chars\(used < source.text.count ? " (\(used) used)" : "")")
            }

            let start = ContinuousClock.now
            var lines: [String] = []
            for await sentence in storyteller.sentences(for: artwork) {
                lines.append("[\(String(format: "%5d", ms(.now - start))) ms] \(sentence)")
            }
            let r = storyteller.report
            print("    web in \(r.gatherTime.map(ms) ?? -1) ms, timed out: \(r.timedOut) | first written sentence at \(r.firstWrittenSentence.map(ms) ?? -1) ms | total \(ms(.now - start)) ms | \(r.outcome)")
            if let plan = await writer.lastPlan {
                print("    plan:")
                plan.split(separator: "\n").forEach { print("      | \($0)") }
            }
            lines.forEach { print("    " + $0) }
            print()
        }
    }
}
