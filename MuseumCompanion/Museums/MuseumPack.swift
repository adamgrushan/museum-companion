import Foundation

// CONTRACT (with MuseumLibrary.swift): Foundation only, because the Mac research harness compiles
// this file too. `MuseumPack.load(from:)` lives in MuseumPackLoader.swift (also Foundation only).

/// A museum pack installed on this device, as listed in Settings › Downloaded Museums.
struct InstalledMuseum: Sendable, Hashable, Identifiable {
    /// The museum's slug, e.g. "rijksmuseum".
    let id: String
    let name: String
    let city: String?
    let country: String?
    /// The installed pack version (compare with `CloudPack.version`).
    let version: String
    let builtAt: Date?
    let artworkCount: Int
    /// Bytes the installed pack takes on this device.
    let sizeOnDisk: Int64

    /// "Amsterdam, Netherlands", or whichever part is known.
    var location: String? {
        let parts = [city, country].compactMap { $0?.isEmpty == false ? $0 : nil }
        return parts.isEmpty ? nil : parts.joined(separator: ", ")
    }
}

/// An installed pack loaded into memory: what the artwork catalog and identification index are built from.
struct MuseumPack: Sendable {
    let manifest: PackManifest
    /// The installed pack's folder (Application Support/Museums/<museum-id>/).
    let directory: URL
    /// In fingerprint-row order.
    let artworks: [Artwork]
    /// Row-major `artworks.count × manifest.fingerprints.dimension` Float32, converted from the
    /// pack's float16 file; each row L2-normalised.
    let fingerprints: [Float]
}
