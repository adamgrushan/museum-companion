import SwiftUI

// The visitor: the silhouette from the app icon, standing in front of the art. It appears at most
// once per screen, as a sign (BRIEF.md, "The visitor"): an empty room, the default profile picture,
// and View at scale, the one place it moves: it walks along a wall of works.

/// The visitor's silhouette, from the kit's 144 × 366 drawing. Fill it with `.figure`.
struct VisitorShape: Shape {
    /// Width over height when standing.
    static let aspectRatio: CGFloat = 144 / 366

    /// Walking: how far apart the legs are, from 0 (standing) to 1 (mid-stride).
    var stride: CGFloat = 0
    /// Walking: leaning into the walk, from -1 (to the left) to 1 (to the right).
    var lean: CGFloat = 0

    /// Mid-stride, each leg swings this far out from the hip; leaning, the body tips this far.
    private static let strideAngle = Angle.degrees(16)
    private static let leanAngle = Angle.degrees(3)

    func path(in rect: CGRect) -> Path {
        // The drawing's own units: x from -72 to 72, y from 0 to 366.
        let angle = Self.strideAngle.radians * min(max(stride, 0), 1)
        // The legs swing from the hip, 250 down, and the body comes down to keep the feet on the floor:
        // each foot is a half circle of radius 14 whose center is 99 below the hip.
        let drop = 99 * (1 - cos(angle))
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x, y: y + drop) }
        func box(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect {
            CGRect(origin: p(x, y), size: CGSize(width: w, height: h))
        }
        /// A leg whose left edge is at `x`, its foot swinging out to `side` (-1 left, 1 right).
        func leg(_ x: CGFloat, side: CGFloat) -> Path {
            let hip = p(x + 14, 250)
            let swing = CGAffineTransform(translationX: hip.x, y: hip.y).rotated(by: -side * angle)
                .translatedBy(x: -hip.x, y: -hip.y)
            return Path(roundedRect: box(x, 250, 28, 113), cornerSize: CGSize(width: 14, height: 14)).applying(swing)
        }

        var coat = Path()
        coat.move(to: p(-50, 90))
        coat.addCurve(to: p(-30, 75), control1: p(-50, 80), control2: p(-42, 76))
        coat.addQuadCurve(to: p(30, 75), control: p(0, 71))
        coat.addCurve(to: p(52, 90), control1: p(42, 76), control2: p(52, 80))
        coat.addLine(to: p(67, 262))
        coat.addQuadCurve(to: p(58, 271), control: p(68, 270))
        coat.addQuadCurve(to: p(-58, 271), control: p(0, 280))
        coat.addQuadCurve(to: p(-67, 262), control: p(-68, 270))
        coat.closeSubpath()
        // The parts overlap (head and neck, coat and legs): joined, so no overlap cancels out.
        let figure = Path(ellipseIn: box(-36, 0, 72, 72))
            .union(Path(box(-12, 60, 24, 24)))
            .union(coat)
            .union(leg(-32, side: -1))
            .union(leg(4, side: 1))
        // Leaning tips everything over the feet, 363 down; then to the frame.
        let tip = tan(Self.leanAngle.radians * min(max(lean, -1), 1))
        let sx = rect.width / 144, sy = rect.height / 366
        return figure
            .applying(CGAffineTransform(a: 1, b: 0, c: -tip, d: 1, tx: tip * 363, ty: 0))
            .applying(CGAffineTransform(a: sx, b: 0, c: 0, d: sy, tx: rect.minX + 72 * sx, ty: rect.minY))
    }
}

/// The profile picture for someone without a photo: the visitor's head and shoulders on the floor color.
struct VisitorAvatar: View {
    var size: CGFloat = 40

    var body: some View {
        // The kit's 80 × 80 drawing: the visitor at x 0.7, y 16, 78.6 wide and 200 tall, cut off by the circle.
        let unit = size / 80
        Circle()
            .fill(.floor)
            .overlay(alignment: .topLeading) {
                VisitorShape()
                    .fill(.figure)
                    .frame(width: 78.6 * unit, height: 200 * unit)
                    .offset(x: 0.7 * unit, y: 16 * unit)
            }
            .clipShape(Circle())
            .frame(width: size, height: size)
            .accessibilityHidden(true)
    }
}

/// The visitor in front of an empty wall: a nail and a dashed outline where a work will hang.
struct EmptyWall: View {
    var width: CGFloat = 260

    var body: some View {
        // The kit's 300 × 250 drawing.
        Canvas { context, size in
            let unit = size.width / 300
            context.scaleBy(x: unit, y: unit)
            context.fill(Path(CGRect(x: 0, y: 196, width: 300, height: 54)), with: .style(.floor))
            context.fill(Path(CGRect(x: 0, y: 195, width: 300, height: 2)), with: .style(.floorLine))
            context.stroke(Path(CGRect(x: 88, y: 38, width: 96, height: 118)), with: .style(.graphite),
                           style: StrokeStyle(lineWidth: 1.2, dash: [4, 5]))
            context.fill(Path(ellipseIn: CGRect(x: 136 - 2.6, y: 30 - 2.6, width: 5.2, height: 5.2)), with: .style(.graphite))
            context.fill(VisitorShape().path(in: CGRect(x: 170.4, y: 98, width: 51.1, height: 130)), with: .style(.figure))
        }
        .frame(width: width, height: width * 250 / 300)
        .accessibilityHidden(true)
    }
}

/// An empty room: the visitor before an empty wall, one ink line, one graphite line and at most
/// one text button. "No liked works yet." / "Tap Like on a work to hang it here."
struct EmptyRoom<Action: View>: View {
    let title: String
    let message: String
    @ViewBuilder var action: () -> Action

    var body: some View {
        VStack(spacing: 0) {
            EmptyWall()
                .padding(.bottom, 24)
            Text(title)
                .font(.galleryHeadline)
                .foregroundStyle(.ink)
            Text(message)
                .font(.newsreader(15, relativeTo: .subheadline))
                .foregroundStyle(.graphite)
                .padding(.top, 4)
            action()
                .buttonStyle(.inkText)
                .padding(.top, 16)
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .padding(.horizontal, 24)
    }
}

extension EmptyRoom where Action == EmptyView {
    init(title: String, message: String) {
        self.init(title: title, message: message) { EmptyView() }
    }
}

/// Loading: the spinner and one graphite line, "Loading art…".
struct LoadingMessage: View {
    var text = "Loading art…"

    var body: some View {
        VStack(spacing: 12) {
            GallerySpinner()
            Text(text)
                .font(.galleryBody)
                .foregroundStyle(.graphite)
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .combine)
    }
}

/// An error: one ink line saying what went wrong, one graphite line saying what to do, and Try Again.
struct ErrorMessage: View {
    let title: String
    let message: String
    var retry: (() -> Void)?

    var body: some View {
        VStack(spacing: 0) {
            Text(title)
                .font(.galleryHeadline)
                .foregroundStyle(.ink)
            Text(message)
                .font(.galleryBody)
                .foregroundStyle(.graphite)
                .padding(.top, 4)
            if let retry {
                Button("Try Again", action: retry)
                    .buttonStyle(.inkText)
                    .padding(.top, 16)
            }
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .padding(.horizontal, 24)
    }
}

/// The kit's spinner: an ink arc turning on a hairline ring.
struct GallerySpinner: View {
    var size: CGFloat = 20
    /// The arc's color: ink, or the wall's on a solid ink button.
    var color = GalleryColor(token: .ink)
    @State private var turning = false

    var body: some View {
        ZStack {
            Circle().stroke(.hairline, lineWidth: 2)
            Circle()
                .trim(from: 0, to: 0.25)
                .stroke(color, style: StrokeStyle(lineWidth: 2, lineCap: .round))
                .rotationEffect(.degrees(turning ? 270 : -90))
        }
        .frame(width: size - 2, height: size - 2)
        .frame(width: size, height: size)
        .onAppear {
            withAnimation(.linear(duration: 0.9).repeatForever(autoreverses: false)) { turning = true }
        }
        .accessibilityLabel("Loading")
    }
}

/// A download's progress: an ink arc filling a hairline ring. `progress` from 0 to 1.
struct ProgressRing: View {
    let progress: Double
    var size: CGFloat = 22

    var body: some View {
        ZStack {
            Circle().stroke(.hairline, lineWidth: 2.5)
            Circle()
                .trim(from: 0, to: min(max(progress, 0), 1))
                .stroke(.ink, style: StrokeStyle(lineWidth: 2.5))
                .rotationEffect(.degrees(-90))
        }
        .frame(width: size - 2.5, height: size - 2.5)
        .frame(width: size, height: size)
        .accessibilityElement()
        .accessibilityLabel("Downloading")
        .accessibilityValue(Text(progress, format: .percent.precision(.fractionLength(0))))
    }
}
