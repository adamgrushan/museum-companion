import SwiftUI

/// An artwork from the cloud, opened from Search, on the shared `ArtworkPage`: the work, its label
/// (the artist opens their page, the museum its page), Like, your visit and note if you've seen it,
/// and the museum's text about it.
struct CloudArtworkView: View {
    /// Shown at once; the rest loads.
    let summary: CloudArtworkSummary
    let search: CloudSearch
    let library: MuseumLibrary
    let myMuseum: MyMuseum
    /// When you saw it, and your note.
    let history: IdentificationHistory
    /// The downloaded museums: an artwork in one has its museum's image link in its pack.
    let catalog: ArtworkCatalog

    /// The longer texts, once loaded (nil fields when the museum has none).
    @State private var details: CloudArtworkDetails?
    @State private var isLoaded = false
    @State private var failure: String?
    @State private var showsArtist = false
    @State private var showsMuseum = false

    var body: some View {
        let visit = history.latestVisit(to: summary.id, in: catalog)
        ScrollView {
            ArtworkPage(work: .remote(summary.imageURL),
                        viewer: ArtworkImageSource(summary, details: details, artwork: catalog.artwork(withID: summary.id)),
                        label: TombstoneLabel(summary, details: details, city: city),
                        likeItem: SavedArtwork(summary, creatorInfo: details?.creatorInfo, details: details?.details), myMuseum: myMuseum,
                        openArtist: summary.artistID == nil ? nil : { showsArtist = true },
                        openMuseum: { showsMuseum = true },
                        visit: visit, notes: visit == nil ? nil : history) {
                description
            } footer: {
                if let url = details?.url {
                    MuseumWebsiteLink(museum: summary.museumName, url: url)
                        .padding(.top, 26)
                }
            }
            .padding(.bottom, 32)
        }
        .navigationBarTitleDisplayMode(.inline)
        .roomWall(.galleryWhite)
        .navigationDestination(isPresented: $showsArtist) {
            if let artistID = summary.artistID {
                ArtistView(artistID: artistID, preview: nil, search: search)
            }
        }
        .navigationDestination(isPresented: $showsMuseum) {
            MuseumDetailView(library: library, museumID: summary.museumID)
        }
        .task { await load() }
    }

    /// The museum's description, "From the Rijksmuseum"; a spinner while it loads; Try Again if it didn't.
    @ViewBuilder private var description: some View {
        if let description = details?.description, !description.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                WallText(text: description, title: summary.title)
                Text("From the \(summary.museumName)")
                    .font(.detail)
                    .foregroundStyle(.graphite)
            }
        } else if let failure {
            VStack(alignment: .leading, spacing: 4) {
                Text("Couldn't load the description.")
                    .font(.galleryHeadline)
                Text(failure)
                    .font(.galleryBody)
                    .foregroundStyle(.graphite)
                Button("Try Again") { Task { await load() } }
                    .buttonStyle(.inkText)
                    .padding(.top, 12)
            }
        } else if !isLoaded {
            HStack(spacing: 12) {
                GallerySpinner()
                Text("Loading the description…")
                    .font(.galleryBody)
                    .foregroundStyle(.graphite)
            }
        }
    }

    private var city: String? {
        catalog.city(ofMuseum: summary.museumID) ?? library.city(ofMuseum: summary.museumID)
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
    /// An artwork from the cloud, to like or put in the Top 5 without seeing it in person.
    init(_ artwork: CloudArtworkSummary, creatorInfo: String?, details: String? = nil) {
        self.artworkID = artwork.id
        self.title = artwork.title
        self.creatorInfo = creatorInfo ?? artwork.byline
        self.museumName = artwork.museumName
        self.imageURL = artwork.imageURL
        setSize(TombstoneLabel.readDetails(details).size)
    }
}

extension MuseumLibrary {
    /// A museum's city from the museum list, for labels.
    func city(ofMuseum museumID: String) -> String? {
        catalog?.museums.first { $0.id == museumID }?.city
    }
}
