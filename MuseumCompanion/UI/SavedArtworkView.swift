import SwiftUI

/// An artwork from your Visits or an Artroom, on the shared `ArtworkPage`: the work, its label,
/// Like, when you saw it and your note, then the narration from that visit (else the museum's text).
struct SavedArtworkView: View {
    let item: SavedArtwork
    /// The visit whose date is shown. Nil when it's no longer in the history.
    let visit: HistoryEntry?
    /// The narration heard on a visit, if one was saved. Without one, the museum's own text is shown.
    let narration: String?
    /// Nil when its museum isn't installed (any more).
    let artwork: Artwork?
    let myMuseum: MyMuseum
    /// Set on Visits' pages: the visitor's note on the artwork shows, to add or edit. Artrooms leave notes out.
    var notes: IdentificationHistory? = nil
    /// The museum's city, for the label.
    var city: String? = nil

    var body: some View {
        ScrollView {
            ArtworkPage(work: work, viewer: ArtworkImageSource(item, artwork: artwork),
                        label: TombstoneLabel(item, artwork: artwork, city: city),
                        likeItem: item, myMuseum: myMuseum, visit: visit,
                        notes: visit == nil ? nil : notes) {
                if let text = narration ?? artwork?.narration ?? artwork?.writeup {
                    WallText(text: text, title: item.title)
                }
            } footer: {
                if let artwork, let url = artwork.url {
                    MuseumWebsiteLink(museum: artwork.museumName, url: url)
                        .padding(.top, 26)
                }
            }
            .padding(.bottom, 32)
        }
        .navigationBarTitleDisplayMode(.inline)
        .roomWall(.galleryWhite)
    }

    /// Its pack's image while the museum is downloaded, else the image saved with it (the museum's
    /// own, or Search's for a work liked from Search).
    private var work: HungWork.Source {
        if let artwork { return .artwork(artwork) }
        return .remote(item.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: ArtworkImageSource.screenPixels) })
    }
}

/// "Rijksmuseum website ↗": the work's page on its museum's website.
struct MuseumWebsiteLink: View {
    let museum: String
    let url: URL

    var body: some View {
        Link(destination: url) {
            HStack(spacing: 8) {
                Text("\(museum) website")
                Image(systemName: "arrow.up.right")
                    .font(.system(size: 13, weight: .medium))
            }
        }
        .buttonStyle(.inkText)
    }
}

/// An artwork's image cropped to a 3:4 tile. Once its museum is removed from this device: the
/// museum's remote image if it has one, else a placeholder, with the title when `showsTitle`.
struct ArtworkTile: View {
    let item: SavedArtwork
    /// Nil when its museum isn't installed (any more).
    let artwork: Artwork?
    /// Name the work on a placeholder, where nothing else on screen does.
    var showsTitle = false
    var cornerRadius: CGFloat = 8

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        Color.secondary.opacity(0.15)
            .aspectRatio(3 / 4, contentMode: .fit)
            .overlay {
                if let artwork {
                    ArtworkImageView(artwork: artwork, remoteWidth: 400, contentMode: .fill)
                } else if let url = item.imageURL.flatMap({ MuseumImageURL.image(from: $0, pixels: 400) }) {
                    AsyncImage(url: url) { phase in
                        if let image = phase.image {
                            image.resizable().aspectRatio(contentMode: .fill)
                        } else {
                            placeholder
                        }
                    }
                } else {
                    placeholder
                }
            }
            .clipShape(shape)
            .contentShape(shape)
    }

    private var placeholder: some View {
        VStack(spacing: 4) {
            Image(systemName: "photo")
                .font(.caption)
            if showsTitle {
                Text(item.title)
                    .font(.caption2.weight(.medium))
                    .multilineTextAlignment(.center)
                    .lineLimit(4)
                    .minimumScaleFactor(0.8)
            }
        }
        .foregroundStyle(.secondary)
        .padding(4)
    }
}
