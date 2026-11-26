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
        let favorites = myMuseum.favorites.map(\.artwork)
        let favoriteIDs = Set(favorites.map(\.artworkID))
        let seen = history.seenArtworks(in: catalog).map(\.artwork).filter { !favoriteIDs.contains($0.artworkID) }
        let shownFavorites = favorites.filter { matches($0, query) }
        let shownSeen = seen.filter { matches($0, query) }
        let shownIDs = Set((shownFavorites + shownSeen).map(\.artworkID))
        // The last search's matches stay up while a new one runs (it takes milliseconds).
        let everything = query.isEmpty ? nil : results?.filter { !shownIDs.contains($0.id) }

        NavigationStack {
            List {
                if !shownFavorites.isEmpty {
                    Section("Favorites") { ForEach(shownFavorites, content: row) }
                }
                if !shownSeen.isEmpty {
                    Section("Seen") { ForEach(shownSeen, content: row) }
                }
                if !query.isEmpty {
                    allArtworks(everything)
                }
            }
            .searchable(text: $searchText, placement: .navigationBarDrawer(displayMode: .always),
                        prompt: "Search all artworks")
            .overlay {
                if query.isEmpty, favorites.isEmpty, seen.isEmpty {
                    ContentUnavailableView("Choose Any Artwork", systemImage: "magnifyingglass",
                                           description: Text("Search every artwork in Artroom by title or artist."))
                } else if !query.isEmpty, shownFavorites.isEmpty, shownSeen.isEmpty, everything?.isEmpty == true {
                    ContentUnavailableView.search(text: query)
                }
            }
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
                Section("All Artworks") { ForEach(artworks, content: row) }
            }
        } else if let failure {
            Section {
                Label(failure, systemImage: "wifi.exclamationmark")
                    .foregroundStyle(.secondary)
            }
        } else {
            Section {
                HStack(spacing: 10) {
                    ProgressView()
                    Text("Searching…").foregroundStyle(.secondary)
                }
            }
        }
    }

    private func row(_ item: SavedArtwork) -> some View {
        choice(item) {
            ArtworkTile(item: item, artwork: catalog.artwork(withID: item.artworkID), cornerRadius: 6)
        }
    }

    private func row(_ artwork: CloudArtworkSummary) -> some View {
        choice(SavedArtwork(artwork, creatorInfo: nil)) {
            CloudArtworkTile(artwork: artwork, cornerRadius: 6)
        }
    }

    private func choice(_ item: SavedArtwork, @ViewBuilder tile: () -> some View) -> some View {
        let rank = myMuseum.topFiveRank(of: item.artworkID)
        return Button {
            myMuseum.place(item, inTopFiveAt: slot)
            dismiss()
        } label: {
            HStack(spacing: 12) {
                tile()
                    .frame(width: 42)
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.title)
                        .font(.headline)
                        .lineLimit(2)
                    if let creator = item.creatorInfo {
                        Text(creator)
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                    if let museum = item.museumName {
                        Text(museum)
                            .font(.caption)
                            .foregroundStyle(.tertiary)
                            .lineLimit(1)
                    }
                }
                Spacer(minLength: 8)
                if let rank {
                    Text("No. \(rank)")
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(rank == slot + 1 ? Color.accentColor : .secondary)
                        .accessibilityLabel("Number \(rank) in your Top 5")
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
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
