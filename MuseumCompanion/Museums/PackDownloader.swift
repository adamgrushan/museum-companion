import Foundation
import Synchronization

/// What a pack download is for. Kept as JSON in its task's `taskDescription`, which the background
/// session stores with the task: a download that finishes while the app isn't running can still be
/// checked and installed, without anything else the app remembered.
struct PackDownloadInfo: Codable, Sendable, Hashable {
    let museumID: String
    let museumName: String
    let version: String
    /// Of `pack.aar`, lowercase hex, from the catalog.
    let sha256: String
    /// Of `pack.aar`, in bytes, from the catalog.
    let size: Int64

    /// The download's name in Caches/PackDownloads, e.g. "rijksmuseum-20261114-101500.aar".
    var archiveFileName: String {
        "\(museumID)-\(version).aar"
    }

    /// Whether the fields are safe to build file names from and to check a download against.
    var isUsable: Bool {
        PackFormat.isValidMuseumID(museumID) && PackFormat.isValidPackVersion(version) && size > 0
            && sha256.utf8.count == 64 && sha256.allSatisfy(\.isHexDigit)
    }
}

/// A finished download waiting to be installed, as listed in Caches/PackDownloads/pending.json.
struct PendingPack: Codable, Sendable, Hashable {
    let info: PackDownloadInfo
    /// The archive's name in Caches/PackDownloads. A name rather than a path: the app's container
    /// can move between launches.
    let fileName: String
}

/// Why a download failed, for the message the visitor sees.
enum PackDownloadFailure: Sendable, Hashable {
    /// No internet connection.
    case offline
    /// The connection dropped, timed out or couldn't be made.
    case network
    /// The server doesn't have the pack (HTTP 403, 404 or 410).
    case notFound
    /// Any other unsuccessful answer from the server.
    case server(status: Int)
    /// The finished download couldn't be kept on this iPhone.
    case storage
    /// iOS stopped it, for example because the app was force-quit.
    case stopped
    case other
}

/// What happens to pack downloads, in order, for `MuseumLibrary`.
enum PackDownloadEvent: Sendable {
    /// At most about ten a second per download.
    case progress(museumID: String, taskID: Int, fraction: Double)
    /// Downloaded and listed as pending: ready to install (`PackDownloader.pendingDownloads()`).
    case finished(museumID: String, taskID: Int)
    case failed(museumID: String, museumName: String, taskID: Int, failure: PackDownloadFailure)
    /// Cancelled by the app (`cancelDownload(of:)`): nothing else arrives from it.
    case cancelled(museumID: String, taskID: Int)
}

/// A download in progress, as found when the library attaches.
struct ActivePackDownload: Sendable {
    let info: PackDownloadInfo
    let taskID: Int
    /// Nil until something has arrived.
    let fraction: Double?
}

/// Downloads museum packs in a background URLSession, so a download carries on when the visitor
/// leaves the app and finishes even if iOS stops the app meanwhile.
///
/// One per process (`shared`), created at launch by `AppDelegate`: when iOS relaunches the app to
/// deliver a finished download, the session has to exist before the events arrive. A finished
/// download is moved to Caches/PackDownloads and listed in `pending.json` before the delegate call
/// returns (iOS deletes the file after it), then reported to the library, which installs it; at
/// launch the library installs whatever finished while the app wasn't running. Events that arrive
/// before the library attaches wait in the event stream.
final class PackDownloader: Sendable {
    static let shared = PackDownloader(configuration: backgroundConfiguration, storage: .standard)

    /// The background session's identifier: "<bundle ID>.museum-packs".
    static let sessionIdentifier = "\(Bundle.main.bundleIdentifier ?? "MuseumCompanion").museum-packs"

    /// How often a download reports progress, at most: about ten updates a second.
    static let progressInterval: Duration = .milliseconds(100)

    let session: URLSession
    let storage: MuseumStorage
    private let delegate: SessionDelegate

    /// `shared` uses the background session; anything else (a test, say) can use another configuration.
    init(configuration: URLSessionConfiguration, storage: MuseumStorage) {
        let delegate = SessionDelegate(storage: storage)
        let queue = OperationQueue()
        queue.name = "MuseumCompanion.pack-downloads"
        // One callback at a time, in order: events reach the library in the order they happened.
        queue.maxConcurrentOperationCount = 1
        self.delegate = delegate
        self.storage = storage
        session = URLSession(configuration: configuration, delegate: delegate, delegateQueue: queue)
    }

    private static var backgroundConfiguration: URLSessionConfiguration {
        let configuration = URLSessionConfiguration.background(withIdentifier: sessionIdentifier)
        // Relaunch the app when a download finishes after it was stopped.
        configuration.sessionSendsLaunchEvents = true
        // The visitor is waiting for it: don't hold it for Wi-Fi and power.
        configuration.isDiscretionary = false
        configuration.allowsCellularAccess = true
        return configuration
    }

    // MARK: For the library

    /// The download events, from launch on (earlier ones wait until this is called). Only the
    /// first caller gets them: nil afterwards.
    func attach() -> AsyncStream<PackDownloadEvent>? {
        delegate.state.withLock { state in
            guard !state.isAttached else { return nil }
            state.isAttached = true
            return delegate.events
        }
    }

    /// Starts downloading a pack, resuming the museum's last failed attempt when it was for the
    /// same pack. A museum is never downloaded twice at once: if it's already downloading, that
    /// download's task ID is returned instead.
    func download(_ info: PackDownloadInfo, from url: URL) -> Int {
        delegate.state.withLock { state in
            if let current = state.activeTaskID(for: info.museumID) {
                return current
            }
            let task: URLSessionDownloadTask
            if let saved = state.resumeData.removeValue(forKey: info.museumID), saved.info == info {
                task = session.downloadTask(withResumeData: saved.data)
            } else {
                task = session.downloadTask(with: URLRequest(url: url))
            }
            task.taskDescription = Self.taskDescription(for: info)
            task.countOfBytesClientExpectsToReceive = info.size
            state.tasks[task.taskIdentifier] = TrackedDownload(info: info, task: task)
            task.resume()
            return task.taskIdentifier
        }
    }

    /// Cancels a museum's download and forgets what it had received (the visitor's choice): only
    /// `.cancelled` arrives from it afterwards. Returns its task ID, or nil if the museum wasn't
    /// downloading, or its download had just finished.
    func cancelDownload(of museumID: String) -> Int? {
        delegate.state.withLock { state in
            guard let taskID = state.activeTaskID(for: museumID), let tracked = state.tasks[taskID] else { return nil }
            state.cancelled.insert(taskID)
            state.resumeData[museumID] = nil
            tracked.task.cancel()
            return taskID
        }
    }

    /// Whether a download is still in progress: not finished, failed or cancelled.
    func isActive(_ taskID: Int) -> Bool {
        delegate.state.withLock { $0.isActive(taskID) }
    }

    /// Every download in progress, including ones that carried on while the app wasn't running.
    func activeDownloads() async -> [ActivePackDownload] {
        let tasks = await session.allTasks
        var found: [(task: URLSessionDownloadTask, info: PackDownloadInfo)] = []
        for task in tasks where task.state == .running || task.state == .suspended {
            guard let download = task as? URLSessionDownloadTask, let info = Self.info(of: task) else {
                // Nothing could install it.
                print("Cancelling a download the app can't identify: \(task.taskDescription ?? "no description")")
                task.cancel()
                continue
            }
            found.append((download, info))
        }
        return delegate.state.withLock { state in
            for (task, info) in found {
                let taskID = task.taskIdentifier
                guard !state.completed.contains(taskID), !state.cancelled.contains(taskID) else { continue }
                if state.tasks[taskID] == nil {
                    if state.activeTaskID(for: info.museumID) != nil {
                        // Two downloads of one museum: keep the one already known.
                        state.cancelled.insert(taskID)
                        task.cancel()
                        continue
                    }
                    state.tasks[taskID] = TrackedDownload(info: info, task: task)
                }
                if task.state == .suspended {
                    task.resume()
                }
            }
            return state.tasks.compactMap { taskID, tracked in
                guard state.isActive(taskID) else { return nil }
                let received = tracked.task.countOfBytesReceived
                return ActivePackDownload(info: tracked.info, taskID: taskID,
                                          fraction: received > 0 ? Self.fraction(received, of: tracked.info) : nil)
            }
        }
    }

    /// Finished downloads waiting to be installed, oldest first.
    func pendingDownloads() -> [PendingPack] {
        delegate.state.withLock { _ in storage.readPendingPacks() }
    }

    /// Forgets a pending download once it's installed, or couldn't be, and deletes its file.
    func finishPending(_ pending: PendingPack) {
        delegate.state.withLock { _ in
            var list = storage.readPendingPacks()
            list.removeAll { $0.fileName == pending.fileName }
            do {
                try storage.writePendingPacks(list)
            } catch {
                print("Couldn't update \(MuseumStorage.pendingFileName): \(error)")
            }
            try? FileManager.default.removeItem(at: storage.downloadsDirectory.appending(path: pending.fileName))
        }
    }

    /// Deletes files in Caches/PackDownloads that no pending record lists: left by a crash
    /// between moving a download there and recording it. Under the lock, like keeping a download,
    /// so a download that's finishing right now is never mistaken for one.
    func removeOrphanedFiles() {
        delegate.state.withLock { _ in
            let listed = Set(storage.readPendingPacks().map(\.fileName))
            let fileManager = FileManager.default
            let names = (try? fileManager.contentsOfDirectory(atPath: storage.downloadsDirectory.path(percentEncoded: false))) ?? []
            for name in names where name != MuseumStorage.pendingFileName && !listed.contains(name) {
                print("Deleting the leftover download \(name)")
                try? fileManager.removeItem(at: storage.downloadsDirectory.appending(path: name))
            }
        }
    }

    // MARK: Background events

    /// From `AppDelegate`: iOS woke or relaunched the app to deliver this session's events. The
    /// handler is called once they've all been delivered (each finished download is moved and
    /// recorded by then), so iOS can suspend the app again.
    @MainActor
    func handleEventsForBackgroundURLSession(completionHandler: @escaping () -> Void) {
        BackgroundEvents.handlerArrived(completionHandler)
    }

    // MARK: Helpers

    /// `fraction` of the catalog's size: it's exact, and known before the server says anything.
    static func fraction(_ received: Int64, of info: PackDownloadInfo) -> Double {
        min(max(Double(received) / Double(info.size), 0), 1)
    }

    static func taskDescription(for info: PackDownloadInfo) -> String {
        guard let data = try? JSONEncoder().encode(info) else { return "" }
        return String(decoding: data, as: UTF8.self)
    }

    /// What a task downloads, or nil if it isn't a pack download this app can use.
    static func info(of task: URLSessionTask) -> PackDownloadInfo? {
        guard let text = task.taskDescription,
              let info = try? JSONDecoder().decode(PackDownloadInfo.self, from: Data(text.utf8)),
              info.isUsable else { return nil }
        return info
    }

    static func failure(for error: any Error) -> PackDownloadFailure {
        let error = error as NSError
        if error.domain == NSPOSIXErrorDomain, error.code == Int(ENOSPC) { return .storage }
        guard error.domain == NSURLErrorDomain else { return .other }
        switch URLError.Code(rawValue: error.code) {
        case .notConnectedToInternet, .dataNotAllowed, .internationalRoamingOff, .callIsActive:
            return .offline
        case .timedOut, .networkConnectionLost, .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed,
             .secureConnectionFailed, .badServerResponse, .cannotParseResponse, .zeroByteResource:
            return .network
        case .cancelled, .backgroundSessionWasDisconnected:
            return .stopped
        case .cannotCreateFile, .cannotOpenFile, .cannotWriteToFile, .cannotMoveFile, .cannotRemoveFile, .cannotCloseFile:
            return .storage
        case .fileDoesNotExist, .resourceUnavailable:
            return .notFound
        default:
            return .other
        }
    }
}

// MARK: - Session delegate

private struct TrackedDownload: Sendable {
    let info: PackDownloadInfo
    let task: URLSessionDownloadTask
}

private struct SavedResumeData: Sendable {
    let info: PackDownloadInfo
    let data: Data
}

private struct DownloaderState: Sendable {
    /// Downloads this process knows about, by task ID, until their result is handled.
    var tasks: [Int: TrackedDownload] = [:]
    /// Tasks whose result has been handled. A list of tasks taken at launch can still show them as
    /// running, and they mustn't come back.
    var completed: Set<Int> = []
    /// Tasks the app cancelled: whatever they produce is dropped, and `.cancelled` reported.
    var cancelled: Set<Int> = []
    /// Tasks whose download arrived but can't be used (an HTTP error, or the file couldn't be kept).
    var rejected: [Int: PackDownloadFailure] = [:]
    /// When each task last reported progress.
    var lastProgress: [Int: ContinuousClock.Instant] = [:]
    /// What a failed download had received, by museum ID, so trying again resumes it.
    var resumeData: [String: SavedResumeData] = [:]
    var isAttached = false

    func isActive(_ taskID: Int) -> Bool {
        tasks[taskID] != nil && !completed.contains(taskID) && !cancelled.contains(taskID)
    }

    func activeTaskID(for museumID: String) -> Int? {
        tasks.first { $0.value.info.museumID == museumID && isActive($0.key) }?.key
    }
}

/// The session's delegate. Callbacks arrive one at a time on the session's queue; everything they
/// share with the app is in `state`, behind a lock.
private final class SessionDelegate: NSObject, URLSessionDownloadDelegate, Sendable {
    let storage: MuseumStorage
    let state = Mutex(DownloaderState())
    let events: AsyncStream<PackDownloadEvent>
    private let sink: AsyncStream<PackDownloadEvent>.Continuation

    init(storage: MuseumStorage) {
        self.storage = storage
        let (events, sink) = AsyncStream.makeStream(of: PackDownloadEvent.self)
        self.events = events
        self.sink = sink
        super.init()
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {
        let taskID = downloadTask.taskIdentifier
        guard let info = PackDownloader.info(of: downloadTask) else { return }
        let status = (downloadTask.response as? HTTPURLResponse)?.statusCode
        let event: PackDownloadEvent? = state.withLock { state in
            guard !state.cancelled.contains(taskID) else { return nil }
            // An error page is a finished download too: don't keep it as a pack.
            if let status, !(200..<300).contains(status) {
                print("The download of \(info.museumID) \(info.version) failed: HTTP \(status)")
                state.rejected[taskID] = [403, 404, 410].contains(status) ? .notFound : .server(status: status)
                return nil
            }
            do {
                try keep(location, for: info)
            } catch {
                print("Couldn't keep the download of \(info.museumID) \(info.version): \(error)")
                state.rejected[taskID] = .storage
                return nil
            }
            state.completed.insert(taskID)
            state.tasks[taskID] = nil
            state.lastProgress[taskID] = nil
            state.resumeData[info.museumID] = nil
            return .finished(museumID: info.museumID, taskID: taskID)
        }
        if let event {
            sink.yield(event)
        }
    }

    /// Moves a finished download to Caches/PackDownloads and lists it in pending.json. Called with
    /// the lock held, so no one sees the file without its record.
    private func keep(_ location: URL, for info: PackDownloadInfo) throws {
        let fileManager = FileManager.default
        try fileManager.createDirectory(at: storage.downloadsDirectory, withIntermediateDirectories: true)
        let destination = storage.downloadsDirectory.appending(path: info.archiveFileName)
        if MuseumStorage.itemExists(at: destination) {
            try fileManager.removeItem(at: destination)
        }
        try fileManager.moveItem(at: location, to: destination)
        var pending = storage.readPendingPacks()
        pending.removeAll { $0.fileName == info.archiveFileName }
        pending.append(PendingPack(info: info, fileName: info.archiveFileName))
        do {
            try storage.writePendingPacks(pending)
        } catch {
            try? fileManager.removeItem(at: destination)
            throw error
        }
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytesWritten: Int64,
                    totalBytesWritten: Int64, totalBytesExpectedToWrite: Int64) {
        reportProgress(of: downloadTask, received: totalBytesWritten)
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didResumeAtOffset fileOffset: Int64,
                    expectedTotalBytes: Int64) {
        reportProgress(of: downloadTask, received: fileOffset)
    }

    private func reportProgress(of task: URLSessionDownloadTask, received: Int64) {
        let taskID = task.taskIdentifier
        let now = ContinuousClock.now
        // Decoding the description is only needed for a download that carried on while the app
        // wasn't running and reports before `activeDownloads()` is asked.
        let known = state.withLock { $0.tasks[taskID]?.info }
        guard let info = known ?? PackDownloader.info(of: task) else { return }
        let event: PackDownloadEvent? = state.withLock { state in
            if state.tasks[taskID] == nil {
                guard !state.completed.contains(taskID), !state.cancelled.contains(taskID),
                      state.activeTaskID(for: info.museumID) == nil else { return nil }
                state.tasks[taskID] = TrackedDownload(info: info, task: task)
            }
            guard state.isActive(taskID) else { return nil }
            let fraction = PackDownloader.fraction(received, of: info)
            if let last = state.lastProgress[taskID], now - last < PackDownloader.progressInterval, fraction < 1 {
                return nil
            }
            state.lastProgress[taskID] = now
            return .progress(museumID: info.museumID, taskID: taskID, fraction: fraction)
        }
        if let event {
            sink.yield(event)
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: (any Error)?) {
        let taskID = task.taskIdentifier
        guard let info = PackDownloader.info(of: task) else { return }
        let resumeData = (error as NSError?)?.userInfo[NSURLSessionDownloadTaskResumeData] as? Data
        let event: PackDownloadEvent? = state.withLock { state in
            defer {
                state.tasks[taskID] = nil
                state.lastProgress[taskID] = nil
                state.rejected[taskID] = nil
                state.completed.insert(taskID)
            }
            if state.cancelled.remove(taskID) != nil {
                return .cancelled(museumID: info.museumID, taskID: taskID)
            }
            if state.completed.contains(taskID) {
                return nil  // Finished: already reported.
            }
            let failure: PackDownloadFailure
            if let rejected = state.rejected[taskID] {
                failure = rejected
            } else if let error {
                print("The download of \(info.museumID) \(info.version) failed: \(error)")
                if let resumeData {
                    state.resumeData[info.museumID] = SavedResumeData(info: info, data: resumeData)
                }
                failure = PackDownloader.failure(for: error)
            } else {
                print("The download of \(info.museumID) \(info.version) ended without a file")
                failure = .other
            }
            return .failed(museumID: info.museumID, museumName: info.museumName, taskID: taskID, failure: failure)
        }
        if let event {
            sink.yield(event)
        }
    }

    func urlSessionDidFinishEvents(forBackgroundURLSession session: URLSession) {
        Task { @MainActor in
            BackgroundEvents.eventsFinished()
        }
    }
}

/// The completion handler from `application(_:handleEventsForBackgroundURLSession:completionHandler:)`,
/// called on the main thread once the session has delivered everything.
@MainActor
private enum BackgroundEvents {
    private static var completionHandler: (() -> Void)?
    /// When the session last finished delivering events with no handler waiting: the app
    /// delegate's call can come just after the events, at a relaunch.
    private static var finishedAt: ContinuousClock.Instant?

    static func handlerArrived(_ handler: @escaping () -> Void) {
        if let finishedAt, ContinuousClock.now - finishedAt < .seconds(30) {
            self.finishedAt = nil
            handler()
        } else {
            completionHandler = handler
        }
    }

    static func eventsFinished() {
        if let handler = completionHandler {
            completionHandler = nil
            handler()
        } else {
            finishedAt = .now
        }
    }
}
