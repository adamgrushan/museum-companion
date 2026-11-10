// Benchmark Apple's on-device Foundation Model (iOS/macOS 27, vision capability) for artwork ID.
//
// Two modes over a task list prepared by fm_tasks.py:
//   zeroshot  "Which artwork is this?": the model must know the painting itself
//   rerank    the model picks from the top-5 candidates an embedding model already found
//             (or says none), i.e. Foundation Models as a verifier on top of retrieval
//
// Usage: swiftc -parse-as-library -O bench_foundation_models.swift -o bin/bench_fm
//        bin/bench_fm results/fm_tasks.json queries results/fm_results.json
import CoreGraphics
import Foundation
import FoundationModels
import ImageIO

struct Task_: Decodable {
    struct Candidate: Decodable { let id: String; let title: String; let creatorInfo: String? }
    let file: String
    let candidates: [Candidate]
}

@Generable
struct Identification {
    @Guide(description: "Title of the artwork, or an empty string if you don't know it")
    let title: String
    @Guide(description: "Artist, or an empty string if unknown")
    let artist: String
}

@Generable
struct Choice {
    @Guide(description: "Number of the matching candidate, or 0 if none of them is the artwork in the photo", .range(0...5))
    let candidate: Int
}

func ms(_ d: Duration) -> Double { Double(d.components.seconds) * 1000 + Double(d.components.attoseconds) / 1e15 }

@main
struct Bench {
    static func main() async throws {
        let args = CommandLine.arguments
        let tasks = try JSONDecoder().decode([Task_].self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
        let queriesDir = URL(fileURLWithPath: args[2])
        let model = SystemLanguageModel.default
        guard model.capabilities.contains(.vision) else { print("on-device model has no vision capability"); return }

        // Warm up once so the first measurement doesn't include model load.
        _ = try? await LanguageModelSession(model: model).respond(to: "Say OK.")

        var results: [[String: Any]] = []
        for (i, task) in tasks.enumerated() {
            guard let src = CGImageSourceCreateWithURL(queriesDir.appending(path: task.file) as CFURL, nil),
                  let image = CGImageSourceCreateImageAtIndex(src, 0, nil) else { continue }
            var row: [String: Any] = ["file": task.file]

            // Zero-shot identification. Fresh session per query so nothing leaks between photos.
            do {
                let session = LanguageModelSession(model: model, instructions: "You identify artworks in museum photos. If you are not sure, leave the title empty.")
                let start = ContinuousClock.now
                let response = try await session.respond(to: Prompt {
                    "Which artwork is shown in this photo?"
                    Attachment(image)
                }, generating: Identification.self)
                row["zeroshot_ms"] = ms(.now - start)
                row["zeroshot_title"] = response.content.title
                row["zeroshot_artist"] = response.content.artist
            } catch {
                row["zeroshot_error"] = "\(error)"
            }

            // Re-rank / verify the retrieval shortlist.
            do {
                let list = task.candidates.enumerated().map { "\($0.offset + 1). \($0.element.title) (\($0.element.creatorInfo ?? ""))" }.joined(separator: "\n")
                let session = LanguageModelSession(model: model, instructions: "You match museum photos to catalog entries.")
                let start = ContinuousClock.now
                let response = try await session.respond(to: Prompt {
                    "Which catalog entry is the artwork in this photo? Answer 0 if none match.\n\(list)"
                    Attachment(image)
                }, generating: Choice.self)
                row["rerank_ms"] = ms(.now - start)
                let pick = response.content.candidate
                row["rerank_pick"] = (1...task.candidates.count).contains(pick) ? task.candidates[pick - 1].id : ""
            } catch {
                row["rerank_error"] = "\(error)"
            }

            results.append(row)
            print("\(i + 1)/\(tasks.count) \(task.file): \(row["zeroshot_title"] ?? "-") | pick \(row["rerank_pick"] ?? "-")")
        }
        try JSONSerialization.data(withJSONObject: results, options: .prettyPrinted).write(to: URL(fileURLWithPath: args[3]))
    }
}
