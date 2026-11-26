import SwiftUI
import UIKit

/// A work on the wall: its image at its true proportions, never cropped, casting the soft shadow
/// only artworks cast. Until the image arrives, its space is a faint patch of floor; then the work
/// lights up (fades in from the wall), with no shimmer.
///
/// Give it a width (it fills a column, or a share of a row) or a height (on a center line); the
/// other side follows the work's proportions. Pass `aspectRatio` (width over height, from the
/// label's size in centimeters) when it's known, so the space is right before the image loads.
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

    let source: Source
    var aspectRatio: CGFloat?
    var shadow: Shadow = .regular

    @State private var loaded: UIImage?
    @Environment(\.galleryPalette) private var palette

    var body: some View {
        let image = immediateImage ?? loaded
        ZStack {
            if let image {
                Image(uiImage: image)
                    .resizable()
                    .transition(.opacity)
            } else {
                Rectangle()
                    .fill(.floor.opacity(0.45))
            }
        }
        .aspectRatio(image.map { $0.size.width / max($0.size.height, 1) } ?? aspectRatio ?? 4 / 5, contentMode: .fit)
        .shadow(color: image == nil ? .clear : palette.artShadow, radius: shadowRadius, x: shadowOffset.width, y: shadowOffset.height)
        .task(id: remoteURL) { await loadRemote() }
    }

    /// An image there's no need to wait for.
    private var immediateImage: UIImage? {
        switch source {
        case .image(let image): image
        case .artwork(let artwork, _): artwork.localImageURL.flatMap { UIImage(contentsOfFile: $0.path(percentEncoded: false)) }
        case .remote: nil
        }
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
