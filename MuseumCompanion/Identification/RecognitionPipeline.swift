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
    /// reference vectors are missing (e.g. the bundled index wasn't rebuilt for new artworks).
    private(set) var indexedCount: Int?

    @ObservationIgnored var onLock: ((Artwork) -> Void)?

    let catalog: ArtworkCatalog
    let identifier: any ArtworkIdentifier
    /// Consecutive confident frames that must agree before committing. 2 trades a
    /// few tens of milliseconds for not announcing a misread from a single blurry frame.
    let requiredAgreement = 2

    @ObservationIgnored private let gate = FrameGate()
    @ObservationIgnored private var streak: (artworkID: String, count: Int, firstSeen: ContinuousClock.Instant)?

    init(catalog: ArtworkCatalog, identifier: any ArtworkIdentifier) {
        self.catalog = catalog
        self.identifier = identifier
    }

    var isReady: Bool {
        switch phase {
        case .idle, .scanning, .locked: true
        case .loading, .failed: false
        }
    }

    func prepare() async {
        do {
            try await identifier.prepare(catalog: catalog) { [weak self] progress in
                Task { @MainActor in
                    guard let self, case .loading = self.phase else { return }
                    self.phase = .loading(progress: progress)
                }
            }
            indexedCount = await identifier.indexedCount
            phase = .idle
        } catch {
            phase = .failed(error.localizedDescription)
        }
    }

    /// Start identifying camera frames, clearing the previous result.
    func startScanning() {
        guard isReady else { return }
        phase = .scanning
        lastResult = nil
        capturedPhoto = nil
        timeToLock = nil
        streak = nil
        framesAnalyzed = 0
        gate.isAccepting = true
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

    /// Identify a still photo (for the Simulator, or testing from the photo library).
    func identify(still image: UIImage) async {
        guard isReady, let cgImage = image.cgImage else { return }
        let frame = Frame(image: .cgImage(cgImage), orientation: .init(image.imageOrientation), capturedAt: .now)
        guard let result = try? await identifier.identify(frame) else { return }
        lastResult = result
        framesAnalyzed = 1
        streak = nil
        if result.isConfident, let best = result.best, let artwork = catalog.artwork(withID: best.artworkID) {
            lock(on: artwork, photo: image, firstSeen: frame.capturedAt)
        }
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
