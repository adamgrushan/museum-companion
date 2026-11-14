import Foundation

/// Where the app finds the museum list. See docs/cloud-data.md.
enum CloudConfig {
    /// The catalog in the `museum-companion-data` R2 bucket, through its public r2.dev address.
    /// Cloudflare rate-limits r2.dev addresses: put a custom domain in front before real users.
    static let defaultCatalogURL = URL(string: "https://pub-55fc0026df1747d89703fd0c2a0f5f33.r2.dev/v1/catalog.json")!

    /// The user default that overrides the catalog URL, for testing against a local copy of the
    /// bucket: launch with `-MuseumCatalogURL http://localhost:8000/v1/catalog.json`.
    static let catalogURLOverrideKey = "MuseumCatalogURL"

    static var catalogURL: URL {
        if let override = UserDefaults.standard.string(forKey: catalogURLOverrideKey),
           let url = URL(string: override), url.scheme != nil {
            return url
        }
        return defaultCatalogURL
    }
}

/// `v1/catalog.json`: every museum the app knows about, with its download if one exists.
struct CloudCatalog: Codable, Sendable, Hashable {
    let formatVersion: Int
    let generatedAt: Date?
    let museums: [CloudMuseum]
}

/// A museum in the catalog.
struct CloudMuseum: Codable, Sendable, Hashable, Identifiable {
    /// Slug, `[a-z0-9-]+`, e.g. "rijksmuseum". Never changes.
    let id: String
    let name: String
    var city: String? = nil
    var country: String? = nil
    /// ISO 3166-1 alpha-2, e.g. "NL".
    var countryCode: String? = nil
    var latitude: Double? = nil
    var longitude: Double? = nil
    var website: String? = nil
    /// Nil: listed, but there's nothing to download yet ("Coming soon").
    var pack: CloudPack? = nil

    /// "Amsterdam, Netherlands", or whichever part is known.
    var location: String? {
        let parts = [city, country].compactMap { $0?.isEmpty == false ? $0 : nil }
        return parts.isEmpty ? nil : parts.joined(separator: ", ")
    }

    /// Whether this app can use the museum's pack (same pack format and fingerprint model).
    var packIsCompatible: Bool {
        guard let pack else { return false }
        return pack.formatVersion == PackFormat.version && pack.fingerprintModel == PackFormat.fingerprintModel
    }
}

/// A museum's downloadable pack, as listed in the catalog.
struct CloudPack: Codable, Sendable, Hashable {
    let formatVersion: Int
    /// UTC timestamp `YYYYMMDD-HHMMSS`; any difference from the installed version means an update.
    let version: String
    /// Relative to the catalog's own URL (like a link on a web page), or absolute.
    let url: String
    /// Of `pack.aar`, in bytes.
    let size: Int64
    /// Of `pack.aar`, lowercase hex.
    let sha256: String
    let artworkCount: Int
    let fingerprintModel: String
    let builtAt: Date?

    /// The pack's download URL, resolved against the catalog's URL.
    func downloadURL(relativeTo catalogURL: URL) -> URL? {
        URL(string: url, relativeTo: catalogURL)?.absoluteURL
    }
}

extension JSONDecoder {
    /// Decodes the catalog and pack manifests: ISO 8601 dates ("2026-11-14T10:15:00Z").
    static var cloudData: JSONDecoder {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }
}
