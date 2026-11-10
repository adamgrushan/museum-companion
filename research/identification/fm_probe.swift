// Probe: does the on-device Foundation Model (and Private Cloud Compute) accept images on this Mac,
// and how long does an image prompt take?
// Usage: swiftc -parse-as-library -O fm_probe.swift -o fm_probe && ./fm_probe <image.jpg>
import CoreGraphics
import Foundation
import FoundationModels
import ImageIO

@main
struct Probe {
    static func main() async {
        let model = SystemLanguageModel.default
        print("on-device availability:", model.availability)
        print("on-device vision capability:", model.capabilities.contains(.vision))
        let pcc = PrivateCloudComputeLanguageModel()
        print("PCC availability:", pcc.availability, "vision:", pcc.capabilities.contains(.vision))

        guard CommandLine.arguments.count > 1,
              let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, nil),
              let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { return }

        for (label, session) in [("on-device", LanguageModelSession(model: model)), ("PCC", LanguageModelSession(model: pcc))] {
            let start = ContinuousClock.now
            do {
                let response = try await session.respond(to: Prompt {
                    "Which artwork is this? Reply with only the title and the artist."
                    Attachment(image)
                })
                print("\(label): \(start.duration(to: .now)) → \(response.content)")
            } catch {
                print("\(label): error after \(start.duration(to: .now)): \(error)")
            }
        }
    }
}
