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
    /// Proportions / Scale, across from the title on every Search screen.
    @State private var isScale = false

    var body: some View {
        NavigationStack {
            Group {
                if MuseumListSearch(text).isEmpty {
                    BrowseView(search: search, isScale: isScale)
                } else {
                    SearchResultsView(query: text, search: search, library: library, account: account, isScale: $isScale)
                }
            }
            .roomWall(.galleryWhite)
            .navigationTitle("Search")
            .toolbarTitleDisplayMode(.inlineLarge)
            .toolbar {
                // The switch across from the title. While you search, the title row hides and the
                // results' Artworks heading has its own.
                ToolbarItem(placement: .largeTitle) {
                    WallTitleRow(title: "Search") {
                        ScaleSwitch(isScale: $isScale)
                    }
                }
            }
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

/// Rows of notable art: the most popular works, famous artists, movements and museums'
/// highlights, each a short wall of works on a center line that scrolls sideways.
private struct BrowseView: View {
    let search: CloudSearch
    /// Scale: every artwork row at one true scale.
    var isScale = false

    /// Browse rows' sizes, by artwork ID (browse.json has none), once looked up.
    @State private var sizes: [String: TombstoneLabel.Size]?

    var body: some View {
        switch search.browse {
        case .idle, .loading:
            LoadingMessage()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .failed(let message):
            ErrorMessage(title: "Couldn't load art", message: message) {
                Task { await search.reload() }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .loaded(let rows):
            ScrollView {
                if isScale {
                    scaleRows(rows)
                } else {
                    LazyVStack(alignment: .leading, spacing: 32) {
                        ForEach(Array(rows.enumerated()), id: \.element.id) { index, row in
                            BrowseRowView(row: row, isFeatured: index == 0)
                        }
                    }
                    .padding(.top, 16)
                    .padding(.bottom, 32)
                }
            }
            // No pull to refresh: with the search field pinned in the bar, iOS puts the refresh
            // control in the bar too, over the title's row, where it takes every tap meant for
            // Proportions / Scale. Search refreshes on launch, and Try Again retries a failure.
            .task(id: isScale ? rows.map(\.id) : []) {
                guard isScale else { return }
                let ids = rows.flatMap { row -> [String] in
                    if case .artworks(let works) = row.items { return works.map(\.id) }
                    return []
                }
                sizes = await search.sizes(for: ids)
            }
        }
    }

    /// Every artwork row at one scale for the whole screen; works whose size isn't known stay off.
    @ViewBuilder
    private func scaleRows(_ rows: [BrowseRow]) -> some View {
        if let sizes {
            Group {
                let walls = rows.map { row -> [ScaleRow.Item] in
                    guard case .artworks(let works) = row.items else { return [] }
                    return works.compactMap { work in sizes[work.id].map { ScaleRow.Item(work: work, size: $0) } }
                }
                let scale = Hanging.scale(for: walls.flatMap { $0.map(\.size) }, typical: true)
                LazyVStack(alignment: .leading, spacing: 32) {
                    ForEach(Array(rows.enumerated()), id: \.element.id) { index, row in
                        if case .artworks = row.items {
                            if !walls[index].isEmpty {
                                VStack(alignment: .leading, spacing: 16) {
                                    Text(row.title).eyebrow()
                                        .padding(.horizontal, 24)
                                    ScaleRow(items: walls[index], scale: scale)
                                }
                            }
                        } else {
                            BrowseRowView(row: row, isFeatured: false)
                        }
                    }
                }
                .padding(.top, 16)
                .padding(.bottom, 32)
            }
        } else {
            LoadingMessage(text: "Measuring the wall…")
                .frame(maxWidth: .infinity)
                .padding(.top, 80)
        }
    }
}

private struct BrowseRowView: View {
    let row: BrowseRow
    /// The first row: larger works.
    let isFeatured: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text(row.title).eyebrow()
                .padding(.horizontal, 24)
            switch row.items {
            case .artworks(let artworks):
                WorkStrip(works: artworks, size: isFeatured ? .featured : .regular, caption: \.artist)
            case .artists(let artists):
                ScrollView(.horizontal) {
                    LazyHStack(alignment: .top, spacing: 20) {
                        ForEach(artists) { artist in
                            NavigationLink(value: SearchRoute.artist(id: artist.id, preview: artist)) {
                                ArtistBubble(artist: artist)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .padding(.horizontal, 24)
                }
                .scrollIndicators(.hidden)
            }
        }
    }
}

/// Works from Search hung on one center line, each at its true proportions with the same weight,
/// its title (italic) and a caption under it, scrolling sideways.
struct WorkStrip: View {
    enum Size {
        case featured, regular

        var area: CGFloat { self == .featured ? 30_000 : 18_000 }
        var band: CGFloat { self == .featured ? 200 : 150 }
        var labelWidth: CGFloat { self == .featured ? 170 : 132 }
    }

    let works: [CloudArtworkSummary]
    var size: Size = .regular
    /// The line under the title: the artist, or (on an artist's page) the year.
    let caption: (CloudArtworkSummary) -> String?

    init(works: [CloudArtworkSummary], size: Size = .regular, caption: KeyPath<CloudArtworkSummary, String?>) {
        self.works = works
        self.size = size
        self.caption = { $0[keyPath: caption] }
    }

    init(works: [CloudArtworkSummary], size: Size = .regular, caption: @escaping (CloudArtworkSummary) -> String?) {
        self.works = works
        self.size = size
        self.caption = caption
    }

    var body: some View {
        ScrollView(.horizontal) {
            LazyHStack(alignment: .top, spacing: 28) {
                ForEach(works) { work in
                    NavigationLink(value: SearchRoute.artwork(work)) {
                        VStack(alignment: .leading, spacing: 12) {
                            HungWork(source: .remote(work.imageURL), shadow: .small,
                                     size: .area(size.area, maxHeight: size.band))
                                .frame(height: size.band)
                            VStack(alignment: .leading, spacing: 1) {
                                Text(work.title)
                                    .font(.newsreader(15, italic: true, relativeTo: .subheadline))
                                    .foregroundStyle(.ink)
                                    .lineLimit(2)
                                if let caption = caption(work) {
                                    Text(caption)
                                        .font(.detail)
                                        .foregroundStyle(.graphite)
                                        .lineLimit(1)
                                }
                            }
                            .frame(width: size.labelWidth, alignment: .leading)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(work.byline.map { "\(work.title), \($0)" } ?? work.title)
                    .accessibilityAddTraits(.isLink)
                }
            }
            .padding(.horizontal, 24)
        }
        .scrollIndicators(.hidden)
        .scrollClipDisabled()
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
    /// Scale: the artworks on one wall at true scale, the visitor walking along. Its switch is also on
    /// the Artworks heading, as iOS hides the bar while the search field is active.
    @Binding var isScale: Bool

    @State private var cache = MuseumListCache()
    @State private var results: SearchResults?
    @State private var failure: String?
    /// Nil until searched, and when people search failed (the rest of Search works offline, so
    /// that isn't worth a message).
    @State private var people: [PersonSummary]?

    private static let museumsShown = 3
    private static let peopleShown = 3

    var body: some View {
        let museums = cache.results(for: library.catalog, search: MuseumListSearch(query)).1.bestFirst
        let peopleFirst = query.hasPrefix("@")
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                if peopleFirst { peopleSection }
                if search.indexState != .ready {
                    List { SearchIndexStatus(search: search) }
                        .frame(height: 140)
                        .scrollDisabled(true)
                } else if let results {
                    if !results.artworks.isEmpty {
                        HStack(alignment: .firstTextBaseline) {
                            Text("Artworks").eyebrow()
                            Spacer(minLength: 16)
                            ScaleSwitch(isScale: $isScale)
                        }
                        .padding(.horizontal, 24)
                        .padding(.top, 32)
                        if isScale {
                            scaleWall(results.artworks)
                        } else {
                            ArtworkResultGrid(artworks: results.artworks)
                                .padding(.horizontal, 24)
                                .padding(.top, 16)
                        }
                    }
                    if !results.artists.isEmpty {
                        heading("Artists")
                        rows(results.artists) { artist in
                            NavigationLink(value: SearchRoute.artist(id: artist.id, preview: artist)) {
                                ArtistRow(artist: artist)
                            }
                        }
                    }
                } else if let failure {
                    ErrorMessage(title: "Couldn't search", message: failure)
                        .padding(.top, 40)
                } else {
                    HStack(spacing: 10) {
                        GallerySpinner()
                        Text("Searching…").foregroundStyle(.graphite)
                    }
                    .padding(.horizontal, 24)
                    .padding(.top, 24)
                }
                if !museums.isEmpty {
                    heading("Museums")
                    rows(Array(museums.prefix(Self.museumsShown))) { museum in
                        MuseumListLink(library: library, item: .listed(museum))
                    }
                    if museums.count > Self.museumsShown {
                        RoomMoreLink(title: "All \(museums.count) museums", route: SearchRoute.museums(query: query))
                            .padding(.horizontal, 24)
                            .padding(.top, 12)
                    }
                }
                if !peopleFirst { peopleSection }
            }
            .padding(.bottom, 32)
        }
        .scrollDismissesKeyboard(.immediately)
        .overlay {
            if museums.isEmpty, people?.isEmpty != false, let results, results.artists.isEmpty, results.artworks.isEmpty {
                VStack(spacing: 4) {
                    Text("No results for \u{201C}\(query)\u{201D}").font(.galleryHeadline)
                    Text("Check the spelling or try another title, artist or museum.")
                        .font(.newsreader(15, relativeTo: .subheadline))
                        .foregroundStyle(.graphite)
                }
                .multilineTextAlignment(.center)
                .padding(.horizontal, 32)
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

extension SearchResultsView {
    /// The results at true scale on one wall, fitted to the largest; those whose size isn't known
    /// are listed below it.
    @ViewBuilder
    func scaleWall(_ artworks: [CloudArtworkSummary]) -> some View {
        let sized = artworks.compactMap { work in work.size.map { ScaleRow.Item(work: work, size: $0) } }
        let unsized = artworks.filter { $0.size == nil }
        if !sized.isEmpty {
            ScaleRow(items: sized, scale: Hanging.scale(for: sized.map(\.size)), walks: true)
                .padding(.top, 16)
        }
        if !unsized.isEmpty {
            if !sized.isEmpty {
                Text("Size not known")
                    .font(.detail)
                    .foregroundStyle(.graphite)
                    .padding(.horizontal, 24)
                    .padding(.top, 24)
            }
            ArtworkResultGrid(artworks: unsized)
                .padding(.horizontal, 24)
                .padding(.top, 16)
        }
    }

    @ViewBuilder var peopleSection: some View {
        if let people, !people.isEmpty {
            heading("People")
            rows(Array(people.prefix(Self.peopleShown))) { person in
                NavigationLink(value: PeopleRoute.person(person)) {
                    PersonRow(person: person, account: account)
                }
            }
            if people.count > Self.peopleShown {
                RoomMoreLink(title: "All people", route: PeopleRoute.people(query: query))
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
            }
        }
    }

    func heading(_ title: String) -> some View {
        Text(title).eyebrow()
            .padding(.horizontal, 24)
            .padding(.top, 32)
    }

    /// Plain rows separated by hairlines, where the art meets the list.
    func rows<Item: Identifiable, Row: View>(_ items: [Item], @ViewBuilder row: @escaping (Item) -> Row) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(items) { item in
                row(item)
                    .buttonStyle(.plain)
                    .frame(maxWidth: .infinity, minHeight: 56, alignment: .leading)
                    .overlay(alignment: .bottom) { Rectangle().fill(.hairline).frame(height: 1) }
            }
        }
        .padding(.horizontal, 24)
        .padding(.top, 8)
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

/// Every museum matching a search, best match first, with their download buttons.
private struct MuseumResultsView: View {
    let query: String
    let library: MuseumLibrary

    @State private var cache = MuseumListCache()

    var body: some View {
        let museums = cache.results(for: library.catalog, search: MuseumListSearch(query)).1.bestFirst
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
            ArtistPortrait(url: artist.portraitURL, name: artist.name, size: 40)
            VStack(alignment: .leading, spacing: 2) {
                Text(artist.name)
                    .font(.galleryHeadline)
                Text([artist.lifespan, artist.workCount == 1 ? "1 work" : "\(artist.workCount.formatted()) works"]
                        .compactMap { $0 }.joined(separator: " · "))
                    .font(.detail)
                    .foregroundStyle(.graphite)
            }
        }
        .padding(.vertical, 4)
    }
}

/// Works found, in rows of three at true proportions, each row on one center line, with title and year.
private struct ArtworkResultGrid: View {
    let artworks: [CloudArtworkSummary]

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 18, alignment: .top), count: 3)

    var body: some View {
        LazyVGrid(columns: columns, alignment: .leading, spacing: 24) {
            ForEach(artworks) { work in
                NavigationLink(value: SearchRoute.artwork(work)) {
                    VStack(alignment: .leading, spacing: 10) {
                        HungWork(source: .remote(work.imageURL), shadow: .small)
                            .frame(maxWidth: .infinity, maxHeight: 110, alignment: .leading)
                            .frame(height: 110)
                        VStack(alignment: .leading, spacing: 1) {
                            Text(work.title)
                                .font(.newsreader(14, italic: true, relativeTo: .footnote))
                                .foregroundStyle(.ink)
                                .lineLimit(2)
                            Text(work.year.map(String.init) ?? work.artist ?? "")
                                .font(.newsreader(12, relativeTo: .caption))
                                .monospacedDigit()
                                .foregroundStyle(.graphite)
                                .lineLimit(1)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(work.byline.map { "\(work.title), \($0)" } ?? work.title)
                .accessibilityAddTraits(.isLink)
            }
        }
    }
}

// MARK: - Shared pieces

/// An artist's portrait in a circle, or their initials.
struct ArtistPortrait: View {
    let url: URL?
    let name: String
    var size: CGFloat = 96

    var body: some View {
        RemoteImage(url: url) {
            Text(initials)
                .font(.newsreader(size * 0.36, weight: .medium))
                .foregroundStyle(.ink)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(.floor)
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
                .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                .multilineTextAlignment(.center)
                .lineLimit(2)
                .frame(width: size + 8)
        }
        .contentShape(Rectangle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(artist.name)
    }
}
