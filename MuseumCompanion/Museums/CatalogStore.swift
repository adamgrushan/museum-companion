import Foundation

/// The museum list as last fetched (Caches/museum-catalog.json), with the URL it came from and its
/// ETag beside it (museum-catalog.etag.json): the list shows at launch and offline, and a refresh
/// downloads it again only when it changed.
struct CatalogCache: Sendable {
    struct Entry: Sendable {
        let catalog: CloudCatalog
        /// Nil if the server didn't send one.
        let etag: String?
    }

    /// The sidecar file.
    private struct Info: Codable {
        let url: String
        let etag: String?
    }

    let storage: MuseumStorage

    /// The saved list, if this app can read it and it came from `catalogURL`. Pack URLs are relative
    /// to the catalog's URL, so a list saved from another server (a local test copy, say) is no use.
    func load(for catalogURL: URL) -> Entry? {
        guard let data = try? Data(contentsOf: storage.catalogFile) else { return nil }
        var etag: String?
        if let infoData = try? Data(contentsOf: storage.catalogInfoFile),
           let info = try? JSONDecoder().decode(Info.self, from: infoData) {
            guard info.url == catalogURL.absoluteString else { return nil }
            etag = info.etag
        }
        guard let catalog = try? JSONDecoder.cloudData.decode(CloudCatalog.self, from: data),
              catalog.formatVersion == PackFormat.version else { return nil }
        return Entry(catalog: catalog, etag: etag)
    }

    /// Saves the list exactly as downloaded, then its sidecar. In that order: if the app stops in
    /// between, the old ETag no longer matches, and the next refresh downloads the list again.
    func save(_ data: Data, etag: String?, from catalogURL: URL) throws {
        try FileManager.default.createDirectory(at: storage.catalogFile.deletingLastPathComponent(),
                                                withIntermediateDirectories: true)
        try data.write(to: storage.catalogFile, options: .atomic)
        let info = try JSONEncoder().encode(Info(url: catalogURL.absoluteString, etag: etag))
        try info.write(to: storage.catalogInfoFile, options: .atomic)
    }
}

/// How fetching the museum list went.
enum CatalogFetchResult: Sendable {
    /// The server says the saved copy is current (HTTP 304).
    case notModified
    /// A new list, already saved to the cache.
    case updated(CloudCatalog, etag: String?)
    /// Why not, for the visitor.
    case failed(String)
}

/// Fetches `catalog.json`.
enum CatalogFetcher {
    /// A foreground session: the list is small and the visitor is waiting for it. No URL cache:
    /// the ETag decides whether the list changed, and a 304 has to reach the app as a 304.
    static let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 20
        configuration.timeoutIntervalForResource = 60
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        configuration.urlCache = nil
        return URLSession(configuration: configuration)
    }()

    private struct FormatVersion: Decodable {
        let formatVersion: Int
    }

    /// GETs the list (with If-None-Match when there's a saved copy), checks it, and saves a new one.
    @concurrent
    static func fetch(_ url: URL, etag: String?, cache: CatalogCache) async -> CatalogFetchResult {
        // Until the bucket exists, `CloudConfig.defaultCatalogURL` is a placeholder.
        guard !url.absoluteString.contains("REPLACE-ME") else {
            return .failed("The museum list isn't set up yet.")
        }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        if let etag {
            request.setValue(etag, forHTTPHeaderField: "If-None-Match")
        }
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: request)
        } catch {
            print("Couldn't fetch the museum list from \(url): \(error)")
            return .failed(message(for: error))
        }

        let http = response as? HTTPURLResponse
        if let status = http?.statusCode {
            if status == 304, etag != nil {
                return .notModified
            }
            guard (200..<300).contains(status) else {
                print("Couldn't fetch the museum list from \(url): HTTP \(status)")
                return .failed("The museum list isn't available right now. Try again later.")
            }
        }
        // The format version first: a newer format may not decode as this app's catalog at all.
        guard let format = try? JSONDecoder().decode(FormatVersion.self, from: data) else {
            print("The museum list from \(url) isn't a catalog")
            return .failed("The museum list couldn't be read. Try again later.")
        }
        guard format.formatVersion == PackFormat.version else {
            print("The museum list from \(url) is format \(format.formatVersion); this app reads \(PackFormat.version)")
            return .failed("This version of the app can't read the museum list. Update Museum Companion.")
        }
        let catalog: CloudCatalog
        do {
            catalog = try JSONDecoder.cloudData.decode(CloudCatalog.self, from: data)
        } catch {
            print("The museum list from \(url) couldn't be decoded: \(error)")
            return .failed("The museum list couldn't be read. Try again later.")
        }

        let newETag = http?.value(forHTTPHeaderField: "ETag")
        do {
            try cache.save(data, etag: newETag, from: url)
        } catch {
            // The list still shows; it just isn't there offline until a later refresh saves it.
            print("Couldn't save the museum list: \(error)")
        }
        return .updated(catalog, etag: newETag)
    }

    private static func message(for error: any Error) -> String {
        switch PackDownloader.failure(for: error) {
        case .offline: "You're offline. Connect to the internet and try again."
        default: "Couldn't reach the museum list. Try again."
        }
    }
}
