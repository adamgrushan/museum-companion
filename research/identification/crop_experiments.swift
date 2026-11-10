// Tries several ways to crop a painting that runs off the edge of the frame, and saves each crop.
// Usage: swiftc -parse-as-library -O crop_experiments.swift -o bin/crop_experiments
//        bin/crop_experiments <image> <out dir>
import CoreImage
import Foundation
import Vision

@main
struct CropExperiments {
    static func main() async throws {
        let image = CIImage(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))!
        let out = URL(fileURLWithPath: CommandLine.arguments[2])
        try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
        let context = CIContext()
        let extent = image.extent
        func save(_ name: String, _ crop: CIImage?) throws {
            guard let crop else { print("\(name): none"); return }
            try context.writeJPEGRepresentation(of: crop, to: out.appending(path: "\(name).jpg"), colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
            print("\(name): \(Int(crop.extent.width))×\(Int(crop.extent.height))")
        }
        func pixels(_ box: CGRect, in e: CGRect = extent) -> CGRect {
            CGRect(x: e.minX + box.minX * e.width, y: e.minY + box.minY * e.height, width: box.width * e.width, height: box.height * e.height)
        }
        func rectangles(_ img: CIImage) async throws -> [RectangleObservation] {
            var r = DetectRectanglesRequest()
            r.minimumAspectRatio = 0.2; r.maximumAspectRatio = 1.0; r.minimumSize = 0.15
            r.quadratureToleranceDegrees = 35; r.minimumConfidence = 0.5; r.maximumObservations = 8
            return try await r.perform(on: img)
        }

        // 0. Plain rectangle detection (what the app does first).
        let plain = try await rectangles(image)
        print("rectangles on the plain frame: \(plain.count)")

        // 1. Pad the frame with a flat border so a painting cut off by the frame edge gets a closed outline.
        let pad = extent.width * 0.06
        let padded = image.composited(over: CIImage(color: CIColor(red: 0.5, green: 0.5, blue: 0.5)).cropped(to: extent.insetBy(dx: -pad, dy: -pad)))
        let paddedRects = try await rectangles(padded)
        let bestPadded = paddedRects.max { $0.boundingBox.cgRect.width * $0.boundingBox.cgRect.height < $1.boundingBox.cgRect.width * $1.boundingBox.cgRect.height }
        try save("1-padded-rectangle", bestPadded.map { padded.cropped(to: pixels($0.boundingBox.cgRect, in: padded.extent)).cropped(to: extent) })

        // 2. Attention saliency: one box for where a person would look.
        let attention = try await GenerateAttentionBasedSaliencyImageRequest().perform(on: image)
        try save("2-attention", attention.salientObjects.first.map { image.cropped(to: pixels($0.boundingBox.cgRect)) })

        // 3. Union of all objectness boxes.
        let objectness = try await GenerateObjectnessBasedSaliencyImageRequest().perform(on: image)
        let union = objectness.salientObjects.map(\.boundingBox.cgRect).reduce(CGRect.null) { $0.union($1) }
        try save("3-objectness-union", union.isNull ? nil : image.cropped(to: pixels(union)))

        // 4. Centred landscape band: full width, 3:4 height (portrait phone, landscape painting).
        let bandHeight = extent.width * 0.75
        try save("4-landscape-band", image.cropped(to: CGRect(x: extent.minX, y: extent.midY - bandHeight / 2, width: extent.width, height: bandHeight)))
    }
}
