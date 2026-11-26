import SwiftUI

/// An artwork's image: the copy in its museum pack on this device, else the museum's larger
/// remote image (such as a IIIF server or Wikimedia Commons), else a placeholder (e.g. a history
/// entry whose museum was removed and has no remote image).
struct ArtworkImageView: View {
    let artwork: Artwork
    /// Size to ask the museum's server for, where it lets the app choose (`MuseumImageURL`).
    var remoteWidth = ArtworkImageSource.screenPixels
    var contentMode: ContentMode = .fit

    var body: some View {
        if let image = packImage {
            Image(uiImage: image).resizable().aspectRatio(contentMode: contentMode)
        } else if let remote = remoteURL {
            RemoteImage(url: remote, contentMode: contentMode) { placeholder }
        } else {
            placeholder
        }
    }

    private var placeholder: some View {
        Color.secondary.opacity(0.15).aspectRatio(4 / 3, contentMode: .fit)
    }

    /// The pack's image, while the museum is installed.
    private var packImage: UIImage? {
        guard let url = artwork.localImageURL else { return nil }
        return UIImage(contentsOfFile: url.path(percentEncoded: false))
    }

    /// The museum's image at the size this view needs (a Commons file page as an image, say).
    private var remoteURL: URL? {
        artwork.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: remoteWidth) }
    }
}
