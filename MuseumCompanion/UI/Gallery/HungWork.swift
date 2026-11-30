import SwiftUI
import UIKit

/// A work on the wall: its image at its true proportions, never cropped, casting the soft shadow
/// only artworks cast. Until the image arrives, its space is a faint patch of floor; then the work
/// lights up (fades in from the wall), with no shimmer.
///
/// Give it a width (it fills a column, or a share of a row) or a height (on a center line); the
/// other side follows the work's proportions. Pass `aspectRatio` (width over height, from the
/// label's size in centimeters) when it's known, so the space is right before the image loads.
///
/// Give it `hiResArtworkID` to fade in our high-res copy over the image when there is one
/// (`HiResImages`): on an artwork's page, and in View at scale to zoom into. Only for a work you're
/// looking at: the image takes up to 64 MB in memory, and it's let go once the ID is nil again or
/// the work goes off screen (a page under the next one), and taken back from memory on its return.
struct HungWork: View {
    enum Source {
        /// An image already in hand (a pack's image, a photo).
        case image(UIImage)
        /// A museum's image on the web.
        case remote(URL?)
        /// An artwork from an installed museum: the pack's copy, else the museum's larger image.
        case artwork(Artwork, remoteWidth: Int = ArtworkImageSource.screenPixels)
    }

    enum Shadow {
        /// For a work that's the subject of the screen.
        case regular
        /// For small works in rows and walls.
        case small
        case none
    }

    /// How big the work hangs.
    enum Size {
        /// As wide as it's offered (a column, a share of a row); the height follows.
        case fill
        /// This tall, on a center line; the width follows.
        case height(CGFloat)
        /// About this much wall (in square points), no taller than `maxHeight`: works of different
        /// shapes hang with the same weight, as the Top 5 does.
        case area(CGFloat, maxHeight: CGFloat)
    }

    let source: Source
    var aspectRatio: CGFloat?
    var shadow: Shadow = .regular
    var size: Size = .fill
    /// `Artwork.id`, to show the work's high-res copy.
    var hiResArtworkID: String?

    @State private var loaded: UIImage?
    @State private var hiRes: UIImage?
    @Environment(\.galleryPalette) private var palette

    var body: some View {
        let image = immediateImage ?? loaded
        let shown = image ?? hiRes
        let ratio = shown.map { $0.size.width / max($0.size.height, 1) } ?? aspectRatio ?? 4 / 5
        ZStack {
            if let image {
                Image(uiImage: image)
                    .resizable()
                    .transition(.opacity)
            } else if hiRes == nil {
                Rectangle()
                    .fill(.floor.opacity(0.45))
            }
            if let hiRes {
                // Over the image, the same picture: it sharpens rather than changes. A work with no
                // image of its own (saved without one) lights up with it instead.
                Image(uiImage: hiRes)
                    .resizable()
                    .transition(.opacity)
            }
        }
        .modifier(WorkFrame(ratio: ratio, size: size))
        .shadow(color: shown == nil ? .clear : palette.artShadow, radius: shadowRadius, x: shadowOffset.width, y: shadowOffset.height)
        .task(id: remoteURL) { await loadRemote() }
        .task(id: hiResArtworkID) { await loadHiRes() }
        .onDisappear { hiRes = nil }
    }

    /// The frame for `size`, from the work's width over height.
    private struct WorkFrame: ViewModifier {
        let ratio: CGFloat
        let size: Size

        func body(content: Content) -> some View {
            switch size {
            case .fill:
                content.aspectRatio(ratio, contentMode: .fit)
            case .height(let height):
                content.frame(width: height * ratio, height: height)
            case .area(let area, let maxHeight):
                let height = min((area / ratio).squareRoot(), maxHeight)
                content.frame(width: height * ratio, height: height)
            }
        }
    }

    /// An image there's no need to wait for.
    private var immediateImage: UIImage? {
        switch source {
        case .image(let image): image
        case .artwork(let artwork, _): artwork.localImageURL.flatMap(Self.localImage(at:))
        case .remote: nil
        }
    }

    /// Pack images read from disk, by file. A work drawn again keeps the very same image: a new one
    /// read each time cross-fades from the last, and mid-animation (a work flying to View at scale's
    /// wall) that leaves a fading copy behind at its old size.
    private static let localImages: NSCache<NSURL, UIImage> = {
        let cache = NSCache<NSURL, UIImage>()
        cache.totalCostLimit = 96 * 1024 * 1024
        return cache
    }()

    private static func localImage(at url: URL) -> UIImage? {
        if let image = localImages.object(forKey: url as NSURL) { return image }
        guard let image = UIImage(contentsOfFile: url.path(percentEncoded: false)) else { return nil }
        let pixels = image.size.width * image.scale * image.size.height * image.scale
        localImages.setObject(image, forKey: url as NSURL, cost: Int(pixels) * 4)
        return image
    }

    private var remoteURL: URL? {
        switch source {
        case .image: nil
        case .remote(let url): url
        case .artwork(let artwork, let width):
            artwork.localImageURL == nil ? artwork.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: width) } : nil
        }
    }

    private func loadRemote() async {
        guard let url = remoteURL else {
            loaded = nil
            return
        }
        if let cached = RemoteImageCache.shared.image(for: url) {
            loaded = cached
            return
        }
        loaded = nil
        let image = await RemoteImageCache.shared.load(url)
        withAnimation(.easeOut(duration: 0.45)) { loaded = image }
    }

    private func loadHiRes() async {
        guard let hiResArtworkID else {
            withAnimation(.easeOut(duration: 0.25)) { hiRes = nil }
            return
        }
        if let cached = HiResImages.shared.cachedImage(forArtwork: hiResArtworkID) {
            hiRes = cached
            return
        }
        let image = await HiResImages.shared.image(forArtwork: hiResArtworkID)
        guard !Task.isCancelled, let image else { return }
        withAnimation(.easeOut(duration: 0.3)) { hiRes = image }
    }

    // CSS box-shadow 5px 8px 16px for a featured work, 3px 5px 10px for small ones (kit/shared.css).
    private var shadowRadius: CGFloat {
        switch shadow {
        case .regular: 8
        case .small: 5
        case .none: 0
        }
    }

    private var shadowOffset: CGSize {
        switch shadow {
        case .regular: CGSize(width: 5, height: 8)
        case .small: CGSize(width: 3, height: 5)
        case .none: .zero
        }
    }
}

/// A color field standing in for a work (as in the prototypes and the icon): bands of four colors,
/// the edge color glowing in, with the art's shadow. For examples, never for a real work.
struct ColorField: View {
    /// Edge, light band, dark band, lower band (the kit's `--c0` to `--c3`).
    let colors: [UInt32]

    @Environment(\.galleryPalette) private var palette

    var body: some View {
        let c = colors.map { Color.hex($0) }
        LinearGradient(stops: [
            .init(color: c[0], location: 0), .init(color: c[0], location: 0.05),
            .init(color: c[1], location: 0.11), .init(color: c[1], location: 0.49),
            .init(color: c[2], location: 0.56), .init(color: c[2], location: 0.65),
            .init(color: c[3], location: 0.72), .init(color: c[3], location: 0.92),
            .init(color: c[0], location: 0.97), .init(color: c[0], location: 1),
        ], startPoint: .top, endPoint: .bottom)
        .overlay(Rectangle().strokeBorder(c[0].opacity(0.6), lineWidth: 5).blur(radius: 4))
        .clipped()
        .shadow(color: palette.artShadow, radius: 5, x: 3, y: 5)
    }
}
