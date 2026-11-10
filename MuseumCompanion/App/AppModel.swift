import Foundation
import Observation

/// Wires the pipeline together: Scan → camera → identification → lock-on → narration.
///
/// The camera and identification only run between tapping Scan and recognizing an
/// artwork (or cancelling), not the whole time the app is open.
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
    /// Decides what to say: museum text, or (Rijksmuseum) web research written up by a language model.
    let storyteller: Storyteller
    /// The visitor's typed follow-up questions about the artwork on screen.
    let chat: FollowUpChat
    /// Every artwork identified, saved on device.
    let history = IdentificationHistory()
    /// The history entry for the artwork on screen, so its narration can be saved once written.
    @ObservationIgnored private var currentEntry: (id: HistoryEntry.ID, artworkID: String)?
    let catalog: ArtworkCatalog?
    let pipeline: RecognitionPipeline?
    let setupError: String?

    private(set) var cameraState: CameraState = .off
    /// From tapping Scan to the camera running (permission, configuration, start-up).
    private(set) var cameraStartTime: Duration?
    var showsDebugOverlay = true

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

    init() {
        let storyteller = Storyteller(writer: FoundationModelsWriter())
        self.storyteller = storyteller
        self.chat = FollowUpChat(answerer: Self.makeAnswerer(), storyteller: storyteller)
        do {
            let catalog = try ArtworkCatalog()
            let pipeline = RecognitionPipeline(catalog: catalog, identifier: try Self.makeIdentifier(Self.identifierChoice))
            self.catalog = catalog
            self.pipeline = pipeline
            self.setupError = nil
            pipeline.onLock = { [weak self] artwork in self?.didLock(on: artwork) }
        } catch {
            self.catalog = nil
            self.pipeline = nil
            self.setupError = error.localizedDescription
        }
        storyteller.onNarrationWritten = { [weak self] artwork, text in
            guard let self, let entry = self.currentEntry, entry.artworkID == artwork.id else { return }
            self.history.setNarration(text, for: entry.id)
        }
    }

    /// At launch, side by side: load the identification model and index, the voice, and the
    /// narration writer. The camera stays off.
    func start() async {
        async let voice: Void = narrator.prepare()
        async let writer: Void = storyteller.prewarm()
        await pipeline?.prepare()
        await voice
        await writer
    }

    /// Open the camera and identify frames until an artwork is recognized.
    func scan() async {
        guard let pipeline, pipeline.isReady, pipeline.phase != .scanning else { return }
        narrator.reset()
        chat.reset(for: nil)
        cameraStartTime = nil
        pipeline.startScanning()
        let tapped = ContinuousClock.now
        if await startCamera(feeding: pipeline) {
            cameraStartTime = .now - tapped
        } else {
            pipeline.stopScanning()
        }
    }

    /// Stop scanning without a result.
    func cancelScan() {
        pipeline?.stopScanning()
        stopCamera()
    }

    private func didLock(on artwork: Artwork) {
        stopCamera()
        currentEntry = (history.record(artwork), artwork.id)
        chat.reset(for: artwork)
        narrator.narrate(storyteller.sentences(for: artwork))
    }

    /// The follow-up bar appears once the narration has been written.
    var canAskFollowUp: Bool {
        guard case .locked = pipeline?.phase else { return false }
        return !storyteller.isWriting && chat.isAvailable
    }

    func askFollowUp(_ question: String) {
        chat.ask(question, narration: storyteller.writtenNarration)
    }

    private func stopCamera() {
        camera.stop()
        if cameraState == .running || cameraState == .starting {
            cameraState = .off
        }
    }

    private func startCamera(feeding pipeline: RecognitionPipeline) async -> Bool {
        guard CameraController.isAvailable else {
            cameraState = .unavailable
            return false
        }
        guard await camera.requestAccess() else {
            cameraState = .denied
            return false
        }
        cameraState = .starting
        camera.setFrameHandler { frame in pipeline.submit(frame) }
        do {
            try await camera.start()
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
