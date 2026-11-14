import SwiftUI

/// The Museums tab: every museum in the cloud catalog, to download ahead of a visit.
///
/// "On This iPhone" (installed, downloading, installing or failed) comes first, then every museum
/// by country. The catalog lists ~1,000 museums, so it's sorted and grouped once per catalog and
/// filtered once per search, not on every redraw. Each row reads its own download status, so
/// progress redraws the visible rows and the "On This iPhone" section, not the whole list.
struct MuseumsView: View {
    let library: MuseumLibrary

    @State private var searchText = ""
    @State private var cache = MuseumListCache()
    /// The first appearance's catalog fetch has been started (it only happens once).
    @State private var requestedCatalog = false

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("Museums")
                .navigationDestination(for: MuseumListRoute.self) { route in
                    MuseumDetailView(library: library, museumID: route.museumID)
                }
        }
        .task {
            // The fetch at launch has usually loaded the list by now. If it hasn't (it failed,
            // and there's no saved copy yet), try once more.
            guard !requestedCatalog else { return }
            requestedCatalog = true
            if library.catalog == nil, library.catalogState != .loading {
                refreshCatalog()
            }
        }
    }

    @ViewBuilder
    private var content: some View {
        if library.catalog == nil, library.installed.isEmpty {
            switch library.catalogState {
            case .failed(let message):
                ContentUnavailableView {
                    Label("Couldn't load museums", systemImage: "wifi.exclamationmark")
                } description: {
                    Text(message)
                } actions: {
                    Button("Try Again", action: refreshCatalog)
                }
            case .idle, .loading:
                ProgressView("Loading museums…")
            }
        } else {
            list
        }
    }

    private var list: some View {
        let search = MuseumListSearch(searchText)
        let (directory, results) = cache.results(for: library.catalog, search: search)
        // Installed museums the catalog doesn't list: offline with no saved copy, or dropped from it.
        let unlisted = library.installed.values.filter {
            !directory.contains($0.id) && search.matches(name: $0.name, city: $0.city, country: $0.country)
        }
        return List {
            OnThisIPhoneSection(library: library, candidates: results.byName, unlisted: unlisted)
            ForEach(results.countries) { country in
                Section(country.title) {
                    ForEach(country.museums) { museum in
                        MuseumListLink(library: library, item: .listed(museum))
                    }
                }
            }
            catalogFooter
        }
        .searchable(text: $searchText, prompt: "Museums, cities or countries")
        .refreshable { [library] in
            await library.refreshCatalog()
        }
        .overlay {
            if library.catalog != nil, results.byName.isEmpty, unlisted.isEmpty {
                if search.isEmpty {
                    ContentUnavailableView("No museums to show", systemImage: "building.columns",
                                           description: Text("Pull down to check again."))
                } else {
                    ContentUnavailableView.search(text: searchText)
                }
            }
        }
    }

    /// The end of the list: how the last catalog fetch went, when there's something to say.
    @ViewBuilder
    private var catalogFooter: some View {
        if library.catalog == nil {
            // Only installed museums are listed so far (offline, with no saved copy of the list).
            Section {
                switch library.catalogState {
                case .failed(let message):
                    Label(message, systemImage: "wifi.exclamationmark")
                        .foregroundStyle(.secondary)
                    Button("Try Again", action: refreshCatalog)
                case .idle, .loading:
                    HStack(spacing: 10) {
                        ProgressView()
                        Text("Loading museums…")
                            .foregroundStyle(.secondary)
                    }
                }
            }
        } else if case .failed = library.catalogState {
            // The list is the saved copy: say so, quietly.
            Section {
            } footer: {
                Text("Couldn't update the list. Pull down to try again.")
            }
        }
    }

    /// Fetch the list again. Not tied to this view, so switching tabs doesn't cancel it.
    private func refreshCatalog() {
        Task { await library.refreshCatalog() }
    }
}

/// How museum downloads are described, here and on a museum's page.
enum MuseumDownloadFormat {
    /// "42 MB".
    static func size(_ bytes: Int64) -> String {
        bytes.formatted(.byteCount(style: .file))
    }

    /// Whole percent done, rounded down, so it only says 100 once the download is complete.
    static func percent(_ fraction: Double) -> Int {
        guard fraction.isFinite else { return 0 }
        return Int((min(max(fraction, 0), 1) * 100).rounded(.down))
    }
}

// MARK: - Rows

/// "On This iPhone": installed museums, and any downloading, installing or failed. A view of its
/// own because it reads every listed museum's status: download progress redraws this section
/// (and the visible rows), not the whole list.
private struct OnThisIPhoneSection: View {
    let library: MuseumLibrary
    /// Catalog museums matching the search, by name.
    let candidates: [CloudMuseum]
    /// Installed museums the catalog doesn't list, matching the search.
    let unlisted: [InstalledMuseum]

    var body: some View {
        let items = self.items
        if !items.isEmpty {
            Section("On This iPhone") {
                ForEach(items) { item in
                    MuseumListLink(library: library, item: item)
                }
            }
        }
    }

    private var items: [MuseumListItem] {
        // Installed ones stay here whatever the catalog now says about them (pack withdrawn,
        // or rebuilt for a newer app).
        let listed = candidates
            .filter { library.installed[$0.id] != nil || Self.isOnItsWay(library.status(of: $0)) }
            .map(MuseumListItem.listed)
        guard !unlisted.isEmpty else { return listed }
        return (listed + unlisted.map(MuseumListItem.unlisted)).sorted(by: MuseumListItem.byName)
    }

    private static func isOnItsWay(_ status: MuseumLibrary.Status) -> Bool {
        switch status {
        case .downloading, .installing, .installed, .updateAvailable, .failed: true
        case .comingSoon, .needsAppUpdate, .available: false
        }
    }
}

/// A museum's row, opening its page. The trailing control downloads, cancels or retries in place.
private struct MuseumListLink: View {
    let library: MuseumLibrary
    let item: MuseumListItem

    var body: some View {
        let status = self.status
        NavigationLink(value: MuseumListRoute(museumID: item.id)) {
            MuseumListRow(item: item, status: status, onDownload: download, onCancel: cancel)
        }
        // VoiceOver: the row's own action, without having to find the small control.
        .accessibilityActions {
            switch status {
            case .available: Button("Download", action: download)
            case .updateAvailable: Button("Update", action: download)
            case .failed: Button("Try Again", action: download)
            case .downloading: Button("Cancel Download", action: cancel)
            case .comingSoon, .needsAppUpdate, .installing, .installed: EmptyView()
            }
        }
    }

    /// An installed museum the catalog doesn't list can't be downloaded, only opened and removed.
    private var status: MuseumLibrary.Status {
        switch item {
        case .listed(let museum): library.status(of: museum)
        case .unlisted(let museum): .installed(museum)
        }
    }

    private func download() {
        if case .listed(let museum) = item { library.download(museum) }
    }

    private func cancel() {
        library.cancelDownload(of: item.id)
    }
}

/// Name, location and (after a failed download) why, with the status control on the trailing
/// edge, or under the text at the largest text sizes.
private struct MuseumListRow: View {
    let item: MuseumListItem
    let status: MuseumLibrary.Status
    let onDownload: @MainActor () -> Void
    let onCancel: @MainActor () -> Void

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8))
            : AnyLayout(HStackLayout(spacing: 12))
        layout {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.name)
                    .font(.headline)
                if let location = item.location {
                    Text(location)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
                if case .failed(let message) = status {
                    Text(message)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            MuseumStatusControl(status: status, onDownload: onDownload, onCancel: onCancel)
        }
        .padding(.vertical, 2)
    }
}

/// The row's trailing control: download (with its size), progress (tap to cancel), installing,
/// installed, update, retry, or why it can't be downloaded. Its buttons are borderless or
/// bordered, so tapping them doesn't also open the museum's page.
private struct MuseumStatusControl: View {
    let status: MuseumLibrary.Status
    let onDownload: @MainActor () -> Void
    let onCancel: @MainActor () -> Void

    var body: some View {
        switch status {
        case .available(let size):
            let sizeText = MuseumDownloadFormat.size(size)
            Button(action: onDownload) {
                HStack(spacing: 6) {
                    Text(sizeText)
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                    Image(systemName: "arrow.down.circle")
                        .font(.title2)
                }
                .frame(minHeight: 44)
                .contentShape(.rect)
            }
            .buttonStyle(.borderless)
            .accessibilityLabel("Download, \(sizeText)")
        case .downloading(let fraction):
            Button(action: onCancel) {
                MuseumDownloadRing(fraction: fraction)
                    .frame(minWidth: 44, minHeight: 44)
                    .contentShape(.rect)
            }
            .buttonStyle(.borderless)
            .accessibilityLabel(fraction.map { "Downloading, \(MuseumDownloadFormat.percent($0)) percent" } ?? "Downloading")
            .accessibilityHint("Double-tap to cancel")
        case .installing:
            HStack(spacing: 6) {
                ProgressView()
                    .controlSize(.small)
                Text("Installing")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            .accessibilityElement(children: .combine)
        case .installed:
            Image(systemName: "checkmark.circle.fill")
                .font(.title2)
                .foregroundStyle(.tint)
                .accessibilityLabel("Downloaded")
        case .updateAvailable(_, let size):
            Button("Update", action: onDownload)
                .buttonStyle(.bordered)
                .buttonBorderShape(.capsule)
                .controlSize(.small)
                .accessibilityHint("Downloads \(MuseumDownloadFormat.size(size))")
        case .failed:
            Button(action: onDownload) {
                Image(systemName: "arrow.clockwise.circle")
                    .font(.title2)
                    .frame(minWidth: 44, minHeight: 44)
                    .contentShape(.rect)
            }
            .buttonStyle(.borderless)
            .accessibilityLabel("Try Again")
        case .comingSoon:
            Text("Coming soon")
                .font(.caption)
                .foregroundStyle(.secondary)
        case .needsAppUpdate:
            Text("Needs app update")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
    }
}

/// Download progress as a ring around a stop glyph, like Music's. Until the download's size is
/// known it spins (or, with Reduce Motion, shows just the track).
private struct MuseumDownloadRing: View {
    let fraction: Double?

    @ScaledMetric(relativeTo: .title2) private var diameter: CGFloat = 26
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        ZStack {
            Circle()
                .stroke(.tint.opacity(0.25), lineWidth: 2.5)
            if let fraction {
                arc(to: fraction.isFinite ? min(max(fraction, 0.02), 1) : 0.02)
                    .rotationEffect(.degrees(-90))
                    .animation(.linear(duration: 0.25), value: fraction)
            } else if !reduceMotion {
                TimelineView(.animation) { context in
                    let turn = context.date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 1)
                    arc(to: 0.25)
                        .rotationEffect(.degrees(turn * 360))
                }
            }
            RoundedRectangle(cornerRadius: diameter * 0.05)
                .fill(.tint)
                .frame(width: diameter * 0.3, height: diameter * 0.3)
        }
        .frame(width: diameter, height: diameter)
    }

    private func arc(to end: Double) -> some View {
        Circle()
            .trim(from: 0, to: end)
            .stroke(.tint, style: StrokeStyle(lineWidth: 2.5, lineCap: .round))
    }
}

// MARK: - Model

/// A row of the Museums list: a museum in the catalog, or an installed one the catalog doesn't list.
private enum MuseumListItem: Identifiable, Hashable {
    case listed(CloudMuseum)
    case unlisted(InstalledMuseum)

    var id: String {
        switch self {
        case .listed(let museum): museum.id
        case .unlisted(let museum): museum.id
        }
    }

    var name: String {
        switch self {
        case .listed(let museum): museum.name
        case .unlisted(let museum): museum.name
        }
    }

    var location: String? {
        switch self {
        case .listed(let museum): museum.location
        case .unlisted(let museum): museum.location
        }
    }

    static func byName(_ a: MuseumListItem, _ b: MuseumListItem) -> Bool {
        MuseumListDirectory.precedes(name: a.name, id: a.id, name: b.name, id: b.id)
    }
}

/// Opens a museum's page by museum ID; the page looks the museum up itself, so it stays current.
private struct MuseumListRoute: Hashable {
    let museumID: String
}

/// A search of the museum list. Every word typed has to appear in the museum's name, city or
/// country, ignoring case and accents: "musee paris" finds the Musée d'Orsay.
private struct MuseumListSearch: Equatable {
    let words: [String]

    init(_ text: String) {
        words = Self.fold(text).split(whereSeparator: \.isWhitespace).map(String.init)
    }

    var isEmpty: Bool { words.isEmpty }

    /// `key` is from `key(name:city:country:)`.
    func matches(_ key: String) -> Bool {
        words.allSatisfy { key.contains($0) }
    }

    func matches(name: String, city: String?, country: String?) -> Bool {
        isEmpty || matches(Self.key(name: name, city: city, country: country))
    }

    /// What a museum is found by.
    static func key(name: String, city: String?, country: String?) -> String {
        fold([name, city, country].compactMap { $0 }.joined(separator: "\n"))
    }

    /// Lowercased and without accents, with curly apostrophes made straight (the keyboard types
    /// "d’Orsay", catalogs tend to say "d'Orsay").
    static func fold(_ text: String) -> String {
        text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil)
            .replacingOccurrences(of: "’", with: "'")
    }
}

/// The catalog's museums in list order: by name, and grouped by country (A–Z, then "Other" for
/// museums without one), with what search matches against folded ahead of time.
private struct MuseumListDirectory {
    struct Country: Identifiable {
        let id: String
        let title: String
        let museums: [CloudMuseum]
    }

    struct Results {
        /// Every matching museum, by name.
        var byName: [CloudMuseum] = []
        /// The matching museums by country; countries without a match are left out.
        var countries: [Country] = []
    }

    private struct Entry {
        let museum: CloudMuseum
        let searchKey: String
    }

    private struct CountryGroup {
        /// Nil for museums without a country.
        let country: String?
        /// Into `entries`, so already by name.
        let indices: [Int]

        var id: String { country.map { "country:\($0)" } ?? "other" }
        var title: String { country ?? "Other" }

        static func precedes(_ a: CountryGroup, _ b: CountryGroup) -> Bool {
            switch (a.country, b.country) {
            case let (a?, b?): a.localizedStandardCompare(b) == .orderedAscending
            case (_?, nil): true
            case (nil, _): false
            }
        }
    }

    /// By name.
    private let entries: [Entry]
    private let groups: [CountryGroup]
    private let ids: Set<String>
    /// The results with no search.
    private let all: Results

    init(catalog: CloudCatalog?) {
        // A duplicated ID (a broken catalog) would confuse the list's rows: keep the first.
        var ids = Set<String>()
        let museums = (catalog?.museums ?? []).filter { ids.insert($0.id).inserted }
        let entries = museums
            .map { (museum: $0, sortKey: MuseumListSearch.fold($0.name)) }
            .sorted { ($0.sortKey, $0.museum.id) < ($1.sortKey, $1.museum.id) }
            .map { Entry(museum: $0.museum,
                         searchKey: MuseumListSearch.key(name: $0.museum.name, city: $0.museum.city, country: $0.museum.country)) }

        var indicesByCountry: [String?: [Int]] = [:]
        for (index, entry) in entries.enumerated() {
            indicesByCountry[Self.country(of: entry.museum), default: []].append(index)
        }
        let groups = indicesByCountry
            .map { CountryGroup(country: $0.key, indices: $0.value) }
            .sorted(by: CountryGroup.precedes)

        self.entries = entries
        self.groups = groups
        self.ids = ids
        self.all = Self.results(entries: entries, groups: groups, matched: nil)
    }

    func contains(_ museumID: String) -> Bool {
        ids.contains(museumID)
    }

    func results(matching search: MuseumListSearch) -> Results {
        guard !search.isEmpty else { return all }
        let matched = entries.map { search.matches($0.searchKey) }
        return Self.results(entries: entries, groups: groups, matched: matched)
    }

    /// The order used everywhere on the list: by name ignoring case and accents, then by ID.
    static func precedes(name a: String, id aID: String, name b: String, id bID: String) -> Bool {
        (MuseumListSearch.fold(a), aID) < (MuseumListSearch.fold(b), bID)
    }

    /// `matched[i]` says whether `entries[i]` is in; nil means every entry is.
    private static func results(entries: [Entry], groups: [CountryGroup], matched: [Bool]?) -> Results {
        func isIn(_ index: Int) -> Bool { matched?[index] ?? true }
        return Results(
            byName: entries.indices.filter(isIn).map { entries[$0].museum },
            countries: groups.compactMap { group in
                let museums = group.indices.filter(isIn).map { entries[$0].museum }
                return museums.isEmpty ? nil : Country(id: group.id, title: group.title, museums: museums)
            }
        )
    }

    private static func country(of museum: CloudMuseum) -> String? {
        guard let country = museum.country?.trimmingCharacters(in: .whitespacesAndNewlines), !country.isEmpty else {
            return nil
        }
        return country
    }
}

/// The sorted catalog and the current search's results, kept between redraws: rebuilt only when
/// the catalog or the search changes, never because a row's download status did.
@MainActor
private final class MuseumListCache {
    private var catalog: CloudCatalog?
    private var search = MuseumListSearch("")
    private var directory = MuseumListDirectory(catalog: nil)
    private var results = MuseumListDirectory.Results()

    func results(for catalog: CloudCatalog?, search: MuseumListSearch) -> (MuseumListDirectory, MuseumListDirectory.Results) {
        if catalog != self.catalog {
            directory = MuseumListDirectory(catalog: catalog)
            results = directory.results(matching: search)
        } else if search != self.search {
            results = directory.results(matching: search)
        }
        // Keep the newest copy even when it's equal, so the next comparison is an identity check.
        self.catalog = catalog
        self.search = search
        return (directory, results)
    }
}
