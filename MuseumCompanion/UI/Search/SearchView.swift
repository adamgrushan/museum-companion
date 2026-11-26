import SwiftUI

/// Where Search's links go. Museums open through `MuseumListRoute`, as on Downloaded Museums.
enum SearchRoute: Hashable {
    case artwork(CloudArtworkSummary)
    /// `preview` (from a list) shows the name and portrait while the page loads.
    case artist(id: String, preview: CloudArtistSummary?)
    /// Every museum matching a search.
    case museums(query: String)
}

/// The Search tab: every artwork, artist and museum in the cloud, whether or not it's downloaded,
/// and people by username. With no search, rows of notable art to browse; while searching,
/// results by kind.
struct SearchView: View {
    let search: CloudSearch
    let library: MuseumLibrary
    let myMuseum: MyMuseum
    let account: Account
    let following: Following
    let catalog: ArtworkCatalog
    /// When you saw a work, and your note on it, for its page.
    let history: IdentificationHistory

    @State private var text = ""

    var body: some View {
        NavigationStack {
            Group {
                if MuseumListSearch(text).isEmpty {
                    BrowseView(search: search)
                } else {
                    SearchResultsView(query: text, search: search, library: library, account: account)
                }
            }
            .navigationTitle("Search")
            .searchable(text: $text, placement: .navigationBarDrawer(displayMode: .always),
                        prompt: "Artworks, artists, museums or people")
            .navigationDestination(for: SearchRoute.self) { route in
                switch route {
                case .artwork(let summary):
                    CloudArtworkView(summary: summary, search: search, library: library, myMuseum: myMuseum,
                                     history: history, catalog: catalog)
                case .artist(let id, let preview):
                    ArtistView(artistID: id, preview: preview, search: search)
                case .museums(let query):
                    MuseumResultsView(query: query, library: library)
                }
            }
            .navigationDestination(for: MuseumListRoute.self) { route in
                MuseumDetailView(library: library, museumID: route.museumID)
            }
            .peopleDestinations(account: account, following: following, catalog: catalog, myMuseum: myMuseum)
        }
        .task {
            await search.start()
        }
        .task {
            // Museums are searched over the catalog on this iPhone: fetch it if the launch's fetch failed.
            if library.catalog == nil, library.catalogState != .loading {
                await library.refreshCatalog()
            }
        }
    }
}

// MARK: - Browse

/// Rows of notable art, Netflix-style: the most popular works, famous artists, movements and
/// museums' highlights, each scrolling sideways.
private struct BrowseView: View {
    let search: CloudSearch

    var body: some View {
        switch search.browse {
        case .idle, .loading:
            ProgressView("Loading art…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .failed(let message):
            ContentUnavailableView {
                Label("Couldn't load art", systemImage: "wifi.exclamationmark")
            } description: {
                Text(message)
            } actions: {
                Button("Try Again") { Task { await search.reload() } }
            }
        case .loaded(let rows):
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 28) {
                    ForEach(Array(rows.enumerated()), id: \.element.id) { index, row in
                        BrowseRowView(row: row, isFeatured: index == 0)
                    }
                }
                .padding(.vertical, 12)
            }
            .refreshable { await search.reload() }
        }
    }
}

private struct BrowseRowView: View {
    let row: BrowseRow
    /// The first row: bigger posters.
    let isFeatured: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(row.title)
                .font(.title3.weight(.bold))
                .padding(.horizontal, 20)
                .accessibilityAddTraits(.isHeader)
            ScrollView(.horizontal) {
                LazyHStack(alignment: .top, spacing: 12) {
                    switch row.items {
                    case .artworks(let artworks):
                        ForEach(artworks) { artwork in
                            NavigationLink(value: SearchRoute.artwork(artwork)) {
                                PosterTile(artwork: artwork, width: isFeatured ? 168 : 124)
                            }
                            .buttonStyle(.plain)
                        }
                    case .artists(let artists):
                        ForEach(artists) { artist in
                            NavigationLink(value: SearchRoute.artist(id: artist.id, preview: artist)) {
                                ArtistBubble(artist: artist)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
                .scrollTargetLayout()
                .padding(.horizontal, 20)
            }
            .scrollIndicators(.hidden)
            .scrollTargetBehavior(.viewAligned)
        }
    }
}

// MARK: - Results

/// Results while searching: museums (from the catalog on this iPhone, with their download
/// buttons), people (by username, from the accounts server), then artists and artworks from the
/// downloaded index, most popular first. Until the index has downloaded, its progress shows in
/// their place.
private struct SearchResultsView: View {
    let query: String
    let search: CloudSearch
    let library: MuseumLibrary
    let account: Account

    @State private var cache = MuseumListCache()
    @State private var results: SearchResults?
    @State private var failure: String?
    /// Nil until searched, and when people search failed (the rest of Search works offline, so
    /// that isn't worth a message).
    @State private var people: [PersonSummary]?

    private static let museumsShown = 3
    private static let peopleShown = 3

    var body: some View {
        let museums = cache.results(for: library.catalog, search: MuseumListSearch(query)).1.byName
        List {
            if !museums.isEmpty {
                Section("Museums") {
                    ForEach(museums.prefix(Self.museumsShown)) { museum in
                        MuseumListLink(library: library, item: .listed(museum))
                    }
                    if museums.count > Self.museumsShown {
                        NavigationLink("All \(museums.count) Museums", value: SearchRoute.museums(query: query))
                    }
                }
            }
            if let people, !people.isEmpty {
                Section("People") {
                    ForEach(people.prefix(Self.peopleShown)) { person in
                        NavigationLink(value: PeopleRoute.person(person)) {
                            PersonRow(person: person, account: account)
                        }
                    }
                    if people.count > Self.peopleShown {
                        NavigationLink("All People", value: PeopleRoute.people(query: query))
                    }
                }
            }
            if search.indexState != .ready {
                SearchIndexStatus(search: search)
            } else if let results {
                if !results.artists.isEmpty {
                    Section("Artists") {
                        ForEach(results.artists) { artist in
                            NavigationLink(value: SearchRoute.artist(id: artist.id, preview: artist)) {
                                ArtistRow(artist: artist)
                            }
                        }
                    }
                }
                if !results.artworks.isEmpty {
                    Section("Artworks") {
                        ForEach(results.artworks) { artwork in
                            NavigationLink(value: SearchRoute.artwork(artwork)) {
                                ArtworkResultRow(artwork: artwork)
                            }
                        }
                    }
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
        .overlay {
            if museums.isEmpty, people?.isEmpty != false, let results, results.artists.isEmpty, results.artworks.isEmpty {
                ContentUnavailableView.search(text: query)
            }
        }
        .task(id: query) {
            // A network search: wait a little longer for typing to settle.
            try? await Task.sleep(for: .milliseconds(250))
            guard !Task.isCancelled else { return }
            do {
                let found = try await account.searchPeople(query)
                guard !Task.isCancelled else { return }
                people = found
            } catch {
                guard !Task.isCancelled else { return }
                people = nil
            }
        }
        .task(id: QueryKey(query: query, isReady: search.indexState == .ready)) {
            guard search.indexState == .ready else { return }
            // Let a burst of typing settle (searching itself takes milliseconds).
            try? await Task.sleep(for: .milliseconds(60))
            guard !Task.isCancelled else { return }
            do {
                let found = try await search.search(query)
                guard !Task.isCancelled else { return }
                results = found
                failure = nil
            } catch {
                guard !Task.isCancelled, (error as? URLError)?.code != .cancelled else { return }
                results = nil
                failure = CloudSearch.message(for: error)
            }
        }
    }
}

private struct QueryKey: Equatable {
    let query: String
    let isReady: Bool
}

/// Where the downloaded index stands, while it isn't ready: a section for a list of results.
struct SearchIndexStatus: View {
    let search: CloudSearch

    var body: some View {
        Section {
            switch search.indexState {
            case .downloading(let fraction?):
                LabeledContent("Getting search ready…") {
                    Text(fraction, format: .percent.precision(.fractionLength(0)))
                        .monospacedDigit()
                }
                .foregroundStyle(.secondary)
            case .idle, .downloading(nil), .installing:
                HStack(spacing: 10) {
                    ProgressView()
                    Text("Getting search ready…").foregroundStyle(.secondary)
                }
            case .failed(let message):
                Label(message, systemImage: "wifi.exclamationmark")
                    .foregroundStyle(.secondary)
                Button("Try Again") { Task { await search.reload() } }
            case .ready:
                EmptyView()
            }
        } footer: {
            Text("Search downloads an index of every artwork and artist once, then works offline.")
        }
    }
}

/// Every museum matching a search, with their download buttons.
private struct MuseumResultsView: View {
    let query: String
    let library: MuseumLibrary

    @State private var cache = MuseumListCache()

    var body: some View {
        let museums = cache.results(for: library.catalog, search: MuseumListSearch(query)).1.byName
        List(museums) { museum in
            MuseumListLink(library: library, item: .listed(museum))
        }
        .navigationTitle("Museums")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct ArtistRow: View {
    let artist: CloudArtistSummary

    var body: some View {
        HStack(spacing: 12) {
            ArtistPortrait(url: artist.portraitURL, name: artist.name, size: 48)
            VStack(alignment: .leading, spacing: 2) {
                Text(artist.name)
                    .font(.headline)
                Text([artist.lifespan, artist.workCount == 1 ? "1 work" : "\(artist.workCount.formatted()) works"]
                        .compactMap { $0 }.joined(separator: " · "))
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 2)
    }
}

private struct ArtworkResultRow: View {
    let artwork: CloudArtworkSummary

    var body: some View {
        HStack(spacing: 12) {
            RemoteImage(url: artwork.imageURL)
                .frame(width: 48, height: 64)
                .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
            VStack(alignment: .leading, spacing: 2) {
                Text(artwork.title)
                    .font(.headline)
                    .lineLimit(2)
                if let byline = artwork.byline {
                    Text(byline)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Text(artwork.museumName)
                    .font(.caption)
                    .foregroundStyle(.tertiary)
                    .lineLimit(1)
            }
        }
        .padding(.vertical, 2)
    }
}

// MARK: - Shared pieces

/// An artwork's image as a 3:4 poster of a fixed width, with its title and artist under it.
struct PosterTile: View {
    let artwork: CloudArtworkSummary
    var width: CGFloat = 124

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            RemoteImage(url: artwork.imageURL)
                .frame(width: width, height: width * 4 / 3)
                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            VStack(alignment: .leading, spacing: 1) {
                Text(artwork.title)
                    .font(.footnote.weight(.semibold))
                    .lineLimit(1)
                if let artist = artwork.artist {
                    Text(artist)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
            }
            .frame(width: width, alignment: .leading)
        }
        .contentShape(Rectangle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(artwork.byline.map { "\(artwork.title), \($0)" } ?? artwork.title)
    }
}

/// An artwork's image filling a 3:4 tile as wide as it's offered, for rows of five.
struct CloudArtworkTile: View {
    let artwork: CloudArtworkSummary
    var cornerRadius: CGFloat = 8

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        Color.secondary.opacity(0.15)
            .aspectRatio(3 / 4, contentMode: .fit)
            .overlay { RemoteImage(url: artwork.imageURL) }
            .clipShape(shape)
            .contentShape(shape)
    }
}

/// An artist's portrait in a circle, or their initials.
struct ArtistPortrait: View {
    let url: URL?
    let name: String
    var size: CGFloat = 96

    var body: some View {
        RemoteImage(url: url) {
            Text(initials)
                .font(.system(size: size * 0.36, weight: .semibold, design: .rounded))
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color.secondary.opacity(0.2))
        }
        // Portraits are mostly upright: keep the head when cropping to a circle.
        .frame(width: size, height: size, alignment: .top)
        .clipShape(Circle())
        .accessibilityHidden(true)
    }

    /// "VG" for Vincent van Gogh: the first letters of the first and last words.
    private var initials: String {
        let words = name.split(separator: " ").filter { $0.first?.isLetter == true }
        let letters = [words.first, words.count > 1 ? words.last : nil].compactMap { $0?.first }
        return String(letters).uppercased()
    }
}

/// An artist in a browse row: their portrait and name.
private struct ArtistBubble: View {
    let artist: CloudArtistSummary
    private let size: CGFloat = 96

    var body: some View {
        VStack(spacing: 8) {
            ArtistPortrait(url: artist.portraitURL, name: artist.name, size: size)
            Text(artist.name)
                .font(.footnote.weight(.semibold))
                .multilineTextAlignment(.center)
                .lineLimit(2)
                .frame(width: size + 8)
        }
        .contentShape(Rectangle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(artist.name)
    }
}
