import CoreGraphics
import CoreImage
import CoreVideo
import ImageIO
#if canImport(UIKit)
import UIKit
#endif

/// A single image to identify: a live camera frame or a still photo.
///
/// Pixel buffers aren't `Sendable`, but a frame is never mutated after capture,
/// so handing it across concurrency domains is safe.
struct Frame: @unchecked Sendable {
    enum Image {
        case pixelBuffer(CVPixelBuffer)
        case cgImage(CGImage)
    }

    let image: Image
    /// How to rotate `image` so it is upright (back camera in portrait = `.right`).
    let orientation: CGImagePropertyOrientation
    let capturedAt: ContinuousClock.Instant

    /// The frame rotated upright. Lazy: nothing is rendered until something reads the pixels.
    var uprightImage: CIImage {
        let ciImage: CIImage = switch image {
        case .pixelBuffer(let buffer): CIImage(cvPixelBuffer: buffer)
        case .cgImage(let cgImage): CIImage(cgImage: cgImage)
        }
        return ciImage.oriented(orientation)
    }
}

#if canImport(UIKit)
extension Frame {
    /// An upright UIImage of the frame, used as the automatically captured "photo".
    func makeUIImage(context: CIContext = CIContext()) -> UIImage? {
        let upright = uprightImage
        guard let cgImage = context.createCGImage(upright, from: upright.extent) else { return nil }
        return UIImage(cgImage: cgImage)
    }
}

extension CGImagePropertyOrientation {
    init(_ orientation: UIImage.Orientation) {
        switch orientation {
        case .up: self = .up
        case .down: self = .down
        case .left: self = .left
        case .right: self = .right
        case .upMirrored: self = .upMirrored
        case .downMirrored: self = .downMirrored
        case .leftMirrored: self = .leftMirrored
        case .rightMirrored: self = .rightMirrored
        @unknown default: self = .up
        }
    }
}
#endif
