// Runs the app's own identification code (MuseumCompanion/Identification) on this Mac, so the
// Neural Engine path can be checked without a phone: same Swift classes, same Vision requests,
// same self-test and crop logic, Core ML on the Mac's Neural Engine. It also computes the museum
// packs' fingerprints, with the same code and model the app identifies with.
//
// Build:  research/identification/app_harness/build.sh
// Run:    bin/app_harness <project root> <work dir> [normal | broken-primary <broken model.mlpackage> | image <photo>…]
//         bin/app_harness <project root> <work dir> fingerprint-pack <staged pack dir>
//
// The benchmark modes identify against museum packs built by tools/packs/build_pack.py: PACKS
// lists staged pack folders (space-separated), by default the newest build of each museum in
// build/packs/<museum-id>/<version>/pack. The works the query set holds out are taken out of the
// packs, so their photos test "not in the catalog". QUERIES is the photo set (default: queries).
//
// "broken-primary" swaps in an fp16 model known to be wrong on the Neural Engine, to prove the
// self-test catches it and falls back to fp32.
//
// "fingerprint-pack" writes a staged pack's fingerprints.f16 (tools/packs/build_pack.py runs it).
import CoreImage
import CoreML
import Foundation
import ImageIO

struct Manifest: Decodable {
    struct Query: Decodable { let file: String; let objectNumber: String; let level: String; let inCatalog: Bool }
    let queries: [Query]
    let holdout: [String]
}

struct HarnessError: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

func ms(_ d: Duration) -> Double { Double(d.components.seconds) * 1000 + Double(d.components.attoseconds) / 1e15 }

func percentile(_ values: [Double], _ p: Double) -> Double {
    let sorted = values.sorted()
    return sorted[min(sorted.count - 1, Int(Double(sorted.count - 1) * p))]
}

@main
struct Harness {
    static func main() async throws {
        let args = CommandLine.arguments
        guard args.count >= 3 else {
            print("usage: app_harness <project root> <work dir> [normal | broken-primary <model.mlpackage> | image <photo>… | fingerprint-pack <pack dir>]")
            exit(2)
        }
        let root = URL(fileURLWithPath: args[1])
        let work = URL(fileURLWithPath: args[2])
        let mode = args.count > 3 ? args[3] : "normal"
        let research = root.appending(path: "research/identification")
        // The app's own models: pack fingerprints are made with its fp32 copy, so the benchmark
        // must identify with these too.
        let appModels = root.appending(path: "MuseumCompanion/Resources/Models")
        let env = ProcessInfo.processInfo.environment
        let queries = env["QUERIES"].map { URL(fileURLWithPath: $0) } ?? research.appending(path: "queries")
        try FileManager.default.createDirectory(at: work, withIntermediateDirectories: true)

        // Compiled under the app bundle's names, so self-test verdicts and logs read the same.
        let models = work.appending(path: "models")
        try? FileManager.default.removeItem(at: models)
        try FileManager.default.createDirectory(at: models, withIntermediateDirectories: true)
        func compiled(_ package: URL, as name: String) async throws -> URL {
            let destination = models.appending(path: "\(name).mlmodelc")
            try FileManager.default.moveItem(at: try await MLModel.compileModel(at: package), to: destination)
            return destination
        }

        if mode == "fingerprint-pack" {
            guard args.count > 4 else {
                print("usage: app_harness <project root> <work dir> fingerprint-pack <staged pack dir>")
                exit(2)
            }
            do {
                try await fingerprintPack(at: URL(fileURLWithPath: args[4]), work: work) {
                    try await compiled(appModels.appending(path: "dinov3_s_fp32.mlpackage"), as: "dinov3_s_fp32")
                }
            } catch {
                print("fingerprint-pack failed: \(error.localizedDescription)")
                exit(1)
            }
            return
        }

        // Catalog = the museum packs minus the held-out works (they are the "not ours" photos).
        // The query manifests name works by object number.
        let manifest = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: queries.appending(path: "manifest.json")))
        let holdout = Set(manifest.holdout)
        let packs = try packFolders(root: root, environment: env).map { try MuseumPack.load(from: $0) }
        let kept = packs.map { pack($0, excluding: holdout) }
        let catalog = ArtworkCatalog(packs: kept)
        let heldOut = packs.reduce(0) { $0 + $1.artworks.count } - kept.reduce(0) { $0 + $1.artworks.count }
        print("packs: \(packs.map { "\($0.manifest.museum.id) \($0.manifest.version)" }.joined(separator: ", "))")
        print("catalog: \(catalog.artworks.count) artworks (\(heldOut) held out)")
        guard !catalog.artworks.isEmpty else {
            throw HarnessError("None of the packs could be used (their fingerprint model must be \(PackFormat.fingerprintModel)).")
        }

        let fp16Package = mode == "broken-primary" ? URL(fileURLWithPath: args[4]) : appModels.appending(path: "dinov3_s_fp16.mlpackage")
        let fp16 = try await compiled(fp16Package, as: "dinov3_s_fp16")
        let fp32 = try await compiled(appModels.appending(path: "dinov3_s_fp32.mlpackage"), as: "dinov3_s_fp32")
        // Results name works by object number, as the query manifests do.
        func objectNumber(_ artworkID: String?) -> String {
            guard let artworkID else { return "" }
            return catalog.artwork(withID: artworkID)?.objectNumber ?? artworkID
        }

        let cache = work.appending(path: "cache-\(mode)")
        try? FileManager.default.removeItem(at: cache)
        try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)

        let identifier = CoreMLEmbeddingIdentifier(
            name: "DINOv3-S",
            primary: .init(url: fp16, computeUnits: .cpuAndNeuralEngine, label: "fp16 · Neural Engine"),
            fallback: .init(url: fp32, computeUnits: .cpuAndGPU, label: "fp32 · GPU (fallback)"),
            minScore: 0.82, minMargin: 0.08, strongScore: 0.90, strongMargin: 0.04, cacheDirectory: cache)

        let prepStart = ContinuousClock.now
        try await identifier.prepare(catalog: catalog) { _ in }
        let active = await identifier.activeModel!
        let selfTest = await identifier.selfTest
        print("prepare: \(Int(ms(.now - prepStart))) ms | self-test cosine \(selfTest.map { String($0.cosine) } ?? "-") → using \(active.label)")

        // Image mode: run one or more photos through identify() and show what the app would see.
        if mode == "image" {
            for path in args.dropFirst(4) {
                let file = URL(fileURLWithPath: path)
                print("\n\(file.lastPathComponent)")
                guard let source = CGImageSourceCreateWithURL(file as CFURL, nil),
                      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { print("  can't read \(path)"); continue }
                let frame = Frame(image: .cgImage(image), orientation: .up, capturedAt: .now)
                if let crop = await PaintingCropper().crop(frame.uprightImage) {
                    let out = work.appending(path: "crop-\(crop.method)-\(file.deletingPathExtension().lastPathComponent).jpg")
                    try CIContext().writeJPEGRepresentation(of: crop.image, to: out, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
                    print("  cropper: \(crop.method) \(Int(crop.image.extent.width))×\(Int(crop.image.extent.height)) → \(out.path)")
                } else {
                    print("  cropper: nothing found")
                }
                let result = try await identifier.identify(frame)
                print("  \(result.detail ?? "") | confident: \(result.isConfident) | \(Int(ms(result.inferenceTime))) ms")
                for candidate in result.candidates.prefix(3) {
                    print(String(format: "  %.3f  %@", candidate.score, catalog.artwork(withID: candidate.artworkID)?.title ?? candidate.artworkID))
                }
            }
            return
        }

        // Where Core ML actually places the active model's ops.
        let config = MLModelConfiguration()
        config.computeUnits = active.computeUnits
        let plan = try await MLComputePlan.load(contentsOf: active.url, configuration: config)
        var placement: [String: Int] = [:]
        if case .program(let program) = plan.modelStructure, let main = program.functions["main"] {
            for op in main.block.operations where op.operatorName != "const" {
                let device = switch plan.deviceUsage(for: op)?.preferred {
                case .neuralEngine: "Neural Engine"
                case .gpu: "GPU"
                case .cpu: "CPU"
                default: "unknown"
                }
                placement[device, default: 0] += 1
            }
        }
        print("op placement: \(placement.sorted { $0.value > $1.value })")

        // Every synthetic visitor photo through identify(), exactly as the app calls it.
        struct Row: Codable { let file: String; let truth: String; let level: String; let inCatalog: Bool; let top1: String; let score: Float; let second: Float; let confident: Bool; let view: String; let ms: Double }
        var rows: [Row] = []
        for q in manifest.queries {
            guard let source = CGImageSourceCreateWithURL(queries.appending(path: q.file) as CFURL, nil),
                  let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { continue }
            let start = ContinuousClock.now
            let result = try await identifier.identify(Frame(image: .cgImage(image), orientation: .up, capturedAt: start))
            let elapsed = ms(.now - start)
            rows.append(Row(file: q.file, truth: q.objectNumber, level: q.level, inCatalog: q.inCatalog,
                            top1: objectNumber(result.best?.artworkID), score: result.best?.score ?? -1,
                            second: result.candidates.count > 1 ? result.candidates[1].score : -1, confident: result.isConfident,
                            view: result.detail?.components(separatedBy: " · ").last ?? "", ms: elapsed))
        }

        let inCatalog = rows.filter(\.inCatalog), outside = rows.filter { !$0.inCatalog }
        func r1(_ subset: [Row]) -> Double { Double(subset.filter { $0.top1 == $0.truth }.count) / Double(max(subset.count, 1)) }
        print(String(format: "top-1: overall %.3f | easy %.3f medium %.3f hard %.3f", r1(inCatalog),
                     r1(inCatalog.filter { $0.level == "easy" }), r1(inCatalog.filter { $0.level == "medium" }), r1(inCatalog.filter { $0.level == "hard" })))
        for view in ["frame", "crop", "band"] {
            print(String(format: "%@ view won on %.0f%% of photos", view, 100 * Double(rows.filter { $0.view == view }.count) / Double(rows.count)))
        }

        // Open set at the app's threshold, and re-calibrated to 2% false accepts.
        let spokenCorrect = Double(inCatalog.filter { $0.confident && $0.top1 == $0.truth }.count) / Double(inCatalog.count)
        let spokenWrong = Double(inCatalog.filter { $0.confident && $0.top1 != $0.truth }.count) / Double(inCatalog.count)
        let outsideAccepted = Double(outside.filter(\.confident).count) / Double(max(outside.count, 1))
        print(String(format: "at app threshold: in-catalog spoken correct %.3f, wrong %.3f | out-of-catalog accepted %.3f", spokenCorrect, spokenWrong, outsideAccepted))
        let negatives = outside.map(\.score).sorted(by: >)
        let threshold = negatives[Int(0.02 * Double(negatives.count))] + 1e-6
        let calibrated = Double(inCatalog.filter { $0.score >= threshold && $0.top1 == $0.truth }.count) / Double(inCatalog.count)
        print(String(format: "threshold for 2%% false accepts: %.3f → in-catalog spoken correct %.3f", threshold, calibrated))

        let times = rows.map(\.ms)
        print(String(format: "identify() latency: median %.1f ms, p90 %.1f ms (whole frame + crop + search)", percentile(times, 0.5), percentile(times, 0.9)))

        try JSONEncoder().encode(rows).write(to: research.appending(path: "results/app_harness_\(mode)-\(queries.lastPathComponent).json"))
    }

    /// The staged packs to identify against: PACKS (space-separated pack folders), else the newest
    /// complete build of each museum (build/packs/<museum-id>/<version>/pack with its fingerprints).
    static func packFolders(root: URL, environment: [String: String]) throws -> [URL] {
        if let list = environment["PACKS"], !list.trimmingCharacters(in: .whitespaces).isEmpty {
            return list.split(separator: " ").map { URL(fileURLWithPath: String($0)) }
        }
        let fileManager = FileManager.default
        let builds = root.appending(path: "build/packs")
        let museums = (try? fileManager.contentsOfDirectory(at: builds, includingPropertiesForKeys: nil, options: .skipsHiddenFiles)) ?? []
        let folders = museums.sorted { $0.lastPathComponent < $1.lastPathComponent }.compactMap { museum -> URL? in
            let versions = (try? fileManager.contentsOfDirectory(atPath: museum.path(percentEncoded: false))) ?? []
            // Versions are UTC timestamps (YYYYMMDD-HHMMSS), so the newest sorts last.
            return versions.filter { !$0.hasPrefix(".") }.sorted(by: >)
                .map { museum.appending(path: "\($0)/pack") }
                .first { fileManager.fileExists(atPath: $0.appending(path: "fingerprints.f16").path(percentEncoded: false)) }
        }
        guard !folders.isEmpty else {
            throw HarnessError("No museum packs in \(builds.path). Build them first (tools/packs/README.md): "
                               + "python3 tools/packs/make_sources.py, then python3 tools/packs/build_pack.py build/pack-sources/<museum-id>. Or set PACKS.")
        }
        return folders
    }

    /// The pack without the works whose object numbers are in `excluded`, and without their fingerprint rows.
    static func pack(_ pack: MuseumPack, excluding excluded: Set<String>) -> MuseumPack {
        let dimension = pack.manifest.fingerprints.dimension
        var artworks: [Artwork] = []
        var rows: [Float] = []
        for (row, artwork) in pack.artworks.enumerated() where !excluded.contains(artwork.objectNumber) {
            artworks.append(artwork)
            rows.append(contentsOf: pack.fingerprints[(row * dimension)..<((row + 1) * dimension)])
        }
        let manifest = pack.manifest, fingerprints = manifest.fingerprints
        return MuseumPack(
            manifest: PackManifest(formatVersion: manifest.formatVersion, museum: manifest.museum, version: manifest.version,
                                   builtAt: manifest.builtAt, artworkCount: artworks.count,
                                   fingerprints: PackFingerprints(model: fingerprints.model, dimension: dimension, count: artworks.count,
                                                                  encoding: fingerprints.encoding, file: fingerprints.file)),
            directory: pack.directory, artworks: artworks, fingerprints: rows)
    }

    /// Writes a staged pack's fingerprints.f16: one row per artworks.json record, from its image,
    /// made exactly as the app makes reference embeddings (`referenceEmbedding(for:)`: the whole
    /// image letterboxed, L2-normalised) with the app's fp32 model on the GPU, the accurate copy.
    /// The app's fp16 Neural Engine path agrees with it to cosine ≥ 0.9999 (its self-test checks).
    /// - Parameter compileModel: Compiles the fp32 model; called once the pack has been checked.
    ///   On the main actor, like `main`, which hands it over: the closure isn't Sendable.
    @MainActor
    static func fingerprintPack(at pack: URL, work: URL, compileModel: () async throws -> URL) async throws {
        let manifest = try JSONDecoder.cloudData.decode(PackManifest.self, from: Data(contentsOf: pack.appending(path: PackFormat.manifestFile)))
        let records = try JSONDecoder().decode([PackArtwork].self, from: Data(contentsOf: pack.appending(path: PackFormat.artworksFile)))
        let spec = manifest.fingerprints
        // The pack tools write these values; the app's are the ones that count.
        guard spec.model == PackFormat.fingerprintModel, spec.dimension == PackFormat.fingerprintDimension,
              spec.encoding == PackFormat.fingerprintEncoding, PackPath.isSafe(spec.file) else {
            throw HarnessError("manifest.json asks for \(spec.model), \(spec.dimension) × \(spec.encoding) in \(spec.file); "
                               + "this app makes \(PackFormat.fingerprintModel), \(PackFormat.fingerprintDimension) × \(PackFormat.fingerprintEncoding)")
        }
        guard spec.count == records.count, manifest.artworkCount == records.count else {
            throw HarnessError("manifest.json counts \(manifest.artworkCount) artworks and \(spec.count) fingerprints, artworks.json has \(records.count)")
        }

        let cache = work.appending(path: "cache-fingerprint")
        try? FileManager.default.removeItem(at: cache)
        try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        let identifier = CoreMLEmbeddingIdentifier(
            name: "DINOv3-S", primary: .init(url: try await compileModel(), computeUnits: .cpuAndGPU, label: "fp32 · GPU"),
            fallback: nil, minScore: 0.82, minMargin: 0.08, cacheDirectory: cache)
        try await identifier.prepare(catalog: .empty) { _ in }

        let start = ContinuousClock.now
        var bytes = Data(capacity: records.count * spec.dimension * MemoryLayout<UInt16>.size)
        var lowestNorm = Float.infinity
        for (position, record) in records.enumerated() {
            guard let image = PackPath.resolve(record.image, in: pack),
                  FileManager.default.fileExists(atPath: image.path(percentEncoded: false)) else {
                throw HarnessError("\(record.id): its image \(record.image) isn't in the pack")
            }
            let vector = try await identifier.referenceEmbedding(for: image)
            guard vector.count == spec.dimension else {
                throw HarnessError("\(record.id): the model returned \(vector.count) values, expected \(spec.dimension)")
            }
            // The row as the phone will read it back: measure its norm after rounding to float16.
            let row = vector.map { Float16($0) }
            let norm = row.reduce(Float(0)) { $0 + Float($1) * Float($1) }.squareRoot()
            guard norm.isFinite, norm > 0 else { throw HarnessError("\(record.id): the fingerprint isn't usable (norm \(norm))") }
            lowestNorm = min(lowestNorm, norm)
            for value in row {
                withUnsafeBytes(of: value.bitPattern.littleEndian) { bytes.append(contentsOf: $0) }
            }
            if (position + 1) % 200 == 0 { print("  fingerprints: \(position + 1)/\(records.count)") }
        }
        let destination = pack.appending(path: spec.file)
        try bytes.write(to: destination, options: .atomic)
        let elapsed = ms(.now - start)
        print(String(format: "fingerprinted %d artworks in %.1f s (%.0f ms each) | lowest row norm %.4f → %@",
                     records.count, elapsed / 1000, elapsed / Double(max(records.count, 1)), lowestNorm, destination.path))
    }
}
