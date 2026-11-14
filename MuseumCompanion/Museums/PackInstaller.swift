import AppleArchive
import CryptoKit
import Foundation
import Synchronization
import System

/// Why a downloaded pack wasn't installed. The visitor sees a short message from `MuseumLibrary`;
/// the descriptions are for the log.
enum PackInstallError: LocalizedError {
    /// The download's size or SHA-256 isn't the catalog's: it was cut short or changed on the way.
    case damaged(String)
    /// The download isn't there any more (iOS may empty Caches when space runs low).
    case missingDownload
    /// The archive holds something a pack never does (a link, a path outside the pack…), or
    /// couldn't be unpacked.
    case unpackFailed(String)
    /// The unpacked files aren't a usable pack, or not the pack that was downloaded.
    case invalidPack(String)
    /// The pack couldn't be moved into place; the installed version, if any, was put back.
    case couldNotMove(String)

    var errorDescription: String? {
        switch self {
        case .damaged(let detail): "The download is damaged: \(detail)."
        case .missingDownload: "The download is missing."
        case .unpackFailed(let detail): "The download couldn't be unpacked: \(detail)."
        case .invalidPack(let detail): "The download isn't a usable pack: \(detail)"
        case .couldNotMove(let detail): "The pack couldn't be put in place: \(detail)."
        }
    }
}

/// Installs a downloaded pack: checks the download against the catalog, unpacks it into a hidden
/// staging folder, checks every file, and only then swaps it in for the installed version, so a
/// failure at any step leaves the museum as it was.
///
/// Synchronous, and slow for a large museum (seconds): call it off the main actor, one at a time.
enum PackInstaller {
    struct Installed: Sendable {
        /// Loaded from its final folder, so its artworks' image URLs point there.
        let pack: MuseumPack
        let sizeOnDisk: Int64
    }

    static func install(_ archive: URL, expecting info: PackDownloadInfo, storage: MuseumStorage) throws -> Installed {
        try verify(archive, size: info.size, sha256: info.sha256)
        try storage.prepareMuseumsDirectory()
        let staging = storage.newStagingDirectory()
        let fileManager = FileManager.default
        do {
            try fileManager.createDirectory(at: staging, withIntermediateDirectories: false)
            try extract(archive, into: staging)
            let staged: MuseumPack
            do {
                staged = try MuseumPack.load(from: staging)
            } catch {
                throw PackInstallError.invalidPack(error.localizedDescription)
            }
            let manifest = staged.manifest
            guard manifest.museum.id == info.museumID, manifest.version == info.version else {
                throw PackInstallError.invalidPack(
                    "it holds \(manifest.museum.id) \(manifest.version), not \(info.museumID) \(info.version)")
            }
        } catch {
            try? fileManager.removeItem(at: staging)
            throw error
        }
        return try swapIn(staging, for: info.museumID, storage: storage)
    }

    /// Whether an installed pack that failed to load is broken for good (so it's deleted), rather
    /// than unreadable just now (kept, to try again at the next launch). See `PackError`.
    static func meansBrokenPack(_ error: any Error) -> Bool {
        error is PackError
    }

    // MARK: Checking the download

    /// The download must be exactly the file the catalog describes.
    static func verify(_ archive: URL, size: Int64, sha256 expected: String) throws {
        let values: URLResourceValues
        do {
            values = try archive.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey])
        } catch {
            throw PackInstallError.missingDownload
        }
        guard values.isRegularFile == true, let fileSize = values.fileSize else { throw PackInstallError.missingDownload }
        guard Int64(fileSize) == size else {
            throw PackInstallError.damaged("\(fileSize) bytes instead of \(size)")
        }
        let actual = try sha256(of: archive)
        guard actual == expected.lowercased() else {
            throw PackInstallError.damaged("SHA-256 \(actual) instead of \(expected.lowercased())")
        }
    }

    /// Lowercase hex. Read in 1 MB chunks, so a large pack never sits in memory whole.
    static func sha256(of file: URL) throws -> String {
        let handle: FileHandle
        do {
            handle = try FileHandle(forReadingFrom: file)
        } catch {
            throw PackInstallError.missingDownload
        }
        defer { try? handle.close() }
        var hasher = SHA256()
        while true {
            let chunk = try autoreleasepool { try handle.read(upToCount: 1 << 20) }
            guard let chunk, !chunk.isEmpty else { break }
            hasher.update(data: chunk)
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }

    // MARK: Unpacking

    /// Unpacks the LZFSE-compressed Apple Archive `archive` into the empty folder `directory`.
    ///
    /// Every entry is checked before it's written (`EntryCheck`): only plain files and folders with
    /// plain relative paths. Anything else stops the whole extraction and throws, so a pack is
    /// never installed with parts quietly left out.
    static func extract(_ archive: URL, into directory: URL) throws {
        let check = EntryCheck()
        do {
            try ArchiveByteStream.withFileStream(path: FilePath(archive.path(percentEncoded: false)), mode: .readOnly,
                                                 options: [], permissions: FilePermissions(rawValue: 0o644)) { file in
                try ArchiveByteStream.withDecompressionStream(readingFrom: file) { decompressed in
                    try ArchiveStream.withDecodeStream(readingFrom: decompressed) { decoder in
                        try ArchiveStream.withExtractStream(extractingTo: FilePath(directory.path(percentEncoded: false)),
                                                            selectUsing: { check.inspect($0, $1, $2) },
                                                            flags: [.ignoreOperationNotPermitted]) { extractor in
                            _ = try ArchiveStream.process(readingFrom: decoder, writingTo: extractor)
                        }
                    }
                }
            }
        } catch {
            throw PackInstallError.unpackFailed(check.refusal ?? "AppleArchive \(error)")
        }
        // Belt and braces: a refused entry always makes `process` throw, but never trust that alone.
        if let refusal = check.refusal {
            throw PackInstallError.unpackFailed(refusal)
        }
    }

    // MARK: Swapping in

    /// Moves the checked pack in `staging` to Museums/<museum-id>. An installed version is moved
    /// aside first and deleted only once the new one is in place; if anything fails it's put back.
    private static func swapIn(_ staging: URL, for museumID: String, storage: MuseumStorage) throws -> Installed {
        let fileManager = FileManager.default
        let destination = storage.packDirectory(for: museumID)
        var previous: URL?
        if MuseumStorage.itemExists(at: destination) {
            let trash = storage.newTrashDirectory()
            do {
                try fileManager.moveItem(at: destination, to: trash)
            } catch {
                try? fileManager.removeItem(at: staging)
                throw PackInstallError.couldNotMove("moving the installed version aside: \(error.localizedDescription)")
            }
            previous = trash
        }
        do {
            try fileManager.moveItem(at: staging, to: destination)
        } catch {
            if let previous {
                try? fileManager.moveItem(at: previous, to: destination)
            }
            try? fileManager.removeItem(at: staging)
            throw PackInstallError.couldNotMove("moving the new version into place: \(error.localizedDescription)")
        }

        // Read it again where it now lives: every artwork's image URL points into this folder.
        let pack: MuseumPack
        do {
            pack = try MuseumPack.load(from: destination)
        } catch {
            let failed = storage.newTrashDirectory()
            try? fileManager.moveItem(at: destination, to: failed)
            if let previous {
                try? fileManager.moveItem(at: previous, to: destination)
            }
            try? fileManager.removeItem(at: failed)
            throw PackInstallError.invalidPack("after moving it into place: \(error.localizedDescription)")
        }
        if let previous {
            do {
                try fileManager.removeItem(at: previous)
            } catch {
                print("Couldn't delete the previous version of \(museumID) (it goes at the next launch): \(error)")
            }
        }
        return Installed(pack: pack, sizeOnDisk: MuseumStorage.sizeOnDisk(of: destination))
    }
}

/// Decides, entry by entry, whether an archive is unpacked. AppleArchive calls it from several
/// threads, so the first refusal is kept behind a lock.
private final class EntryCheck: Sendable {
    private let firstRefusal = Mutex<String?>(nil)

    /// Why the archive was refused, if it was.
    var refusal: String? {
        firstRefusal.withLock { $0 }
    }

    func inspect(_ message: ArchiveHeader.EntryMessage, _ path: FilePath,
                 _ data: ArchiveHeader.EntryFilterData?) -> ArchiveHeader.EntryMessageStatus {
        switch message {
        case .extractBegin:
            guard case .header(let header)? = data else {
                return refuse("no header for \"\(path.string)\"")
            }
            if let problem = Self.problem(with: header, at: path.string) {
                return refuse(problem)
            }
            return .ok
        case .extractFail:
            return refuse("couldn't write \"\(path.string)\"")
        default:
            return .ok
        }
    }

    /// `.cancel` makes the extraction stop and throw; `.skip` would quietly leave the entry out.
    private func refuse(_ reason: String) -> ArchiveHeader.EntryMessageStatus {
        firstRefusal.withLock { refusal in
            if refusal == nil { refusal = reason }
        }
        return .cancel
    }

    /// Why an entry can't be part of a pack, or nil if it can.
    static func problem(with header: ArchiveHeader, at path: String) -> String? {
        guard let type = header.entryType else { return "\"\(path)\" has no type" }
        if path.isEmpty {
            // The archive's own folder (`aa archive -d` writes one): the staging folder itself.
            guard type == .directory else { return "the archive's root is a \(type), not a folder" }
        } else {
            guard PackPath.isSafe(path) else { return "\"\(path)\" isn't a plain path inside the pack" }
            guard type == .regularFile || type == .directory else { return "\"\(path)\" is a \(type), not a file or folder" }
        }
        // A link target, or a place in a group of hard links: packs hold independent files only.
        for key in ["LNK", "HLC"] where header.field(forKey: ArchiveHeader.FieldKey(key)) != nil {
            return "\"\(path)\" is a link"
        }
        // File flags (such as "immutable"), an access control list or permissions that lock out
        // the app itself could make the folder impossible to delete again.
        if case .uint(_, let flags)? = header.field(forKey: ArchiveHeader.FieldKey("FLG")), flags != 0 {
            return "\"\(path)\" has file flags \(flags)"
        }
        if header.field(forKey: ArchiveHeader.FieldKey("ACL")) != nil {
            return "\"\(path)\" has an access control list"
        }
        if case .uint(_, let mode)? = header.field(forKey: ArchiveHeader.FieldKey("MOD")) {
            let needed: UInt64 = type == .directory ? 0o700 : 0o600
            guard mode & needed == needed else { return "\"\(path)\" has permissions \(String(mode, radix: 8))" }
        }
        return nil
    }
}
