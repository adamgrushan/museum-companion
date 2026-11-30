import PhotosUI
import SwiftUI

/// The Identify tab (docs/design/prototypes, group 1). With the camera off it's a plain wall: a sign
/// at the top saying what's happening, faint corners where the camera will open, one line on what
/// Identify covers and the Identify button. Scanning, the camera fills the screen; once a work is
/// identified, its page (`ArtworkDetailView`) replaces the camera in place. With Take a Photo to
/// Identify on, the camera has a shutter, and the photo taken stays on screen while it's identified.
struct ContentView: View {
    @Bindable var model: AppModel
    /// Opens Search to find museums, from the empty room shown until a museum is downloaded.
    let onChooseMuseum: @MainActor () -> Void
    @State private var pickedPhoto: PhotosPickerItem?
    /// Developer setting (Settings): the timings of each step, over the camera and the result.
    @AppStorage(AppSettings.showsTimingsKey) private var showsTimings = false
    @Environment(\.openURL) private var openURL

    private var phase: RecognitionPipeline.Phase? { model.pipeline?.phase }
    private var isScanning: Bool { phase == .scanning }
    /// The live camera fills the screen: the sign and the controls go white over it.
    private var isOnCamera: Bool { isScanning && model.cameraState == .running }

    /// No museum downloaded, so there's nothing to identify: the visitor is sent to Search instead of
    /// the Identify button. A scan or result already on screen stays.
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
            } else if showsNoMuseums {
                firstRun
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
                    await model.identifyPhoto(image)
                }
                pickedPhoto = nil
            }
        }
    }

    // MARK: - Screens

    /// Before any museum is downloaded: the visitor before an empty wall, and the way to Search.
    private var firstRun: some View {
        EmptyRoom(title: "No museums yet", message: "Download a museum before you go to identify its works.") {
            Button("Choose Museums", action: onChooseMuseum)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .roomWall(.galleryWhite)
    }

    /// Ready, preparing and scanning: the wall with the camera off, the camera while scanning.
    private var cameraScreen: some View {
        VStack(spacing: 0) {
            topBar
            if showsTimings {
                debugOverlay
                    .padding(.horizontal, 16)
            }
            Spacer(minLength: 16)
            AimCorners(color: isOnCamera ? .white.opacity(0.62) : nil)
                .frame(width: isOnCamera ? 250 : 236, height: isOnCamera ? 284 : 268)
                .opacity(isOnCamera ? 1 : 0.5)
                .opacity(model.cameraState == .starting ? 0 : 1)
            Spacer(minLength: 16)
            if isScanning, model.scansWithShutter {
                shutterBar
            } else if isScanning {
                cancelButton
            } else {
                dock
            }
        }
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background {
            if isOnCamera {
                CameraPreview(session: model.camera.session)
                    .ignoresSafeArea()
                    .overlay {
                        // The photo just taken, held while it's identified.
                        if let photo = model.shutterPhoto {
                            Color.clear
                                .overlay { Image(uiImage: photo).resizable().scaledToFill() }
                                .clipped()
                                .ignoresSafeArea()
                        }
                    }
            }
        }
        .sensoryFeedback(.warning, trigger: model.photoNotRecognized) { _, notRecognized in notRecognized }
        .roomWall(.galleryWhite)
    }

    /// After identifying: the artwork's page, the camera off until Identify.
    private func resultScreen(_ artwork: Artwork, pipeline: RecognitionPipeline) -> some View {
        VStack(spacing: 0) {
            topBar
            if showsTimings {
                debugOverlay
                    .padding(.horizontal, 16)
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
                onReplay: { model.narrator.play() },
                onStop: { model.narrator.stop() },
                onIdentify: { Task { await model.scan() } },
                collectResult: model.collectResult
            )
        }
        .roomWall(.galleryWhite)
    }

    // MARK: - Parts

    /// The sign on the left (white over the camera), Identify a photo on the right.
    private var topBar: some View {
        HStack {
            IdentifySign(phase: phase, preparing: preparingName, cameraStarting: model.cameraState == .starting,
                         setupError: model.setupError, photo: model.pipeline?.capturedPhoto, shutter: shutterSign)
                .foregroundStyle(isOnCamera ? AnyShapeStyle(.white) : AnyShapeStyle(.ink))
                .shadow(color: isOnCamera ? .black.opacity(0.6) : .clear, radius: 8, y: 1)
            Spacer()
            if !isScanning {
                PhotosPicker(selection: $pickedPhoto, matching: .images) {
                    Image(systemName: "photo")
                        .font(.system(size: 17))
                        .frame(width: 44, height: 44)
                }
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .foregroundStyle(.ink)
                .accessibilityLabel("Identify a photo")
            }
        }
        .frame(height: 52)
        .padding(.leading, 24)
        .padding(.trailing, 16)
    }

    /// One line on what Identify covers (or why it can't), and the Identify button.
    private var dock: some View {
        VStack(spacing: 0) {
            VStack(spacing: 8) {
                Text(dockLine)
                    .font(.detail)
                    .foregroundStyle(.graphite)
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: 280)
                if model.cameraState == .denied {
                    Button("Open Settings") {
                        if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) }
                    }
                    .buttonStyle(.inkText)
                }
            }
            Button {
                Task { await model.scan() }
            } label: {
                Label("Identify", systemImage: "viewfinder")
            }
            .buttonStyle(.inkFill)
            .disabled(!(model.pipeline?.isReady ?? false))
            .padding(.top, 26)
        }
        .padding(.horizontal, 24)
    }

    /// What the sign says while the camera waits for the shutter; nil for a scan of frames.
    private var shutterSign: IdentifySign.Shutter? {
        guard isScanning, model.scansWithShutter else { return nil }
        if model.isTakingPhoto { return .identifying }
        return model.photoNotRecognized ? .notRecognized : .aim
    }

    /// Take a Photo to Identify: the shutter in the middle, Cancel to its left.
    private var shutterBar: some View {
        ZStack {
            ShutterButton { Task { await model.takePhoto() } }
                .disabled(model.cameraState != .running || model.isTakingPhoto)
            HStack {
                cancelButton
                Spacer()
            }
        }
        .padding(.horizontal, 20)
    }

    private var cancelButton: some View {
        Button {
            model.cancelScan()
        } label: {
            Label("Cancel", systemImage: "xmark")
                .font(.newsreader(16, weight: .medium, relativeTo: .callout))
                .padding(.horizontal, 10)
                .frame(minHeight: 36)
        }
        .buttonStyle(.glass)
        .foregroundStyle(isOnCamera ? AnyShapeStyle(.white) : AnyShapeStyle(.ink))
    }

    @ViewBuilder
    private var debugOverlay: some View {
        if let pipeline = model.pipeline {
            DebugOverlay(pipeline: pipeline, narrator: model.narrator, storyteller: model.storyteller,
                         cameraStartTime: model.cameraStartTime)
        }
    }

    /// The museum being prepared, for the sign: "the Rijksmuseum", or "3 museums".
    private var preparingName: String {
        let names = model.library.installed.values.map(\.name)
        return names.count == 1 ? Self.withArticle(names[0]) : "\(names.count) museums"
    }

    /// What Identify covers, "Identifies works at the Rijksmuseum and the Van Gogh Museum.", or why
    /// it can't use the camera.
    private var dockLine: String {
        if case .failed(let message) = phase { return message }
        switch model.cameraState {
        case .denied: return "Camera access is off. Turn it on in Settings, or identify a photo."
        case .unavailable: return "There's no camera here. Identify a photo instead."
        case .failed(let message): return message
        case .off, .starting, .running: break
        }
        let names = model.library.installed.values.map(\.name)
            .sorted { $0.localizedStandardCompare($1) == .orderedAscending }
        switch names.count {
        case 1, 2: return "Identifies works at \(names.map(Self.withArticle).formatted(.list(type: .and)))."
        default: return "Identifies works at \(names.count) museums."
        }
    }

    /// "the Rijksmuseum"; a name with its own article ("The Broad") keeps it.
    private static func withArticle(_ name: String) -> String {
        name.lowercased().hasPrefix("the ") ? name : "the \(name)"
    }
}

/// Identify's sign: a room marker in small caps, with its pictogram. "READY", "PREPARING THE
/// RIJKSMUSEUM · 64%", "POINT AT A WORK", and "IDENTIFIED" with the photo it was identified from.
private struct IdentifySign: View {
    let phase: RecognitionPipeline.Phase?
    /// "the Rijksmuseum" or "3 museums".
    let preparing: String
    let cameraStarting: Bool
    let setupError: String?
    let photo: UIImage?
    /// Take a Photo to Identify, with the camera open: what the shutter's doing.
    var shutter: Shutter?

    enum Shutter {
        case aim
        case identifying
        case notRecognized
    }

    var body: some View {
        HStack(spacing: 8) {
            pictogram
            Text(text)
                .font(.eyebrow)
                .tracking(1.1)
                .textCase(.uppercase)
                .monospacedDigit()
                .lineLimit(1)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }

    @ViewBuilder private var pictogram: some View {
        switch phase {
        case .loading(let progress):
            ProgressRing(progress: progress, size: 15)
        case .idle where setupError == nil:
            Image(systemName: "checkmark")
                .font(.system(size: 13, weight: .semibold))
        case .locked:
            if let photo {
                Image(uiImage: photo)
                    .resizable()
                    .scaledToFill()
                    .frame(width: 24, height: 32)
                    .clipShape(RoundedRectangle(cornerRadius: 3))
                    .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(.hairline, lineWidth: 0.5))
                    .accessibilityLabel("Your photo")
            }
        case .failed, .idle:
            Image(systemName: "exclamationmark.triangle")
                .font(.system(size: 13, weight: .medium))
        case .scanning, nil:
            EmptyView()
        }
    }

    private var text: String {
        if setupError != nil { return "Not ready" }
        switch phase {
        case .loading(let progress): return "Preparing \(preparing) · \(Int(progress * 100))%"
        case .idle: return "Ready"
        case .scanning:
            if cameraStarting { return "Starting the camera" }
            switch shutter {
            case .aim: return "Take a photo of a work"
            case .identifying: return "Identifying"
            case .notRecognized: return "Not recognized · try again"
            case nil: return "Point at a work"
            }
        case .locked: return "Identified"
        case .failed: return "Not ready"
        case nil: return ""
        }
    }
}

/// Take a Photo to Identify's shutter: a white disc in a white ring, over the camera.
private struct ShutterButton: View {
    let action: () -> Void
    @Environment(\.isEnabled) private var isEnabled

    var body: some View {
        Button(action: action) {
            Circle()
                .fill(.white)
                .padding(6)
                .background(Circle().strokeBorder(.white, lineWidth: 4))
                .frame(width: 76, height: 76)
                .shadow(color: .black.opacity(0.35), radius: 8, y: 1)
                .contentShape(Circle())
        }
        .buttonStyle(ShutterPress())
        .opacity(isEnabled ? 1 : 0.55)
        .accessibilityLabel("Take Photo")
    }

    /// The disc sinks a little under the finger.
    private struct ShutterPress: ButtonStyle {
        func makeBody(configuration: Configuration) -> some View {
            configuration.label
                .scaleEffect(configuration.isPressed ? 0.92 : 1)
                .animation(.snappy(duration: 0.15), value: configuration.isPressed)
        }
    }
}

/// The four corners from the Identify icon: where to aim. Graphite on the wall unless `color` is given.
private struct AimCorners: View {
    var color: Color?

    var body: some View {
        AimCornersShape()
            .stroke(color.map(AnyShapeStyle.init) ?? AnyShapeStyle(.graphite),
                    style: StrokeStyle(lineWidth: color == nil ? 1.4 : 1.6, lineCap: .round))
            .accessibilityHidden(true)
    }
}

/// Four rounded corners, each arm 27 pt with an 11 pt radius, inset by the stroke.
private struct AimCornersShape: Shape {
    func path(in rect: CGRect) -> Path {
        let r = rect.insetBy(dx: 1, dy: 1)
        let arm: CGFloat = 27, radius: CGFloat = 11
        var path = Path()
        // Top left
        path.move(to: CGPoint(x: r.minX, y: r.minY + arm))
        path.addLine(to: CGPoint(x: r.minX, y: r.minY + radius))
        path.addArc(tangent1End: CGPoint(x: r.minX, y: r.minY), tangent2End: CGPoint(x: r.minX + radius, y: r.minY), radius: radius)
        path.addLine(to: CGPoint(x: r.minX + arm, y: r.minY))
        // Top right
        path.move(to: CGPoint(x: r.maxX - arm, y: r.minY))
        path.addLine(to: CGPoint(x: r.maxX - radius, y: r.minY))
        path.addArc(tangent1End: CGPoint(x: r.maxX, y: r.minY), tangent2End: CGPoint(x: r.maxX, y: r.minY + radius), radius: radius)
        path.addLine(to: CGPoint(x: r.maxX, y: r.minY + arm))
        // Bottom right
        path.move(to: CGPoint(x: r.maxX, y: r.maxY - arm))
        path.addLine(to: CGPoint(x: r.maxX, y: r.maxY - radius))
        path.addArc(tangent1End: CGPoint(x: r.maxX, y: r.maxY), tangent2End: CGPoint(x: r.maxX - radius, y: r.maxY), radius: radius)
        path.addLine(to: CGPoint(x: r.maxX - arm, y: r.maxY))
        // Bottom left
        path.move(to: CGPoint(x: r.minX + arm, y: r.maxY))
        path.addLine(to: CGPoint(x: r.minX + radius, y: r.maxY))
        path.addArc(tangent1End: CGPoint(x: r.minX, y: r.maxY), tangent2End: CGPoint(x: r.minX, y: r.maxY - radius), radius: radius)
        path.addLine(to: CGPoint(x: r.minX, y: r.maxY - arm))
        return path
    }
}
