// Realistic version of the "oracle" crop: find the painting with Vision's rectangle detector,
// perspective-correct it, and save the crop. Falls back to the full frame when nothing is found.
// This is exactly what the app would do on device before embedding.
//
// Usage: swiftc -parse-as-library -O detect_crops.swift -o bin/detect_crops
//        bin/detect_crops queries        → queries/detected/<file>.jpg, queries/detected/stats.json
import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

struct Manifest: Decodable {
    struct Query: Decodable { let file: String }
    let queries: [Query]
}

@main
struct DetectCrops {
    static func main() async throws {
        let dir = URL(fileURLWithPath: CommandLine.arguments[1])
        let out = dir.appending(path: "detected")
        try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
        let manifest = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: dir.appending(path: "manifest.json")))
        let context = CIContext()

        var request = DetectRectanglesRequest()
        request.minimumAspectRatio = 0.2
        request.maximumAspectRatio = 1.0
        request.minimumSize = 0.15          // painting covers at least 15% of the frame's short side
        request.quadratureToleranceDegrees = 35    // allow strong perspective
        request.minimumConfidence = 0.5
        request.maximumObservations = 8

        var found = 0
        var times: [Double] = []
        for q in manifest.queries {
            guard let image = CIImage(contentsOf: dir.appending(path: q.file)) else { continue }
            let start = ContinuousClock.now
            let rects = try await request.perform(on: image)
            let elapsed = start.duration(to: .now)
            times.append(Double(elapsed.components.seconds) * 1000 + Double(elapsed.components.attoseconds) / 1e15)

            // Prefer big rectangles near the centre: that's what the visitor is pointing at.
            let best = rects.max { score($0) < score($1) }
            var crop = image
            if let best {
                found += 1
                let size = image.extent.size
                func point(_ p: NormalizedPoint) -> CIVector { CIVector(x: p.x * size.width, y: p.y * size.height) }
                crop = image.applyingFilter("CIPerspectiveCorrection", parameters: [
                    "inputTopLeft": point(best.topLeft), "inputTopRight": point(best.topRight),
                    "inputBottomLeft": point(best.bottomLeft), "inputBottomRight": point(best.bottomRight),
                ])
            }
            try context.writeJPEGRepresentation(of: crop, to: out.appending(path: q.file),
                                                colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
                                                options: [kCGImageDestinationLossyCompressionQuality as CIImageRepresentationOption: 0.92])
        }
        times.sort()
        let stats: [String: Any] = ["queries": manifest.queries.count, "rectangle_found": found,
                                    "latency_ms_median": times[times.count / 2]]
        try JSONSerialization.data(withJSONObject: stats).write(to: out.appending(path: "stats.json"))
        print(stats)
    }

    static func score(_ r: RectangleObservation) -> Double {
        let box = r.boundingBox.cgRect
        let area = box.width * box.height
        let dx = box.midX - 0.5, dy = box.midY - 0.5
        return area * Double(r.confidence) - 0.5 * (dx * dx + dy * dy)
    }
}
