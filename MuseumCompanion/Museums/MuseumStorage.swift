import Foundation

/// Where museum data lives on this device (docs/cloud-data.md, "On the phone").
struct MuseumStorage: Sendable {
    /// Application Support/Museums: one extracted pack per installed museum, in a folder named by
    /// its ID. Unpacking and replacing happen in hidden `.staging-…` and `.trash-…` folders beside them.
    let museumsDirectory: URL
    /// Caches/PackDownloads: finished downloads waiting to be installed, listed in `pending.json`.
    let downloadsDirectory: URL
    /// Caches/museum-catalog.json: the museum list as last fetched, so it shows at launch and offline.
    let catalogFile: URL
    /// Caches/museum-catalog.etag.json: where that list came from and its ETag, so a refresh only
    /// downloads it again when it changed.
    let catalogInfoFile: URL

    static let standard = MuseumStorage(
        museumsDirectory: URL.applicationSupportDirectory.appending(path: "Museums", directoryHint: .isDirectory),
        downloadsDirectory: URL.cachesDirectory.appending(path: "PackDownloads", directoryHint: .isDirectory),
        catalogFile: URL.cachesDirectory.appending(path: "museum-catalog.json"),
        catalogInfoFile: URL.cachesDirectory.appending(path: "museum-catalog.etag.json"))

    private static let stagingPrefix = ".staging-"
    private static let trashPrefix = ".trash-"
    static let pendingFileName = "pending.json"

    /// Only call with a valid museum ID (`PackFormat.isValidMuseumID`): it becomes a folder name.
    func packDirectory(for museumID: String) -> URL {
        museumsDirectory.appending(path: museumID, directoryHint: .isDirectory)
    }

    /// A new folder to unpack a download into, on the same volume as the packs so it can be moved
    /// into place in one step.
    func newStagingDirectory() -> URL {
        museumsDirectory.appending(path: Self.stagingPrefix + UUID().uuidString, directoryHint: .isDirectory)
    }

    /// A new name to move a pack aside to before it's deleted or replaced.
    func newTrashDirectory() -> URL {
        museumsDirectory.appending(path: Self.trashPrefix + UUID().uuidString, directoryHint: .isDirectory)
    }

    /// Creates Application Support/Museums if needed and keeps it out of iCloud backups: packs can be
    /// downloaded again, and backing them up would fill the visitor's iCloud storage.
    func prepareMuseumsDirectory() throws {
        try FileManager.default.createDirectory(at: museumsDirectory, withIntermediateDirectories: true)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        var directory = museumsDirectory
        try directory.setResourceValues(values)
    }

    /// What's in the Museums folder at launch.
    struct Contents: Sendable {
        /// Museums whose manifest reads and checks out, by ID.
        var installed: [String: InstalledMuseum] = [:]
        /// Folders that can never load (no or unusable manifest, a name that isn't a museum ID).
        var broken: [String] = []
        /// Staging and trash folders left by an install or removal that was interrupted.
        var leftovers: [URL] = []
    }

    /// Reads every installed museum's manifest: one small JSON file per museum, cheap enough for
    /// launch on the main thread. Adding up each pack's file sizes isn't (hundreds of files per
    /// museum), so without `measuringSizes` every `sizeOnDisk` is 0 until it's measured later.
    func readContents(measuringSizes: Bool) -> Contents {
        var contents = Contents()
        let names: [String]
        do {
            names = try FileManager.default.contentsOfDirectory(atPath: museumsDirectory.path(percentEncoded: false))
        } catch {
            return contents  // Nothing installed yet.
        }
        for name in names.sorted() {
            if name.hasPrefix(Self.stagingPrefix) || name.hasPrefix(Self.trashPrefix) {
                contents.leftovers.append(museumsDirectory.appending(path: name))
                continue
            }
            guard !name.hasPrefix(".") else { continue }
            guard PackFormat.isValidMuseumID(name) else {
                contents.broken.append(name)
                continue
            }
            let directory = packDirectory(for: name)
            do {
                let manifest = try MuseumPack.readManifest(in: directory)
                guard manifest.museum.id == name else {
                    print("Museums/\(name) holds the pack of \(manifest.museum.id)")
                    contents.broken.append(name)
                    continue
                }
                let size = measuringSizes ? Self.sizeOnDisk(of: directory) : 0
                contents.installed[name] = InstalledMuseum(manifest: manifest, sizeOnDisk: size)
            } catch {
                print("Couldn't read the installed museum \(name): \(error)")
                if PackInstaller.meansBrokenPack(error) {
                    contents.broken.append(name)
                }
            }
        }
        return contents
    }

    /// Deletes a museum's folder (or anything else in the Museums folder, by name). It's renamed to
    /// a trash folder first, so an interrupted delete never leaves a half-deleted pack that looks
    /// installed: the trash goes at the next launch. Returns false if the folder is still there.
    @discardableResult
    func deleteFromMuseums(named name: String) -> Bool {
        let fileManager = FileManager.default
        let folder = museumsDirectory.appending(path: name, directoryHint: .isDirectory)
        guard Self.itemExists(at: folder) else { return true }
        let trash = newTrashDirectory()
        do {
            try fileManager.moveItem(at: folder, to: trash)
        } catch {
            print("Couldn't move Museums/\(name) aside to delete it: \(error)")
            do {
                try fileManager.removeItem(at: folder)
            } catch {
                print("Couldn't delete Museums/\(name): \(error)")
                return false
            }
            return true
        }
        do {
            try fileManager.removeItem(at: trash)
        } catch {
            print("Couldn't delete \(trash.lastPathComponent) (it goes at the next launch): \(error)")
        }
        return true
    }

    /// Deletes staging and trash folders that an interrupted install or removal left behind. Only
    /// safe before any install starts.
    func removeLeftovers(_ leftovers: [URL]) {
        for folder in leftovers {
            do {
                try FileManager.default.removeItem(at: folder)
                print("Deleted the leftover \(folder.lastPathComponent)")
            } catch {
                print("Couldn't delete the leftover \(folder.lastPathComponent): \(error)")
            }
        }
    }

    /// Whether anything (file, folder or link) is at `url`, without following a link.
    static func itemExists(at url: URL) -> Bool {
        (try? FileManager.default.attributesOfItem(atPath: url.path(percentEncoded: false))) != nil
    }

    /// Bytes a folder takes on this device: the allocated size of every file in it.
    static func sizeOnDisk(of directory: URL) -> Int64 {
        let keys: [URLResourceKey] = [.isRegularFileKey, .totalFileAllocatedSizeKey, .fileSizeKey]
        guard let enumerator = FileManager.default.enumerator(at: directory, includingPropertiesForKeys: keys) else { return 0 }
        var total: Int64 = 0
        for case let url as URL in enumerator {
            guard let values = try? url.resourceValues(forKeys: Set(keys)), values.isRegularFile == true else { continue }
            total += Int64(values.totalFileAllocatedSize ?? values.fileSize ?? 0)
        }
        return total
    }

    /// Free space for something the visitor asked for (counting space iOS would free up for it),
    /// or nil if the system doesn't say. Can take a moment: call it off the main actor.
    func availableCapacity() -> Int64? {
        // The downloads folder may not exist yet: ask about the nearest folder that does (Caches).
        var candidate = downloadsDirectory
        for _ in 0..<4 {
            if let capacity = try? candidate.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey])
                .volumeAvailableCapacityForImportantUsage {
                return capacity
            }
            candidate = candidate.deletingLastPathComponent()
        }
        return nil
    }

    // MARK: Pending downloads

    /// Caches/PackDownloads/pending.json: finished downloads waiting to be installed. Only
    /// `PackDownloader` reads and writes it, under its lock.
    var pendingFile: URL {
        downloadsDirectory.appending(path: Self.pendingFileName)
    }

    /// Finished downloads waiting to be installed, oldest first. Entries that couldn't be used
    /// safely (a museum ID or file name that isn't plain) are left out.
    func readPendingPacks() -> [PendingPack] {
        guard let data = try? Data(contentsOf: pendingFile),
              let list = try? JSONDecoder().decode([PendingPack].self, from: data) else { return [] }
        return list.filter { $0.info.isUsable && $0.fileName == $0.info.archiveFileName }
    }

    func writePendingPacks(_ list: [PendingPack]) throws {
        try FileManager.default.createDirectory(at: downloadsDirectory, withIntermediateDirectories: true)
        try JSONEncoder().encode(list).write(to: pendingFile, options: .atomic)
    }
}

extension InstalledMuseum {
    init(manifest: PackManifest, sizeOnDisk: Int64) {
        self.init(id: manifest.museum.id, name: manifest.museum.name, city: manifest.museum.city,
                  country: manifest.museum.country, version: manifest.version, builtAt: manifest.builtAt,
                  artworkCount: manifest.artworkCount, sizeOnDisk: sizeOnDisk)
    }
}
