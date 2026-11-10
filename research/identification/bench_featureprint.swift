// Benchmark Apple Vision image feature prints on the same queries as bench_embeddings.py.
// Writes cosine-style similarity rankings in the same format so evaluate() can score them.
//
// Usage: swiftc -parse-as-library -O bench_featureprint.swift -o bin/bench_featureprint
//        bin/bench_featureprint <queries dir> <data dir> <out dir>
import Accelerate
import CoreGraphics
import Foundation
import ImageIO
import Vision

struct Manifest: Decodable {
    struct Query: Decodable { let file: String; let objectNumber: String; let level: String; let inCatalog: Bool; let paintingQuad: [[Double]] }
    struct Ref: Decodable { let objectNumber: String; let image: String }
    let queries: [Query]
    let index: [Ref]
}

func loadImage(_ url: URL) -> CGImage? {
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil) else { return nil }
    return CGImageSourceCreateImageAtIndex(src, 0, nil)
}

func vector(_ obs: FeaturePrintObservation) -> [Float] {
    obs.data.withUnsafeBytes { raw in
        obs.elementType == .double ? raw.bindMemory(to: Double.self).map(Float.init) : Array(raw.bindMemory(to: Float.self))
    }
}

@main
struct Bench {
    static func main() async throws {
        let args = CommandLine.arguments
        let queriesDir = URL(fileURLWithPath: args[1]), dataDir = URL(fileURLWithPath: args[2]), outDir = URL(fileURLWithPath: args[3])
        let manifest = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: queriesDir.appending(path: "manifest.json")))

        for (label, action) in [("fill", ImageCropAndScaleAction.scaleToFill), ("fit", .scaleToFit), ("centercrop", .centerCrop)] {
            var request = GenerateImageFeaturePrintRequest()
            request.cropAndScaleAction = action

            var refs: [[Float]] = []
            for ref in manifest.index {
                let obs = try await request.perform(on: dataDir.appending(path: ref.image))
                refs.append(vector(obs))
            }

          for (mode, dir) in [("full", queriesDir), ("oracle", queriesDir.appending(path: "oracle"))] {
            var queryVectors: [[Float]] = []
            var times: [Double] = []
            for q in manifest.queries {
                guard let image = loadImage(dir.appending(path: q.file)) else { continue }
                let start = ContinuousClock.now
                let obs = try await request.perform(on: image)
                let d = start.duration(to: .now)
                times.append(Double(d.components.attoseconds) / 1e15 + Double(d.components.seconds) * 1000)
                queryVectors.append(vector(obs))
            }

            // Similarity = -euclidean distance (Vision's own distance metric for feature prints).
            var sims: [[Float]] = []
            for q in queryVectors {
                sims.append(refs.map { -vDSP.distanceSquared(q, $0).squareRoot() })
            }
            // Sanity check that our distance equals Vision's.
            let a = try await request.perform(on: dataDir.appending(path: manifest.index[0].image))
            let b = try await request.perform(on: dataDir.appending(path: manifest.index[1].image))
            let ours = vDSP.distanceSquared(vector(a), vector(b)).squareRoot()
            let theirs = try a.distance(to: b)

            let sorted = times.sorted()
            let out: [String: Any] = [
                "sims": sims.map { $0.map { Double($0) } },
                "files": manifest.queries.map(\.file),
                "index": manifest.index.map(\.objectNumber),
                "latency_ms_median": sorted[sorted.count / 2],
                "dim": refs.first?.count ?? 0,
                "distance_check": ["ours": Double(ours), "vision": theirs],
            ]
            try JSONSerialization.data(withJSONObject: out).write(to: outDir.appending(path: "featureprint_\(label)_\(mode).json"))
            print("\(label) \(mode): dim \(refs.first?.count ?? 0), median \(String(format: "%.1f", sorted[sorted.count / 2])) ms, distance check ours=\(ours) vision=\(theirs)")
          }
        }
    }
}
