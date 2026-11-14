import Foundation

/// Step 3 of the pipeline: given a camera frame, say which artwork it shows.
///
/// Every candidate method (Vision feature prints, a Core ML embedding model, Apple
/// Foundation Models, a cloud VLM, …) implements this, so they can be swapped and
/// compared without touching the camera, lock-on or narration code.
protocol ArtworkIdentifier: Sendable {
    /// Shown in the debug overlay.
    var name: String { get }

    /// Get ready to recognize `catalog`'s artworks. Called at launch (possibly with no museums
    /// installed) and again whenever the installed museums change, one call at a time:
    /// one-time setup, such as loading a model, belongs in the first call.
    func prepare(catalog: ArtworkCatalog, progress: @escaping @Sendable (Double) -> Void) async throws

    /// After `prepare`: how many catalog artworks have reference vectors, i.e. can be recognized at all.
    var indexedCount: Int { get async }

    /// With nothing to match against (no museums installed), a result with no candidates.
    func identify(_ frame: Frame) async throws -> IdentificationResult
}

struct IdentificationCandidate: Sendable, Hashable {
    let artworkID: String
    /// Method-specific similarity; higher is better. Only comparable within one method.
    let score: Float
}

struct IdentificationResult: Sendable {
    /// Best match first.
    let candidates: [IdentificationCandidate]
    /// Whether the best candidate clears the method's calibrated acceptance threshold.
    /// When false, the frame probably shows something that isn't in the catalog.
    let isConfident: Bool
    let inferenceTime: Duration
    /// How this result was produced (e.g. "fp16 · Neural Engine · crop"), for the debug overlay.
    var detail: String? = nil

    var best: IdentificationCandidate? { candidates.first }
}

extension [IdentificationCandidate] {
    /// Shared acceptance rule: the best match is good enough on its own and clearly ahead of the runner-up.
    /// Optionally, a very strong match may lead by less (`strongScore`, `strongMargin`): that's a painting
    /// with a copy or a near-identical version in the catalog, e.g. the Night Watch and its copy.
    func passes(minScore: Float, minMargin: Float, strongScore: Float = .infinity, strongMargin: Float = 0) -> Bool {
        guard let best = first else { return false }
        let lead = best.score - (count > 1 ? self[1].score : -.infinity)
        return (best.score >= minScore && lead >= minMargin) || (best.score >= strongScore && lead >= strongMargin)
    }
}
