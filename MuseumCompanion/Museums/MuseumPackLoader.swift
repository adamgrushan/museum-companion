import Foundation

// Foundation only: the Mac research harness compiles this file (with Artwork.swift, PackFormat.swift,
// MuseumPack.swift and CloudCatalog.swift) to read packs and fingerprint them.

/// Why a pack can't be used. The descriptions are for logs and the research tools; the visitor sees
/// a short message from `MuseumLibrary` instead.
///
/// Every case means the pack itself is wrong. A file that exists but can't be read (say, a
/// protected file while the iPhone is locked) is thrown as the system's own error instead: that's
/// no reason to delete a museum the visitor downloaded (`PackInstaller.meansBrokenPack`).
enum PackError: LocalizedError {
    case missingFile(String)
    case unreadableFile(String, reason: String)
    case unsupportedFormat(Int)
    case invalidMuseumID(String)
    case wrongFingerprintModel(String)
    case wrongFingerprintDimension(Int)
    case wrongFingerprintEncoding(String)
    case countMismatch(manifest: Int, artworks: Int, fingerprints: Int)
    case wrongFingerprintFileSize(expected: Int, actual: Int)
    case invalidFingerprint(row: Int)
    case unsafePath(String)
    case missingImage(String)
    case duplicateArtwork(String)

    var errorDescription: String? {
        switch self {
        case .missingFile(let name):
            "The pack has no \(name)."
        case .unreadableFile(let name, let reason):
            "The pack's \(name) can't be read: \(reason)"
        case .unsupportedFormat(let version):
            "The pack is format \(version); this app reads format \(PackFormat.version)."
        case .invalidMuseumID(let id):
            "\"\(id)\" isn't a museum ID (lowercase letters, digits and hyphens)."
        case .wrongFingerprintModel(let model):
            "The pack's fingerprints come from \(model); this app uses \(PackFormat.fingerprintModel)."
        case .wrongFingerprintDimension(let dimension):
            "The pack's fingerprints have \(dimension) values; this app uses \(PackFormat.fingerprintDimension)."
        case .wrongFingerprintEncoding(let encoding):
            "The pack's fingerprints are \(encoding); this app reads \(PackFormat.fingerprintEncoding)."
        case .countMismatch(let manifest, let artworks, let fingerprints):
            "The pack's counts disagree: \(manifest) in the manifest, \(artworks) in artworks.json, \(fingerprints) fingerprints."
        case .wrongFingerprintFileSize(let expected, let actual):
            "The fingerprint file is \(actual) bytes instead of \(expected)."
        case .invalidFingerprint(let row):
            "Fingerprint \(row) holds values that aren't numbers."
        case .unsafePath(let path):
            "The pack names \"\(path)\", which isn't a plain path inside the pack."
        case .missingImage(let path):
            "The pack has no \(path)."
        case .duplicateArtwork(let id):
            "Artwork \(id) is listed twice."
        }
    }
}

extension PackFormat {
    /// Whether `id` is a museum ID: a lowercase slug, `[a-z0-9-]+` (docs/cloud-data.md). Museum IDs
    /// name folders on the device, so anything else is refused rather than used in a path.
    static func isValidMuseumID(_ id: String) -> Bool {
        guard !id.isEmpty, id.utf8.count <= 100 else { return false }
        return id.unicodeScalars.allSatisfy { ("a"..."z").contains($0) || ("0"..."9").contains($0) || $0 == "-" }
    }

    /// Whether a pack version can name a file: normally `YYYYMMDD-HHMMSS`; any run of letters, digits,
    /// `.`, `_` and `-` that doesn't start with a dot is accepted, since versions are only compared.
    static func isValidPackVersion(_ version: String) -> Bool {
        guard let first = version.unicodeScalars.first, first != ".", version.utf8.count <= 64 else { return false }
        return version.unicodeScalars.allSatisfy {
            ("a"..."z").contains($0) || ("A"..."Z").contains($0) || ("0"..."9").contains($0) || "-_.".unicodeScalars.contains($0)
        }
    }
}

extension MuseumPack {
    /// Reads an extracted pack and checks everything the app relies on: the format, fingerprint model
    /// and encoding, that the manifest, `artworks.json` and the fingerprint file agree on the count,
    /// that every image is a safe path to a file that's there, and that object numbers are unique.
    /// Used on every install (before the pack replaces anything) and on every launch.
    static func load(from directory: URL) throws -> MuseumPack {
        let manifest = try readManifest(in: directory)
        let records: [PackArtwork] = try decode(PackFormat.artworksFile, in: directory)
        let declared = manifest.fingerprints
        guard records.count == manifest.artworkCount, records.count == declared.count else {
            throw PackError.countMismatch(manifest: manifest.artworkCount, artworks: records.count, fingerprints: declared.count)
        }

        var objectNumbers = Set<String>(minimumCapacity: records.count)
        let fileManager = FileManager.default
        for record in records {
            guard objectNumbers.insert(record.id).inserted else { throw PackError.duplicateArtwork(record.id) }
            guard let image = PackPath.resolve(record.image, in: directory) else { throw PackError.unsafePath(record.image) }
            var isDirectory: ObjCBool = false
            guard fileManager.fileExists(atPath: image.path(percentEncoded: false), isDirectory: &isDirectory),
                  !isDirectory.boolValue else {
                throw PackError.missingImage(record.image)
            }
        }

        let fingerprints = try readFingerprints(declared, rows: records.count, in: directory)
        let artworks = records.map { Artwork($0, museum: manifest.museum, packDirectory: directory) }
        return MuseumPack(manifest: manifest, directory: directory, artworks: artworks, fingerprints: fingerprints)
    }

    /// A pack's `manifest.json`, checked for what this app can read (format version, museum ID,
    /// fingerprint model, dimension and encoding). Cheap: it reads no artworks or fingerprints, so
    /// the app reads every installed museum's manifest at launch.
    static func readManifest(in directory: URL) throws -> PackManifest {
        let manifest: PackManifest = try decode(PackFormat.manifestFile, in: directory)
        guard manifest.formatVersion == PackFormat.version else { throw PackError.unsupportedFormat(manifest.formatVersion) }
        guard PackFormat.isValidMuseumID(manifest.museum.id) else { throw PackError.invalidMuseumID(manifest.museum.id) }
        let fingerprints = manifest.fingerprints
        guard fingerprints.model == PackFormat.fingerprintModel else { throw PackError.wrongFingerprintModel(fingerprints.model) }
        guard fingerprints.dimension == PackFormat.fingerprintDimension else {
            throw PackError.wrongFingerprintDimension(fingerprints.dimension)
        }
        guard fingerprints.encoding == PackFormat.fingerprintEncoding else {
            throw PackError.wrongFingerprintEncoding(fingerprints.encoding)
        }
        guard PackPath.isSafe(fingerprints.file) else { throw PackError.unsafePath(fingerprints.file) }
        return manifest
    }

    /// A missing file is the pack's fault (`PackError`); other read errors are thrown as they are.
    private static func decode<Value: Decodable>(_ file: String, in directory: URL) throws -> Value {
        let data: Data
        do {
            data = try Data(contentsOf: directory.appending(path: file))
        } catch let error as CocoaError where error.code == .fileReadNoSuchFile {
            throw PackError.missingFile(file)
        }
        do {
            return try JSONDecoder.cloudData.decode(Value.self, from: data)
        } catch {
            throw PackError.unreadableFile(file, reason: String(describing: error))
        }
    }

    /// The fingerprint file as row-major Float32. Each row is scaled back to length 1: rows are
    /// stored L2-normalised, but rounding to float16 moves their length slightly, and cosine scores
    /// assume unit vectors. An all-zero row stays zero (it matches nothing).
    private static func readFingerprints(_ declared: PackFingerprints, rows: Int, in directory: URL) throws -> [Float] {
        guard let url = PackPath.resolve(declared.file, in: directory) else { throw PackError.unsafePath(declared.file) }
        let data: Data
        do {
            data = try Data(contentsOf: url, options: .mappedIfSafe)
        } catch let error as CocoaError where error.code == .fileReadNoSuchFile {
            throw PackError.missingFile(declared.file)
        }
        // `dimension` was checked against PackFormat and `rows` is a real array's count: no overflow.
        let dimension = declared.dimension
        let expectedSize = rows * dimension * MemoryLayout<UInt16>.size
        guard data.count == expectedSize else {
            throw PackError.wrongFingerprintFileSize(expected: expectedSize, actual: data.count)
        }

        var vectors = [Float](repeating: 0, count: rows * dimension)
        try data.withUnsafeBytes { (bytes: UnsafeRawBufferPointer) in
            try vectors.withUnsafeMutableBufferPointer { output in
                for row in 0..<rows {
                    let values = (row * dimension)..<((row + 1) * dimension)
                    var squares: Float = 0
                    for index in values {
                        let bits = UInt16(littleEndian: bytes.loadUnaligned(fromByteOffset: index * 2, as: UInt16.self))
                        let value = float(fromFloat16Bits: bits)
                        output[index] = value
                        squares += value * value
                    }
                    guard squares.isFinite else { throw PackError.invalidFingerprint(row: row) }
                    guard squares > 0 else { continue }
                    let scale = 1 / squares.squareRoot()
                    for index in values {
                        output[index] *= scale
                    }
                }
            }
        }
        return vectors
    }

    /// IEEE 754 half precision to single precision (exact: every half value is a float). Written out
    /// rather than using `Float16`, which doesn't exist on Intel Macs, where the harness may be built.
    static func float(fromFloat16Bits bits: UInt16) -> Float {
        let sign = UInt32(bits & 0x8000) << 16
        let exponent = UInt32(bits >> 10 & 0x1F)
        let fraction = UInt32(bits & 0x03FF)
        switch exponent {
        case 0:
            // Zero or subnormal: fraction × 2⁻²⁴.
            let magnitude = Float(fraction) * 0x1p-24
            return sign == 0 ? magnitude : -magnitude
        case 0x1F:
            // Infinity or NaN.
            return Float(bitPattern: sign | 0x7F80_0000 | fraction << 13)
        default:
            // Normal: rebias the exponent (15 → 127) and widen the fraction (10 → 23 bits).
            return Float(bitPattern: sign | (exponent + 112) << 23 | fraction << 13)
        }
    }
}
