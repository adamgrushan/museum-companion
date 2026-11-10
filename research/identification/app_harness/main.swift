// Runs the app's own identification code (MuseumCompanion/Identification) on this Mac, so the
// Neural Engine path can be checked without a phone: same Swift classes, same Vision requests,
// same self-test and crop logic, Core ML on the Mac's Neural Engine.
//
// Build:  research/identification/app_harness/build.sh
// Run:    bin/app_harness <project root> <work dir> [normal|broken-primary [<broken model.mlpackage>]]
//
// "broken-primary" swaps in an fp16 model known to be wrong on the Neural Engine, to prove the
// self-test catches it and falls back to fp32.
import CoreImage
import CoreML
import Foundation
import ImageIO

struct Manifest: Decodable {
    struct Query: Decodable { let file: String; let objectNumber: String; let level: String; let inCatalog: Bool }
    let queries: [Query]
    let holdout: [String]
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
        let root = URL(fileURLWithPath: args[1])
        let work = URL(fileURLWithPath: args[2])
        let mode = args.count > 3 ? args[3] : "normal"
        let research = root.appending(path: "research/identification")
        let collectionDir = root.appending(path: "MuseumCompanion/Resources/Collection")
        // REFS: a folder with every artwork's <id>.jpg (both museums); QUERIES: the photo set to test.
        let env = ProcessInfo.processInfo.environment
        let refs = env["REFS"].map { URL(fileURLWithPath: $0) } ?? collectionDir
        let queries = env["QUERIES"].map { URL(fileURLWithPath: $0) } ?? research.appending(path: "queries")
        try FileManager.default.createDirectory(at: work, withIntermediateDirectories: true)

        // Compiled model names must match the app bundle's, since index files are keyed by them.
        let models = work.appending(path: "models")
        try? FileManager.default.removeItem(at: models)
        try FileManager.default.createDirectory(at: models, withIntermediateDirectories: true)
        func compiled(_ package: URL, as name: String) async throws -> URL {
            let destination = models.appending(path: "\(name).mlmodelc")
            try FileManager.default.moveItem(at: try await MLModel.compileModel(at: package), to: destination)
            return destination
        }
        let fp16Package = mode == "broken-primary" ? URL(fileURLWithPath: args[4]) : research.appending(path: "coreml/dinov3_s_fp16.mlpackage")
        let fp16 = try await compiled(fp16Package, as: "dinov3_s_fp16")
        let fp32 = try await compiled(research.appending(path: "coreml/dinov3_s_fp32.mlpackage"), as: "dinov3_s_fp32")

        // Build-index mode: the index shipped in the app, for the full bundled catalog, one per model.
        if mode == "build-index" {
            let catalog = try ArtworkCatalog(collectionURL: collectionDir.appending(path: "collection.json"), resourceRoot: refs)
            let out = root.appending(path: "MuseumCompanion/Resources/Index")
            try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
            // The app finds its index by model name alone (index-<model>.plist) and checks coverage itself.
            for old in try FileManager.default.contentsOfDirectory(at: out, includingPropertiesForKeys: nil) where old.lastPathComponent.hasPrefix("index-") {
                try FileManager.default.removeItem(at: old)
            }
            for (url, units, label) in [(fp16, MLComputeUnits.cpuAndNeuralEngine, "fp16"), (fp32, MLComputeUnits.cpuAndGPU, "fp32")] {
                let cache = work.appending(path: "cache-build-\(label)")
                try? FileManager.default.removeItem(at: cache)
                try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
                let builder = CoreMLEmbeddingIdentifier(name: "DINOv3-S", primary: .init(url: url, computeUnits: units, label: label),
                                                        fallback: nil, minScore: 0.82, minMargin: 0.08, cacheDirectory: cache)
                let start = ContinuousClock.now
                try await builder.prepare(catalog: catalog) { _ in }
                let indexed = await builder.indexedCount
                guard indexed == catalog.artworks.count else {
                    let missing = catalog.artworks.filter { catalog.referenceImageURL(for: $0) == nil }.map(\.id)
                    print("\(label): only \(indexed) of \(catalog.artworks.count) artworks have an image in \(refs.path). Missing: \(missing.prefix(10).joined(separator: ", "))…")
                    exit(1)
                }
                let name = url.deletingPathExtension().lastPathComponent
                for file in try FileManager.default.contentsOfDirectory(at: cache, includingPropertiesForKeys: nil) where file.lastPathComponent.hasPrefix("index-") {
                    let destination = out.appending(path: "index-\(name).plist")
                    try FileManager.default.copyItem(at: file, to: destination)
                    print("\(label): indexed \(indexed) artworks in \(Int(ms(.now - start))) ms → \(destination.lastPathComponent)")
                }
            }
            return
        }

        // Catalog = the app's bundled collection minus the held-out works (they are the "not ours" photos).
        let manifest = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: queries.appending(path: "manifest.json")))
        let holdout = Set(manifest.holdout)
        let all = try JSONSerialization.jsonObject(with: Data(contentsOf: collectionDir.appending(path: "collection.json"))) as! [[String: Any]]
        let kept = all.filter { !holdout.contains($0["id"] as! String) }
        let collectionURL = work.appending(path: "collection.json")
        try JSONSerialization.data(withJSONObject: kept).write(to: collectionURL)
        let catalog = try ArtworkCatalog(collectionURL: collectionURL, resourceRoot: refs)
        print("catalog: \(catalog.artworks.count) artworks (\(all.count - kept.count) held out)")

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
                            top1: result.best?.artworkID ?? "", score: result.best?.score ?? -1,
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
}
