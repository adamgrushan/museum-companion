import SwiftUI

/// An artwork's image: the copy in its museum pack on this device, else the museum's larger
/// remote image (such as a IIIF server), else a placeholder (e.g. a history entry whose museum
/// was removed and has no remote image).
struct ArtworkImageView: View {
    let artwork: Artwork
    /// Width to request from a IIIF server.
    var remoteWidth = 1200
    var contentMode: ContentMode = .fit

    var body: some View {
        if let image = packImage {
            Image(uiImage: image).resizable().aspectRatio(contentMode: contentMode)
        } else if let remote = remoteURL {
            AsyncImage(url: remote) { image in
                image.resizable().aspectRatio(contentMode: contentMode)
            } placeholder: {
                placeholder
            }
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

    /// Museums' IIIF URLs are often 400 px wide; ask for the width this view needs.
    private var remoteURL: URL? {
        guard let url = artwork.imageURL else { return nil }
        return URL(string: url.absoluteString.replacingOccurrences(of: "/full/400,/", with: "/full/\(remoteWidth),/")) ?? url
    }
}
