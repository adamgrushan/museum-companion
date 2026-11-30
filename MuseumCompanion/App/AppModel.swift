import CoreLocation
import ImageIO
import UIKit
import Foundation
import Observation

/// Wires the pipeline together: camera → identification → lock-on → narration, over the museums
/// the visitor has downloaded (`library`).
///
/// The camera opens whenever Identify is on screen with nothing in its place (a result, or the
/// camera paused with Cancel), and runs until an artwork is recognized, Cancel pauses it or the
/// visitor leaves Identify, not the whole time the app is open.
@MainActor @Observable
final class AppModel {
    enum CameraState: Equatable {
        case off
        case starting
        case running
        case denied
        case unavailable
        case failed(String)
    }

    let camera = CameraController()
    let narrator = Narrator()
    /// Decides what to say: the narration that came with the museum's pack, or one researched
    /// and written live by a language model.
    let storyteller: Storyteller
    /// The visitor's typed follow-up questions about the artwork on screen.
    let chat: FollowUpChat
    /// Who's signed in. Everything below that's the visitor's own belongs to their account.
    let account: Account
    /// Every artwork the signed-in person identified, saved on this device (`AccountData`).
    private(set) var history: IdentificationHistory
    /// The signed-in person's profile photo, Top 5 and favorites, saved on this device and on
    /// their account.
    private(set) var myMuseum: MyMuseum
    /// Whom the signed-in person follows, for Follow buttons and the Activity tab.
    private(set) var following: Following
    /// Keeps `myMuseum` and the account's profile the same while someone's signed in.
    @ObservationIgnored private var sync: MuseumSync?
    /// Whose history and museum are loaded; nil while signed out.
    @ObservationIgnored private var loadedUserID: UUID?
    /// The museums on this device and in the cloud catalog: downloads, updates and removals.
    let library = MuseumLibrary()
    /// Search and browse over everything in the cloud (the Search tab).
    let search = CloudSearch()
    /// Where the visitor is, read only while identifying, for collecting.
    let locator = MuseumLocator()
    /// What the location check found for the work on screen: collected, or why not. Nil while checking.
    private(set) var collectResult: CollectResult?
    /// The current identification is from a photo, which never collects.
    @ObservationIgnored private var identifiesFromPhoto = false
    /// The photo the current identification was made from, kept with its visit if it collects the
    /// work (Identify's Photo mode). Nil for camera frames.
    @ObservationIgnored private var photoToKeep: UIImage?

    /// The scan under way waits for the shutter (Identify's Photo mode) instead of identifying
    /// the camera's frames.
    private(set) var scansWithShutter = false
    /// The photo just taken, shown over the camera while it's identified.
    private(set) var shutterPhoto: UIImage?
    /// A photo is being taken or identified.
    private(set) var isTakingPhoto = false
    /// The last photo taken wasn't recognized: Identify says so until the next one.
    private(set) var photoNotRecognized = false
    /// The history entry for the artwork on screen, so its narration can be saved once written.
    @ObservationIgnored private var currentEntry: (id: HistoryEntry.ID, artworkID: String)?
    /// Every installed museum's artworks. Empty until the installed packs have loaded, and
    /// rebuilt whenever a museum is installed, updated or removed.
    private(set) var catalog: ArtworkCatalog = .empty
    /// Nil only when the identifier couldn't be set up (`setupError` says why).
    let pipeline: RecognitionPipeline?
    let setupError: String?

    /// `start()` has finished: the installed museums and the model have loaded (the catalog may
    /// still be being prepared).
    private(set) var hasStarted = false
    /// The Identify tab is on screen: the camera opens there whenever nothing's in its place.
    @ObservationIgnored private var isOnIdentify = false
    /// Cancel paused the camera: Identify keeps its last frame, dimmed, until a tap resumes it.
    private(set) var isCameraPaused = false

    private(set) var cameraState: CameraState = .off
    /// From tapping Scan to the camera running (permission, configuration, start-up).
    private(set) var cameraStartTime: Duration?

    /// Which step-3 method the app runs. See docs/identification-evaluation.md.
    enum IdentifierChoice {
        /// Apple Vision feature prints. No model to ship; doesn't work in the Simulator.
        case featurePrint
        /// DINOv3 ViT-S/16 in Core ML: fp16 on the Neural Engine with an fp32 fallback
        /// (Resources/Models/), matching both the whole frame and the detected painting.
        case dinov3
    }

    static let identifierChoice: IdentifierChoice = .dinov3

    /// The model that answers follow-up questions. To try another (e.g. Claude), implement
    /// `QuestionAnswerer` and return it here.
    private static func makeAnswerer() -> any QuestionAnswerer {
        FoundationModelsAnswerer()
    }

    private static func makeIdentifier(_ choice: IdentifierChoice) throws -> any ArtworkIdentifier {
        switch choice {
        case .featurePrint: FeaturePrintIdentifier()
        case .dinov3: try CoreMLEmbeddingIdentifier.bundledDINOv3()
        }
    }

    /// Whether any museum is installed. Without one there's nothing to recognize.
    var hasMuseums: Bool { !library.installed.isEmpty }

    init() {
        let account = Account()
        self.account = account
        history = IdentificationHistory(directory: AccountData.signedOutDirectory)
        myMuseum = MyMuseum(directory: AccountData.signedOutDirectory)
        following = Following(client: account.client)
        let storyteller = Storyteller(writer: FoundationModelsWriter())
        self.storyteller = storyteller
        self.chat = FollowUpChat(answerer: Self.makeAnswerer(), storyteller: storyteller)
        do {
            // Made once, with no museums: the installed ones arrive through `packsDidChange`.
            let pipeline = RecognitionPipeline(catalog: .empty, identifier: try Self.makeIdentifier(Self.identifierChoice))
            self.pipeline = pipeline
            self.setupError = nil
            pipeline.onLock = { [weak self] artwork in self?.didLock(on: artwork) }
            pipeline.onScanInterrupted = { [weak self] in self?.stopCamera() }
        } catch {
            self.pipeline = nil
            self.setupError = error.localizedDescription
        }
        storyteller.onNarrationWritten = { [weak self] artwork, text in
            guard let self, let entry = self.currentEntry, entry.artworkID == artwork.id else { return }
            self.history.setNarration(text, for: entry.id)
        }
        library.onPacksChanged = { [weak self] packs in self?.packsDidChange(packs) }
        account.onUserChanged = { [weak self] user in self?.load(user) }
    }

    // MARK: Account

    /// Someone signed in or out: load their history and museum, from this iPhone and their account.
    private func load(_ user: Account.User?) {
        guard user?.id != loadedUserID else { return }
        // Leave nothing of the last person's on screen or playing.
        sync?.stop()
        sync = nil
        if loadedUserID != nil {
            cancelScan()
            narrator.reset()
            chat.reset(for: nil)
            pipeline?.clearResult()
            currentEntry = nil
        }
        loadedUserID = user?.id
        following = Following(client: account.client)

        guard let user else {
            history = IdentificationHistory(directory: AccountData.signedOutDirectory)
            myMuseum = MyMuseum(directory: AccountData.signedOutDirectory)
            return
        }
        AccountData.claimLegacyData(for: user.id)
        let directory = AccountData.directory(for: user.id)
        history = IdentificationHistory(directory: directory)
        myMuseum = MyMuseum(directory: directory)
        history.resolveLegacyIDs(in: catalog)
        myMuseum.refreshSavedArtworks(in: catalog)

        let sync = MuseumSync(client: account.client, user: user, myMuseum: myMuseum,
                              collection: { [weak self] in self?.collectionForProfile() }) { [weak self] in
            self?.recentActivity()
        }
        myMuseum.onChange = { [weak sync] in sync?.scheduleUpload() }
        history.onChange = { [weak sync] in sync?.scheduleUpload() }
        self.sync = sync
        sync.refresh()
        let following = following
        Task { await following.refresh() }
    }

    /// The works collected, newest first, for the profile (the newest 500, well within its size
    /// limit): nil until the installed museums have loaded.
    private func collectionForProfile() -> [SeenArtwork]? {
        guard hasStarted else { return nil }
        return Array(history.collection(in: catalog).prefix(500))
    }

    /// The last artworks identified, for the profile: nil until the installed museums have loaded
    /// (before then, entries can't be matched to their images).
    private func recentActivity() -> [SeenArtwork]? {
        guard hasStarted else { return nil }
        return history.seenArtworks(in: catalog, limit: MyMuseum.recentCount)
            .map { SeenArtwork(artwork: $0.artwork, date: $0.visit.date) }
    }

    /// The app came back: catch up with changes made on another iPhone, and send any made offline.
    func refreshAccountData() {
        sync?.refresh()
        guard loadedUserID != nil else { return }
        let following = following
        Task { await following.refresh() }
    }

    /// Deletes the account, then its data on this iPhone.
    func deleteAccount() async throws {
        guard let id = account.user?.id else { return }
        try await account.deleteAccount()
        AccountData.remove(for: id)
    }

    /// At launch, side by side: the installed museums, the identification model, the voice and
    /// the narration writer. The model loads even with no museums installed, so the first scan
    /// after a download is quick. The camera stays off.
    func start() async {
        account.start()
        // Corrected sizes from the last launch, before the museums' labels are built; then newer ones.
        await Task.detached(priority: .userInitiated) { SizeCorrections.loadSaved() }.value
        Task.detached(priority: .utility) { await SizeCorrections.refresh() }
        async let voice: Void = narrator.prepare()
        async let writer: Void = storyteller.prewarm()
        async let museums: Void = library.start()
        await pipeline?.prepare()
        await voice
        await writer
        await museums
        hasStarted = true
        // Recent Activity can be told now that the museums have loaded.
        sync?.scheduleUpload()
    }

    /// The installed museums changed (or were loaded at launch): rebuild the catalog from their
    /// packs and switch identification over to it.
    private func packsDidChange(_ packs: [MuseumPack]) {
        let catalog = ArtworkCatalog(packs: packs)
        self.catalog = catalog
        history.resolveLegacyIDs(in: catalog)
        myMuseum.refreshSavedArtworks(in: catalog)
        sync?.scheduleUpload()
        guard let pipeline else { return }
        Task {
            await pipeline.update(catalog: catalog)
            // Ready, or ready again: the camera opens if Identify is waiting for it.
            openCameraIfIdle()
        }
    }

    // MARK: Open Camera Automatically

    /// Whether an artwork's narration is still being written or spoken.
    var isNarrating: Bool { narrator.isSpeaking || storyteller.isWriting }

    /// "Open Camera Automatically" (Settings) is on and nothing stands in its way: a museum is
    /// installed, no artwork is still being narrated (opening the camera would cut it off), no
    /// note is being written (it would close the editor and lose the draft), and no artwork is
    /// open full screen (it would switch tabs or replace the result under it).
    var shouldOpenCameraAutomatically: Bool {
        AppSettings.opensCameraAutomatically && hasMuseums && !isNarrating && history.openNoteEditors == 0
            && ArtworkViewer.openCount == 0
    }

    /// The app opened or came back with "Open Camera Automatically" on: start identifying, even
    /// over a result or a paused camera, now or once identification is ready. The caller shows
    /// Identify.
    func openCameraAutomatically() {
        guard let pipeline else { return }
        isCameraPaused = false
        if pipeline.isReady {
            Task { await scan() }
        }
        // Otherwise it opens once the catalog is prepared (`openCameraIfIdle()`).
    }

    // MARK: The camera on Identify

    /// Identify came on screen: open the camera, unless a result or a pause is there.
    func showedIdentify() {
        isOnIdentify = true
        // A camera that failed to start gets another try each time.
        if case .failed = cameraState { cameraState = .off }
        openCameraIfIdle()
    }

    /// The visitor left the Identify tab: stop the camera. Coming back opens it again, live.
    func leftIdentify() {
        isOnIdentify = false
        isCameraPaused = false
        if pipeline?.phase == .scanning {
            cancelScan()
        }
    }

    /// The app is active again: camera access may have been turned on in Settings meanwhile.
    func becameActive() {
        if cameraState == .denied, CameraController.isAuthorized { cameraState = .off }
        openCameraIfIdle()
    }

    /// Cancel: stop the camera, and keep its last frame on Identify until `resumeCamera()`.
    func pauseCamera() {
        isCameraPaused = true
        cancelScan(freezingPreview: true)
    }

    func resumeCamera() {
        isCameraPaused = false
        Task { await scan() }
    }

    /// Identify's mode wheel: Photo (a shutter) or Scan (identifying frames), remembered for next
    /// time. An open camera switches over without closing; a paused one opens in the new mode.
    func setUsesShutter(_ usesShutter: Bool) {
        UserDefaults.standard.set(usesShutter, forKey: AppSettings.takesPhotoKey)
        if isCameraPaused {
            resumeCamera()
            return
        }
        guard let pipeline, pipeline.phase == .scanning, usesShutter != scansWithShutter, !isTakingPhoto else { return }
        scansWithShutter = usesShutter
        resetShutter()
        if usesShutter {
            camera.setFrameHandler(nil)
        } else {
            camera.setFrameHandler { frame in pipeline.submit(frame) }
        }
        pipeline.acceptFrames(!usesShutter)
        #if DEBUG
        if Self.fakesCamera { return }
        #endif
        Task {
            do {
                try await camera.start(usesShutter ? .photo : .frames)
            } catch {
                cameraState = .failed(error.localizedDescription)
                pipeline.stopScanning()
                locator.stopReading()
            }
        }
    }

    /// "Not recognized" has been shown long enough.
    func dismissNotRecognized() {
        photoNotRecognized = false
    }

    /// The camera couldn't start: try again.
    func retryCamera() {
        cameraState = .off
        openCameraIfIdle()
    }

    /// Opens the camera if Identify is on screen with nothing in its place: no result, no pause,
    /// a museum to identify, and a camera that can open. Before identification is ready, this is
    /// called again once it is.
    private func openCameraIfIdle() {
        guard isOnIdentify, !isCameraPaused, hasMuseums, let pipeline, pipeline.phase == .idle else { return }
        switch cameraState {
        case .denied, .unavailable, .failed: return
        case .off, .starting, .running: break
        }
        Task { await scan() }
    }

    /// Open the camera and identify frames until an artwork is recognized.
    func scan() async {
        guard let pipeline else { return }
        guard hasMuseums else {
            // Every museum was removed while a result was on screen: Identify leaves it for the
            // Identify screen, which offers to choose museums, instead of doing nothing.
            if case .locked = pipeline.phase {
                narrator.reset()
                chat.reset(for: nil)
                pipeline.clearResult()
            }
            return
        }
        guard !catalog.artworks.isEmpty, pipeline.isReady, pipeline.phase != .scanning else { return }
        isCameraPaused = false
        narrator.reset()
        chat.reset(for: nil)
        cameraStartTime = nil
        identifiesFromPhoto = false
        photoToKeep = nil
        resetShutter()
        // Read now, so the setting applies from the next Identify.
        scansWithShutter = AppSettings.takesPhoto
        if AppSettings.collectsAtMuseums { locator.startReading() }
        pipeline.startScanning(acceptsFrames: !scansWithShutter)
        let tapped = ContinuousClock.now
        if await startCamera(feeding: pipeline) {
            cameraStartTime = .now - tapped
        } else {
            pipeline.stopScanning()
            locator.stopReading()
        }
    }

    /// Stop scanning without a result. With `freezingPreview`, the camera's last frame stays on
    /// screen (a pause).
    func cancelScan(freezingPreview: Bool = false) {
        pipeline?.stopScanning()
        stopCamera(freezingPreview: freezingPreview)
        locator.stopReading()
        resetShutter()
    }

    /// Photo mode: take a photo with the camera open on Identify and identify it. If
    /// it isn't recognized, the camera stays open for another.
    func takePhoto() async {
        guard let pipeline, scansWithShutter, pipeline.phase == .scanning, cameraState == .running,
              !isTakingPhoto else { return }
        isTakingPhoto = true
        photoNotRecognized = false
        defer { isTakingPhoto = false }
        let image: UIImage?
        do {
            let data = try await camera.capturePhoto()
            image = await Task.detached(priority: .userInitiated) { Self.uprightImage(from: data) }.value
        } catch {
            image = nil
        }
        // Cancelled while the photo was being taken.
        guard pipeline.phase == .scanning else { return }
        guard let image else {
            photoNotRecognized = true
            return
        }
        shutterPhoto = image
        identifiesFromPhoto = false
        photoToKeep = image
        if !(await pipeline.identify(still: image)) {
            photoToKeep = nil
            shutterPhoto = nil
            photoNotRecognized = pipeline.phase == .scanning
        }
    }

    private func resetShutter() {
        shutterPhoto = nil
        photoNotRecognized = false
    }

    /// The photo upright, its long edge at most 2048 px: enough for the page and the viewer, and
    /// quick to identify (the identifier shrinks it far more).
    nonisolated private static func uprightImage(from data: Data, maxPixelSize: Int = 2048) -> UIImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: maxPixelSize,
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        return UIImage(cgImage: image)
    }

    /// Identify a photo chosen from the library. It's never collected (it could have been taken
    /// anywhere), but the location still says whether you were at the museum.
    func identifyPhoto(_ image: UIImage) async {
        guard let pipeline else { return }
        identifiesFromPhoto = true
        // Kept only if it collects the work, which a library photo never does (but can in a debug
        // build, to try the stacked photo in the Simulator).
        photoToKeep = AppSettings.takesPhoto ? image : nil
        #if DEBUG
        // Testing collecting in the Simulator, which has no camera.
        if UserDefaults.standard.bool(forKey: "GalleryPhotoCollects") { identifiesFromPhoto = false }
        #endif
        if AppSettings.collectsAtMuseums { locator.startReading() }
        // Picked over the camera: Identify says "Identifying", as for a photo taken.
        let overCamera = pipeline.phase == .scanning
        if overCamera {
            isTakingPhoto = true
            photoNotRecognized = false
        }
        defer { if overCamera { isTakingPhoto = false } }
        if !(await pipeline.identify(still: image)) {
            photoToKeep = nil
            switch pipeline.phase {
            case .scanning:
                // A buzz; with the shutter, the sign says so too.
                photoNotRecognized = true
            case .locked:
                break
            default:
                locator.stopReading()
            }
        }
    }

    private func didLock(on artwork: Artwork) {
        stopCamera()
        resetShutter()
        isCameraPaused = false
        let entryID = history.record(artwork)
        currentEntry = (entryID, artwork.id)
        checkCollecting(artwork, entry: entryID)
        chat.reset(for: artwork)
        narrator.narrate(storyteller.sentences(for: artwork), aloud: AppSettings.playsNarrationAutomatically)
    }

    /// Whether the visitor is at the work's museum: collects it with the camera there, and says why
    /// not on the label otherwise. Location is read only for this, and stops once checked.
    private func checkCollecting(_ artwork: Artwork, entry: HistoryEntry.ID) {
        collectResult = nil
        let fromPhoto = identifiesFromPhoto
        let photo = photoToKeep
        photoToKeep = nil
        let museum = library.cloudMuseum(withID: artwork.museumID)
        let position = museum.flatMap { museum -> CLLocationCoordinate2D? in
            guard let latitude = museum.latitude, let longitude = museum.longitude else { return nil }
            return CLLocationCoordinate2D(latitude: latitude, longitude: longitude)
        }
        Task {
            let location = AppSettings.collectsAtMuseums ? await locator.reading(timeout: .seconds(6)) : nil
            locator.stopReading()
            let result = CollectResult.check(location: location, access: locator.access,
                                             isOn: AppSettings.collectsAtMuseums, museum: position,
                                             museumName: artwork.museumName, fromPhoto: fromPhoto)
            history.setCollect(result, for: entry)
            if currentEntry?.id == entry { collectResult = result }
            if result == .collected, let photo { await history.setPhoto(photo, for: entry) }
        }
    }

    /// The follow-up bar appears once the narration has been written.
    var canAskFollowUp: Bool {
        guard case .locked = pipeline?.phase else { return false }
        return !storyteller.isWriting && chat.isAvailable
    }

    func askFollowUp(_ question: String) {
        chat.ask(question, narration: storyteller.writtenNarration)
    }

    private func stopCamera(freezingPreview: Bool = false) {
        camera.stop(freezingPreview: freezingPreview)
        if cameraState == .running || cameraState == .starting {
            cameraState = .off
        }
    }

    #if DEBUG
    /// `-GalleryFakeCamera YES` (GalleryScreens.swift).
    private static var fakesCamera: Bool { UserDefaults.standard.bool(forKey: "GalleryFakeCamera") }
    #endif

    private func startCamera(feeding pipeline: RecognitionPipeline) async -> Bool {
        #if DEBUG
        // The Simulator has no camera: pretend one opened, to see Identify's camera screens.
        if Self.fakesCamera {
            cameraState = .running
            return true
        }
        #endif
        guard CameraController.isAvailable else {
            cameraState = .unavailable
            return false
        }
        guard await camera.requestAccess() else {
            cameraState = .denied
            return false
        }
        cameraState = .starting
        if scansWithShutter {
            camera.setFrameHandler(nil)
        } else {
            camera.setFrameHandler { frame in pipeline.submit(frame) }
        }
        do {
            try await camera.start(scansWithShutter ? .photo : .frames)
        } catch {
            cameraState = .failed(error.localizedDescription)
            return false
        }
        // Cancelled (or already recognized from a photo) while the camera was starting.
        guard pipeline.phase == .scanning else {
            stopCamera()
            return false
        }
        cameraState = .running
        return true
    }
}
