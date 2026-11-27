import Foundation
import Observation

/// Where Search's files are: `index.json` in the public bucket (docs/search.md). Launch with
/// `-SearchIndexURL http://localhost:8000/v1/search/index.json` to test a local build.
enum SearchConfig {
    static let defaultIndexURL = URL(string: "https://pub-55fc0026df1747d89703fd0c2a0f5f33.r2.dev/v1/search/index.json")!

    static var indexURL: URL {
        if let override = UserDefaults.standard.string(forKey: "SearchIndexURL"),
           let url = URL(string: override), url.scheme != nil {
            return url
        }
        return defaultIndexURL
    }
}

// MARK: - What Search shows

/// An artwork anywhere in the cloud, as listed in browse rows, search results and on artist pages.
struct CloudArtworkSummary: Hashable, Identifiable, Sendable {
    /// `<museum-id>/<object number>`, the same as `Artwork.id`.
    let id: String
    let title: String
    let artist: String?
    let artistID: String?
    let museumID: String
    let museumName: String
    /// The year it was made, when known.
    let year: Int?
    let imageURL: URL
    /// Its size, for View at scale: from the index (built with sizes since 2026-11-27), else from
    /// the size corrections. Browse rows get theirs with `CloudSearch.sizes(for:)`.
    var size: TombstoneLabel.Size? = nil

    /// "Rembrandt van Rijn, 1642", "Rembrandt van Rijn", "1642" or nil.
    var byline: String? {
        let parts = [artist, year.map(String.init)].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: ", ")
    }
}

/// An artist, as listed in browse rows and search results.
struct CloudArtistSummary: Codable, Hashable, Identifiable, Sendable {
    /// A Wikidata ID ("Q5593"), or "n:" and the name for artists without one.
    let id: String
    let name: String
    let born: Int?
    let died: Int?
    let portraitURL: URL?
    let workCount: Int

    /// "1853–1890", "born 1937", or nil.
    var lifespan: String? {
        switch (born, died) {
        case let (born?, died?): "\(born)–\(died)"
        case let (born?, nil): "born \(born)"
        case let (nil, died?): "died \(died)"
        case (nil, nil): nil
        }
    }
}

/// An artist's page.
struct CloudArtist: Hashable, Sendable {
    let id: String
    let name: String
    let born: Int?
    let died: Int?
    let portraitURL: URL?
    let workCount: Int
    /// Up to three sentences from English Wikipedia (CC BY-SA), shown with `bioURL`.
    let bio: String?
    let bioURL: URL?
    /// e.g. "Photo: Jane Doe, CC BY-SA 4.0".
    let portraitCredit: String?
    let portraitPage: URL?
    /// Up to 5, most popular first.
    let popular: [CloudArtworkSummary]
    /// Up to 5, latest made first.
    let recent: [CloudArtworkSummary]

    var summary: CloudArtistSummary {
        CloudArtistSummary(id: id, name: name, born: born, died: died, portraitURL: portraitURL, workCount: workCount)
    }
}

/// An artwork's longer texts, from its details file.
struct CloudArtworkDetails: Decodable, Hashable, Sendable {
    /// e.g. "Rembrandt van Rijn, 1642".
    let creatorInfo: String?
    /// Medium and size.
    let details: String?
    /// The museum's own English text.
    let description: String?
    /// The work's page on the museum's website.
    let url: URL?
    /// The museum's own image, in its own form (`MuseumImageURL` turns it into an image URL):
    /// larger than Search's image, for the full-screen viewer.
    let imageURL: URL?
    let wikidataID: String?
}

/// A row of the Search tab's browse screen.
struct BrowseRow: Identifiable, Sendable {
    enum Items: Sendable {
        case artworks([CloudArtworkSummary])
        case artists([CloudArtistSummary])
    }

    let id: String
    let title: String
    let items: Items

    var isEmpty: Bool {
        switch items {
        case .artworks(let artworks): artworks.isEmpty
        case .artists(let artists): artists.isEmpty
        }
    }
}

struct SearchResults: Sendable {
    let artists: [CloudArtistSummary]
    let artworks: [CloudArtworkSummary]

    static let empty = SearchResults(artists: [], artworks: [])
}

// MARK: - Files (docs/search.md, "Published files")

struct SearchIndexFile: Codable, Sendable {
    struct Archive: Codable, Sendable {
        let url: String
        let size: Int64
        let sha256: String
    }

    struct Details: Codable, Sendable {
        /// With "{shard}" for the shard number.
        let url: String
        let shardCount: Int
    }

    struct File: Codable, Sendable {
        let url: String
    }

    let formatVersion: Int
    let version: String
    let search: Archive
    let browse: File
    let details: Details
    let images: String

    static let supportedFormat = 1
}

private struct BrowseFile: Decodable {
    struct Row: Decodable {
        let id: String
        let title: String
        let kind: String
        let artworks: [Artwork]?
        let artists: [CloudArtistSummary]?
    }

    struct Artwork: Decodable {
        let id: String
        let title: String
        let artist: String?
        let artistID: String?
        let museumID: String
        let museumName: String
        let year: Int?
        /// "<museum-id>/<hash>".
        let image: String
    }

    let rows: [Row]
}

// MARK: - Client

/// Search's data: the browse rows (fetched at once), the downloaded full-text index of every artwork
/// and artist (fetched in the background, kept on the phone and searched there), and artworks'
/// longer texts (fetched when a page opens).
@MainActor @Observable
final class CloudSearch {
    enum BrowseState {
        case idle
        case loading
        case loaded([BrowseRow])
        case failed(String)

        var isLoaded: Bool {
            if case .loaded = self { true } else { false }
        }
    }

    enum IndexState: Equatable {
        case idle
        /// Fraction downloaded, when known.
        case downloading(Double?)
        case installing
        case ready
        case failed(String)
    }

    private(set) var browse: BrowseState = .idle
    private(set) var indexState: IndexState = .idle

    /// The newest index.json known: where the browse rows, details files and images are.
    @ObservationIgnored private var files: SearchIndexFile?
    /// The index.json whose full-text index is open.
    @ObservationIgnored private var index: SearchIndexFile?
    @ObservationIgnored private var database: SearchDatabase?
    @ObservationIgnored private var startTask: Task<Void, Never>?
    @ObservationIgnored private let session: URLSession
    @ObservationIgnored private let storage = SearchStorage()

    init(session: URLSession = .shared) {
        self.session = session
    }

    /// At first sight of the Search tab: open the index already on the phone, then check for a
    /// newer one, show its browse rows and download it in the background. Runs once at a time.
    func start(force: Bool = false) async {
        if let startTask, !force {
            await startTask.value
            return
        }
        let task = Task { await self.refresh() }
        startTask = task
        await task.value
    }

    /// Retry after a failure (pull to refresh, Try Again).
    func reload() async {
        startTask = nil
        await start(force: true)
    }

    private func refresh() async {
        // The copy on the phone first: Search works offline, and opens at once.
        if database == nil, let saved = storage.savedIndex(), storage.hasDatabase(for: saved) {
            files = files ?? saved
            await open(saved)
            await loadBrowse(for: saved, quietly: true)
        }

        let latest: SearchIndexFile
        do {
            latest = try await fetchIndex()
            files = latest
        } catch {
            let message = CloudSearch.message(for: error)
            // Search keeps working from the copy on the phone, but rows that never loaded say so
            // (with Try Again) rather than spin forever.
            if index == nil { indexState = .failed(message) }
            if !browse.isLoaded { browse = .failed(message) }
            return
        }
        if latest.version != index?.version || database == nil {
            await loadBrowse(for: latest, quietly: false)
            await install(latest)
        } else if !browse.isLoaded {
            // Same index, but its rows didn't load from the copy on the phone's address (or failed).
            await loadBrowse(for: latest, quietly: false)
        }
    }

    private func fetchIndex() async throws -> SearchIndexFile {
        var request = URLRequest(url: SearchConfig.indexURL, cachePolicy: .reloadRevalidatingCacheData, timeoutInterval: 20)
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        let (data, response) = try await session.data(for: request)
        try Self.check(response)
        let index = try JSONDecoder().decode(SearchIndexFile.self, from: data)
        guard index.formatVersion == SearchIndexFile.supportedFormat else { throw CloudSearchError.needsAppUpdate }
        return index
    }

    private func loadBrowse(for index: SearchIndexFile, quietly: Bool) async {
        if !quietly {
            // Rows already showing stay while newer ones load.
            if case .loaded = browse {} else { browse = .loading }
        }
        do {
            let url = try Self.resolve(index.browse.url)
            let (data, response) = try await session.data(from: url)
            try Self.check(response)
            let file = try JSONDecoder().decode(BrowseFile.self, from: data)
            let imageBase = try Self.resolve(index.images)
            browse = .loaded(file.rows.map { Self.row($0, imageBase: imageBase) }.filter { !$0.isEmpty })
        } catch {
            if quietly { return }
            if case .loaded = browse { return }
            browse = .failed(CloudSearch.message(for: error))
        }
    }

    /// Downloads, checks and opens a new index, then removes older ones.
    private func install(_ latest: SearchIndexFile) async {
        indexState = .downloading(nil)
        do {
            let archiveURL = try Self.resolve(latest.search.url)
            let archive = try await download(archiveURL) { [weak self] fraction in
                self?.indexState = .downloading(fraction)
            }
            indexState = .installing
            let storage = self.storage
            try await Task.detached(priority: .utility) {
                defer { try? FileManager.default.removeItem(at: archive) }
                try PackInstaller.verify(archive, size: latest.search.size, sha256: latest.search.sha256)
                try storage.install(archive, as: latest)
            }.value
            await open(latest)
            storage.removeOtherVersions(keeping: latest.version)
        } catch {
            // An older index stays in use if there is one.
            if database == nil { indexState = .failed(CloudSearch.message(for: error)) } else { indexState = .ready }
        }
    }

    private func open(_ index: SearchIndexFile) async {
        do {
            let imageBase = try Self.resolve(index.images)
            let file = storage.databaseFile(for: index)
            database = try await Task.detached(priority: .userInitiated) {
                try SearchDatabase(file: file, imageBase: imageBase)
            }.value
            self.index = index
            storage.saveIndex(index)
            indexState = .ready
        } catch {
            indexState = .failed(CloudSearch.message(for: error))
        }
    }

    // MARK: Queries

    /// Artists and artworks matching the text, most popular first. Throws while the index isn't ready.
    func search(_ text: String) async throws -> SearchResults {
        guard let database else { throw CloudSearchError.notReady }
        return try await database.search(text)
    }

    func artist(id: String) async throws -> CloudArtist {
        if database == nil { await start() }
        guard let database else { throw CloudSearchError.notReady }
        guard let artist = try await database.artist(id: id) else { throw CloudSearchError.notFound }
        return artist
    }

    /// The sizes of these works (browse rows, whose file has none), by artwork ID: from the index
    /// when it has them, else from the size corrections.
    func sizes(for ids: [String]) async -> [String: TombstoneLabel.Size] {
        var sizes = (try? await database?.sizes(for: ids)) ?? [:]
        for id in ids where sizes[id] == nil {
            sizes[id] = SizeCorrections.size(for: id)
        }
        return sizes
    }

    /// A museum's best-known works, for its page's highlights: none until the index is on this iPhone.
    func highlights(ofMuseum museumID: String, limit: Int = 12) async -> [CloudArtworkSummary] {
        if database == nil { await start() }
        guard let database else { return [] }
        return (try? await database.highlights(ofMuseum: museumID, limit: limit)) ?? []
    }

    /// An artwork's longer texts, from its details file (fetched once, then cached by URLCache).
    /// Needs only index.json, not the downloaded index.
    func details(for artworkID: String) async throws -> CloudArtworkDetails? {
        let index = try await filesIndex()
        let shard = Self.shard(of: artworkID, count: index.details.shardCount)
        let url = try Self.resolve(index.details.url.replacingOccurrences(of: "{shard}", with: String(shard)))
        let (data, response) = try await session.data(from: url)
        try Self.check(response)
        let shardFile = try JSONDecoder().decode([String: CloudArtworkDetails].self, from: data)
        return shardFile[artworkID]
    }

    private func filesIndex() async throws -> SearchIndexFile {
        if let files { return files }
        if let saved = storage.savedIndex() {
            files = saved
            return saved
        }
        let latest = try await fetchIndex()
        files = latest
        return latest
    }

    /// FNV-1a (32-bit) of the ID's UTF-8 bytes, modulo the shard count (docs/search.md).
    nonisolated static func shard(of artworkID: String, count: Int) -> Int {
        var hash: UInt32 = 2_166_136_261
        for byte in artworkID.utf8 {
            hash ^= UInt32(byte)
            hash = hash &* 16_777_619
        }
        return Int(hash % UInt32(max(count, 1)))
    }

    // MARK: Helpers

    /// What to tell the visitor when something fails.
    static func message(for error: any Error) -> String {
        if let error = error as? CloudSearchError, let description = error.errorDescription {
            return description
        }
        if let error = error as? URLError {
            switch error.code {
            case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed:
                return "You're offline. Search needs an internet connection the first time."
            case .timedOut, .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed:
                return "Couldn't reach the art database. Try again in a moment."
            default:
                break
            }
        }
        if error is DecodingError { return "The art database sent something this version of the app can't read." }
        return "Couldn't load this. Try again in a moment."
    }

    /// A URL in index.json, relative to index.json.
    private static func resolve(_ relative: String) throws -> URL {
        guard let url = URL(string: relative, relativeTo: SearchConfig.indexURL)?.absoluteURL else {
            throw CloudSearchError.badFile
        }
        return url
    }

    private static func check(_ response: URLResponse) throws {
        guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
        guard (200..<300).contains(http.statusCode) else {
            throw http.statusCode == 404 ? CloudSearchError.notFound : URLError(.badServerResponse)
        }
    }

    private static func row(_ row: BrowseFile.Row, imageBase: URL) -> BrowseRow {
        let items: BrowseRow.Items
        if row.kind == "artists" {
            items = .artists(row.artists ?? [])
        } else {
            items = .artworks((row.artworks ?? []).map { artwork in
                CloudArtworkSummary(id: artwork.id, title: artwork.title, artist: artwork.artist, artistID: artwork.artistID,
                                    museumID: artwork.museumID, museumName: artwork.museumName, year: artwork.year,
                                    imageURL: imageBase.appending(path: artwork.image + ".jpg"))
            })
        }
        return BrowseRow(id: row.id, title: row.title, items: items)
    }

    /// Downloads to a temporary file the caller owns, reporting progress on the main actor.
    private func download(_ url: URL, progress: @escaping @MainActor @Sendable (Double?) -> Void) async throws -> URL {
        let destination = FileManager.default.temporaryDirectory.appending(path: "search-\(UUID().uuidString).aar")
        let observer = ProgressObserver()
        defer { observer.stop() }
        return try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<URL, any Error>) in
            let task = session.downloadTask(with: url) { location, response, error in
                if let error { return continuation.resume(throwing: error) }
                do {
                    guard let location, let response else { throw URLError(.badServerResponse) }
                    try Self.check(response)
                    try FileManager.default.moveItem(at: location, to: destination)
                    continuation.resume(returning: destination)
                } catch {
                    continuation.resume(throwing: error)
                }
            }
            observer.watch(task.progress, report: progress)
            task.resume()
        }
    }
}

/// Keeps a download's progress observation alive until it's stopped.
private final class ProgressObserver: @unchecked Sendable {
    private let lock = NSLock()
    private var observation: NSKeyValueObservation?

    func watch(_ progress: Progress, report: @escaping @MainActor @Sendable (Double?) -> Void) {
        let observation = progress.observe(\.fractionCompleted) { progress, _ in
            let fraction = progress.totalUnitCount > 0 ? progress.fractionCompleted : nil
            Task { @MainActor in report(fraction) }
        }
        lock.withLock { self.observation = observation }
    }

    func stop() {
        lock.withLock {
            observation?.invalidate()
            observation = nil
        }
    }
}

enum CloudSearchError: LocalizedError {
    case notFound
    case notReady
    case needsAppUpdate
    case badFile

    var errorDescription: String? {
        switch self {
        case .notFound: "This isn't in the art database any more."
        case .notReady: "Search is still getting ready."
        case .needsAppUpdate: "Search needs a newer version of the app."
        case .badFile: "The art database sent something this version of the app can't read."
        }
    }
}

/// Search's files on the phone: Application Support/Search/<version>/search.sqlite and the
/// index.json it came from. Re-downloadable, so kept out of backups.
private struct SearchStorage: Sendable {
    let root = URL.applicationSupportDirectory.appending(path: "Search", directoryHint: .isDirectory)

    private var savedIndexFile: URL { root.appending(path: "index.json") }

    func databaseFile(for index: SearchIndexFile) -> URL {
        root.appending(path: index.version, directoryHint: .isDirectory).appending(path: "search.sqlite")
    }

    func hasDatabase(for index: SearchIndexFile) -> Bool {
        FileManager.default.fileExists(atPath: databaseFile(for: index).path(percentEncoded: false))
    }

    func savedIndex() -> SearchIndexFile? {
        guard let data = try? Data(contentsOf: savedIndexFile),
              let index = try? JSONDecoder().decode(SearchIndexFile.self, from: data),
              index.formatVersion == SearchIndexFile.supportedFormat else { return nil }
        return index
    }

    func saveIndex(_ index: SearchIndexFile) {
        guard let data = try? JSONEncoder().encode(index) else { return }
        try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        try? data.write(to: savedIndexFile, options: .atomic)
    }

    /// Unpacks the checked archive into a fresh folder, then moves it into place as <version>.
    func install(_ archive: URL, as index: SearchIndexFile) throws {
        let fileManager = FileManager.default
        try fileManager.createDirectory(at: root, withIntermediateDirectories: true)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        var rootURL = root
        try? rootURL.setResourceValues(values)

        let staging = root.appending(path: ".staging-\(UUID().uuidString)", directoryHint: .isDirectory)
        try fileManager.createDirectory(at: staging, withIntermediateDirectories: true)
        defer { try? fileManager.removeItem(at: staging) }
        try PackInstaller.extract(archive, into: staging)
        guard fileManager.fileExists(atPath: staging.appending(path: "search.sqlite").path(percentEncoded: false)) else {
            throw CloudSearchError.badFile
        }
        let destination = root.appending(path: index.version, directoryHint: .isDirectory)
        try? fileManager.removeItem(at: destination)
        try fileManager.moveItem(at: staging, to: destination)
    }

    /// Deletes every other version's folder (and leftovers of interrupted installs).
    func removeOtherVersions(keeping version: String) {
        let fileManager = FileManager.default
        guard let items = try? fileManager.contentsOfDirectory(at: root, includingPropertiesForKeys: [.isDirectoryKey]) else { return }
        for item in items where item.lastPathComponent != version {
            let isFolder = (try? item.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) ?? false
            if isFolder { try? fileManager.removeItem(at: item) }
        }
    }
}
