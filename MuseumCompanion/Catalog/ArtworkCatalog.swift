import CryptoKit
import Foundation

enum CatalogError: LocalizedError {
    case missingCollection

    var errorDescription: String? {
        switch self {
        case .missingCollection:
            "collection.json is missing from the app bundle. Run tools/build_app_catalog.py."
        }
    }
}

/// The on-device database of artworks: metadata, writeups and one reference image per object.
final class ArtworkCatalog: Sendable {
    let artworks: [Artwork]
    /// Short hash of collection.json.
    let version: String
    /// Short hash of what reference vectors are computed from: each artwork's ID and image source.
    /// Editing texts (writeups, translations, Wikipedia links) leaves it unchanged, so cached
    /// embeddings stay valid.
    let referenceVersion: String

    private let index: [String: Artwork]
    private let resourceRoot: URL

    convenience init(bundle: Bundle = .main) throws {
        guard let url = bundle.url(forResource: "collection", withExtension: "json"),
              let resourceRoot = bundle.resourceURL else {
            throw CatalogError.missingCollection
        }
        try self.init(collectionURL: url, resourceRoot: resourceRoot)
    }

    /// - Parameters:
    ///   - collectionURL: A collection.json.
    ///   - resourceRoot: The folder holding the `<objectNumber>.jpg` reference images.
    init(collectionURL url: URL, resourceRoot: URL) throws {
        let data = try Data(contentsOf: url)
        let artworks = try JSONDecoder().decode([Artwork].self, from: data)
        self.artworks = artworks
        self.index = Dictionary(artworks.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        func shortHash(_ data: Data) -> String {
            SHA256.hash(data: data).prefix(8).map { String(format: "%02x", $0) }.joined()
        }
        self.version = shortHash(data)
        let references = artworks.map { "\($0.id)|\($0.imageURL?.absoluteString ?? "bundled")" }.sorted()
        self.referenceVersion = shortHash(Data(references.joined(separator: "\n").utf8))
        self.resourceRoot = resourceRoot
    }

    func artwork(withID id: String) -> Artwork? {
        index[id]
    }

    /// The museum's reference photo for an artwork, bundled as `<objectNumber>.jpg`.
    func referenceImageURL(for artwork: Artwork) -> URL? {
        let candidates = [
            resourceRoot.appending(path: "\(artwork.id).jpg"),
            resourceRoot.appending(path: "Collection/\(artwork.id).jpg"),
        ]
        return candidates.first { FileManager.default.fileExists(atPath: $0.path(percentEncoded: false)) }
    }
}
