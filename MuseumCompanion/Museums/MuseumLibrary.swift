import Foundation
import Observation
#if canImport(UIKit)
import UIKit
#endif

// CONTRACT: this file fixes the API the UI (DownloadedMuseumsView, Search…) and AppModel code against.
// The data-layer implementation fills in the bodies (and may add private helpers/files), but
// keeps every declaration below with the same name, type and meaning.

/// The museums on this device and in the cloud catalog: downloads, installs, updates and removals.
/// See docs/cloud-data.md ("On the phone").
///
/// Downloads run in a background session (`PackDownloader`), so they carry on outside the app.
/// Each finished download is checked, unpacked and swapped in by `PackInstaller`, one at a time
/// and off the main actor; removals queue behind installs, so the Museums folder only ever
/// changes one step at a time.
@MainActor @Observable
final class MuseumLibrary {
    /// Where one museum stands on this device.
    enum Status: Equatable {
        /// Listed in the catalog, but there's nothing to download yet.
        case comingSoon
        /// Its pack was built for a different pack format or fingerprint model than this app's.
        case needsAppUpdate
        /// Can be downloaded; `size` is the download in bytes.
        case available(size: Int64)
        /// Downloading; `fraction` is nil until the total size is known.
        case downloading(fraction: Double?)
        /// Downloaded: verifying the checksum, unpacking and checking the files.
        case installing
        case installed(InstalledMuseum)
        /// Installed, and the catalog has a newer compatible version of `size` bytes.
        case updateAvailable(InstalledMuseum, size: Int64)
        /// The last download or install failed (message for the visitor); `download` retries.
        case failed(String)
    }

    enum CatalogState: Equatable {
        case idle
        case loading
        /// The last refresh failed; `catalog` may still hold an earlier (cached) copy.
        case failed(String)
    }

    /// The museum list: the latest fetched, or the copy cached on disk while offline. Nil until one is available.
    private(set) var catalog: CloudCatalog?
    private(set) var catalogState: CatalogState = .idle
    /// Museums installed on this device, by museum ID. Read from disk in `init`, so it's right from launch.
    private(set) var installed: [String: InstalledMuseum] = [:]
    /// The installed packs, loaded by `start()` and reloaded after every install, update or removal.
    private(set) var packs: [MuseumPack] = []

    /// Called on the main actor with the new `packs` whenever they change (after `start()` loads
    /// them, and after each install, update or removal). AppModel rebuilds the catalog and index here.
    @ObservationIgnored var onPacksChanged: (@MainActor ([MuseumPack]) -> Void)?

    let catalogURL: URL

    // What `status(of:)` reads, by museum ID.

    /// Downloads in progress.
    private var downloads: [String: LibraryDownload] = [:]
    /// Downloads about to start, while the free space is checked.
    private var startingDownloads: Set<String> = []
    /// Installs queued or running. A count: two finished downloads of one museum can be waiting.
    private var installsInProgress: [String: Int] = [:]
    /// Why the last download or install failed, until the next try.
    private var failures: [String: String] = [:]

    private let storage: MuseumStorage
    /// Nil in the app, which uses `PackDownloader.shared`.
    @ObservationIgnored private let injectedDownloader: PackDownloader?
    @ObservationIgnored private var catalogETag: String?
    @ObservationIgnored private var catalogRefresh: Task<Void, Never>?
    @ObservationIgnored private var hasStarted = false
    @ObservationIgnored private var downloadEvents: Task<Void, Never>?
    /// The last queued change to the Museums folder: the initial load, installs and removals each
    /// wait for the one before.
    @ObservationIgnored private var fileWork: Task<Void, Never>?
    /// Finished downloads already queued to install, by file name.
    @ObservationIgnored private var queuedArchives: Set<String> = []
    /// Downloads cancelled here whose last events may still be on the way.
    @ObservationIgnored private var cancelledTasks: Set<Int> = []

    /// The app's is created at launch by `AppDelegate`. Only touched once there's a download to
    /// do or reconnect to, so making a library (in a preview, say) doesn't start a session.
    private var downloader: PackDownloader {
        injectedDownloader ?? .shared
    }

    init(catalogURL: URL = CloudConfig.catalogURL) {
        self.catalogURL = catalogURL
        storage = .standard
        injectedDownloader = nil
        readFromDisk()
    }

    /// A library over other folders and another downloader than the app's, for tests.
    init(catalogURL: URL, storage: MuseumStorage, downloader: PackDownloader) {
        self.catalogURL = catalogURL
        self.storage = storage
        injectedDownloader = downloader
        readFromDisk()
    }

    /// Cheap enough for launch: one small manifest per museum (their sizes are measured in
    /// `start()`), and the saved museum list, so both show before anything else has loaded.
    private func readFromDisk() {
        installed = storage.readContents(measuringSizes: false).installed
        if let cached = CatalogCache(storage: storage).load(for: catalogURL) {
            catalog = cached.catalog
            catalogETag = cached.etag
        }
    }

    /// At launch: load the installed packs (then `onPacksChanged`), reconnect to downloads that
    /// continued in the background, and refresh the catalog (showing the cached copy meanwhile).
    func start() async {
        guard !hasStarted else { return }
        hasStarted = true
        let storage = self.storage
        let downloader = self.downloader
        await enqueueFileWork { [self] in
            let loaded = await Self.loadInstalledPacks(storage: storage, downloader: downloader)
            installed = loaded.installed
            packs = loaded.packs
            onPacksChanged?(packs)
        }.value
        await reconnectDownloads()
        await refreshCatalog()
    }

    /// Fetch the catalog again (pull to refresh, retry). Keeps the cached copy if it fails.
    func refreshCatalog() async {
        // One fetch at a time: a pull to refresh during the launch fetch waits for that one.
        if let catalogRefresh {
            await catalogRefresh.value
            return
        }
        let refresh = Task { @MainActor in
            await performCatalogRefresh()
        }
        catalogRefresh = refresh
        await refresh.value
        if catalogRefresh == refresh {
            catalogRefresh = nil
        }
    }

    func status(of museum: CloudMuseum) -> Status {
        let id = museum.id
        if startingDownloads.contains(id) {
            return .downloading(fraction: nil)
        }
        if let download = downloads[id] {
            return .downloading(fraction: download.fraction)
        }
        if installsInProgress[id] != nil {
            return .installing
        }
        if let message = failures[id] {
            return .failed(message)
        }
        if let installed = installed[id] {
            if museum.packIsCompatible, let pack = museum.pack, pack.version != installed.version {
                return .updateAvailable(installed, size: pack.size)
            }
            return .installed(installed)
        }
        guard let pack = museum.pack else { return .comingSoon }
        return museum.packIsCompatible ? .available(size: pack.size) : .needsAppUpdate
    }

    /// The catalog's entry for a museum ID, if the catalog lists it.
    func cloudMuseum(withID id: String) -> CloudMuseum? { catalog?.museums.first { $0.id == id } }

    /// Download and install a museum's pack (also used to update or retry). Does nothing if it's
    /// already downloading or its pack is missing or incompatible.
    func download(_ museum: CloudMuseum) {
        guard let pack = museum.pack, museum.packIsCompatible else { return }
        let id = museum.id
        guard !startingDownloads.contains(id), downloads[id] == nil, installsInProgress[id] == nil else { return }
        if let current = installed[id], current.version == pack.version {
            failures[id] = nil  // Already up to date: there's nothing to retry.
            return
        }
        let info = PackDownloadInfo(museumID: id, museumName: museum.name, version: pack.version,
                                    sha256: pack.sha256.lowercased(), size: pack.size)
        // The ID and version name files on this iPhone, and only web addresses are downloaded.
        guard info.isUsable, let url = pack.downloadURL(relativeTo: catalogURL),
              let scheme = url.scheme?.lowercased(), scheme == "https" || scheme == "http" else {
            print("Can't download \(id): its catalog entry isn't usable (\(pack.url), version \(pack.version))")
            failures[id] = "This museum can't be downloaded right now."
            return
        }
        failures[id] = nil
        startingDownloads.insert(id)
        let storage = self.storage
        Task { @MainActor in
            let available = await Self.availableCapacity(storage)
            // Cancelled while the space was checked.
            guard startingDownloads.remove(id) != nil else { return }
            // Room for the download, the pack unpacked beside it, and the installed version
            // until the new one replaces it.
            let (needed, overflow) = pack.size.multipliedReportingOverflow(by: 3)
            if let available, overflow || available < needed {
                let size = (overflow ? Int64.max : needed).formatted(.byteCount(style: .file))
                failures[id] = "Not enough space on this iPhone. \(museum.name) needs about \(size)."
                return
            }
            downloads[id] = LibraryDownload(taskID: downloader.download(info, from: url), fraction: nil)
        }
    }

    func cancelDownload(of museumID: String) {
        if startingDownloads.remove(museumID) != nil { return }
        // Nil: it wasn't downloading, or it has just finished (it's being installed instead).
        guard let taskID = downloader.cancelDownload(of: museumID) else { return }
        cancelledTasks.insert(taskID)
        downloads[museumID] = nil
    }

    /// Delete an installed museum from this device.
    func remove(_ museumID: String) async {
        cancelDownload(of: museumID)
        failures[museumID] = nil
        let storage = self.storage
        await enqueueFileWork { [self] in
            await Self.deletePack(museumID, storage: storage)
            let wasInstalled = installed.removeValue(forKey: museumID) != nil
            let packCount = packs.count
            packs.removeAll { $0.manifest.museum.id == museumID }
            if wasInstalled || packs.count != packCount {
                onPacksChanged?(packs)
            }
        }.value
    }

    // MARK: - Catalog

    private func performCatalogRefresh() async {
        catalogState = .loading
        // The ETag only helps when there's a copy to keep.
        let etag = catalog == nil ? nil : catalogETag
        switch await CatalogFetcher.fetch(catalogURL, etag: etag, cache: CatalogCache(storage: storage)) {
        case .notModified:
            catalogState = .idle
        case .updated(let fetched, let etag):
            if fetched != catalog {
                catalog = fetched
            }
            catalogETag = etag
            catalogState = .idle
        case .failed(let message):
            catalogState = .failed(message)
        }
    }

    // MARK: - Downloads

    /// Listens to the downloader, shows the downloads that carried on while the app wasn't
    /// running, and installs the ones that finished meanwhile.
    private func reconnectDownloads() async {
        let downloader = self.downloader
        guard let events = downloader.attach() else { return }
        downloadEvents = Task { @MainActor [weak self] in
            for await event in events {
                self?.handle(event)
            }
        }
        for active in await downloader.activeDownloads() {
            let id = active.info.museumID
            // It may have finished, or been cancelled, while the list was being made.
            guard downloads[id] == nil, !startingDownloads.contains(id), !cancelledTasks.contains(active.taskID),
                  downloader.isActive(active.taskID) else { continue }
            downloads[id] = LibraryDownload(taskID: active.taskID, fraction: active.fraction)
        }
        installPendingDownloads()
    }

    private func handle(_ event: PackDownloadEvent) {
        switch event {
        case .progress(let id, let taskID, let fraction):
            guard !cancelledTasks.contains(taskID) else { return }
            if downloads[id]?.taskID == taskID {
                downloads[id]?.fraction = fraction
            } else if downloads[id] == nil, !startingDownloads.contains(id), downloader.isActive(taskID) {
                // One that carried on in the background, reporting before `reconnectDownloads` saw it.
                downloads[id] = LibraryDownload(taskID: taskID, fraction: fraction)
            }
        case .finished(let id, let taskID):
            cancelledTasks.remove(taskID)
            if downloads[id]?.taskID == taskID {
                downloads[id] = nil
            }
            installPendingDownloads()
        case .failed(let id, let name, let taskID, let failure):
            if cancelledTasks.remove(taskID) != nil { return }
            // A failure from an older attempt doesn't replace a download that's starting or running.
            guard downloads[id]?.taskID == taskID || (downloads[id] == nil && !startingDownloads.contains(id)) else { return }
            downloads[id] = nil
            failures[id] = Self.message(for: failure, museumName: name)
        case .cancelled(let id, let taskID):
            cancelledTasks.remove(taskID)
            if downloads[id]?.taskID == taskID {
                downloads[id] = nil
            }
        }
    }

    private static func message(for failure: PackDownloadFailure, museumName: String) -> String {
        switch failure {
        case .offline: "You're offline. Connect to the internet and try again."
        case .network: "The download didn't finish. Check your connection and try again."
        case .notFound: "\(museumName) can't be downloaded right now. Try again later."
        case .server: "The download didn't finish. Try again later."
        case .storage: "The download couldn't be saved on this iPhone. Try again."
        case .stopped: "The download stopped. Try again."
        case .other: "The download didn't finish. Try again."
        }
    }

    // MARK: - Installs and removals

    /// Queues every finished download that isn't queued yet. Installs run one at a time, off the
    /// main actor, in the order the downloads finished.
    private func installPendingDownloads() {
        let storage = self.storage
        let downloader = self.downloader
        for pending in downloader.pendingDownloads() where queuedArchives.insert(pending.fileName).inserted {
            let id = pending.info.museumID
            installsInProgress[id, default: 0] += 1
            enqueueFileWork { [self] in
                let backgroundTime = BackgroundTime(named: "Install \(id)")
                let outcome = await Self.install(pending, storage: storage, downloader: downloader)
                backgroundTime.end()
                queuedArchives.remove(pending.fileName)
                if let count = installsInProgress[id], count > 1 {
                    installsInProgress[id] = count - 1
                } else {
                    installsInProgress[id] = nil
                }
                switch outcome {
                case .installed(let pack, let sizeOnDisk):
                    installed[id] = InstalledMuseum(manifest: pack.manifest, sizeOnDisk: sizeOnDisk)
                    packs = (packs.filter { $0.manifest.museum.id != id } + [pack])
                        .sorted { $0.manifest.museum.id < $1.manifest.museum.id }
                    failures[id] = nil
                    onPacksChanged?(packs)
                case .failed(let message):
                    failures[id] = message
                }
            }
        }
    }

    /// Runs `work` once every install and removal queued before it is done.
    @discardableResult
    private func enqueueFileWork(_ work: @escaping @MainActor () async -> Void) -> Task<Void, Never> {
        let previous = fileWork
        let task = Task { @MainActor in
            await previous?.value
            await work()
        }
        fileWork = task
        return task
    }

    /// The packs on this device, read off the main actor. Also tidies the Museums folder: nothing
    /// is installing yet, so staging and trash folders are left from a run that stopped, and a
    /// pack that's broken for good is deleted (one that just can't be read now is kept).
    @concurrent
    private nonisolated static func loadInstalledPacks(storage: MuseumStorage, downloader: PackDownloader) async -> LoadedPacks {
        let contents = storage.readContents(measuringSizes: false)
        storage.removeLeftovers(contents.leftovers)
        for name in contents.broken {
            print("Removing Museums/\(name): it isn't a usable pack")
            storage.deleteFromMuseums(named: name)
        }
        if !contents.installed.isEmpty {
            // Keeps packs installed by earlier builds out of iCloud backups too.
            try? storage.prepareMuseumsDirectory()
        }
        downloader.removeOrphanedFiles()

        var loaded = LoadedPacks()
        for id in contents.installed.keys.sorted() {
            let directory = storage.packDirectory(for: id)
            do {
                let pack = try MuseumPack.load(from: directory)
                loaded.packs.append(pack)
                loaded.installed[id] = InstalledMuseum(manifest: pack.manifest, sizeOnDisk: MuseumStorage.sizeOnDisk(of: directory))
            } catch let error where PackInstaller.meansBrokenPack(error) {
                print("Removing \(id): its pack doesn't load (\(error.localizedDescription))")
                storage.deleteFromMuseums(named: id)
            } catch {
                print("Couldn't load \(id) this time (keeping it for the next launch): \(error.localizedDescription)")
            }
        }
        return loaded
    }

    /// Checks, unpacks and swaps in a finished download, then forgets the download either way: a
    /// damaged one is downloaded again rather than retried.
    @concurrent
    private nonisolated static func install(_ pending: PendingPack, storage: MuseumStorage,
                                            downloader: PackDownloader) async -> InstallOutcome {
        let info = pending.info
        defer { downloader.finishPending(pending) }
        do {
            let result = try PackInstaller.install(storage.downloadsDirectory.appending(path: pending.fileName),
                                                   expecting: info, storage: storage)
            print("Installed \(info.museumID) \(info.version): \(result.pack.artworks.count) artworks")
            return .installed(result.pack, sizeOnDisk: result.sizeOnDisk)
        } catch PackInstallError.damaged(let detail) {
            print("Couldn't install \(info.museumID) \(info.version): the download is damaged (\(detail))")
            return .failed("The download was damaged. Try again.")
        } catch {
            print("Couldn't install \(info.museumID) \(info.version): \(error.localizedDescription)")
            return .failed("Couldn't install \(info.museumName). Try again.")
        }
    }

    @concurrent
    private nonisolated static func deletePack(_ museumID: String, storage: MuseumStorage) async {
        guard PackFormat.isValidMuseumID(museumID) else { return }
        if storage.deleteFromMuseums(named: museumID) {
            print("Removed \(museumID)")
        }
    }

    @concurrent
    private nonisolated static func availableCapacity(_ storage: MuseumStorage) async -> Int64? {
        storage.availableCapacity()
    }
}

/// A download in progress, as the library shows it.
private struct LibraryDownload: Equatable {
    let taskID: Int
    var fraction: Double?
}

private struct LoadedPacks: Sendable {
    var installed: [String: InstalledMuseum] = [:]
    var packs: [MuseumPack] = []
}

private enum InstallOutcome: Sendable {
    case installed(MuseumPack, sizeOnDisk: Int64)
    case failed(String)
}

/// Asks iOS for a little time to finish an install when the app is in the background: iOS wakes
/// it to deliver a finished download, then suspends it soon after.
@MainActor
private final class BackgroundTime {
    #if canImport(UIKit)
    private var identifier = UIBackgroundTaskIdentifier.invalid
    #endif

    init(named name: String) {
        #if canImport(UIKit)
        identifier = UIApplication.shared.beginBackgroundTask(withName: name) { [weak self] in
            // Out of time: the install carries on when the app runs again (or starts over from
            // the pending download at the next launch).
            self?.end()
        }
        #endif
    }

    func end() {
        #if canImport(UIKit)
        guard identifier != .invalid else { return }
        UIApplication.shared.endBackgroundTask(identifier)
        identifier = .invalid
        #endif
    }
}
