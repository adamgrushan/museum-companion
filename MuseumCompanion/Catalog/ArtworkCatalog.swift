import CryptoKit
import Foundation

/// Every artwork in the museum packs installed on this device, and their identification fingerprints.
///
/// Rebuilt from the packs whenever a museum is installed, updated or removed; the app starts with
/// `empty`. Foundation only: the Mac research harness compiles this file too.
final class ArtworkCatalog: Sendable {
    /// No museums installed.
    static let empty = ArtworkCatalog(packs: [])

    /// Pack by pack, each pack's artworks in fingerprint-row order.
    let artworks: [Artwork]
    /// Short hash of the installed packs (their sorted `<museum-id>@<pack-version>`). Published
    /// packs never change, so the same packs always make the same catalog.
    let version: String
    /// Short hash of what the reference fingerprints come from: the same packs, so it equals
    /// `version`. Identifiers that compute and cache their own reference vectors key the cache with it.
    let referenceVersion: String
    /// Every artwork's reference fingerprint, computed in the cloud and shipped in its pack.
    /// Cosine similarity; IDs are `Artwork.id`.
    let fingerprints: EmbeddingIndex
    /// The museums the artworks come from, in pack order.
    let museums: [PackMuseumInfo]

    private let byID: [String: Artwork]
    /// Object number → the first artwork with it, for IDs saved by older app versions.
    private let byObjectNumber: [String: Artwork]

    /// - Parameter packs: The installed packs. A pack whose fingerprints come from another model or
    ///   have another size is skipped: they can't be compared with what this app computes from the
    ///   camera. An artwork whose ID is already in the catalog is skipped too (the first one wins).
    init(packs: [MuseumPack]) {
        let dimension = PackFormat.fingerprintDimension
        let usable = packs.filter { pack in
            pack.manifest.fingerprints.model == PackFormat.fingerprintModel
                && pack.manifest.fingerprints.dimension == dimension
                && pack.fingerprints.count == pack.artworks.count * dimension
        }

        var artworks: [Artwork] = []
        var vectors: [Float] = []
        var museums: [PackMuseumInfo] = []
        var seen = Set<String>()
        let total = usable.reduce(0) { $0 + $1.artworks.count }
        artworks.reserveCapacity(total)
        vectors.reserveCapacity(total * dimension)
        for pack in usable {
            if !museums.contains(where: { $0.id == pack.manifest.museum.id }) {
                museums.append(pack.manifest.museum)
            }
            for (row, artwork) in pack.artworks.enumerated() where seen.insert(artwork.id).inserted {
                artworks.append(artwork)
                vectors.append(contentsOf: pack.fingerprints[(row * dimension)..<((row + 1) * dimension)])
            }
        }

        self.artworks = artworks
        self.museums = museums
        self.fingerprints = EmbeddingIndex(metric: .cosine, ids: artworks.map(\.id), dimension: dimension, vectors: vectors)
        self.byID = Dictionary(artworks.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        self.byObjectNumber = Dictionary(artworks.map { ($0.objectNumber, $0) }, uniquingKeysWith: { first, _ in first })

        let installed = usable.map { "\($0.manifest.museum.id)@\($0.manifest.version)" }.sorted()
        let version = SHA256.hash(data: Data(installed.joined(separator: "\n").utf8))
            .prefix(8).map { String(format: "%02x", $0) }.joined()
        self.version = version
        self.referenceVersion = version
    }

    /// The artwork with this ID (`<museum-id>/<object-number>`). History saved by app versions
    /// from before museum packs holds bare object numbers ("SK-C-5"): those match the first
    /// artwork with that object number.
    func artwork(withID id: String) -> Artwork? {
        if let artwork = byID[id] { return artwork }
        return id.contains("/") ? nil : byObjectNumber[id]
    }

    /// The pack's image of an artwork, if it's on this device (it isn't once its museum is removed).
    func referenceImageURL(for artwork: Artwork) -> URL? {
        guard let url = artwork.localImageURL,
              FileManager.default.fileExists(atPath: url.path(percentEncoded: false)) else { return nil }
        return url
    }
}
