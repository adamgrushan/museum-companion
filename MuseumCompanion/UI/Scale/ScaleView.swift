import SwiftUI

/// A work with a known size, for View at scale.
struct ScaleWork: Identifiable {
    let id: String
    let label: TombstoneLabel
    let size: TombstoneLabel.Size
    let source: HungWork.Source
    var collectedOn: Date?
    var isLiked = false
    /// Under the label in Activity: "@jonas collected *The Night Watch* at the Rijksmuseum ●", and the day.
    var note: Text?
    var noteDetail: String?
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
///
/// Without `onClose` it's part of a screen (Activity with Scale on): no Close or title of its own,
/// no arrival, and a floor that reaches under the tab bar with room for each work's note.
struct ScaleView: View {
    /// The section's name ("Top 5"), at the top; nil for one work.
    var title: String?
    let works: [ScaleWork]
    var startID: String?
    /// Where the work was on its page, in screen coordinates: it settles from there to its true size.
    var from: CGRect?
    /// Nil inside a screen, which has its own way back (Activity's Proportions).
    var onClose: (() -> Void)?

    @State private var current: String?
    /// How far you've zoomed in, and where the zoomed scene's top left corner is on screen.
    @State private var zoom: CGFloat = 1
    @State private var pan: CGSize = .zero
    @GestureState private var pinch = Pinch()
    @GestureState private var drag: CGSize = .zero
    /// The work has settled from its page to its true size (at once inside a screen).
    @State private var hasArrived = false
    @Namespace private var walk

    private var isInScreen: Bool { onClose == nil }
    private var hasSettled: Bool { isInScreen || hasArrived }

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
    /// Inside a screen, above the tab bar: the label and the note under it.
    private static let floorHeightWithNotes: CGFloat = 216

    var body: some View {
        GeometryReader { proxy in
            let screen = proxy.size
            let floorHeight = isInScreen ? Self.floorHeightWithNotes : Self.floorHeight
            let floorY = screen.height - floorHeight
            let scale = baseScale(screen: screen, floorY: floorY)
            let shown = framing(in: screen, pinch: pinch, drag: drag)
            ZStack(alignment: .topLeading) {
                Rectangle().fill(.wall)
                    .opacity(hasSettled ? 1 : 0)
                // The scene zooms as a whole, the visitor along with the art, around your fingers.
                ZStack(alignment: .topLeading) {
                    // Inside a screen, the floor runs on under the tab bar.
                    floor(floorY: floorY, width: screen.width, height: floorHeight + (isInScreen ? 400 : 0))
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
                if !isInScreen {
                    topBar
                        .padding(.top, proxy.safeAreaInsets.top + 8)
                        .opacity(hasSettled ? 1 : 0)
                }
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
        // Full screen it covers everything; inside a screen it keeps clear of the tab bar.
        .ignoresSafeArea(edges: isInScreen ? [] : .all)
        .statusBarHidden(!isInScreen)
        .onTapGesture(count: 2) {
            withAnimation(.snappy) {
                zoom = 1
                pan = .zero
            }
        }
        .onAppear {
            current = current ?? startID ?? works.first?.id
            withAnimation(.spring(duration: 0.6, bounce: 0.1)) { hasArrived = true }
        }
        .accessibilityAction(.escape, close)
    }

    // MARK: Scale

    /// Points per centimeter: the visitor at the prototype's size (2.5 on an 844 pt screen), unless a
    /// work needs more room, up or across. Inside a screen there's no Close bar to leave room for.
    private func baseScale(screen: CGSize, floorY: CGFloat) -> CGFloat {
        let visitorFit = (floorY - (isInScreen ? 96 : 238)) / Self.visitorHeight
        let tallest = works.map { Self.bottom(of: $0.size) + $0.size.heightCM }.max() ?? Self.visitorHeight
        let widest = works.map(\.size.widthCM).max() ?? 0
        let heightFit = (floorY - (isInScreen ? 28 : 120)) / tallest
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

    /// Works evenly spaced along the wall, each followed by the gap the visitor stands in. Each stop
    /// centers the work and the visitor beside it on screen (a work too wide for that starts 24 points
    /// in), as in the prototype; scrolling stops only there.
    private func wall(scale: CGFloat, screen: CGSize, floorY: CGFloat) -> some View {
        let visitor = CGSize(width: Self.visitorWidth * scale, height: Self.visitorHeight * scale)
        let gap = visitor.width + 48
        let widths: [CGFloat] = works.map { CGFloat($0.size.widthCM) * scale }
        let starts = widths.indices.map { index in widths[..<index].reduce(0) { $0 + $1 + gap } }
        // Where each work's left edge sits on screen when you stop at it.
        let lefts = widths.map { max((screen.width - ($0 + 24 + visitor.width)) / 2, 24) }
        let leading = lefts.first ?? 24
        let trailing = max(screen.width - (lefts.last ?? 24) - ((widths.last ?? 0) + gap), 0)
        let stops = widths.indices.map { leading + starts[$0] - lefts[$0] }
        let currentIndex = works.firstIndex { $0.id == current } ?? 0
        return ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: 0) {
                Color.clear.frame(width: leading, height: 1)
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
                }
                Color.clear.frame(width: trailing, height: 1)
            }
        }
        .scrollIndicators(.hidden)
        .scrollDisabled(zoom > 1)
        .scrollTargetBehavior(WallStops(stops: stops, from: currentIndex))
        // The work in front of you is the one whose stop is nearest.
        .onScrollGeometryChange(for: Int.self) { geometry in
            let offset = geometry.contentOffset.x + geometry.contentInsets.leading
            return stops.indices.min { abs(stops[$0] - offset) < abs(stops[$1] - offset) } ?? 0
        } action: { _, index in
            if works.indices.contains(index) { current = works[index].id }
        }
        .frame(height: floorY)
        .animation(.easeInOut(duration: 0.5), value: current)
    }

    // MARK: Floor, label, top

    private func floor(floorY: CGFloat, width: CGFloat, height: CGFloat) -> some View {
        VStack(spacing: 0) {
            Rectangle().fill(.floorLine).frame(height: 2)
            Rectangle().fill(.floor)
                .overlay {
                    Rectangle().fill(.floorDeep)
                        .mask(LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom))
                }
        }
        .frame(width: width, height: height + 2)
        .offset(y: floorY - 2)
    }

    @ViewBuilder private var label: some View {
        if let work = works.first(where: { $0.id == current }) ?? works.first {
            VStack(alignment: .leading, spacing: 14) {
                Tombstone(label: work.label, collectedOn: work.collectedOn, isLiked: work.isLiked)
                if let note = work.note {
                    VStack(alignment: .leading, spacing: 4) {
                        note
                            .font(.galleryBody)
                            .fixedSize(horizontal: false, vertical: true)
                        if let detail = work.noteDetail {
                            Text(detail)
                                .font(.detail)
                                .foregroundStyle(.graphite)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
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
        guard let onClose else { return }
        withAnimation(.spring(duration: 0.45, bounce: 0)) {
            hasArrived = false
            zoom = 1
            pan = .zero
        }
        Task {
            try? await Task.sleep(for: .milliseconds(450))
            onClose()
        }
    }
}

/// View at scale's wall stops only where a work and the visitor are centered (`stops`, content
/// offsets): at the one nearest where a swipe would end, and at least one along for a short swipe.
private struct WallStops: ScrollTargetBehavior {
    let stops: [CGFloat]
    /// The stop you're at.
    let from: Int

    func updateTarget(_ target: inout ScrollTarget, context: TargetContext) {
        guard !stops.isEmpty else { return }
        let x = target.rect.minX
        var index = stops.indices.min { abs(stops[$0] - x) < abs(stops[$1] - x) } ?? 0
        if index == from, stops.indices.contains(from), abs(x - stops[from]) > 12 {
            index = min(max(from + (x > stops[from] ? 1 : -1), 0), stops.count - 1)
        }
        target.rect.origin.x = stops[index]
    }
}
