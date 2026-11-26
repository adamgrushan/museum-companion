import SwiftUI

/// An artwork from your history or My Museum: the image, what it is, when you saw it and the
/// narration from that visit, with the heart to favorite it.
struct SavedArtworkView: View {
    let item: SavedArtwork
    /// The visit whose date is shown. Nil when it's no longer in the history.
    let visit: HistoryEntry?
    /// The narration heard on a visit, if one was saved. Without one, the museum's own text is shown.
    let narration: String?
    /// Nil when its museum isn't installed (any more).
    let artwork: Artwork?
    let myMuseum: MyMuseum
    /// Set on History's pages: the visitor's note on the artwork shows, to add or edit. My Museum leaves notes out.
    var notes: IdentificationHistory? = nil

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                // Tapped, the image opens full screen. One opener for both kinds of image, so an open
                // viewer stays open when the museum finishes downloading and the pack's image takes over.
                if artwork != nil || imageSource.preview != nil {
                    ZStack {
                        if let artwork {
                            ArtworkImageView(artwork: artwork)
                        } else if let url = imageSource.preview {
                            // Not downloaded (favorited from Search, or its museum removed): the image saved with it.
                            RemoteImage(url: url, contentMode: .fit) {
                                Color.secondary.opacity(0.15).aspectRatio(3 / 4, contentMode: .fit)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .opensArtworkViewer(imageSource, cornerRadius: 12)
                }

                HStack(alignment: .top, spacing: 8) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(item.title)
                            .font(.title.weight(.bold))
                        if let creator = item.creatorInfo {
                            Text(creator).font(.headline).foregroundStyle(.secondary)
                        }
                        if let details {
                            Text(details).font(.subheadline).foregroundStyle(.secondary)
                        }
                        if let visit {
                            Label(visit.date.formatted(date: .complete, time: .shortened), systemImage: "clock")
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                                .padding(.top, 2)
                        }
                    }
                    Spacer(minLength: 0)
                    FavoriteButton(item: item, myMuseum: myMuseum)
                }

                if let notes, visit != nil {
                    // The resolved artwork ID, as on the result page, so every visit shows the same note.
                    ArtworkNoteSection(history: notes, artworkID: item.artworkID, artworkTitle: item.title)
                }

                if let text = narration ?? artwork?.narration ?? artwork?.writeup {
                    Text(text)
                        .font(.body)
                        .lineSpacing(3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }

                if let artwork, let url = artwork.url {
                    Link(destination: url) {
                        Label("View on the \(artwork.museumName) website", systemImage: "arrow.up.right.square")
                            .font(.footnote)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 24)
        }
        .navigationBarTitleDisplayMode(.inline)
    }

    private var imageSource: ArtworkImageSource {
        ArtworkImageSource(item, artwork: artwork)
    }

    /// Medium and size, and the museum (saved with the artwork, so it's known even once removed).
    private var details: String? {
        let parts = [artwork?.details, artwork?.museumName ?? item.museumName].compactMap { $0 }.filter { !$0.isEmpty }
        return parts.isEmpty ? nil : parts.joined(separator: " · ")
    }
}

/// The heart that adds an artwork to Favorites, or takes it out.
struct FavoriteButton: View {
    let item: SavedArtwork
    let myMuseum: MyMuseum

    var body: some View {
        let isFavorite = myMuseum.isFavorite(item.artworkID)
        Button {
            myMuseum.toggleFavorite(item)
        } label: {
            Image(systemName: isFavorite ? "heart.fill" : "heart")
                .font(.title2)
                .foregroundStyle(isFavorite ? AnyShapeStyle(.favorite) : AnyShapeStyle(.secondary))
                .contentTransition(.symbolEffect(.replace))
                .symbolEffect(.bounce, value: isFavorite)
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .sensoryFeedback(.impact(weight: .light), trigger: isFavorite)
        .accessibilityLabel("Favorite")
        .accessibilityAddTraits(isFavorite ? .isSelected : [])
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
