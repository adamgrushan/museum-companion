import SwiftUI

/// Chooses an artwork for one Top 5 slot: your favorites first, then everything else you've
/// identified, and, once you type, every artwork in Search's index. An artwork already in another
/// slot moves to this one.
struct TopFivePicker: View {
    /// 0 to 4.
    let slot: Int
    let myMuseum: MyMuseum
    let history: IdentificationHistory
    let catalog: ArtworkCatalog

    @Environment(CloudSearch.self) private var search
    @Environment(\.dismiss) private var dismiss
    @State private var searchText = ""
    /// The index's matches for the latest search; nil until searched.
    @State private var results: [CloudArtworkSummary]?
    @State private var failure: String?

    var body: some View {
        let query = searchText.trimmingCharacters(in: .whitespaces)
        // Collection, Liked and everything else in Visits, each work once.
        let collection = history.collection(in: catalog).map(\.artwork)
        let collectedIDs = Set(collection.map(\.artworkID))
        let favorites = myMuseum.favorites.map(\.artwork).filter { !collectedIDs.contains($0.artworkID) }
        let favoriteIDs = Set(favorites.map(\.artworkID))
        let seen = history.seenArtworks(in: catalog).map(\.artwork)
            .filter { !favoriteIDs.contains($0.artworkID) && !collectedIDs.contains($0.artworkID) }
        let shownCollection = collection.filter { matches($0, query) }
        let shownFavorites = favorites.filter { matches($0, query) }
        let shownSeen = seen.filter { matches($0, query) }
        let shownIDs = Set((shownCollection + shownFavorites + shownSeen).map(\.artworkID))
        // The last search's matches stay up while a new one runs (it takes milliseconds).
        let everything = query.isEmpty ? nil : results?.filter { !shownIDs.contains($0.id) }

        NavigationStack {
            List {
                if !shownCollection.isEmpty {
                    Section { ForEach(shownCollection, content: row) } header: {
                        HStack(spacing: 8) { heading("Collection"); RedDot().padding(.top, 12) }
                    }
                }
                if !shownFavorites.isEmpty {
                    Section { ForEach(shownFavorites, content: row) } header: {
                        HStack(spacing: 8) { heading("Liked"); LikedMark().padding(.top, 12) }
                    }
                }
                if !shownSeen.isEmpty {
                    Section { ForEach(shownSeen, content: row) } header: { heading("Everything else in Visits") }
                }
                if !query.isEmpty {
                    allArtworks(everything)
                }
            }
            .listStyle(.plain)
            .searchable(text: $searchText, placement: .navigationBarDrawer(displayMode: .always),
                        prompt: "Search all works")
            .overlay {
                if query.isEmpty, collection.isEmpty, favorites.isEmpty, seen.isEmpty {
                    message("Choose any work", "Search every work in Artroom by title or artist.")
                } else if !query.isEmpty, shownCollection.isEmpty, shownFavorites.isEmpty, shownSeen.isEmpty,
                          everything?.isEmpty == true {
                    message("No results for \u{201C}\(query)\u{201D}", "Check the spelling or try another title or artist.")
                }
            }
            .roomWall(myMuseum.wallColor)
            .navigationTitle("Top 5 · No. \(slot + 1)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
            }
        }
        // Gets the index ready (downloading it the first time) if Search hasn't yet.
        .task { await search.start() }
        .task(id: PickerQuery(text: query, isReady: search.indexState == .ready)) {
            guard !query.isEmpty, search.indexState == .ready else { return }
            // Let a burst of typing settle (searching itself takes milliseconds).
            try? await Task.sleep(for: .milliseconds(60))
            guard !Task.isCancelled else { return }
            do {
                let found = try await search.search(query)
                guard !Task.isCancelled else { return }
                results = found.artworks
                failure = nil
            } catch {
                guard !Task.isCancelled, (error as? URLError)?.code != .cancelled else { return }
                results = nil
                failure = CloudSearch.message(for: error)
            }
        }
    }

    /// The index's matches, without the ones already listed above, or where the search stands.
    @ViewBuilder
    private func allArtworks(_ artworks: [CloudArtworkSummary]?) -> some View {
        if search.indexState != .ready {
            SearchIndexStatus(search: search)
        } else if let artworks {
            if !artworks.isEmpty {
                Section { ForEach(artworks, content: row) } header: { heading("All works") }
            }
        } else if let failure {
            Section {
                Text(failure)
                    .foregroundStyle(.graphite)
                    .listRowBackground(Color.clear)
            }
        } else {
            Section {
                HStack(spacing: 10) {
                    GallerySpinner()
                    Text("Searching…").foregroundStyle(.graphite)
                }
                .listRowBackground(Color.clear)
            }
        }
    }

    private func row(_ item: SavedArtwork) -> some View {
        choice(item) {
            RoomWork(item: item, catalog: catalog)
        }
    }

    private func row(_ artwork: CloudArtworkSummary) -> some View {
        choice(SavedArtwork(artwork, creatorInfo: nil)) {
            HungWork(source: .remote(artwork.imageURL), shadow: .small)
        }
    }

    private func heading(_ title: String) -> some View {
        Text(title).eyebrow()
            .padding(.top, 12)
    }

    /// An empty list's two lines: what happened, what to do.
    private func message(_ title: String, _ detail: String) -> some View {
        VStack(spacing: 4) {
            Text(title).font(.galleryHeadline)
            Text(detail).font(.newsreader(15, relativeTo: .subheadline)).foregroundStyle(.graphite)
        }
        .multilineTextAlignment(.center)
        .padding(.horizontal, 32)
    }

    private func choice(_ item: SavedArtwork, @ViewBuilder tile: () -> some View) -> some View {
        let rank = myMuseum.topFiveRank(of: item.artworkID)
        return Button {
            myMuseum.place(item, inTopFiveAt: slot)
            dismiss()
        } label: {
            HStack(spacing: 14) {
                tile()
                    .frame(width: 44, height: 44)
                VStack(alignment: .leading, spacing: 1) {
                    Text(item.title)
                        .font(.newsreader(17, italic: true, relativeTo: .body))
                        .foregroundStyle(.ink)
                        .lineLimit(2)
                    if let byline = TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)).artistAndDate {
                        Text(byline)
                            .font(.detail)
                            .foregroundStyle(.graphite)
                            .lineLimit(1)
                    }
                }
                Spacer(minLength: 8)
                if let rank {
                    Text("No. \(rank)")
                        .font(.newsreader(13, weight: .medium, relativeTo: .footnote))
                        .monospacedDigit()
                        .foregroundStyle(.ink)
                        .accessibilityLabel("Number \(rank) in your Top 5")
                }
            }
            .padding(.vertical, 4)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(Color.clear)
    }

    private func matches(_ item: SavedArtwork, _ query: String) -> Bool {
        guard !query.isEmpty else { return true }
        return [item.title, item.creatorInfo, item.museumName].compactMap { $0 }
            .contains { $0.localizedStandardContains(query) }
    }
}

private struct PickerQuery: Equatable {
    let text: String
    let isReady: Bool
}
