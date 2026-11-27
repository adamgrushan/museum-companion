import SwiftUI
import UIKit

/// After the location step on a new account (docs/design/prototypes, group 4, "Create Account ·
/// step closer / View at scale / pinch to zoom"): three short steps that teach an artwork page's
/// gestures on *The Milkmaid*, each with a small demo that loops until you try it. Skip (on the
/// first) and Start (on the last) go to Identify. Shown once, after signing up.
struct GestureStepsView: View {
    let onDone: () -> Void

    @State private var step = Step.stepCloser

    private enum Step: CaseIterable {
        case stepCloser, trueSize, zoomIn

        var title: String {
            switch self {
            case .stepCloser: "Step closer"
            case .trueSize: "See its true size"
            case .zoomIn: "Zoom in"
            }
        }

        var line: String {
            switch self {
            case .stepCloser: "Tap a work to see it up close."
            case .trueSize: "Press and hold a work to stand beside it."
            case .zoomIn: "Pinch to see a work up close."
            }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Group {
                Text(step.title)
                    .font(.wallTitle)
                    .padding(.top, 56)
                Text(step.line)
                    .font(.wallText)
                    .padding(.top, 14)
            }
            .contentTransition(.opacity)
            Text("Try it on \(Text("The Milkmaid").italic()).")
                .font(.newsreader(15, relativeTo: .subheadline))
                .foregroundStyle(.graphite)
                .padding(.top, 12)

            Spacer(minLength: 16)
            stage
                .id(step)
                .transition(.opacity)
                .frame(height: GestureStage.height)
                // Edge to edge: out past the side margins, clipped at the screen's.
                .clipped()
                .padding(.horizontal, -24)
            Spacer(minLength: 16)

            VStack(spacing: 4) {
                Button(step == .zoomIn ? "Start" : "Next", action: next)
                    .buttonStyle(.inkFill)
                // Skip on the first step only; the space stays so the steps line up.
                Button("Skip", action: onDone)
                    .buttonStyle(.inkText)
                    .frame(maxWidth: .infinity, minHeight: 48)
                    .opacity(step == .stepCloser ? 1 : 0)
                    .disabled(step != .stepCloser)
                    .accessibilityHidden(step != .stepCloser)
            }
        }
        .padding(.horizontal, 24)
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .roomWall(.galleryWhite)
    }

    @ViewBuilder private var stage: some View {
        switch step {
        case .stepCloser: TapStage()
        case .trueSize: HoldStage()
        case .zoomIn: PinchStage()
        }
    }

    private func next() {
        guard let index = Step.allCases.firstIndex(of: step), index + 1 < Step.allCases.count else {
            onDone()
            return
        }
        withAnimation(.easeInOut(duration: 0.3)) { step = Step.allCases[index + 1] }
    }
}

// MARK: - The Milkmaid

/// The work to try the gestures on, bundled (the Rijksmuseum's image, public domain) so the steps
/// work before any museum is downloaded.
@MainActor
private enum Milkmaid {
    static let url = Bundle.main.url(forResource: "milkmaid", withExtension: "jpg")
        ?? Bundle.main.url(forResource: "milkmaid", withExtension: "jpg", subdirectory: "Onboarding")
    static let image = url.flatMap { UIImage(contentsOfFile: $0.path(percentEncoded: false)) }
    static let size = TombstoneLabel.Size(heightCM: 45.5, widthCM: 41)
    static let label = TombstoneLabel(artist: "Johannes Vermeer", title: "The Milkmaid", date: "c. 1660",
                                      medium: "Oil on canvas", size: size, museum: "Rijksmuseum", city: "Amsterdam",
                                      objectNumber: "SK-A-2344")

    static var source: HungWork.Source { image.map { .image($0) } ?? .remote(nil) }

    static var viewerSource: ArtworkImageSource {
        ArtworkImageSource(title: "The Milkmaid", preview: url, fullSize: nil, searchID: nil,
                           byline: "Johannes Vermeer, c. 1660")
    }

    static var scaleWork: ScaleWork {
        ScaleWork(id: "onboarding/SK-A-2344", label: label, size: size, source: source)
    }

    /// The work at rest on a stage: hung large, as on its artwork page.
    static func hung(width: CGFloat) -> some View {
        HungWork(source: source, aspectRatio: size.aspectRatio, shadow: .regular)
            .frame(width: width, height: width / size.aspectRatio)
    }
}

// MARK: - Stages

/// The prototype's stage: 390 × 330 points, centered, with the floor's line 300 down.
@MainActor
private enum GestureStage {
    static let width: CGFloat = 390
    static let height: CGFloat = 330
    static let floorY: CGFloat = 300
    /// The Milkmaid at rest: 180 wide, 50 down, centered.
    static let restWidth: CGFloat = 180
    static let restOrigin = CGPoint(x: 105, y: 50)
    /// The visitor (170 cm = 240 points) and the Milkmaid at her true size beside them, hung at eye level.
    static let pointsPerCM: CGFloat = 240 / 170
    static let visitor = CGRect(x: 190, y: 60, width: 240 * 144 / 366, height: 240)
    static var trueSizeWidth: CGFloat { Milkmaid.size.widthCM * pointsPerCM }
    static var trueSizeOrigin: CGPoint {
        let height = Milkmaid.size.heightCM * pointsPerCM
        return CGPoint(x: 91, y: floorY - 150 * pointsPerCM - height / 2)
    }
}

/// The floor under the visitor, as in View at scale.
private struct StageFloor: View {
    var body: some View {
        VStack(spacing: 0) {
            Rectangle().fill(.floorLine).frame(height: 2)
            Rectangle().fill(.floor)
                .overlay {
                    Rectangle().fill(.floorDeep)
                        .mask(LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom))
                }
        }
        .frame(width: GestureStage.width + 400, height: GestureStage.height - GestureStage.floorY + 2)
        .offset(x: -200, y: GestureStage.floorY - 2)
    }
}

/// The demo's finger: a ring, full or filling.
private struct DemoRing: View {
    var progress: CGFloat = 1

    var body: some View {
        ZStack {
            Circle().stroke(.white.opacity(0.4), lineWidth: 3)
            Circle()
                .trim(from: 0, to: progress)
                .stroke(.white, style: StrokeStyle(lineWidth: 3, lineCap: .round))
                .rotationEffect(.degrees(-90))
        }
        .frame(width: 44, height: 44)
        .shadow(color: .black.opacity(0.45), radius: 2, y: 1)
        .allowsHitTesting(false)
    }
}

/// Step closer: tap the work for the full-screen viewer. Demo (5 s): a tap ripples, the work grows
/// to fill the stage, then settles back.
private struct TapStage: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var hasTried = false

    private struct Frame {
        var scale: CGFloat = 1
        var ring: Double = 0
        var ringScale: CGFloat = 0.6
    }

    var body: some View {
        // Trying it fades the demo out without rebuilding the work under the finger.
        let k: CGFloat = hasTried ? 0 : 1
        let height = GestureStage.restWidth / Milkmaid.size.aspectRatio
        ZStack(alignment: .topLeading) {
            Milkmaid.hung(width: GestureStage.restWidth)
                .opensArtworkViewer(Milkmaid.viewerSource, cornerRadius: 0)
                .keyframeAnimator(initialValue: Frame(), repeating: !reduceMotion) { work, frame in
                    // Grows about the point that keeps it centered and brings its top to the stage's.
                    work
                        .scaleEffect(1 + (frame.scale - 1) * k, anchor: UnitPoint(x: 0.5, y: GestureStage.restOrigin.y / 0.65 / height))
                        .overlay {
                            DemoRing().scaleEffect(frame.ringScale).opacity(frame.ring * k)
                        }
                } keyframes: { _ in
                    KeyframeTrack(\.scale) {
                        LinearKeyframe(1, duration: 1.3)
                        CubicKeyframe(1.65, duration: 0.9)
                        LinearKeyframe(1.65, duration: 1.6)
                        CubicKeyframe(1, duration: 0.9)
                        LinearKeyframe(1, duration: 0.3)
                    }
                    KeyframeTrack(\.ring) {
                        LinearKeyframe(0, duration: 0.9)
                        LinearKeyframe(1, duration: 0.2)
                        LinearKeyframe(0, duration: 0.5)
                        LinearKeyframe(0, duration: 3.4)
                    }
                    KeyframeTrack(\.ringScale) {
                        LinearKeyframe(0.6, duration: 0.9)
                        LinearKeyframe(1, duration: 0.2)
                        LinearKeyframe(1.4, duration: 0.5)
                        LinearKeyframe(1.4, duration: 3.4)
                    }
                }
                .offset(x: GestureStage.restOrigin.x, y: GestureStage.restOrigin.y)
        }
        .frame(width: GestureStage.width, height: GestureStage.height, alignment: .topLeading)
        .frame(maxWidth: .infinity)
        .simultaneousGesture(DragGesture(minimumDistance: 0).onChanged { _ in
            if !hasTried { withAnimation(.easeOut(duration: 0.25)) { hasTried = true } }
        })
    }
}

/// See its true size: press and hold for View at scale. Demo (7 s): a ring fills, the work settles
/// to its true size, the floor comes up and the visitor steps in beside it. The work, the floor and
/// the visitor run the one timeline side by side.
private struct HoldStage: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var hasTried = false

    private struct Work {
        var scale: CGFloat = 1
        var dx: CGFloat = 0
        var dy: CGFloat = 0
        var ring: Double = 0
        var progress: CGFloat = 0
    }

    private struct Visitor {
        var opacity: Double = 0
        var x: CGFloat = 24
    }

    var body: some View {
        let demo = !reduceMotion
        // Trying it fades the demo out without rebuilding the work under the finger.
        let k: CGFloat = hasTried ? 0 : 1
        let settled = GestureStage.trueSizeWidth / GestureStage.restWidth
        let to = CGSize(width: GestureStage.trueSizeOrigin.x - GestureStage.restOrigin.x,
                        height: GestureStage.trueSizeOrigin.y - GestureStage.restOrigin.y)
        ZStack(alignment: .topLeading) {
            StageFloor()
                .keyframeAnimator(initialValue: 0.0, repeating: demo) { floor, opacity in
                    floor.opacity(opacity * k)
                } keyframes: { _ in
                    LinearKeyframe(0, duration: 2.8)
                    CubicKeyframe(1, duration: 1.12)
                    LinearKeyframe(1, duration: 2.1)
                    CubicKeyframe(0, duration: 0.42)
                    LinearKeyframe(0, duration: 0.56)
                }
            VisitorShape()
                .fill(.figure)
                .frame(width: GestureStage.visitor.width, height: GestureStage.visitor.height)
                .keyframeAnimator(initialValue: Visitor(), repeating: demo) { visitor, frame in
                    visitor.offset(x: frame.x).opacity(frame.opacity * k)
                } keyframes: { _ in
                    KeyframeTrack(\.opacity) {
                        LinearKeyframe(0, duration: 3.78)
                        CubicKeyframe(1, duration: 0.98)
                        LinearKeyframe(1, duration: 1.26)
                        CubicKeyframe(0, duration: 0.35)
                        LinearKeyframe(0, duration: 0.63)
                    }
                    KeyframeTrack(\.x) {
                        LinearKeyframe(24, duration: 3.78)
                        CubicKeyframe(0, duration: 0.98)
                        LinearKeyframe(0, duration: 2.24)
                    }
                }
                .offset(x: GestureStage.visitor.minX, y: GestureStage.visitor.minY)
            Milkmaid.hung(width: GestureStage.restWidth)
                .opensViewAtScale(Milkmaid.scaleWork)
                .keyframeAnimator(initialValue: Work(), repeating: demo) { work, frame in
                    work
                        .overlay { DemoRing(progress: frame.progress).opacity(frame.ring * k) }
                        .scaleEffect(1 + (frame.scale - 1) * k, anchor: .topLeading)
                        .offset(x: frame.dx * k, y: frame.dy * k)
                } keyframes: { _ in
                    KeyframeTrack(\.scale) {
                        LinearKeyframe(1, duration: 0.98)
                        CubicKeyframe(0.97, duration: 0.21)
                        LinearKeyframe(0.97, duration: 1.33)
                        CubicKeyframe(settled, duration: 1.54)
                        LinearKeyframe(settled, duration: 1.96)
                        CubicKeyframe(1, duration: 0.77)
                        LinearKeyframe(1, duration: 0.21)
                    }
                    KeyframeTrack(\.dx) {
                        LinearKeyframe(0, duration: 0.98)
                        CubicKeyframe(3, duration: 0.21)
                        LinearKeyframe(3, duration: 1.33)
                        CubicKeyframe(to.width, duration: 1.54)
                        LinearKeyframe(to.width, duration: 1.96)
                        CubicKeyframe(0, duration: 0.77)
                        LinearKeyframe(0, duration: 0.21)
                    }
                    KeyframeTrack(\.dy) {
                        LinearKeyframe(0, duration: 0.98)
                        CubicKeyframe(3.3, duration: 0.21)
                        LinearKeyframe(3.3, duration: 1.33)
                        CubicKeyframe(to.height, duration: 1.54)
                        LinearKeyframe(to.height, duration: 1.96)
                        CubicKeyframe(0, duration: 0.77)
                        LinearKeyframe(0, duration: 0.21)
                    }
                    KeyframeTrack(\.ring) {
                        LinearKeyframe(0, duration: 0.84)
                        LinearKeyframe(1, duration: 0.21)
                        LinearKeyframe(1, duration: 1.47)
                        LinearKeyframe(0, duration: 0.35)
                        LinearKeyframe(0, duration: 4.13)
                    }
                    KeyframeTrack(\.progress) {
                        LinearKeyframe(0, duration: 1.05)
                        LinearKeyframe(1, duration: 1.47)
                        LinearKeyframe(1, duration: 4.48)
                    }
                }
                .offset(x: GestureStage.restOrigin.x, y: GestureStage.restOrigin.y)
        }
        .frame(width: GestureStage.width, height: GestureStage.height, alignment: .topLeading)
        .frame(maxWidth: .infinity)
        .simultaneousGesture(DragGesture(minimumDistance: 0).onChanged { _ in
            if !hasTried { withAnimation(.easeOut(duration: 0.25)) { hasTried = true } }
        })
    }
}

/// Zoom in: The Milkmaid at her true size beside the visitor; pinch to zoom in around your fingers
/// (it springs back when you let go). Demo (6 s): two fingertips spread over the work and the wall
/// zooms in 2.6 times, then settles back.
private struct PinchStage: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var hasTried = false
    /// The pinch under way (back to 1, springing, when it ends), around where it started.
    @GestureState(resetTransaction: Transaction(animation: .snappy)) private var pinch: CGFloat = 1
    @State private var pinchAnchor = UnitPoint.center

    private struct Frame {
        var zoom: CGFloat = 1
        var touch: Double = 0
        var spread: CGFloat = 16
    }

    var body: some View {
        // Trying it fades the demo out without rebuilding the wall under the fingers.
        let k: CGFloat = hasTried ? 0 : 1
        let workWidth = GestureStage.trueSizeWidth
        let origin = GestureStage.trueSizeOrigin
        let center = CGPoint(x: origin.x + workWidth / 2,
                             y: origin.y + workWidth / Milkmaid.size.aspectRatio / 2)
        let demoAnchor = UnitPoint(x: center.x / GestureStage.width, y: center.y / GestureStage.height)
        Color.clear
            .keyframeAnimator(initialValue: Frame(), repeating: !reduceMotion) { canvas, frame in
                ZStack(alignment: .topLeading) {
                    canvas
                    // The wall: floor, work and visitor, zoomed as one.
                    ZStack(alignment: .topLeading) {
                        Color.clear
                        StageFloor()
                        VisitorShape()
                            .fill(.figure)
                            .frame(width: GestureStage.visitor.width, height: GestureStage.visitor.height)
                            .offset(x: GestureStage.visitor.minX, y: GestureStage.visitor.minY)
                        Milkmaid.hung(width: workWidth)
                            .offset(x: origin.x, y: origin.y)
                    }
                    .frame(width: GestureStage.width, height: GestureStage.height, alignment: .topLeading)
                    .scaleEffect(1 + (frame.zoom - 1) * k, anchor: demoAnchor)
                    .scaleEffect(pinch, anchor: pinchAnchor)
                    // The demo's fingertips.
                    ForEach([-1.0, 1.0], id: \.self) { side in
                        Circle()
                            .fill(.white.opacity(0.78))
                            .overlay { Circle().strokeBorder(.black.opacity(0.08), lineWidth: 1) }
                            .shadow(color: .black.opacity(0.35), radius: 3, y: 1)
                            .frame(width: 30, height: 30)
                            .offset(x: center.x - 15 + side * frame.spread, y: center.y - 15 - side * frame.spread)
                            .opacity(frame.touch * k)
                            .allowsHitTesting(false)
                    }
                }
            } keyframes: { _ in
                KeyframeTrack(\.zoom) {
                    LinearKeyframe(1, duration: 1.32)
                    CubicKeyframe(2.6, duration: 1.98)
                    LinearKeyframe(2.6, duration: 1.5)
                    CubicKeyframe(1, duration: 0.9)
                    LinearKeyframe(1, duration: 0.3)
                }
                KeyframeTrack(\.touch) {
                    LinearKeyframe(0, duration: 0.84)
                    LinearKeyframe(1, duration: 0.36)
                    LinearKeyframe(1, duration: 2.1)
                    LinearKeyframe(0, duration: 0.42)
                    LinearKeyframe(0, duration: 2.28)
                }
                KeyframeTrack(\.spread) {
                    LinearKeyframe(16, duration: 1.2)
                    CubicKeyframe(80, duration: 2.1)
                    LinearKeyframe(80, duration: 2.7)
                }
            }
            .frame(width: GestureStage.width, height: GestureStage.height, alignment: .topLeading)
            .contentShape(Rectangle())
            .gesture(
                MagnifyGesture()
                    .updating($pinch) { value, pinch, _ in pinch = min(max(value.magnification, 1), 4) }
                    .onChanged { value in
                        if !hasTried { withAnimation(.easeOut(duration: 0.25)) { hasTried = true } }
                        pinchAnchor = UnitPoint(x: value.startLocation.x / GestureStage.width,
                                                y: value.startLocation.y / GestureStage.height)
                    }
            )
            .frame(maxWidth: .infinity)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("The Milkmaid by Johannes Vermeer, at its true size beside a visitor")
    }
}
