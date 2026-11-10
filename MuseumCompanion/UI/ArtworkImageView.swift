import SwiftUI

/// An artwork's collection image: bundled for the Van Gogh Museum, loaded from the museum's IIIF
/// server for the Rijksmuseum.
struct ArtworkImageView: View {
    let artwork: Artwork
    let catalog: ArtworkCatalog?
    /// Width to request from the IIIF server.
    var remoteWidth = 1200
    var contentMode: ContentMode = .fit

    var body: some View {
        if let catalog, let url = catalog.referenceImageURL(for: artwork),
           let image = UIImage(contentsOfFile: url.path(percentEncoded: false)) {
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

    /// The catalog stores 400 px wide IIIF URLs; ask for the width this view needs.
    private var remoteURL: URL? {
        guard let url = artwork.imageURL else { return nil }
        return URL(string: url.absoluteString.replacingOccurrences(of: "/full/400,/", with: "/full/\(remoteWidth),/")) ?? url
    }
}
