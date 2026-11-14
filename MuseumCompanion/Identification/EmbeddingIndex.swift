import Accelerate
import Foundation

/// Reference vectors for every artwork in the catalog, plus brute-force nearest-neighbour search.
///
/// Brute force is the right call for the museums one visitor installs: 600 artworks × 768 dims is
/// well under a millisecond, and the time grows linearly with the artworks. An approximate index
/// only starts to matter around hundreds of thousands of works.
struct EmbeddingIndex: Codable, Sendable {
    enum Metric: String, Codable, Sendable {
        /// Vectors are L2-normalised; score = cosine similarity (higher is better).
        case cosine
        /// Score = −euclidean distance (Vision feature prints).
        case negativeEuclidean
    }

    private(set) var ids: [String] = []
    private(set) var dimension = 0
    let metric: Metric
    private var matrix: [Float] = []

    init(metric: Metric) {
        self.metric = metric
    }

    /// An index over vectors computed elsewhere, e.g. the fingerprints that come with museum packs.
    /// - Parameter vectors: Row-major, one row of `dimension` values per ID, in `ids` order:
    ///   `ids.count × dimension` values in all.
    init(metric: Metric, ids: [String], dimension: Int, vectors: [Float]) {
        precondition(vectors.count == ids.count * dimension,
                     "EmbeddingIndex: \(vectors.count) values for \(ids.count) vectors of \(dimension)")
        self.metric = metric
        self.ids = ids
        self.dimension = dimension
        self.matrix = vectors
    }

    // The vectors are stored as raw Float32 bytes: a property list of numbers is ~2.5× larger
    // and slower to load.
    private enum CodingKeys: String, CodingKey { case ids, dimension, metric, vectors }

    init(from decoder: any Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        ids = try container.decode([String].self, forKey: .ids)
        dimension = try container.decode(Int.self, forKey: .dimension)
        metric = try container.decode(Metric.self, forKey: .metric)
        let bytes = try container.decode(Data.self, forKey: .vectors)
        matrix = bytes.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
        guard matrix.count == ids.count * dimension else {
            throw DecodingError.dataCorruptedError(forKey: .vectors, in: container, debugDescription: "vector count mismatch")
        }
    }

    func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(ids, forKey: .ids)
        try container.encode(dimension, forKey: .dimension)
        try container.encode(metric, forKey: .metric)
        try container.encode(matrix.withUnsafeBufferPointer { Data(buffer: $0) }, forKey: .vectors)
    }

    var isEmpty: Bool { ids.isEmpty }
    var count: Int { ids.count }

    /// The same index without artworks outside `keep` (e.g. works removed from the catalog).
    func keeping(_ keep: Set<String>) -> EmbeddingIndex {
        var kept = EmbeddingIndex(metric: metric)
        for (row, id) in ids.enumerated() where keep.contains(id) {
            kept.append(id: id, vector: Array(matrix[(row * dimension)..<((row + 1) * dimension)]))
        }
        return kept
    }

    mutating func append(id: String, vector: [Float]) {
        if dimension == 0 { dimension = vector.count }
        guard vector.count == dimension else { return }
        ids.append(id)
        matrix.append(contentsOf: vector)
    }

    /// Best matches first.
    func nearest(to query: [Float], count: Int = 5) -> [IdentificationCandidate] {
        guard query.count == dimension, !ids.isEmpty else { return [] }
        var scores = [Float](repeating: 0, count: ids.count)
        for row in ids.indices {
            let reference = matrix[(row * dimension)..<((row + 1) * dimension)]
            scores[row] = switch metric {
            case .cosine: vDSP.dot(query, reference)
            case .negativeEuclidean: -vDSP.distanceSquared(query, reference).squareRoot()
            }
        }
        return scores.indices
            .sorted { scores[$0] > scores[$1] }
            .prefix(count)
            .map { IdentificationCandidate(artworkID: ids[$0], score: scores[$0]) }
    }

    // MARK: Cache

    /// For identifiers that compute their own reference vectors on device (`FeaturePrintIdentifier`).
    static func cached(named name: String, in directory: URL = .cachesDirectory) -> EmbeddingIndex? {
        guard let data = try? Data(contentsOf: cacheURL(name, in: directory)) else { return nil }
        return try? PropertyListDecoder().decode(EmbeddingIndex.self, from: data)
    }

    func save(named name: String, in directory: URL = .cachesDirectory) {
        let encoder = PropertyListEncoder()
        encoder.outputFormat = .binary
        try? encoder.encode(self).write(to: Self.cacheURL(name, in: directory))
    }

    private static func cacheURL(_ name: String, in directory: URL) -> URL {
        directory.appending(path: "index-\(name).plist")
    }
}
