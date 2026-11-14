import Foundation

/// The museum pack format: what's inside a downloaded `pack.aar`. See docs/cloud-data.md.
enum PackFormat {
    /// The pack and catalog format this app reads (the `v1/` folder in the bucket).
    static let version = 1
    /// The fingerprint model this app identifies with. Packs built with another model can't be used:
    /// their fingerprints aren't comparable with this app's. Bump with the model or its image preparation.
    static let fingerprintModel = "dinov3_s-v1"
    static let fingerprintDimension = 768
    static let fingerprintEncoding = "float16-le"

    static let manifestFile = "manifest.json"
    static let artworksFile = "artworks.json"
}

/// `manifest.json` at the root of a pack.
struct PackManifest: Codable, Sendable, Hashable {
    let formatVersion: Int
    let museum: PackMuseumInfo
    /// UTC timestamp `YYYYMMDD-HHMMSS`; compared for equality only.
    let version: String
    let builtAt: Date?
    let artworkCount: Int
    let fingerprints: PackFingerprints
}

/// The museum a pack belongs to.
struct PackMuseumInfo: Codable, Sendable, Hashable {
    /// Slug, `[a-z0-9-]+`, e.g. "rijksmuseum".
    let id: String
    let name: String
    var city: String? = nil
    var country: String? = nil
    var countryCode: String? = nil
    var website: String? = nil
}

/// The fingerprint file inside a pack: `count × dimension` little-endian float16, one
/// L2-normalised row per artwork in `artworks.json` order.
struct PackFingerprints: Codable, Sendable, Hashable {
    let model: String
    let dimension: Int
    let count: Int
    let encoding: String
    /// Path inside the pack, normally "fingerprints.f16".
    let file: String
}

/// One entry of a pack's `artworks.json`.
struct PackArtwork: Codable, Sendable, Hashable {
    /// Object number, unique within the museum.
    let id: String
    let title: String
    /// Path inside the pack, e.g. "images/SK-C-5.jpg".
    let image: String
    var artist: String? = nil
    var creatorInfo: String? = nil
    var details: String? = nil
    var url: String? = nil
    var imageURL: String? = nil
    var onView: Bool? = nil
    var writeup: String? = nil
    var writeupDutch: String? = nil
    var galleryText: String? = nil
    var provenance: String? = nil
    var wikipediaTitle: String? = nil
    var artistWikipediaTitle: String? = nil
    var dutchWikipediaTitle: String? = nil
    var artistDutchWikipediaTitle: String? = nil
    var wikidataID: String? = nil
    var artistWikidataID: String? = nil
    /// Written ahead of time; spoken as is.
    var narration: String? = nil
    /// Gathered ahead of time; used instead of live web requests.
    var sources: [PackSource]? = nil
}

/// A piece of source material gathered ahead of time.
struct PackSource: Codable, Sendable, Hashable {
    enum Kind: String, Codable, Sendable {
        case record, work, subject, artist
    }

    /// e.g. "Wikipedia: The Night Watch".
    let name: String
    let kind: Kind
    let text: String
}

/// Paths inside a pack: relative, without `..`, never absolute.
enum PackPath {
    /// Whether `path` is a safe relative path inside a pack.
    static func isSafe(_ path: String) -> Bool {
        guard !path.isEmpty, !path.hasPrefix("/"), !path.hasPrefix("~"), !path.contains("\\"), !path.contains("\0") else { return false }
        return !path.split(separator: "/", omittingEmptySubsequences: false).contains { $0 == ".." || $0.isEmpty }
    }

    /// The file a pack-relative path names, or nil if the path could escape the pack folder.
    static func resolve(_ path: String, in directory: URL) -> URL? {
        guard isSafe(path) else { return nil }
        return directory.appending(path: path)
    }
}
