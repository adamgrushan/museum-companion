import Foundation
import UIKit

/// Our own high-res copies of artworks' images, in the public bucket beside the catalog
/// (docs/cloud-data.md, "High-res images"): `v1/hires/<museum-id>/<file>`, long edge up to 4,096 px,
/// with a manifest per museum listing them by artwork ID. The full-screen viewer (`ArtworkViewer`)
/// and View at scale (`HungWork`) show one, when the manifest lists the work, rather than the
/// museum's own image.
///
/// A museum's manifest is fetched once and kept for a day, so a work without a high-res image costs
/// no request of its own (r2.dev is rate-limited). Downloaded images are kept on disk up to
/// `diskLimit`, the least recently viewed going first, and decoded into `RemoteImageCache.fullSize`.
@MainActor
final class HiResImages {
    static let shared = HiResImages()

    /// The most the downloaded images take on disk.
    nonisolated static let diskLimit: Int64 = 500 * 1024 * 1024
    /// How long a museum's manifest is used before it's fetched again.
    static let manifestMaxAge: TimeInterval = 24 * 60 * 60

    /// `v1/hires/<museum-id>/manifest.json`: the museum's high-res images, by `Artwork.id`.
    struct Manifest: Codable, Sendable {
        struct Entry: Codable, Sendable {
            /// The image's file name beside the manifest.
            let file: String
            let w: Int
            let h: Int
            /// The file's size, which also tells a kept copy from a newer upload.
            let bytes: Int
        }

        let version: Int
        let images: [String: Entry]

        static let supportedVersion = 1
    }

    /// `v1/hires/`, beside the catalog, so a local copy of the bucket (`-MuseumCatalogURL`) has them too.
    private var baseURL: URL {
        URL(string: "hires/", relativeTo: CloudConfig.catalogURL)?.absoluteURL ?? CloudConfig.catalogURL
    }

    private let directory = URL.cachesDirectory.appending(path: "HiResImages", directoryHint: .isDirectory)
    private var manifestDirectory: URL { directory.appending(path: "manifests", directoryHint: .isDirectory) }
    private let session: URLSession

    /// Manifests this run, by museum ID: nil when the museum has none.
    private var manifests: [String: (manifest: Manifest?, fetched: Date)] = [:]
    private var manifestLoads: [String: Task<Manifest??, Never>] = [:]
    private var downloads: [URL: Task<URL?, Never>] = [:]

    private init() {
        let configuration = URLSessionConfiguration.default
        configuration.timeoutIntervalForRequest = 30
        configuration.timeoutIntervalForResource = 120
        // The images and manifests are kept on disk here, not in a URLCache.
        configuration.urlCache = nil
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        session = URLSession(configuration: configuration)
    }

    // MARK: Images

    /// The work's high-res image, when its museum's manifest lists it: from disk, else downloaded.
    /// Nil when there's none, or it can't be had now.
    /// - Parameter artworkID: `Artwork.id` (`<museum-id>/<object-number>`).
    func image(forArtwork artworkID: String?) async -> UIImage? {
        guard let artworkID, let museumID = Self.museumID(of: artworkID),
              let entry = await manifest(for: museumID)?.images[artworkID],
              let file = await file(museumID: museumID, entry: entry),
              !Task.isCancelled else { return nil }
        return await RemoteImageCache.fullSize.load(file)
    }

    /// The work's high-res image if it's in memory from an earlier look, without waiting.
    func cachedImage(forArtwork artworkID: String?) -> UIImage? {
        guard let artworkID, let museumID = Self.museumID(of: artworkID),
              let entry = manifests[museumID]?.manifest?.images[artworkID],
              let file = fileURL(museumID: museumID, entry: entry) else { return nil }
        return RemoteImageCache.fullSize.image(for: file)
    }

    /// Whether the work has a high-res image, as far as its museum's manifest is known this run (a
    /// page showing the work has asked for it by the time it's tapped).
    func hasImage(forArtwork artworkID: String?) -> Bool {
        guard let artworkID, let museumID = Self.museumID(of: artworkID) else { return false }
        return manifests[museumID]?.manifest?.images[artworkID] != nil
    }

    /// The museum part of an artwork ID; nil for a bare object number (a history entry saved before
    /// museum packs).
    nonisolated static func museumID(of artworkID: String) -> String? {
        guard let slash = artworkID.firstIndex(of: "/") else { return nil }
        let museumID = String(artworkID[..<slash])
        return museumID.wholeMatch(of: /[a-z0-9-]+/) != nil ? museumID : nil
    }

    // MARK: Manifests

    /// The museum's manifest: this run's, else the one on disk while it's under a day old, else
    /// fetched (an older one on disk if that fails). Nil when the museum has none.
    func manifest(for museumID: String) async -> Manifest? {
        if let known = manifests[museumID], -known.fetched.timeIntervalSinceNow < Self.manifestMaxAge {
            return known.manifest
        }
        if let load = manifestLoads[museumID] { return await load.value ?? nil }
        let load = Task { await loadManifest(museumID) }
        manifestLoads[museumID] = load
        let result = await load.value
        manifestLoads[museumID] = nil
        return result ?? nil
    }

    /// The manifest, nil when the museum has none, or nil-nil when that isn't known (offline, with
    /// nothing on disk): asked again next time.
    private func loadManifest(_ museumID: String) async -> Manifest?? {
        let file = manifestDirectory.appending(path: museumID + ".json")
        let saved = Self.savedManifest(file)
        if let saved, -saved.fetched.timeIntervalSinceNow < Self.manifestMaxAge {
            manifests[museumID] = saved
            return .some(saved.manifest)
        }
        let url = baseURL.appending(path: museumID).appending(path: "manifest.json")
        do {
            let (data, response) = try await session.data(from: url)
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            let manifest: Manifest?
            if (200..<300).contains(status) {
                manifest = try JSONDecoder().decode(Manifest.self, from: data)
                guard manifest?.version == Manifest.supportedVersion else { return .some(nil) }
            } else if status == 404 || status == 403 {
                manifest = nil
            } else {
                throw URLError(.badServerResponse)
            }
            // An empty file: the museum has no high-res images (yet).
            try? FileManager.default.createDirectory(at: manifestDirectory, withIntermediateDirectories: true)
            try? (manifest == nil ? Data() : data).write(to: file, options: .atomic)
            manifests[museumID] = (manifest, Date())
            return .some(manifest)
        } catch {
            guard let saved else { return .none }
            return .some(saved.manifest)
        }
    }

    nonisolated private static func savedManifest(_ file: URL) -> (manifest: Manifest?, fetched: Date)? {
        guard let data = try? Data(contentsOf: file),
              let fetched = try? file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate
        else { return nil }
        if data.isEmpty { return (nil, fetched) }
        guard let manifest = try? JSONDecoder().decode(Manifest.self, from: data),
              manifest.version == Manifest.supportedVersion else { return nil }
        return (manifest, fetched)
    }

    // MARK: Files

    /// Where the image is kept on this device; nil when its file name isn't a plain name.
    private func fileURL(museumID: String, entry: Manifest.Entry) -> URL? {
        guard entry.file.wholeMatch(of: /[A-Za-z0-9_-][A-Za-z0-9._-]*/) != nil else { return nil }
        return directory.appending(path: museumID, directoryHint: .isDirectory).appending(path: entry.file)
    }

    /// The image on disk: kept from before when it's the manifest's size, else downloaded.
    private func file(museumID: String, entry: Manifest.Entry) async -> URL? {
        guard let file = fileURL(museumID: museumID, entry: entry) else { return nil }
        if Self.size(of: file) == entry.bytes {
            // Marks it recently viewed, for `trim`.
            try? FileManager.default.setAttributes([.modificationDate: Date()], ofItemAtPath: file.path(percentEncoded: false))
            return file
        }
        if let download = downloads[file] { return await download.value }
        let url = baseURL.appending(path: museumID).appending(path: entry.file)
        let session = session
        let directory = directory
        let download = Task.detached(priority: .userInitiated) { () -> URL? in
            guard let downloaded = try? await session.download(from: url) else { return nil }
            let (temporary, response) = downloaded
            defer { try? FileManager.default.removeItem(at: temporary) }
            guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else { return nil }
            do {
                try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
                _ = try? FileManager.default.removeItem(at: file)
                try FileManager.default.moveItem(at: temporary, to: file)
            } catch {
                return nil
            }
            Self.trim(directory, keeping: file)
            return file
        }
        downloads[file] = download
        let result = await download.value
        downloads[file] = nil
        return result
    }

    nonisolated private static func size(of file: URL) -> Int? {
        try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize
    }

    /// Deletes the least recently viewed images until they're under `diskLimit`, never `keeping`.
    nonisolated private static func trim(_ directory: URL, keeping: URL) {
        let keys: [URLResourceKey] = [.fileSizeKey, .contentModificationDateKey, .isRegularFileKey]
        guard let enumerator = FileManager.default.enumerator(at: directory, includingPropertiesForKeys: keys) else { return }
        var files: [(url: URL, size: Int64, date: Date)] = []
        for case let url as URL in enumerator where url.pathExtension.lowercased() != "json" {
            guard let values = try? url.resourceValues(forKeys: Set(keys)), values.isRegularFile == true else { continue }
            files.append((url, Int64(values.fileSize ?? 0), values.contentModificationDate ?? .distantPast))
        }
        var total = files.reduce(0) { $0 + $1.size }
        for file in files.sorted(by: { $0.date < $1.date }) where total > diskLimit {
            guard file.url.standardizedFileURL != keeping.standardizedFileURL else { continue }
            try? FileManager.default.removeItem(at: file.url)
            total -= file.size
        }
    }
}
