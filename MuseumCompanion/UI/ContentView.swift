import PhotosUI
import SwiftUI

/// The Identify tab (docs/design/prototypes, group 1): the camera, opened as soon as the tab shows.
/// At the bottom, as in the Camera app: the shutter (Photo) or Cancel (Scan), and under it the
/// mode pill, PHOTO and SCAN, with Identify a photo at the left of its row. In Photo, the photo taken stays on screen
/// while it's identified; in Scan, frames are identified until one locks on, and Cancel pauses the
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
    /// Photo mode (a shutter) rather than Scan: the scan's own mode once it's started.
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

    /// The camera: black until its first frame, then live; paused, its last frame dimmed. No
    /// words over it: the controls at the bottom say what it does.
    private var cameraScreen: some View {
        VStack(spacing: 0) {
            if showsTimings {
                debugOverlay
                    .padding(.horizontal, 16)
                    .padding(.top, 8)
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
            notRecognizedLine
                .frame(height: 34)
                .padding(.bottom, 14)
            controls
            modeRow
                .padding(.top, 14)
        }
        .padding(.bottom, 14)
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
            topBar(sign: Sign(text: reason.sign, pictogram: .warning))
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
            topBar(sign: Sign(text: "Identified", pictogram: pipeline.capturedPhoto.map { .photo($0) } ?? .none))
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

    /// Off the camera (a result, or no camera): the sign on the left, Identify a photo on the right.
    private func topBar(sign: Sign) -> some View {
        HStack {
            IdentifySign(sign: sign)
                .foregroundStyle(.ink)
            Spacer()
            photoPicker(onCamera: false)
        }
        .frame(height: 52)
        .padding(.leading, 24)
        .padding(.trailing, 16)
    }

    /// Identify a photo from the library: white over the camera, ink on the wall.
    private func photoPicker(onCamera: Bool) -> some View {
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

    /// Over the mode pill, in the middle: the shutter (Photo) or Cancel (Scan; nothing while
    /// paused). The shutter's height either way, so the pill stays put when the mode changes.
    private var controls: some View {
        ZStack {
            if !model.isCameraPaused {
                if usesShutter {
                    ShutterButton(isBusy: model.isTakingPhoto, progress: loadingProgress) {
                        Task { await model.takePhoto() }
                    }
                    .disabled(!isLive || model.isTakingPhoto)
                } else {
                    cancelButton
                }
            }
        }
        .frame(height: 76)
    }

    /// The mode pill, with Identify a photo at the left of its row.
    private var modeRow: some View {
        ZStack {
            ModePill(usesShutter: usesShutter) { model.setUsesShutter($0) }
                .disabled(model.isTakingPhoto)
            HStack {
                photoPicker(onCamera: true)
                Spacer()
            }
            .padding(.horizontal, 28)
        }
    }

    /// While the museums are being prepared (at launch), how far along: shown in the shutter.
    private var loadingProgress: Double? {
        if case .loading(let progress) = phase { return progress }
        return nil
    }

    /// A photo that wasn't recognized, for a moment, over the shutter. Its space is kept when it's
    /// gone, so nothing moves.
    private var notRecognizedLine: some View {
        ZStack {
            Color.clear
            if model.photoNotRecognized {
                Text("Not recognized. Try again.")
                    .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                    .foregroundStyle(.white)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 7)
                    .background(.black.opacity(0.55), in: Capsule())
                    .transition(.opacity)
                    .task {
                        try? await Task.sleep(for: .seconds(2.5))
                        withAnimation { model.dismissNotRecognized() }
                    }
            }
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

    /// Scan: pauses the camera, leaving its last frame.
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
        /// The photo a work was identified from.
        case photo(UIImage)
        case warning
    }

    let text: String
    var pictogram: Pictogram = .none
}

/// Identify's sign, off the camera: a room marker in small caps, with its pictogram. "IDENTIFIED"
/// with the photo it was identified from, or why there's no camera ("CAMERA OFF").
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
        case .photo(let photo):
            Image(uiImage: photo)
                .resizable()
                .scaledToFill()
                .frame(width: 24, height: 32)
                .clipShape(RoundedRectangle(cornerRadius: 3))
                .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(.hairline, lineWidth: 0.5))
                .accessibilityLabel("Your photo")
        case .warning:
            Image(systemName: "exclamationmark.triangle")
                .font(.system(size: 13, weight: .medium))
        }
    }
}

/// Photo mode's shutter: a white disc in a white ring, over the camera. While a photo is being
/// identified it spins; while the museums are prepared (at launch) it fills with how far along.
struct ShutterButton: View {
    var isBusy = false
    var progress: Double?
    let action: () -> Void
    @Environment(\.isEnabled) private var isEnabled

    /// Also used by the collecting walkthrough (`CollectingStepView`).
    init(isBusy: Bool = false, progress: Double? = nil, action: @escaping () -> Void) {
        self.isBusy = isBusy
        self.progress = progress
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            Circle()
                .fill(.white)
                .overlay {
                    if let progress {
                        ProgressRing(progress: progress, size: 30)
                    } else if isBusy {
                        ProgressView()
                            .tint(.black)
                    }
                }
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

/// The camera's two modes in a pill under the controls: PHOTO and SCAN, the chosen one on a white
/// highlight that slides between them. Tap a side, or swipe across the pill, to switch. One touch
/// area rather than two buttons, so a swipe that starts on a word still counts.
struct ModePill: View {
    let usesShutter: Bool
    let select: @MainActor @Sendable (Bool) -> Void

    @Namespace private var highlight
    @State private var width: CGFloat = 0

    /// Also used by the collecting walkthrough (`CollectingStepView`).
    init(usesShutter: Bool, select: @escaping @MainActor @Sendable (Bool) -> Void) {
        self.usesShutter = usesShutter
        self.select = select
    }
    @Environment(\.isEnabled) private var isEnabled

    private static let modes: [(usesShutter: Bool, title: String)] = [(true, "Photo"), (false, "Scan")]

    var body: some View {
        HStack(spacing: 0) {
            ForEach(Self.modes, id: \.usesShutter) { mode in
                let isChosen = mode.usesShutter == usesShutter
                Text(mode.title)
                    .font(.eyebrow)
                    .tracking(1.1)
                    .textCase(.uppercase)
                    .foregroundStyle(isChosen ? AnyShapeStyle(.black) : AnyShapeStyle(.white.opacity(0.8)))
                    .padding(.horizontal, 16)
                    .padding(.vertical, 9)
                    .background {
                        if isChosen {
                            Capsule()
                                .fill(.white)
                                .matchedGeometryEffect(id: "chosen", in: highlight)
                        }
                    }
            }
        }
        .padding(4)
        .glassEffect(.regular, in: Capsule())
        .contentShape(Capsule())
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { width = $0 }
        .gesture(
            DragGesture(minimumDistance: 0)
                .onEnded { value in
                    guard isEnabled else { return }
                    let moved = value.translation.width
                    if abs(moved) < 12 {
                        // A tap: the side it landed on.
                        select(value.location.x < width / 2)
                    } else {
                        // A swipe: toward the mode it points at.
                        select(moved < 0)
                    }
                }
        )
        .opacity(isEnabled ? 1 : 0.6)
        .animation(.snappy, value: usesShutter)
        .sensoryFeedback(.selection, trigger: usesShutter)
        .accessibilityRepresentation {
            Picker("Camera mode", selection: Binding(get: { usesShutter }, set: select)) {
                Text("Photo").tag(true)
                Text("Scan").tag(false)
            }
            .pickerStyle(.segmented)
        }
    }
}

/// The four corners from the Identify icon: where to aim. Graphite on the wall unless `color` is given.
struct AimCorners: View {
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
