import Accelerate
import CoreImage
import CoreML
import CryptoKit
import Foundation
import Vision

enum IdentifierError: LocalizedError {
    case missingModel(String)
    case notPrepared
    case unexpectedOutput

    var errorDescription: String? {
        switch self {
        case .missingModel(let name): "The \(name) model isn't in the app bundle."
        case .notPrepared: "The identifier hasn't finished preparing."
        case .unexpectedOutput: "The model didn't return a usable embedding."
        }
    }
}

/// On-device embedding retrieval with a Core ML image encoder converted by
/// `research/identification/convert_coreml.py`: RGB image in, feature vector out
/// (L2-normalised here), matched against the catalog by cosine similarity.
///
/// Per frame it embeds both the whole frame and the painting found by `PaintingCropper`,
/// and keeps whichever matches more confidently.
///
/// It runs a fast model (fp16 on the Neural Engine) unless a one-time self-test shows it
/// disagreeing with an accurate copy (fp32 on the GPU) on this device and OS. The fp16
/// failure mode is silent wrong answers, not crashes, which is why it's checked.
actor CoreMLEmbeddingIdentifier: ArtworkIdentifier {
    /// A compiled Core ML encoder and where to run it.
    struct Model: Sendable {
        let url: URL
        let computeUnits: MLComputeUnits
        let label: String
    }

    struct SelfTest: Codable, Sendable {
        /// Cosine similarity between fast and accurate embeddings of the same image (NaN = broken).
        let cosine: Float
        var passed: Bool { cosine >= 0.99 }
    }

    nonisolated let name: String
    private let primary: Model
    private let fallback: Model?
    private let minScore: Float
    private let minMargin: Float
    private let strongScore: Float
    private let strongMargin: Float
    private let cacheDirectory: URL
    private let cropper = PaintingCropper()

    private(set) var activeModel: Model?
    private(set) var selfTest: SelfTest?
    private var wholeFrameRequest: CoreMLRequest?
    private var paintingRequest: CoreMLRequest?
    private var index = EmbeddingIndex(metric: .cosine)

    /// - Parameters:
    ///   - primary: The model to use when it passes the self-test.
    ///   - fallback: An accurate copy to test against and fall back to.
    ///   - minScore: Cosine similarity the best match must reach. Calibrate with the benchmark.
    ///   - minMargin: How far the best match must lead the runner-up.
    ///   - strongScore, strongMargin: A match this strong only needs this smaller lead.
    init(name: String, primary: Model, fallback: Model?, minScore: Float, minMargin: Float,
         strongScore: Float = .infinity, strongMargin: Float = 0,
         cacheDirectory: URL = .cachesDirectory) {
        self.name = name
        self.primary = primary
        self.fallback = fallback
        self.minScore = minScore
        self.minMargin = minMargin
        self.strongScore = strongScore
        self.strongMargin = strongMargin
        self.cacheDirectory = cacheDirectory
    }

    /// DINOv3-S as bundled: fp16 on the Neural Engine, checked against fp32 on the GPU.
    static func bundledDINOv3(bundle: Bundle = .main) throws -> CoreMLEmbeddingIdentifier {
        func compiled(_ resource: String) throws -> URL {
            guard let url = bundle.url(forResource: resource, withExtension: "mlmodelc") else {
                throw IdentifierError.missingModel(resource)
            }
            return url
        }
        #if targetEnvironment(simulator)
        // The Simulator has no Neural Engine or GPU for Core ML: both run (correctly, slowly) on its CPU.
        let fast = Model(url: try compiled("dinov3_s_fp16"), computeUnits: .cpuOnly, label: "fp16 · CPU (Simulator)")
        let accurate = Model(url: try compiled("dinov3_s_fp32"), computeUnits: .cpuOnly, label: "fp32 · CPU (Simulator)")
        #else
        let fast = Model(url: try compiled("dinov3_s_fp16"), computeUnits: .cpuAndNeuralEngine, label: "fp16 · Neural Engine")
        let accurate = Model(url: try compiled("dinov3_s_fp32"), computeUnits: .cpuAndGPU, label: "fp32 · GPU (fallback)")
        #endif
        // Calibrated on both museums' benchmark photos (research/identification): the best rule that
        // lets at most 2% of other paintings through and names nothing wrongly. The lead over the
        // runner-up matters for the Rijksmuseum, whose Golden Age portraits and landscapes look alike:
        // score alone at 0.81 let 14% of unknown paintings through there; with the lead, 1.1%.
        // A painting with a copy in the catalog never leads by 0.08 (the Night Watch: 0.930 against
        // its copy's 0.881), so a match of 0.90 or more only needs a 0.04 lead. On the benchmark that
        // names 16 more of 936 photos correctly, none wrongly, and lets no more unknown paintings
        // through (the strongest of 210 scores 0.878).
        return CoreMLEmbeddingIdentifier(name: "DINOv3-S", primary: fast, fallback: accurate, minScore: 0.82, minMargin: 0.08,
                                         strongScore: 0.90, strongMargin: 0.04)
    }

    // MARK: Preparing

    func prepare(catalog: ArtworkCatalog, progress: @escaping @Sendable (Double) -> Void) async throws {
        let testImage = catalog.artworks.lazy.compactMap { catalog.referenceImageURL(for: $0) }.first
        let (model, mlModel) = try await loadVerifiedModel(testImage: testImage)
        activeModel = model

        let container = try CoreMLModelContainer(model: mlModel)
        // Whole frame: the painting is usually central, so take the middle square.
        var whole = CoreMLRequest(model: container)
        whole.cropAndScaleAction = .centerCrop
        // Cropped painting and catalog references: keep the whole artwork by letterboxing.
        var painting = CoreMLRequest(model: container)
        painting.cropAndScaleAction = .scaleToFit
        wholeFrameRequest = whole
        paintingRequest = painting

        index = try await loadIndex(modelName: model.url.deletingPathExtension().lastPathComponent,
                                    catalog: catalog, request: painting, progress: progress)
    }

    var indexedCount: Int { index.count }

    /// The catalog's reference vectors. The app ships an index built on a Mac from every artwork's
    /// image, because most Rijksmuseum images aren't bundled and can't be embedded here. It's used
    /// for every artwork it covers, whatever else in the catalog changed since it was built. Only
    /// artworks it lacks are embedded on device, from their bundled images, and that result is cached.
    private func loadIndex(modelName: String, catalog: ArtworkCatalog, request: CoreMLRequest,
                           progress: @escaping @Sendable (Double) -> Void) async throws -> EmbeddingIndex {
        let catalogIDs = Set(catalog.artworks.map(\.id))
        let shipped = EmbeddingIndex.bundled(named: modelName)?.keeping(catalogIDs)
        if let shipped, shipped.count == catalogIDs.count {
            progress(1)
            return shipped
        }
        let cacheName = "\(modelName)-\(catalog.referenceVersion)"
        if let cached = EmbeddingIndex.cached(named: cacheName, in: cacheDirectory) {
            progress(1)
            return cached
        }
        var index = shipped ?? EmbeddingIndex(metric: .cosine)
        let indexed = Set(index.ids)
        let missing = catalog.artworks.filter { !indexed.contains($0.id) }
        for (position, artwork) in missing.enumerated() {
            if let url = catalog.referenceImageURL(for: artwork) {
                index.append(id: artwork.id, vector: try Self.embedding(from: try await request.perform(on: url)))
            }
            progress(Double(position + 1) / Double(missing.count))
        }
        index.save(named: cacheName, in: cacheDirectory)
        return index
    }

    /// Loads the primary model, or the fallback if the primary disagrees with it on this device.
    /// The verdict is cached per model, device and OS build, so the check runs once.
    private func loadVerifiedModel(testImage: URL?) async throws -> (Model, MLModel) {
        let primaryModel = try await Self.load(primary)
        guard let fallback, let testImage else { return (primary, primaryModel) }

        let verdictURL = cacheDirectory.appending(path: "selftest-\(Self.fingerprint(primary)).json")
        var verdict = (try? Data(contentsOf: verdictURL)).flatMap { try? JSONDecoder().decode(SelfTest.self, from: $0) }
        var fallbackModel: MLModel?
        if verdict == nil {
            let loaded = try await Self.load(fallback)
            fallbackModel = loaded
            let accurate = try await embed(testImage, with: loaded)
            let fast = try? await embed(testImage, with: primaryModel) // throws on NaN
            let result = SelfTest(cosine: fast.map { vDSP.dot($0, accurate) } ?? .nan)
            try? JSONEncoder().encode(result).write(to: verdictURL)
            verdict = result
        }
        selfTest = verdict
        if verdict?.passed == true { return (primary, primaryModel) }
        if let fallbackModel { return (fallback, fallbackModel) }
        return (fallback, try await Self.load(fallback))
    }

    private func embed(_ url: URL, with model: MLModel) async throws -> [Float] {
        var request = CoreMLRequest(model: try CoreMLModelContainer(model: model))
        request.cropAndScaleAction = .scaleToFit
        return try Self.embedding(from: try await request.perform(on: url))
    }

    private static func load(_ model: Model) async throws -> MLModel {
        let configuration = MLModelConfiguration()
        configuration.computeUnits = model.computeUnits
        return try await MLModel.load(contentsOf: model.url, configuration: configuration)
    }

    /// Identifies (model contents, compute units, device, OS build): a self-test verdict stays
    /// valid until any of those change.
    private static func fingerprint(_ model: Model) -> String {
        var info = utsname()
        uname(&info)
        let machine = withUnsafeBytes(of: &info.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
        let program = (try? Data(contentsOf: model.url.appending(path: "model.mil"))) ?? Data(model.url.lastPathComponent.utf8)
        var hasher = SHA256()
        hasher.update(data: program)
        hasher.update(data: Data("\(model.computeUnits.rawValue)|\(machine)|\(ProcessInfo.processInfo.operatingSystemVersionString)".utf8))
        return hasher.finalize().prefix(8).map { String(format: "%02x", $0) }.joined()
    }

    // MARK: Identifying

    func identify(_ frame: Frame) async throws -> IdentificationResult {
        guard let wholeFrameRequest, let paintingRequest, let activeModel else { throw IdentifierError.notPrepared }
        let start = ContinuousClock.now
        let image = frame.uprightImage

        var candidates = index.nearest(to: try Self.embedding(from: try await wholeFrameRequest.perform(on: image)))
        var view = "frame"
        if let painting = await cropper.crop(image) {
            let cropped = index.nearest(to: try Self.embedding(from: try await paintingRequest.perform(on: painting.image)))
            if (cropped.first?.score ?? -.infinity) > (candidates.first?.score ?? -.infinity) {
                candidates = cropped
                view = painting.method
            }
        }
        return IdentificationResult(candidates: candidates,
                                    isConfident: candidates.passes(minScore: minScore, minMargin: minMargin,
                                                                     strongScore: strongScore, strongMargin: strongMargin),
                                    inferenceTime: .now - start,
                                    detail: "\(activeModel.label) · \(view)")
    }

    private static func embedding(from observations: [any VisionObservation]) throws -> [Float] {
        guard let value = observations.compactMap({ $0 as? CoreMLFeatureValueObservation }).first?.featureValue else {
            throw IdentifierError.unexpectedOutput
        }
        let raw: [Float]
        if let array = value.shapedArrayValue(of: Float.self) {
            raw = array.scalars
        } else if let array = value.shapedArrayValue(of: Float16.self) {
            raw = array.scalars.map(Float.init)
        } else {
            throw IdentifierError.unexpectedOutput
        }
        // Models output raw features; normalise here in fp32 so cosine similarity is a dot product.
        let norm = vDSP.sumOfSquares(raw).squareRoot()
        guard norm.isFinite, norm > 0 else { throw IdentifierError.unexpectedOutput }
        return vDSP.divide(raw, norm)
    }
}
