import SwiftUI

/// An artwork from the cloud, opened from Search: its image, what it is, who made it (opening the
/// artist's page) and where it is (opening the museum's page), the museum's text about it, and
/// the heart to favorite it.
struct CloudArtworkView: View {
    /// Shown at once; the rest loads.
    let summary: CloudArtworkSummary
    let search: CloudSearch
    let myMuseum: MyMuseum
    /// The downloaded museums: an artwork in one has its museum's image link in its pack.
    let catalog: ArtworkCatalog

    /// The longer texts, once loaded (nil fields when the museum has none).
    @State private var details: CloudArtworkDetails?
    @State private var isLoaded = false
    @State private var failure: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                RemoteImage(url: summary.imageURL, contentMode: .fit) {
                    Color.secondary.opacity(0.15).aspectRatio(3 / 4, contentMode: .fit)
                }
                .frame(maxWidth: .infinity)
                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                // Tapped, it opens full screen, sharpening once the museum's image loads.
                .opensArtworkViewer(ArtworkImageSource(summary, details: details, artwork: catalog.artwork(withID: summary.id)),
                                    cornerRadius: 12)

                HStack(alignment: .top, spacing: 8) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(summary.title)
                            .font(.title.weight(.bold))
                        artistLink
                        if let date {
                            Text(date).font(.subheadline).foregroundStyle(.secondary)
                        }
                        if let medium = details?.details, !medium.isEmpty {
                            Text(medium).font(.subheadline).foregroundStyle(.secondary)
                        }
                        NavigationLink(value: MuseumListRoute(museumID: summary.museumID)) {
                            Label(summary.museumName, systemImage: "building.columns")
                                .font(.subheadline.weight(.medium))
                        }
                        .padding(.top, 2)
                    }
                    Spacer(minLength: 0)
                    FavoriteButton(item: savedArtwork, myMuseum: myMuseum)
                }

                if let description = details?.description, !description.isEmpty {
                    Text(description)
                        .font(.body)
                        .lineSpacing(3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                } else if !isLoaded, failure == nil {
                    ProgressView()
                        .frame(maxWidth: .infinity)
                }

                if let failure {
                    VStack(alignment: .leading, spacing: 8) {
                        Label(failure, systemImage: "wifi.exclamationmark")
                            .foregroundStyle(.secondary)
                        Button("Try Again") { Task { await load() } }
                    }
                }

                if let url = details?.url {
                    Link(destination: url) {
                        Label("View on the \(summary.museumName) website", systemImage: "arrow.up.right.square")
                            .font(.footnote)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 24)
        }
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
    }

    /// The artist's name, opening their page when the database knows them.
    @ViewBuilder
    private var artistLink: some View {
        if let artist = summary.artist {
            if let artistID = summary.artistID {
                NavigationLink(value: SearchRoute.artist(id: artistID, preview: nil)) {
                    HStack(spacing: 4) {
                        Text(artist)
                        Image(systemName: "chevron.right")
                            .font(.footnote.weight(.semibold))
                            .accessibilityHidden(true)
                    }
                    .font(.headline)
                }
            } else {
                Text(artist).font(.headline).foregroundStyle(.secondary)
            }
        }
    }

    /// When it was made: the museum's own wording when it has one ("Arles, January 1889"), else the year.
    private var date: String? {
        if let creatorInfo = details?.creatorInfo {
            // creatorInfo is "artist, date" ("Rembrandt van Rijn, c. 1665 - c. 1669"): drop the artist,
            // already shown above, when the first part names them.
            let parts = creatorInfo.split(separator: ",", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }
            if parts.count == 2, let artist = summary.artist, Self.sharesAWord(parts[0], artist) {
                if !parts[1].isEmpty { return parts[1] }
            } else if summary.artist.map({ !Self.sharesAWord(creatorInfo, $0) || creatorInfo.count > $0.count + 2 }) ?? true {
                return creatorInfo
            }
        }
        return summary.year.map(String.init)
    }

    /// Whether two names have a word in common, ignoring case and accents ("Rembrandt van Rijn" and "Rembrandt").
    private static func sharesAWord(_ a: String, _ b: String) -> Bool {
        func words(_ text: String) -> Set<String> {
            Set(text.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil)
                .split { !$0.isLetter }.map(String.init).filter { $0.count > 2 })
        }
        return !words(a).isDisjoint(with: words(b))
    }

    private var savedArtwork: SavedArtwork {
        SavedArtwork(summary, creatorInfo: details?.creatorInfo)
    }

    private func load() async {
        failure = nil
        do {
            details = try await search.details(for: summary.id)
            isLoaded = true
        } catch {
            guard (error as? URLError)?.code != .cancelled, !(error is CancellationError) else { return }
            failure = CloudSearch.message(for: error)
        }
    }
}

extension SavedArtwork {
    /// An artwork from the cloud, to favorite or put in the Top 5 without seeing it in person.
    init(_ artwork: CloudArtworkSummary, creatorInfo: String?) {
        self.artworkID = artwork.id
        self.title = artwork.title
        self.creatorInfo = creatorInfo ?? artwork.byline
        self.museumName = artwork.museumName
        self.imageURL = artwork.imageURL
    }
}
