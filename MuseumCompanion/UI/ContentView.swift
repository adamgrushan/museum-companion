import PhotosUI
import SwiftUI

/// The Identify tab (docs/design/prototypes, group 1): the camera, opened as soon as the tab shows,
/// with a sign at the top saying what's happening and Identify a photo at the top right. With Take
/// a Photo to Identify on, there's a shutter (the photo taken stays on screen while it's
/// identified). With it off, frames are identified until one locks on, and Cancel pauses the
/// camera: its last frame stays, dimmed, until a tap resumes it. Once a work is identified, its
/// page (`ArtworkDetailView`) replaces the camera in place. Without a camera (no access, none in
/// the Simulator), a wall says why, with Identify a photo.
struct ContentView: View {
    @Bindable var model: AppModel
    /// Opens Search to find museums, from the empty room shown until a museum is downloaded.
    let onChooseMuseum: @MainActor () -> Void
    @State private var pickedPhoto: PhotosPickerItem?
    /// Developer setting (Settings): the timings of each step, over the camera and the result.
    @AppStorage(AppSettings.showsTimingsKey) private var showsTimings = false
    @AppStorage(AppSettings.takesPhotoKey) private var takesPhoto = AppSettings.takesPhotoDefault
    @Environment(\.openURL) private var openURL

    private var phase: RecognitionPipeline.Phase? { model.pipeline?.phase }
    private var isScanning: Bool { phase == .scanning }
    /// The camera is live: the aim corners show and the shutter works.
    private var isLive: Bool { isScanning && model.cameraState == .running }
    /// A shutter rather than identifying frames: the scan's own mode once it's started.
    private var usesShutter: Bool { isScanning ? model.scansWithShutter : takesPhoto }

    /// No museum downloaded, so there's nothing to identify: the visitor is sent to Search instead
    /// of the camera. A scan or result already on screen stays.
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
            } else if let noCamera {
                noCameraScreen(noCamera)
                    .transition(.opacity)
            } else {
                cameraScreen
                    .transition(.opacity)
            }
        }
        .animation(.snappy, value: phase)
        .animation(.snappy, value: model.hasMuseums)
        .onAppear { model.showedIdentify() }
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

    /// The camera: black until its first frame, then live; paused, its last frame dimmed.
    private var cameraScreen: some View {
        VStack(spacing: 0) {
            topBar(sign: cameraSign, onCamera: true, showsPhotoPicker: true)
            if showsTimings {
                debugOverlay
                    .padding(.horizontal, 16)
            }
            Spacer(minLength: 16)
            if model.isCameraPaused {
                resumeButton
            } else {
                AimCorners(color: .white.opacity(0.62))
                    .frame(width: 250, height: 284)
                    .opacity(isLive ? 1 : 0)
            }
            Spacer(minLength: 16)
            if !model.isCameraPaused {
                if usesShutter {
                    shutterBar
                } else {
                    cancelButton
                }
            }
        }
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background {
            ZStack {
                Color.black
                // Always there, so a paused camera keeps its last frame and resuming picks up
                // from it.
                CameraPreview(session: model.camera.session)
                if let photo = model.shutterPhoto {
                    // The photo just taken, held while it's identified.
                    Color.clear
                        .overlay { Image(uiImage: photo).resizable().scaledToFill() }
                        .clipped()
                }
                if model.isCameraPaused {
                    Color.black.opacity(0.5)
                        .contentShape(Rectangle())
                        .onTapGesture { model.resumeCamera() }
                        .transition(.opacity)
                }
            }
            .ignoresSafeArea()
            .animation(.easeOut(duration: 0.2), value: model.isCameraPaused)
        }
        .sensoryFeedback(.warning, trigger: model.photoNotRecognized) { _, notRecognized in notRecognized }
    }

    /// No camera to open: why, what to do about it, and Identify a photo at the top right.
    private func noCameraScreen(_ reason: NoCamera) -> some View {
        VStack(spacing: 0) {
            topBar(sign: Sign(text: reason.sign, pictogram: .warning), onCamera: false, showsPhotoPicker: true)
            Spacer(minLength: 16)
            VStack(spacing: 8) {
                Text(reason.message)
                    .font(.detail)
                    .foregroundStyle(.graphite)
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: 280)
                if let action = reason.action {
                    Button(action.title, action: action.perform)
                        .buttonStyle(.inkText)
                }
            }
            .padding(.horizontal, 24)
            Spacer(minLength: 16)
        }
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .roomWall(.galleryWhite)
    }

    /// After identifying: the artwork's page, the camera off until Identify.
    private func resultScreen(_ artwork: Artwork, pipeline: RecognitionPipeline) -> some View {
        VStack(spacing: 0) {
            topBar(sign: Sign(text: "Identified", pictogram: pipeline.capturedPhoto.map { .photo($0) } ?? .none),
                   onCamera: false, showsPhotoPicker: true)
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
    private func topBar(sign: Sign, onCamera: Bool, showsPhotoPicker: Bool) -> some View {
        HStack {
            IdentifySign(sign: sign)
                .foregroundStyle(onCamera ? AnyShapeStyle(.white) : AnyShapeStyle(.ink))
                .shadow(color: onCamera ? .black.opacity(0.6) : .clear, radius: 8, y: 1)
            Spacer()
            if showsPhotoPicker {
                PhotosPicker(selection: $pickedPhoto, matching: .images) {
                    Image(systemName: "photo")
                        .font(.system(size: 17))
                        .frame(width: 44, height: 44)
                }
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .foregroundStyle(onCamera ? AnyShapeStyle(.white) : AnyShapeStyle(.ink))
                .disabled(model.isTakingPhoto)
                .accessibilityLabel("Identify a photo")
            }
        }
        .frame(height: 52)
        .padding(.leading, 24)
        .padding(.trailing, 16)
    }

    /// What the sign says over the camera.
    private var cameraSign: Sign {
        if model.isCameraPaused { return Sign(text: "Paused", pictogram: .paused) }
        switch phase {
        case .loading(let progress):
            return Sign(text: "Preparing \(preparingName) · \(Int(progress * 100))%", pictogram: .progress(progress))
        case .scanning where model.cameraState == .running:
            // A photo taken, or picked from the library, being identified.
            if model.isTakingPhoto { return Sign(text: "Identifying") }
            guard model.scansWithShutter else { return Sign(text: "Point at a work") }
            return Sign(text: model.photoNotRecognized ? "Not recognized · try again" : "Take a photo of a work")
        default:
            // Ready, with the camera about to open, or opening.
            return Sign(text: "Starting the camera")
        }
    }

    /// Paused: tap anywhere (or here) to open the camera again.
    private var resumeButton: some View {
        Button { model.resumeCamera() } label: {
            VStack(spacing: 10) {
                Image(systemName: "play.fill")
                    .font(.system(size: 22))
                Text("Tap to resume")
                    .font(.newsreader(17, weight: .medium, relativeTo: .body))
            }
            .foregroundStyle(.white)
            .shadow(color: .black.opacity(0.5), radius: 8, y: 1)
            .padding(24)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel("Resume the camera")
    }

    /// Take a Photo to Identify: the shutter, on its own.
    private var shutterBar: some View {
        ShutterButton { Task { await model.takePhoto() } }
            .disabled(!isLive || model.isTakingPhoto)
    }

    /// Without the shutter: pauses the camera, leaving its last frame.
    private var cancelButton: some View {
        Button {
            model.pauseCamera()
        } label: {
            Label("Cancel", systemImage: "xmark")
                .font(.newsreader(16, weight: .medium, relativeTo: .callout))
                .padding(.horizontal, 10)
                .frame(minHeight: 36)
        }
        .buttonStyle(.glass)
        .foregroundStyle(.white)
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

    /// "the Rijksmuseum"; a name with its own article ("The Broad") keeps it.
    private static func withArticle(_ name: String) -> String {
        name.lowercased().hasPrefix("the ") ? name : "the \(name)"
    }

    // MARK: - No camera

    /// Why there's no camera to open, for the wall shown instead.
    private struct NoCamera {
        let sign: String
        let message: String
        var action: (title: String, perform: () -> Void)?
    }

    private var noCamera: NoCamera? {
        if let error = model.setupError { return NoCamera(sign: "Not ready", message: error) }
        if case .failed(let message) = phase { return NoCamera(sign: "Not ready", message: message) }
        switch model.cameraState {
        case .denied:
            return NoCamera(sign: "Camera off", message: "Camera access is off. Turn it on in Settings, or identify a photo.",
                            action: ("Open Settings", openSettings))
        case .unavailable:
            return NoCamera(sign: "No camera", message: "There's no camera here. Identify a photo instead.")
        case .failed(let message):
            return NoCamera(sign: "Camera off", message: message, action: ("Try Again", { model.retryCamera() }))
        case .off, .starting, .running:
            return nil
        }
    }

    private func openSettings() {
        if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) }
    }
}

/// What Identify's sign says, and the pictogram before it.
private struct Sign {
    enum Pictogram {
        case none
        case progress(Double)
        /// The photo a work was identified from.
        case photo(UIImage)
        case paused
        case warning
    }

    let text: String
    var pictogram: Pictogram = .none
}

/// Identify's sign: a room marker in small caps, with its pictogram. "PREPARING THE RIJKSMUSEUM ·
/// 64%", "TAKE A PHOTO OF A WORK", "PAUSED", and "IDENTIFIED" with the photo it was identified from.
private struct IdentifySign: View {
    let sign: Sign

    var body: some View {
        HStack(spacing: 8) {
            pictogram
            Text(sign.text)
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
        switch sign.pictogram {
        case .none:
            EmptyView()
        case .progress(let progress):
            ProgressRing(progress: progress, size: 15)
        case .photo(let photo):
            Image(uiImage: photo)
                .resizable()
                .scaledToFill()
                .frame(width: 24, height: 32)
                .clipShape(RoundedRectangle(cornerRadius: 3))
                .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(.hairline, lineWidth: 0.5))
                .accessibilityLabel("Your photo")
        case .paused:
            Image(systemName: "pause.fill")
                .font(.system(size: 12, weight: .semibold))
        case .warning:
            Image(systemName: "exclamationmark.triangle")
                .font(.system(size: 13, weight: .medium))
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
