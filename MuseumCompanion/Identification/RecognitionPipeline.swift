import Foundation
import Observation
import Synchronization
import UIKit

/// Runs the identifier over camera frames during a scan and decides when to "lock on".
///
/// Nothing runs until the user taps Scan. During a scan, frames stream in, at most one is
/// being identified at a time (the rest are dropped), and once `requiredAgreement`
/// consecutive confident results agree on the same artwork, that frame is kept as the
/// photo, identification stops, and the artwork is handed to narration.
///
/// What it recognizes is the catalog of installed museums, which changes as museums are
/// downloaded and removed (`update(catalog:)`).
@MainActor @Observable
final class RecognitionPipeline {
    enum Phase: Equatable {
        case loading(progress: Double)
        /// Ready. Camera and identification are off until the user taps Scan.
        case idle
        /// Identifying camera frames until one locks on.
        case scanning
        /// Recognized. Camera and identification are off again.
        case locked(Artwork)
        case failed(String)
    }

    private(set) var phase: Phase = .loading(progress: 0)
    private(set) var lastResult: IdentificationResult?
    /// The frame that triggered the current lock: the automatically taken photo.
    private(set) var capturedPhoto: UIImage?
    /// From the first frame that showed the artwork to the moment we locked on.
    private(set) var timeToLock: Duration?
    /// Frames identified in the current or most recent scan. Stops climbing when the scan ends.
    private(set) var framesAnalyzed = 0
    /// Catalog artworks the identifier can recognize, once prepared. Fewer than the catalog means
    /// some have no reference vectors (only possible with an identifier that embeds the pack
    /// images itself and couldn't read some of them).
    private(set) var indexedCount: Int?

    @ObservationIgnored var onLock: ((Artwork) -> Void)?
    /// Called when a catalog update stops a scan that was under way, so the camera can stop too.
    @ObservationIgnored var onScanInterrupted: (() -> Void)?

    /// The installed museums' artworks: what the identifier is matching against.
    private(set) var catalog: ArtworkCatalog
    let identifier: any ArtworkIdentifier
    /// Consecutive confident frames that must agree before committing. 2 trades a
    /// few tens of milliseconds for not announcing a misread from a single blurry frame.
    let requiredAgreement = 2

    @ObservationIgnored private let gate = FrameGate()
    @ObservationIgnored private var streak: (artworkID: String, count: Int, firstSeen: ContinuousClock.Instant)?
    /// The newest catalog asked for, and how many updates have been asked for: an update that's
    /// no longer the newest when its turn comes is skipped.
    @ObservationIgnored private var requestedCatalog: ArtworkCatalog
    @ObservationIgnored private var updateRequests = 0
    /// The latest update. The next one waits for it, so they run one at a time, in order.
    @ObservationIgnored private var updateTask: Task<Void, Never>?

    init(catalog: ArtworkCatalog, identifier: any ArtworkIdentifier) {
        self.catalog = catalog
        self.requestedCatalog = catalog
        self.identifier = identifier
    }

    var isReady: Bool {
        switch phase {
        case .idle, .scanning, .locked: true
        case .loading, .failed: false
        }
    }

    /// At launch: get the identifier ready (loading its model) for the newest catalog asked for,
    /// even if that's still the empty one.
    func prepare() async {
        await update(catalog: requestedCatalog)
    }

    /// Switch to another catalog: a museum was installed, updated or removed. A scan under way
    /// stops. A result on screen stays, even if its museum was removed: an `Artwork` carries
    /// everything shown about it.
    ///
    /// Updates run one at a time, in order, and one that a newer catalog has superseded by the
    /// time its turn comes is skipped, so the newest catalog always wins. Returns once this
    /// update has been applied or skipped.
    func update(catalog: ArtworkCatalog) async {
        requestedCatalog = catalog
        updateRequests += 1
        let request = updateRequests
        let previous = updateTask
        let task = Task { [weak self] in
            await previous?.value
            guard let self, request == self.updateRequests else { return }
            await self.apply(catalog, request: request)
        }
        updateTask = task
        await task.value
    }

    private func apply(_ catalog: ArtworkCatalog, request: Int) async {
        if phase == .scanning {
            stopScanning()
            onScanInterrupted?()
        }
        if !isShowingResult { phase = .loading(progress: 0) }
        do {
            try await identifier.prepare(catalog: catalog) { [weak self] progress in
                Task { @MainActor in
                    guard let self, request == self.updateRequests, case .loading = self.phase else { return }
                    self.phase = .loading(progress: progress)
                }
            }
            self.catalog = catalog
            indexedCount = await identifier.indexedCount
            // Ready, unless a result is on screen or the visitor started a new scan from it meanwhile.
            if case .loading = phase { phase = .idle }
        } catch {
            if case .loading = phase { phase = .failed(error.localizedDescription) }
        }
    }

    private var isShowingResult: Bool {
        if case .locked = phase { return true }
        return false
    }

    /// Start identifying camera frames, clearing the previous result. With `acceptsFrames` false
    /// (Identify's Photo mode), the camera is open but frames are ignored: only photos taken
    /// with the shutter are identified (`identify(still:)`).
    func startScanning(acceptsFrames: Bool = true) {
        guard isReady else { return }
        phase = .scanning
        lastResult = nil
        capturedPhoto = nil
        timeToLock = nil
        streak = nil
        framesAnalyzed = 0
        gate.isAccepting = acceptsFrames
    }

    /// Switch a scan under way between identifying frames and waiting for photos (Identify's mode
    /// wheel), without stopping it.
    func acceptFrames(_ accepts: Bool) {
        guard phase == .scanning else { return }
        streak = nil
        gate.isAccepting = accepts
    }

    /// Put away the result on screen without scanning: there's nothing left to recognize (every
    /// museum was removed while it was showing), so Identify goes back to the start instead.
    func clearResult() {
        guard case .locked = phase else { return }
        phase = .idle
    }

    /// Stop a scan without a result (the user cancelled, or the camera couldn't start).
    func stopScanning() {
        gate.isAccepting = false
        streak = nil
        if phase == .scanning { phase = .idle }
    }

    /// Called from the camera queue for every frame. Drops the frame unless a scan is running
    /// and no other frame is being identified.
    nonisolated func submit(_ frame: Frame) {
        guard gate.tryEnter() else { return }
        Task {
            defer { gate.leave() }
            let result = try? await identifier.identify(frame)
            await handle(result, from: frame)
        }
    }

    /// Identify a still photo: one from the photo library, or one taken with the shutter during a
    /// scan (Identify's Photo mode). Returns whether it was recognized. A photo taken during a
    /// scan that ends (cancelled) before it's identified is let go.
    @discardableResult
    func identify(still image: UIImage) async -> Bool {
        guard isReady, let cgImage = image.cgImage else { return false }
        let duringScan = phase == .scanning
        let frame = Frame(image: .cgImage(cgImage), orientation: .init(image.imageOrientation), capturedAt: .now)
        guard let result = try? await identifier.identify(frame) else { return false }
        if duringScan, phase != .scanning { return false }
        lastResult = result
        framesAnalyzed = 1
        streak = nil
        guard result.isConfident, let best = result.best, let artwork = catalog.artwork(withID: best.artworkID) else {
            return false
        }
        lock(on: artwork, photo: image, firstSeen: frame.capturedAt)
        return true
    }

    private func handle(_ result: IdentificationResult?, from frame: Frame) {
        // A frame can finish after the scan has ended (locked or cancelled): ignore it.
        guard phase == .scanning, let result else { return }
        framesAnalyzed += 1
        lastResult = result

        guard result.isConfident, let best = result.best else {
            streak = nil
            return
        }
        if let current = streak, current.artworkID == best.artworkID {
            streak = (current.artworkID, current.count + 1, current.firstSeen)
        } else {
            streak = (best.artworkID, 1, frame.capturedAt)
        }

        guard let streak, streak.count >= requiredAgreement,
              let artwork = catalog.artwork(withID: best.artworkID) else { return }
        lock(on: artwork, photo: frame.makeUIImage(), firstSeen: streak.firstSeen)
    }

    private func lock(on artwork: Artwork, photo: UIImage?, firstSeen: ContinuousClock.Instant) {
        gate.isAccepting = false
        timeToLock = .now - firstSeen
        capturedPhoto = photo
        phase = .locked(artwork)
        streak = nil
        onLock?(artwork)
    }
}

/// Lets exactly one frame through at a time, and none outside a scan.
private final class FrameGate: Sendable {
    private let state = Mutex((accepting: false, busy: false))

    var isAccepting: Bool {
        get { state.withLock { $0.accepting } }
        set { state.withLock { $0.accepting = newValue } }
    }

    func tryEnter() -> Bool {
        state.withLock { state in
            guard state.accepting, !state.busy else { return false }
            state.busy = true
            return true
        }
    }

    func leave() {
        state.withLock { $0.busy = false }
    }
}
