import Foundation
import Vision

/// Baseline identifier: Apple Vision image feature prints + nearest-neighbour search.
///
/// Fully on device, no model to ship, no training. A *placeholder* so the app runs end to end;
/// see docs/identification-evaluation.md for how it compares with the alternatives.
actor FeaturePrintIdentifier: ArtworkIdentifier {
    nonisolated let name = "Vision feature print"

    /// Accept the best match only if it is at least this similar (−distance)… provisional; calibrate with the benchmark.
    private let minScore: Float
    /// …and beats the runner-up by at least this much.
    private let minMargin: Float
    private var index = EmbeddingIndex(metric: .negativeEuclidean)

    init(minScore: Float = -0.8, minMargin: Float = 0.04) {
        self.minScore = minScore
        self.minMargin = minMargin
    }

    /// Embeds every pack image in `catalog` itself (packs only carry fingerprints for the Core ML
    /// model), and caches the result per catalog version.
    func prepare(catalog: ArtworkCatalog, progress: @escaping @Sendable (Double) -> Void) async throws {
        let cacheName = "featureprint-\(catalog.referenceVersion)"
        if let cached = EmbeddingIndex.cached(named: cacheName) {
            index = cached
            progress(1)
            return
        }
        var index = EmbeddingIndex(metric: .negativeEuclidean)
        let request = Self.makeRequest()
        for (position, artwork) in catalog.artworks.enumerated() {
            if let url = catalog.referenceImageURL(for: artwork) {
                index.append(id: artwork.id, vector: Self.vector(from: try await request.perform(on: url)))
            }
            progress(Double(position + 1) / Double(catalog.artworks.count))
        }
        index.save(named: cacheName)
        self.index = index
        progress(1)
    }

    var indexedCount: Int { index.count }

    func identify(_ frame: Frame) async throws -> IdentificationResult {
        let start = ContinuousClock.now
        // Read once: `prepare` can switch the index while this frame is being analysed.
        let index = self.index
        guard !index.isEmpty else {
            return IdentificationResult(candidates: [], isConfident: false, inferenceTime: .now - start, detail: "no artworks indexed")
        }
        let request = Self.makeRequest()
        let observation: FeaturePrintObservation = switch frame.image {
        case .pixelBuffer(let buffer): try await request.perform(on: buffer, orientation: frame.orientation)
        case .cgImage(let image): try await request.perform(on: image, orientation: frame.orientation)
        }
        let candidates = index.nearest(to: Self.vector(from: observation))
        return IdentificationResult(candidates: candidates,
                                    isConfident: candidates.passes(minScore: minScore, minMargin: minMargin),
                                    inferenceTime: .now - start)
    }

    private static func makeRequest() -> GenerateImageFeaturePrintRequest {
        var request = GenerateImageFeaturePrintRequest()
        // Keep the whole painting in view; matches the benchmark's best-scoring setting for full frames.
        request.cropAndScaleAction = .centerCrop
        #if targetEnvironment(simulator)
        // The Simulator has no Neural Engine/GPU context for Vision models ("Failed to create espresso context").
        // Even on its CPU, feature prints come out near-identical for every image, so this identifier
        // can't be evaluated in the Simulator: use a device, or a Core ML identifier.
        useCPU(for: &request)
        #endif
        return request
    }

    #if targetEnvironment(simulator)
    /// Generic on purpose: keep it that way. The iOS 27 SDK declares `supportedComputeStageDevices`
    /// and `setComputeDevice(_:for:)` on `GenerateImageFeaturePrintRequest` itself, marked iOS 18,
    /// but Vision only has them from iOS 27. Called on the struct, they're linked as required
    /// symbols and the app won't launch on iOS 26 (`if #available` can't help: dyld fails first).
    /// Through `VisionRequest` they go via the protocol, which every version has.
    private static func useCPU<Request: VisionRequest>(for request: inout Request) {
        if let cpu = request.supportedComputeStageDevices[.main]?.first(where: { if case .cpu = $0 { true } else { false } }) {
            request.setComputeDevice(cpu, for: .main)
        }
    }
    #endif

    private static func vector(from observation: FeaturePrintObservation) -> [Float] {
        observation.data.withUnsafeBytes { raw in
            switch observation.elementType {
            case .double: raw.bindMemory(to: Double.self).map(Float.init)
            default: Array(raw.bindMemory(to: Float.self))
            }
        }
    }
}
