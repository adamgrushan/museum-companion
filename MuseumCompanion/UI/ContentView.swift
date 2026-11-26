import PhotosUI
import SwiftUI

struct ContentView: View {
    @Bindable var model: AppModel
    /// Opens Search to find museums, from the empty state shown until a museum is downloaded.
    let onChooseMuseum: @MainActor () -> Void
    @State private var pickedPhoto: PhotosPickerItem?
    /// Timings on the artwork page are hidden unless asked for; the camera shows them by default.
    @State private var showsResultTimings = false

    private var phase: RecognitionPipeline.Phase? { model.pipeline?.phase }
    private var isScanning: Bool { phase == .scanning }

    /// No museum downloaded, so there's nothing to recognize: the visitor is sent to the Museums
    /// tab instead of the Identify button. A scan or result already on screen stays.
    private var showsNoMuseums: Bool {
        guard !model.hasMuseums else { return false }
        switch phase {
        case .scanning, .locked: return false
        default: return true
        }
    }

    var body: some View {
        Group {
            if case .locked(let artwork) = phase, let pipeline = model.pipeline {
                resultScreen(artwork, pipeline: pipeline)
                    .transition(.opacity)
            } else {
                cameraScreen
                    .transition(.opacity)
            }
        }
        .animation(.snappy, value: phase)
        .animation(.snappy, value: model.hasMuseums)
        .onChange(of: pickedPhoto) { _, item in
            guard let item else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self), let image = UIImage(data: data) {
                    await model.pipeline?.identify(still: image)
                }
                pickedPhoto = nil
            }
        }
    }

    /// Idle and scanning: the camera (while scanning) with the model info on top.
    private var cameraScreen: some View {
        ZStack {
            background
                .ignoresSafeArea()
            VStack(spacing: 12) {
                topBar
                if model.showsDebugOverlay { debugOverlay }
                Spacer()
                bottom
            }
            .padding()
        }
    }

    /// After recognition: the artwork full screen. The camera stays off until Identify.
    private func resultScreen(_ artwork: Artwork, pipeline: RecognitionPipeline) -> some View {
        VStack(spacing: 8) {
            topBar
                .padding(.horizontal)
                .padding(.top, 8)
            if showsResultTimings {
                debugOverlay.padding(.horizontal)
            }
            ArtworkDetailView(
                artwork: artwork,
                catalog: pipeline.catalog,
                capturedPhoto: pipeline.capturedPhoto,
                narrationText: model.narrator.spokenText,
                isSpeaking: model.narrator.isSpeaking,
                chat: model.chat,
                myMuseum: model.myMuseum,
                history: model.history,
                canAsk: model.canAskFollowUp,
                onAsk: { model.askFollowUp($0) },
                onReplay: { model.narrator.replay() },
                onStop: { model.narrator.stop() },
                onIdentify: { Task { await model.scan() } }
            )
        }
        .background(Color(white: 0.08).ignoresSafeArea())
    }

    @ViewBuilder
    private var debugOverlay: some View {
        if let pipeline = model.pipeline {
            DebugOverlay(pipeline: pipeline, narrator: model.narrator, storyteller: model.storyteller,
                         cameraStartTime: model.cameraStartTime)
        }
    }

    /// The live camera only while scanning; otherwise the camera is off.
    @ViewBuilder
    private var background: some View {
        if isScanning, model.cameraState == .running {
            CameraPreview(session: model.camera.session)
        } else {
            Color(white: 0.08)
        }
    }

    @ViewBuilder
    private var bottom: some View {
        switch phase {
        case .scanning:
            Button {
                model.cancelScan()
            } label: {
                Label("Cancel", systemImage: "xmark")
                    .font(.headline)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 10)
                    .background(.ultraThinMaterial, in: Capsule())
            }
            .foregroundStyle(.white)
        default:
            if showsNoMuseums {
                noMuseums
            } else {
                VStack(spacing: 20) {
                    Text(idleMessage)
                        .font(.callout)
                        .foregroundStyle(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 24)
                    VStack(spacing: 10) {
                        Button {
                            Task { await model.scan() }
                        } label: {
                            Label("Identify", systemImage: "viewfinder")
                                .font(.title3.weight(.semibold))
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 6)
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .disabled(!(model.pipeline?.isReady ?? false))
                        if let recognizes = recognizesCaption {
                            Text(recognizes)
                                .font(.footnote)
                                .foregroundStyle(.secondary)
                                .multilineTextAlignment(.center)
                        }
                    }
                }
            }
        }
    }

    /// Before any museum is downloaded: what to do first, where the Identify button would be.
    private var noMuseums: some View {
        VStack(spacing: 20) {
            VStack(spacing: 8) {
                Image(systemName: "building.columns")
                    .font(.largeTitle)
                    .imageScale(.large)
                    .foregroundStyle(.secondary)
                    .accessibilityHidden(true)
                Text("No museums yet")
                    .font(.title2.weight(.semibold))
                Text("Download the museums you're visiting, and the app will recognize their artworks.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
            }
            .padding(.horizontal, 24)
            .accessibilityElement(children: .combine)
            Button(action: onChooseMuseum) {
                Text("Choose Museums")
                    .font(.title3.weight(.semibold))
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 6)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
        }
    }

    /// What Identify can recognize: "Recognizes works at the Rijksmuseum and the Van Gogh Museum",
    /// or "Recognizes works at 3 museums".
    private var recognizesCaption: String? {
        let names = model.library.installed.values.map(\.name)
            .sorted { $0.localizedStandardCompare($1) == .orderedAscending }
        switch names.count {
        case 0: return nil
        case 1, 2: return "Recognizes works at \(names.map(Self.withArticle).formatted(.list(type: .and)))"
        default: return "Recognizes works at \(names.count) museums"
        }
    }

    /// "the Rijksmuseum"; a name with its own article ("The Broad") keeps it.
    private static func withArticle(_ name: String) -> String {
        name.lowercased().hasPrefix("the ") ? name : "the \(name)"
    }

    private var timingsVisible: Bool {
        if case .locked = phase { return showsResultTimings }
        return model.showsDebugOverlay
    }

    private var idleMessage: String {
        switch model.cameraState {
        case .denied: "Camera access is off. Turn it on in Settings to recognize artworks, or test with a photo."
        case .unavailable: "No camera here (are you in the Simulator?). Test with a photo instead."
        case .failed(let message): message
        case .off, .starting, .running: "Tap Identify, then point your camera at an artwork."
        }
    }

    private var topBar: some View {
        HStack {
            StatusPill(phase: phase, cameraStarting: model.cameraState == .starting, setupError: model.setupError)
            Spacer()
            // Nothing to match a photo against until a museum is downloaded.
            if !showsNoMuseums {
                PhotosPicker(selection: $pickedPhoto, matching: .images) {
                    Image(systemName: "photo.on.rectangle")
                        .padding(10)
                        .background(.ultraThinMaterial, in: Circle())
                }
                .accessibilityLabel("Identify a photo")
            }
            Button {
                if case .locked = phase { showsResultTimings.toggle() } else { model.showsDebugOverlay.toggle() }
            } label: {
                Image(systemName: timingsVisible ? "gauge.with.dots.needle.67percent" : "gauge.with.dots.needle.0percent")
                    .padding(10)
                    .background(.ultraThinMaterial, in: Circle())
            }
            .accessibilityLabel("Toggle timing overlay")
        }
        .foregroundStyle(.white)
    }
}

private struct StatusPill: View {
    let phase: RecognitionPipeline.Phase?
    let cameraStarting: Bool
    let setupError: String?

    var body: some View {
        Label(text, systemImage: symbol)
            .font(.subheadline.weight(.medium))
            .padding(.horizontal, 14)
            .padding(.vertical, 8)
            .background(.ultraThinMaterial, in: Capsule())
    }

    private var text: String {
        if let setupError { return setupError }
        switch phase {
        case .loading(let progress): return "Preparing collection \(Int(progress * 100))%"
        case .idle: return "Ready"
        case .scanning: return cameraStarting ? "Starting camera…" : "Point at an artwork"
        case .locked: return "Recognized"
        case .failed(let message): return message
        case nil: return ""
        }
    }

    private var symbol: String {
        switch phase {
        case .loading: "hourglass"
        case .idle: "building.columns"
        case .scanning: "viewfinder"
        case .locked: "checkmark.circle.fill"
        case .failed, nil: "exclamationmark.triangle"
        }
    }
}
