import SwiftUI

/// A work with a known size, for View at scale.
struct ScaleWork: Identifiable {
    let id: String
    let label: TombstoneLabel
    let size: TombstoneLabel.Size
    let source: HungWork.Source
    /// `Artwork.id`, for the work's high-res copy when you're looking at it (`HiResImages`).
    var artworkID: String?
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
/// sits on the floor. Pinch to zoom in around your fingers and move them to look around, as in Photos
/// (the visitor scales along); zoomed in, drag or flick to look around, and double-tap to go back (and
/// walk the wall again). See `ScaleZoom`.
///
/// With several works (Top 5, Collection, Liked) it's a wall you swipe sideways, snapping to each
/// work; the visitor walks to the gap beside it, in front of the art, and the label changes to match.
/// Each work flies from its place in the room to the wall, and back on Close (`fromRoom`).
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
    /// A wall of works: where each was in its room's section, by ID, in screen coordinates
    /// (`ScaleSection`). Each settles from there to the wall, and goes back on Close; one without a
    /// place fades in and out with the wall.
    var fromRoom: [String: CGRect] = [:]
    /// Nil inside a screen, which has its own way back (Activity's Proportions).
    var onClose: (() -> Void)?

    @State private var current: String?
    /// The work the visitor stands beside on a wall of works, following `current` at a walk, and
    /// which way it's walking (-1 left, 1 right).
    @State private var visitorAt: String?
    @State private var heading: CGFloat = 1
    /// Where a wall of works is scrolled to, for `WallStops`.
    @State private var wallScroll = WallScroll()
    /// How far you've zoomed in, and where the zoomed scene's top left corner is on screen.
    @State private var zoom = ScaleZoom()
    /// The work has settled from its page to its true size (at once inside a screen).
    @State private var hasArrived = false
    /// The works have finished arriving: only then does the one in front of you on a wall sharpen
    /// (`HungWork`'s high-res copy), which would otherwise fade in on its own mid-flight.
    @State private var hasLanded = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var isInScreen: Bool { onClose == nil }
    private var hasSettled: Bool { isInScreen || hasArrived }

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
            ZStack(alignment: .topLeading) {
                Rectangle().fill(.wall)
                    .opacity(hasSettled ? 1 : 0)
                    .transaction(value: hasSettled, scenery(follows: false))
                // The scene zooms as a whole, the visitor along with the art, around your fingers.
                ZStack(alignment: .topLeading) {
                    // Inside a screen, the floor runs on under the tab bar.
                    floor(floorY: floorY, width: screen.width, height: floorHeight + (isInScreen ? 400 : 0))
                        .opacity(hasSettled ? 1 : 0)
                        .transaction(value: hasSettled, scenery(follows: true))
                    if works.count == 1, let work = works.first {
                        single(work, scale: scale, screen: screen, floorY: floorY)
                    } else {
                        wall(scale: scale, screen: screen, floorY: floorY)
                    }
                }
                .frame(width: screen.width, height: screen.height, alignment: .topLeading)
                .scaleEffect(zoom.scale, anchor: .topLeading)
                .offset(zoom.offset)
                // Zoomed in, you're looking at the art: the label steps aside until you go back.
                label
                    .padding(.horizontal, 24)
                    .offset(y: floorY + 16)
                    .opacity(hasSettled && zoom.scale < 1.02 ? 1 : 0)
                    .animation(.easeOut(duration: 0.2), value: zoom.scale < 1.02)
                    .transaction(value: hasSettled, scenery(follows: true))
            }
            // Pinch and drag as in Photos; zoomed in, a wall of works stays put until you go back.
            .gesture(ScalePinch(zoom: zoom, bounds: screen))
            .gesture(ScaleDrag(zoom: zoom, bounds: screen))
        }
        // Full screen it covers everything; inside a screen it keeps clear of the tab bar.
        .ignoresSafeArea(edges: isInScreen ? [] : .all)
        // Outside the scene, so it keeps to the safe area: below the Dynamic Island, clear of the
        // screen's rounded corners, where the full-screen viewer's ✕ is.
        .overlay(alignment: .top) {
            if !isInScreen {
                topBar
                    .padding(.top, 8)
                    .opacity(hasSettled ? 1 : 0)
                    .transaction(value: hasSettled, scenery(follows: true))
            }
        }
        .statusBarHidden(!isInScreen)
        .onTapGesture(count: 2) {
            withAnimation(.snappy) { zoom.reset() }
        }
        .onAppear {
            current = current ?? startID ?? works.first?.id
            withAnimation(.spring(duration: 0.6, bounce: 0.1)) { hasArrived = true } completion: { hasLanded = true }
        }
        .accessibilityAction(.escape, close)
    }

    // MARK: Scale

    /// How a wall of works' scenery comes and goes around the works, which travel to and from the
    /// room (`fromRoom`). Closing, all of it is gone in a moment and the works travel back over the
    /// room on their own; arriving, the wall comes up as they travel, and what `follows` (the floor,
    /// the visitor, the label and the top bar) once they're there. One work keeps the arrival's pace.
    private func scenery(follows: Bool) -> (inout Transaction) -> Void {
        let isWall = works.count > 1, settled = hasSettled
        return { transaction in
            guard isWall else { return }
            transaction.animation = !settled ? .easeOut(duration: 0.15)
                : follows ? .easeInOut(duration: 0.3).delay(0.3) : .easeOut(duration: 0.4)
        }
    }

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
            HungWork(source: work.source, aspectRatio: work.size.aspectRatio, hiResArtworkID: work.artworkID)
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
        // Where the visitor stands beside each work: its left edge, 24 points past the work's.
        let places = widths.indices.map { leading + starts[$0] + widths[$0] + 24 }
        let visitorIndex = works.firstIndex { $0.id == visitorAt } ?? works.firstIndex { $0.id == current } ?? 0
        return ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: 0) {
                Color.clear.frame(width: leading, height: 1)
                ForEach(Array(works.enumerated()), id: \.element.id) { index, work in
                    let width = work.size.widthCM * scale, height = work.size.heightCM * scale
                    // Where the work hangs on screen, the wall scrolled as it is now.
                    let hung = CGRect(x: leading + starts[index] - wallScroll.offset,
                                      y: floorY - Self.bottom(of: work.size) * scale - height, width: width, height: height)
                    // Arriving and closing, it's at its place in the room (if it has one).
                    let frame = hasSettled ? hung : fromRoom[work.id] ?? hung
                    // Only the work in front of you is sharpened, one large image at a time, once it's
                    // there (closing, it flies back sharp).
                    HungWork(source: work.source, aspectRatio: work.size.aspectRatio,
                             hiResArtworkID: hasLanded && work.id == current ? work.artworkID : nil)
                        .frame(width: frame.width, height: frame.height)
                        .offset(x: frame.minX - hung.minX, y: frame.minY)
                        .opacity(hasSettled || fromRoom[work.id] != nil ? 1 : 0)
                        .accessibilityLabel(work.label.title)
                        .frame(width: width + gap, height: floorY, alignment: .topLeading)
                }
                Color.clear.frame(width: trailing, height: 1)
            }
            // The visitor stands in the gap beside the work in front of you, and walks to the next one
            // in front of the art.
            .overlay {
                WallVisitor(x: places.indices.contains(visitorIndex) ? places[visitorIndex] : 0, heading: heading,
                            places: places, size: visitor, walks: !reduceMotion)
                    .fill(.figure)
                    .allowsHitTesting(false)
                    .accessibilityHidden(true)
                    .opacity(hasSettled ? 1 : 0)
                    .transaction(value: hasSettled, scenery(follows: true))
            }
        }
        // Arriving and closing, the works travel from and to the room, past the wall's edges.
        .scrollClipDisabled()
        .scrollIndicators(.hidden)
        .scrollDisabled(zoom.scale > 1 || zoom.isPinching)
        .scrollTargetBehavior(WallStops(stops: stops, scroll: wallScroll))
        .onScrollGeometryChange(for: CGFloat.self) { geometry in
            geometry.contentOffset.x + geometry.contentInsets.leading
        } action: { _, offset in
            wallScroll.offset = offset
        }
        // The work in front of you is the one whose stop is nearest.
        .onScrollGeometryChange(for: Int.self) { geometry in
            let offset = geometry.contentOffset.x + geometry.contentInsets.leading
            return stops.indices.min { abs(stops[$0] - offset) < abs(stops[$1] - offset) } ?? 0
        } action: { _, index in
            if works.indices.contains(index) { current = works[index].id }
        }
        // The visitor walks there.
        .onChange(of: current) { old, new in
            guard let from = works.firstIndex(where: { $0.id == (visitorAt ?? old) }),
                  let to = works.firstIndex(where: { $0.id == new }), from != to else {
                visitorAt = new
                return
            }
            let duration = WallVisitor.duration(of: abs(places[to] - places[from]), visitorHeight: visitor.height)
            withAnimation(.easeInOut(duration: reduceMotion ? 0.5 : duration)) {
                visitorAt = new
                heading = to > from ? 1 : -1
            }
        }
        .frame(height: floorY)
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
        .padding(.horizontal, 24)
    }

    /// Plays the arrival backwards, then closes once the works have landed back where they were, so
    /// the page's or room's own take over without a jump.
    private func close() {
        guard let onClose else { return }
        withAnimation(.spring(duration: 0.45, bounce: 0), completionCriteria: .removed) {
            hasArrived = false
            zoom.reset()
        } completion: {
            onClose()
        }
    }
}

/// Where View at scale's wall is scrolled to, kept up to date as it scrolls without redrawing anything.
private final class WallScroll {
    var offset: CGFloat = 0
}

/// View at scale's wall stops only where a work and the visitor are centered (`stops`, content
/// offsets, left to right). Let go, and it stops at the stop nearest your finger; let go with a
/// swipe, and it goes on to the next stop that way and no further, so narrow works, whose stops are
/// close together, are as easy to stop at as wide ones.
private struct WallStops: ScrollTargetBehavior {
    let stops: [CGFloat]
    /// Where the wall is as you let go.
    let scroll: WallScroll

    func updateTarget(_ target: inout ScrollTarget, context: TargetContext) {
        guard !stops.isEmpty else { return }
        let released = scroll.offset, projected = target.rect.minX
        let index = if projected > released + 8 {
            stops.firstIndex { $0 > released + 8 } ?? stops.count - 1
        } else if projected < released - 8 {
            stops.lastIndex { $0 < released - 8 } ?? 0
        } else {
            stops.indices.min { abs(stops[$0] - released) < abs(stops[$1] - released) } ?? 0
        }
        target.rect.origin.x = stops[index]
    }
}

/// The visitor on View at scale's wall, at `x` (its left edge), walking between the places it stands
/// beside the works (`places`, left to right). Its stride follows where it is along the wall, a step
/// every quarter of its height (longer strides on a long walk, at most 2.5 steps a second), with its
/// legs together at each place, so a walk cut short or turned around keeps in step. It leans into
/// the walk, the way it's heading.
private struct WallVisitor: Shape {
    /// How long a walk of `distance` points takes: 0.3 s plus half a second a meter, from 0.6 s up to
    /// 1.6 s, so a walk past a 13 m Monet doesn't keep you waiting.
    static func duration(of distance: CGFloat, visitorHeight: CGFloat) -> Double {
        let meters = Double(distance / visitorHeight) * 1.7
        return min(max(0.3 + meters / 2, 0.6), 1.6)
    }

    var x: CGFloat
    var heading: CGFloat
    let places: [CGFloat]
    let size: CGSize
    /// Off with Reduce Motion: it glides, standing.
    var walks = true

    var animatableData: AnimatablePair<CGFloat, CGFloat> {
        get { AnimatablePair(x, heading) }
        set { (x, heading) = (newValue.first, newValue.second) }
    }

    func path(in rect: CGRect) -> Path {
        var stride: CGFloat = 0, lean: CGFloat = 0
        if walks, let i = places.indices.dropLast().last(where: { places[$0] <= x }), x < places[i + 1] {
            let length = places[i + 1] - places[i]
            let along = (x - places[i]) / length
            let steps = max(min((length / (size.height / 4)).rounded(),
                                (2.5 * Self.duration(of: length, visitorHeight: size.height)).rounded()), 1)
            stride = abs(sin(.pi * steps * along))
            lean = min(max(heading, -1), 1) * sin(.pi * along)
        }
        return VisitorShape(stride: stride, lean: lean)
            .path(in: CGRect(x: rect.minX + x, y: rect.maxY - size.height, width: size.width, height: size.height))
    }
}
