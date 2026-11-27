import SwiftUI

/// A work with a known size, for View at scale.
struct ScaleWork: Identifiable {
    let id: String
    let label: TombstoneLabel
    let size: TombstoneLabel.Size
    let source: HungWork.Source
    var collectedOn: Date?
    var isLiked = false
}

/// View at scale (docs/design/prototypes, groups 1 and 3): works at their true size on the wall
/// beside a visitor 170 cm tall, on one scale for the whole view, fitted so the tallest and widest
/// of them fit beside the visitor (a small work is fitted to the visitor, The Night Watch to
/// itself). Works hang centered at eye level, 150 cm up. The full label of the work in front of you
/// sits on the floor. Pinch to zoom in around your fingers (the visitor scales along), drag to look
/// around, double-tap to go back (and walk the wall again).
///
/// With several works (Top 5, Collection, Liked) it's a wall you swipe sideways, snapping to each
/// work; the visitor walks to the gap beside it, behind the art, and the label changes to match.
struct ScaleView: View {
    /// The section's name ("Top 5"), at the top; nil for one work.
    var title: String?
    let works: [ScaleWork]
    var startID: String?
    /// Where the work was on its page, in screen coordinates: it settles from there to its true size.
    var from: CGRect?
    let onClose: () -> Void

    @State private var current: String?
    /// How far you've zoomed in, and where the zoomed scene's top left corner is on screen.
    @State private var zoom: CGFloat = 1
    @State private var pan: CGSize = .zero
    @GestureState private var pinch = Pinch()
    @GestureState private var drag: CGSize = .zero
    @State private var hasSettled = false
    @Namespace private var walk

    /// A pinch under way: how far, around the point between the fingers where it started.
    private struct Pinch {
        var magnification: CGFloat = 1
        var focus: CGPoint = .zero
    }

    /// The scene's scale and where its top left corner is.
    private struct Framing {
        var scale: CGFloat
        var offset: CGSize
    }

    private static let maxZoom: CGFloat = 8

    /// The visitor, in centimeters, and how far below the floor's edge the label starts.
    private static let visitorHeight: CGFloat = 170
    private static let visitorWidth: CGFloat = 170 * 144 / 366
    /// Above the floor: where a work's center hangs, and the lowest its bottom edge goes.
    private static let eyeLevel: CGFloat = 150
    private static let lowestBottom: CGFloat = 60
    private static let floorHeight: CGFloat = 181

    var body: some View {
        GeometryReader { proxy in
            let screen = proxy.size
            let floorY = screen.height - Self.floorHeight
            let scale = baseScale(screen: screen, floorY: floorY)
            let shown = framing(in: screen, pinch: pinch, drag: drag)
            ZStack(alignment: .topLeading) {
                Rectangle().fill(.wall)
                    .opacity(hasSettled ? 1 : 0)
                // The scene zooms as a whole, the visitor along with the art, around your fingers.
                ZStack(alignment: .topLeading) {
                    floor(floorY: floorY, width: screen.width)
                        .opacity(hasSettled ? 1 : 0)
                    if works.count == 1, let work = works.first {
                        single(work, scale: scale, screen: screen, floorY: floorY)
                    } else {
                        wall(scale: scale, screen: screen, floorY: floorY)
                    }
                }
                .frame(width: screen.width, height: screen.height, alignment: .topLeading)
                .scaleEffect(shown.scale, anchor: .topLeading)
                .offset(shown.offset)
                // Zoomed in, you're looking at the art: the label steps aside until you go back.
                label
                    .padding(.horizontal, 24)
                    .offset(y: floorY + 16)
                    .opacity(hasSettled && shown.scale < 1.02 ? 1 : 0)
                    .animation(.easeOut(duration: 0.2), value: shown.scale < 1.02)
                topBar
                    .padding(.top, proxy.safeAreaInsets.top + 8)
                    .opacity(hasSettled ? 1 : 0)
            }
            .simultaneousGesture(
                MagnifyGesture()
                    .updating($pinch) { value, pinch, _ in
                        pinch = Pinch(magnification: value.magnification, focus: value.startLocation)
                    }
                    .onEnded { value in
                        let pinch = Pinch(magnification: value.magnification, focus: value.startLocation)
                        settle(on: framing(in: screen, pinch: pinch, drag: .zero))
                    }
            )
            // Zoomed in, drag to look around (a wall of works stays put until you go back).
            .simultaneousGesture(
                DragGesture(minimumDistance: 8)
                    .updating($drag) { value, drag, _ in drag = value.translation }
                    .onEnded { value in
                        settle(on: framing(in: screen, pinch: Pinch(), drag: value.translation))
                    },
                including: zoom > 1 ? .all : .subviews
            )
        }
        .ignoresSafeArea()
        .statusBarHidden()
        .onTapGesture(count: 2) {
            withAnimation(.snappy) {
                zoom = 1
                pan = .zero
            }
        }
        .onAppear {
            current = startID ?? works.first?.id
            withAnimation(.spring(duration: 0.6, bounce: 0.1)) { hasSettled = true }
        }
        .accessibilityAction(.escape, close)
    }

    // MARK: Scale

    /// Points per centimeter: the visitor at the prototype's size (2.5 on an 844 pt screen), unless a
    /// work needs more room, up or across.
    private func baseScale(screen: CGSize, floorY: CGFloat) -> CGFloat {
        let visitorFit = (floorY - 238) / Self.visitorHeight
        let tallest = works.map { Self.bottom(of: $0.size) + $0.size.heightCM }.max() ?? Self.visitorHeight
        let widest = works.map(\.size.widthCM).max() ?? 0
        let heightFit = (floorY - 120) / tallest
        let widthFit = (screen.width - 48 - 24 - 24) / (widest + Self.visitorWidth)
        return max(min(visitorFit, heightFit, widthFit), 0.05)
    }

    /// The zoom so far, with a pinch under way scaling around the point where it started and a drag
    /// moving it, kept between 1× and 8× and so the scene always fills the screen.
    private func framing(in screen: CGSize, pinch: Pinch, drag: CGSize) -> Framing {
        let scale = min(max(zoom * pinch.magnification, 1), Self.maxZoom)
        let pinched = scale / zoom
        let x = (pan.width - pinch.focus.x) * pinched + pinch.focus.x + drag.width
        let y = (pan.height - pinch.focus.y) * pinched + pinch.focus.y + drag.height
        return Framing(scale: scale,
                       offset: CGSize(width: min(max(x, screen.width * (1 - scale)), 0),
                                      height: min(max(y, screen.height * (1 - scale)), 0)))
    }

    /// Keeps where a pinch or drag left the scene.
    private func settle(on framing: Framing) {
        withAnimation(.snappy(duration: 0.25)) {
            zoom = framing.scale
            pan = framing.offset
        }
    }

    /// How high the work's bottom edge hangs, in centimeters: centered at eye level, never below 60 cm.
    private static func bottom(of size: TombstoneLabel.Size) -> CGFloat {
        max(eyeLevel - size.heightCM / 2, lowestBottom)
    }

    // MARK: One work

    private func single(_ work: ScaleWork, scale: CGFloat, screen: CGSize, floorY: CGFloat) -> some View {
        let width = work.size.widthCM * scale, height = work.size.heightCM * scale
        let visitor = CGSize(width: Self.visitorWidth * scale, height: Self.visitorHeight * scale)
        let groupWidth = width + 24 + visitor.width
        let left = (screen.width - groupWidth) / 2
        let target = CGRect(x: left, y: floorY - (Self.bottom(of: work.size) * scale) - height, width: width, height: height)
        let frame = hasSettled ? target : (from ?? target)
        return ZStack(alignment: .topLeading) {
            VisitorShape()
                .fill(.figure)
                .frame(width: visitor.width, height: visitor.height)
                .offset(x: left + width + 24 + (hasSettled ? 0 : 24), y: floorY - visitor.height)
                .opacity(hasSettled ? 1 : 0)
            HungWork(source: work.source, aspectRatio: work.size.aspectRatio)
                .frame(width: frame.width, height: frame.height)
                .offset(x: frame.minX, y: frame.minY)
        }
    }

    // MARK: A wall of works

    private func wall(scale: CGFloat, screen: CGSize, floorY: CGFloat) -> some View {
        let visitor = CGSize(width: Self.visitorWidth * scale, height: Self.visitorHeight * scale)
        let gap = visitor.width + 48
        return ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: 0) {
                ForEach(works) { work in
                    let width = work.size.widthCM * scale, height = work.size.heightCM * scale
                    ZStack(alignment: .topLeading) {
                        Color.clear
                            .frame(width: width + gap, height: floorY)
                        if work.id == current {
                            // The visitor stands in the gap beside the work in front of you, and walks
                            // to the next one behind the art.
                            VisitorShape()
                                .fill(.figure)
                                .matchedGeometryEffect(id: "visitor", in: walk)
                                .frame(width: visitor.width, height: visitor.height)
                                .offset(x: width + 24, y: floorY - visitor.height)
                        }
                        HungWork(source: work.source, aspectRatio: work.size.aspectRatio)
                            .frame(width: width, height: height)
                            .offset(y: floorY - Self.bottom(of: work.size) * scale - height)
                            .zIndex(1)
                            .accessibilityLabel(work.label.title)
                    }
                    .id(work.id)
                }
            }
            .scrollTargetLayout()
        }
        .scrollIndicators(.hidden)
        .scrollDisabled(zoom > 1)
        .scrollTargetBehavior(.viewAligned)
        .scrollPosition(id: $current, anchor: .leading)
        .contentMargins(.leading, 48, for: .scrollContent)
        .contentMargins(.trailing, max(screen.width - 48 - gap, 0), for: .scrollContent)
        .frame(height: floorY)
        .animation(.easeInOut(duration: 0.5), value: current)
    }

    // MARK: Floor, label, top

    private func floor(floorY: CGFloat, width: CGFloat) -> some View {
        VStack(spacing: 0) {
            Rectangle().fill(.floorLine).frame(height: 2)
            Rectangle().fill(.floor)
                .overlay {
                    Rectangle().fill(.floorDeep)
                        .mask(LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom))
                }
        }
        .frame(width: width, height: Self.floorHeight + 2)
        .offset(y: floorY - 2)
    }

    @ViewBuilder private var label: some View {
        if let work = works.first(where: { $0.id == current }) ?? works.first {
            Tombstone(label: work.label, collectedOn: work.collectedOn, isLiked: work.isLiked)
                .id(work.id)
                .transition(.opacity)
                .animation(.easeInOut(duration: 0.25), value: current)
        }
    }

    private var topBar: some View {
        HStack(spacing: 12) {
            Button("Close", systemImage: "xmark", action: close)
                .labelStyle(.iconOnly)
                .font(.body.weight(.semibold))
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .controlSize(.large)
            if let title {
                Text(title)
                    .font(.galleryHeadline)
                    .frame(maxWidth: .infinity)
                    .padding(.trailing, 56)
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 16)
    }

    /// Plays the arrival backwards, then closes.
    private func close() {
        withAnimation(.spring(duration: 0.45, bounce: 0)) {
            hasSettled = false
            zoom = 1
            pan = .zero
        }
        Task {
            try? await Task.sleep(for: .milliseconds(450))
            onClose()
        }
    }
}
