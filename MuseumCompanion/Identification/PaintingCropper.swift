import CoreImage
import CoreImage.CIFilterBuiltins
import Vision

/// Finds the painting in a camera frame, so the embedding sees the artwork rather than the
/// wall, the frame and the visitor next to it.
///
/// 1. A full rectangle (all four corners visible): crop and straighten it. In the benchmark this
///    lifted DINOv3's open-set accuracy from 74% (whole frame) to 95.5% (best of frame and crop).
/// 2. No full rectangle, typically a landscape painting running off the sides of a portrait
///    frame because you're standing close: take a centred landscape band (full width, 4:3).
///    On a real test photo this scored 0.880 against 0.72 for the whole frame. Vision's
///    saliency requests were tried here and failed: they box the people *in* the painting
///    (0.61–0.63), not the painting.
struct PaintingCropper: Sendable {
    struct Crop {
        let image: CIImage
        /// "crop" (straightened rectangle) or "band" (centred landscape band), for the debug overlay.
        let method: String
    }

    func crop(_ image: CIImage) async -> Crop? {
        if let rectangle = await rectangleCrop(image) {
            return Crop(image: rectangle, method: "crop")
        }
        if let band = landscapeBand(image) {
            return Crop(image: band, method: "band")
        }
        return nil
    }

    private func rectangleCrop(_ image: CIImage) async -> CIImage? {
        var request = DetectRectanglesRequest()
        request.minimumAspectRatio = 0.2
        request.maximumAspectRatio = 1.0
        request.minimumSize = 0.15              // at least 15% of the frame's short side
        request.quadratureToleranceDegrees = 35 // visitors rarely stand square-on
        request.minimumConfidence = 0.5
        request.maximumObservations = 8

        guard let rectangles = try? await request.perform(on: image),
              let best = rectangles.max(by: { Self.score($0) < Self.score($1) }) else { return nil }

        let extent = image.extent
        func point(_ p: NormalizedPoint) -> CGPoint {
            CGPoint(x: extent.minX + p.x * extent.width, y: extent.minY + p.y * extent.height)
        }
        let correction = CIFilter.perspectiveCorrection()
        correction.inputImage = image
        correction.topLeft = point(best.topLeft)
        correction.topRight = point(best.topRight)
        correction.bottomLeft = point(best.bottomLeft)
        correction.bottomRight = point(best.bottomRight)
        return correction.outputImage
    }

    /// Full width, 3:4 of the width tall, centred. Only for portrait frames, where the whole-frame
    /// view's centre square would otherwise add a lot of wall above and below the painting.
    private func landscapeBand(_ image: CIImage) -> CIImage? {
        let extent = image.extent
        guard extent.height > extent.width else { return nil }
        let height = extent.width * 0.75
        return image.cropped(to: CGRect(x: extent.minX, y: extent.midY - height / 2, width: extent.width, height: height))
    }

    /// Prefer big, confident regions near the centre: that's what the visitor is pointing at.
    private static func score(_ rectangle: RectangleObservation) -> Double {
        let box = rectangle.boundingBox.cgRect
        let dx = box.midX - 0.5, dy = box.midY - 0.5
        return Double(box.width * box.height) * Double(rectangle.confidence) - 0.5 * Double(dx * dx + dy * dy)
    }
}
