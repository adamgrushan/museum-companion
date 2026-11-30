import ImageIO
import SwiftUI
import UIKit

/// A work you collected with a photo (Take a Photo to Identify), at the top of its page: your photo
/// and the museum's image, the same size and one on the other, a little off center, so a corner of
/// the one behind shows. Your photo is cut to the work's proportions around its middle (where the
/// work was aimed at); full screen shows all of it. Your photo starts on top. Swipe the top one
/// either way to send it behind, or tap the corner behind to bring it forward; a tap on the top
/// one opens it full screen.
struct PhotoStack: View {
    let work: HungWork.Source
    /// The work's width over height, from its label, when it's known.
    let aspectRatio: CGFloat?
    /// What the work's viewer opens.
    let viewer: ArtworkImageSource
    let photo: UIImage
    /// The photo's file, for its viewer.
    let photoURL: URL

    @State private var photoOnTop = true
    @GestureState(resetTransaction: Transaction(animation: Self.settle)) private var swipe = Swipe()
    @Environment(\.galleryPalette) private var palette

    /// How far apart the two hang, across and down.
    private static let spread: CGFloat = 14
    /// Past this far sideways (or flung past twice it), the top one goes behind.
    private static let swipeDistance: CGFloat = 70
    private static let settle = Animation.spring(response: 0.42, dampingFraction: 0.8)

    /// A drag on the stack: sideways (a swipe) or not, decided by its first move, and how far.
    private struct Swipe {
        var isSideways: Bool?
        var x: CGFloat = 0
    }

    /// The work's width over height: from its label, else its image, else the photo's.
    private var workRatio: CGFloat {
        aspectRatio ?? Self.imageRatio(of: work) ?? photo.size.width / max(photo.size.height, 1)
    }

    var body: some View {
        // The one behind hangs at the column's left edge, lined up with the label; the one on top
        // the spread down and to the right. Both fill the column less the spread.
        Color.clear
            .aspectRatio(workRatio, contentMode: .fit)
            .overlay {
                ZStack(alignment: .topLeading) {
                    card(isPhoto: false)
                    card(isPhoto: true)
                }
            }
            .padding(.trailing, Self.spread)
            .padding(.bottom, Self.spread)
            .frame(maxWidth: .infinity, alignment: .leading)
            .simultaneousGesture(swipeGesture)
            .sensoryFeedback(.selection, trigger: photoOnTop)
    }

    private func card(isPhoto: Bool) -> some View {
        let isTop = isPhoto == photoOnTop
        let shift = isTop ? Self.spread : 0
        let dragged = isTop ? swipe.x : 0
        return Group {
            if isPhoto {
                Color.clear
                    .overlay { Image(uiImage: photo).resizable().scaledToFill() }
                    .clipped()
                    .shadow(color: palette.artShadow, radius: 8, x: 5, y: 8)
                    .opensArtworkViewer(photoViewer, cornerRadius: 0)
                    .accessibilityLabel("Your photo of \(viewer.title)")
            } else {
                // Our high-res copy as soon as the page opens, as on a page without a photo, even
                // while it's behind: its viewer and View at scale open with it already in hand.
                HungWork(source: work, aspectRatio: aspectRatio, hiResArtworkID: viewer.artworkID)
                    .opensArtworkViewer(viewer, cornerRadius: 0)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .overlay {
            // The corner showing behind: a tap brings it forward instead of opening it.
            if !isTop {
                Color.clear
                    .contentShape(Rectangle())
                    .onTapGesture { bringForward() }
            }
        }
        .accessibilityHidden(!isTop)
        .accessibilityAction(named: isPhoto ? "Show the museum's image" : "Show your photo") { bringForward() }
        .rotationEffect(.degrees(Double(dragged) / 24), anchor: .bottom)
        .offset(x: shift + dragged, y: shift)
        .zIndex(isTop ? 1 : 0)
    }

    /// Sideways only: the top one follows the finger, tilting a little, and goes behind once it's
    /// far enough; a drag up or down leaves it be.
    private var swipeGesture: some Gesture {
        DragGesture(minimumDistance: 12)
            .updating($swipe) { value, swipe, _ in
                let move = value.translation
                if swipe.isSideways == nil { swipe.isSideways = abs(move.width) > abs(move.height) }
                swipe.x = swipe.isSideways == true ? move.width : 0
            }
            .onEnded { value in
                let move = value.translation
                guard abs(move.width) > abs(move.height) else { return }
                if abs(move.width) > Self.swipeDistance
                    || abs(value.predictedEndTranslation.width) > Self.swipeDistance * 2 {
                    bringForward()
                }
            }
    }

    /// The one behind comes forward; the one on top goes behind.
    private func bringForward() {
        withAnimation(Self.settle) { photoOnTop.toggle() }
    }

    /// The image's width over height, when it's on this iPhone: read from the file's header.
    private static func imageRatio(of source: HungWork.Source) -> CGFloat? {
        switch source {
        case .image(let image):
            return image.size.width / max(image.size.height, 1)
        case .artwork(let artwork, _):
            guard let url = artwork.localImageURL,
                  let file = CGImageSourceCreateWithURL(url as CFURL, nil),
                  let properties = CGImageSourceCopyPropertiesAtIndex(file, 0, nil) as? [CFString: Any],
                  let width = properties[kCGImagePropertyPixelWidth] as? CGFloat,
                  let height = properties[kCGImagePropertyPixelHeight] as? CGFloat, height > 0 else { return nil }
            return width / height
        case .remote:
            return nil
        }
    }

    /// Your photo full screen: its caption is the work's title, with "Your photo".
    private var photoViewer: ArtworkImageSource {
        ArtworkImageSource(title: viewer.title, preview: photoURL, fullSize: nil, searchID: nil, byline: "Your photo")
    }
}

/// The visitors' photos of works they collected, read from disk once: a page asks for its photo
/// every time it's drawn.
@MainActor
enum CollectedPhotos {
    private static let cache = NSCache<NSURL, UIImage>()

    static func image(at url: URL) -> UIImage? {
        if let cached = cache.object(forKey: url as NSURL) { return cached }
        guard let image = UIImage(contentsOfFile: url.path(percentEncoded: false)) else { return nil }
        cache.setObject(image, forKey: url as NSURL)
        return image
    }
}
