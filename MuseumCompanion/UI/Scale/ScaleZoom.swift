import SwiftUI
import UIKit

/// View at scale's zoom, as in Photos: pinch to zoom around your fingers and move them to look around
/// as you go; zoomed in, drag with one finger, and a flick glides on and slows. Past 1x or 10x, or past
/// an edge, the scene gives less and less and springs back when you let go. `ScaleView` applies it to
/// the scene with `scaleEffect` and `offset`.
///
/// It runs on UIKit's pinch and pan (`ScalePinch`, `ScaleDrag`), not SwiftUI's gestures: the point
/// between your fingers moves as they do, and a finger landing or lifting doesn't move the scene.
@MainActor @Observable
final class ScaleZoom {
    /// How far you've zoomed in, and where the zoomed scene's top left corner is.
    private(set) var scale: CGFloat = 1
    private(set) var offset: CGSize = .zero
    /// A pinch is under way (a wall of works holds still).
    private(set) var isPinching = false

    /// The scene's size: once you let go, it always fills it.
    @ObservationIgnored var bounds: CGSize = .zero

    static let maxScale: CGFloat = 10

    @ObservationIgnored private var isDragging = false
    /// The point between the fingers at the pinch's last step, and how many fingers there were.
    @ObservationIgnored private var focus: CGPoint = .zero
    @ObservationIgnored private var fingers = 0
    /// A flick gliding on, and how fast, in points per second.
    @ObservationIgnored private var glideTicker: FrameTicker?
    @ObservationIgnored private var glideVelocity: CGPoint = .zero

    // MARK: Pinch

    func pinchBegan(at point: CGPoint, fingers: Int) {
        stopGliding()
        isPinching = true
        focus = point
        self.fingers = fingers
    }

    /// One step of a pinch: `ratio` more, with the point between the fingers now at `point`. The spot
    /// under your fingers stays under them, wherever they go.
    func pinchChanged(by ratio: CGFloat, at point: CGPoint, fingers: Int) {
        if fingers != self.fingers {
            // A finger landed or lifted, so the point between them leapt: carry on from there.
            focus = point
            self.fingers = fingers
        }
        let newScale = scale * resisted(ratio)
        let grown = newScale / scale
        offset = CGSize(width: (offset.width - focus.x) * grown + focus.x,
                        height: (offset.height - focus.y) * grown + focus.y)
        scale = newScale
        move(by: CGSize(width: point.x - focus.x, height: point.y - focus.y))
        focus = point
    }

    func pinchEnded() {
        isPinching = false
        if !isDragging { settle() }
    }

    // MARK: Drag

    func dragBegan() {
        stopGliding()
        isDragging = true
    }

    /// One step of a drag. While a pinch lasts, the pinch moves the scene instead.
    func dragChanged(by translation: CGSize) {
        if !isPinching { move(by: translation) }
    }

    func dragEnded(velocity: CGPoint) {
        isDragging = false
        guard !isPinching else { return }
        if hypot(velocity.x, velocity.y) > 200, scale > 1, scale <= Self.maxScale, clamped(offset, at: scale) == offset {
            startGliding(velocity)
        } else {
            settle()
        }
    }

    /// A finger down stops a glide where it is.
    func touchDown() {
        guard glideTicker != nil else { return }
        stopGliding()
        settle()
    }

    /// Back to 1x (inside `withAnimation`, to animate).
    func reset() {
        stopGliding()
        scale = 1
        offset = .zero
    }

    // MARK: Limits

    /// Back within 1x and 10x, around where your fingers were, and filling the scene.
    private func settle() {
        let target = min(max(scale, 1), Self.maxScale)
        let grown = target / scale
        let settled = clamped(CGSize(width: (offset.width - focus.x) * grown + focus.x,
                                     height: (offset.height - focus.y) * grown + focus.y), at: target)
        guard target != scale || settled != offset else { return }
        withAnimation(.spring(duration: 0.4, bounce: 0)) {
            scale = target
            offset = settled
        }
    }

    /// Moves the scene, giving less and less past an edge.
    private func move(by delta: CGSize) {
        offset.width += resisted(delta.width, at: offset.width, in: range(bounds.width, at: scale), length: bounds.width)
        offset.height += resisted(delta.height, at: offset.height, in: range(bounds.height, at: scale), length: bounds.height)
    }

    /// Where the scene's corner can go along one side at a scale: from its far edge at the screen's to 0.
    private func range(_ length: CGFloat, at scale: CGFloat) -> ClosedRange<CGFloat> {
        let far = length * (1 - scale)
        return min(far, 0)...max(far, 0)
    }

    private func clamped(_ offset: CGSize, at scale: CGFloat) -> CGSize {
        let width = range(bounds.width, at: scale), height = range(bounds.height, at: scale)
        return CGSize(width: min(max(offset.width, width.lowerBound), width.upperBound),
                      height: min(max(offset.height, height.lowerBound), height.upperBound))
    }

    private func resisted(_ delta: CGFloat, at value: CGFloat, in range: ClosedRange<CGFloat>, length: CGFloat) -> CGFloat {
        if value >= range.upperBound, delta > 0 { return delta * Self.give(value - range.upperBound, of: length) }
        if value <= range.lowerBound, delta < 0 { return delta * Self.give(range.lowerBound - value, of: length) }
        return delta
    }

    /// A pinch past 1x or 10x gives less and less: none by half of 1x, or twice 10x.
    private func resisted(_ ratio: CGFloat) -> CGFloat {
        if scale <= 1, ratio < 1 { return pow(ratio, Self.give(1 - scale, of: 0.5)) }
        if scale >= Self.maxScale, ratio > 1 { return pow(ratio, Self.give(scale / Self.maxScale - 1, of: 1)) }
        return ratio
    }

    /// How much of a move still shows `overshoot` past the edge: a scroll view's rubber band, about
    /// half at the edge and none by `limit`.
    private static func give(_ overshoot: CGFloat, of limit: CGFloat) -> CGFloat {
        guard limit > 0 else { return 0 }
        return 0.55 * pow(max(1 - overshoot / limit, 0), 2)
    }

    // MARK: Glide

    private func startGliding(_ velocity: CGPoint) {
        stopGliding()
        glideVelocity = velocity
        glideTicker = FrameTicker { [weak self] ticker, elapsed in
            guard let self else { return ticker.stop() }
            self.glide(for: elapsed)
        }
    }

    /// One frame of a glide, slowing as a scroll view does, and fast past an edge.
    private func glide(for elapsed: CFTimeInterval) {
        move(by: CGSize(width: glideVelocity.x * elapsed, height: glideVelocity.y * elapsed))
        let slowing = pow(0.998, elapsed * 1000), stopping = slowing * pow(0.7, elapsed * 60)
        glideVelocity.x *= range(bounds.width, at: scale).contains(offset.width) ? slowing : stopping
        glideVelocity.y *= range(bounds.height, at: scale).contains(offset.height) ? slowing : stopping
        if hypot(glideVelocity.x, glideVelocity.y) < 15 {
            stopGliding()
            settle()
        }
    }

    private func stopGliding() {
        glideTicker?.stop()
        glideTicker = nil
    }
}

/// Calls `step` every frame with the seconds since the last, until stopped.
@MainActor private final class FrameTicker: NSObject {
    private let step: (FrameTicker, CFTimeInterval) -> Void
    private var link: CADisplayLink?
    private var last: CFTimeInterval?

    init(step: @escaping (FrameTicker, CFTimeInterval) -> Void) {
        self.step = step
        super.init()
        let link = CADisplayLink(target: self, selector: #selector(tick))
        link.add(to: .main, forMode: .common)
        self.link = link
    }

    func stop() {
        link?.invalidate()
        link = nil
    }

    @objc private func tick(_ link: CADisplayLink) {
        let elapsed = last.map { link.timestamp - $0 } ?? link.duration
        last = link.timestamp
        step(self, elapsed)
    }
}

// MARK: Gestures

/// View at scale's pinch (`ScaleZoom`).
struct ScalePinch: UIGestureRecognizerRepresentable {
    let zoom: ScaleZoom
    /// The scene's size.
    let bounds: CGSize

    func makeCoordinator(converter: CoordinateSpaceConverter) -> ScaleGestureDelegate {
        ScaleGestureDelegate(zoom: zoom)
    }

    func makeUIGestureRecognizer(context: Context) -> UIPinchGestureRecognizer {
        let pinch = UIPinchGestureRecognizer()
        pinch.delegate = context.coordinator
        return pinch
    }

    func handleUIGestureRecognizerAction(_ pinch: UIPinchGestureRecognizer, context: Context) {
        let point = context.converter.localLocation
        switch pinch.state {
        case .began:
            zoom.bounds = bounds
            zoom.pinchBegan(at: point, fingers: pinch.numberOfTouches)
            zoom.pinchChanged(by: pinch.scale, at: point, fingers: pinch.numberOfTouches)
        case .changed:
            zoom.pinchChanged(by: pinch.scale, at: point, fingers: pinch.numberOfTouches)
        default:
            zoom.pinchEnded()
        }
        // Each step's scale is from the last.
        pinch.scale = 1
    }
}

/// View at scale's drag (`ScaleZoom`): zoomed in, or with two fingers.
struct ScaleDrag: UIGestureRecognizerRepresentable {
    let zoom: ScaleZoom
    /// The scene's size.
    let bounds: CGSize

    func makeCoordinator(converter: CoordinateSpaceConverter) -> ScaleGestureDelegate {
        ScaleGestureDelegate(zoom: zoom)
    }

    func makeUIGestureRecognizer(context: Context) -> UIPanGestureRecognizer {
        let pan = UIPanGestureRecognizer()
        pan.maximumNumberOfTouches = 2
        pan.delegate = context.coordinator
        return pan
    }

    func handleUIGestureRecognizerAction(_ pan: UIPanGestureRecognizer, context: Context) {
        // Each step's translation is from the last.
        let translation = pan.translation(in: pan.view)
        pan.setTranslation(.zero, in: pan.view)
        // A finger landing or lifting moves the point a drag follows: carry on from there.
        let fingersChanged = pan.numberOfTouches != context.coordinator.fingers
        context.coordinator.fingers = pan.numberOfTouches
        switch pan.state {
        case .began:
            zoom.bounds = bounds
            zoom.dragBegan()
            context.coordinator.lastMove = CACurrentMediaTime()
        case .changed:
            if !fingersChanged { zoom.dragChanged(by: CGSize(width: translation.x, height: translation.y)) }
            if translation != .zero { context.coordinator.lastMove = CACurrentMediaTime() }
        case .ended:
            // The pan keeps its last speed after the finger stops, so a finger held still doesn't flick.
            let isMoving = CACurrentMediaTime() - context.coordinator.lastMove < 0.06
            zoom.dragEnded(velocity: isMoving ? pan.velocity(in: pan.view) : .zero)
        default:
            zoom.dragEnded(velocity: .zero)
        }
    }
}

/// Lets View at scale's pinch and drag run together, and a pinch alongside a wall's own scrolling
/// (which it stops). A drag starts only zoomed in or with two fingers, so at 1x a swipe walks the wall.
@MainActor final class ScaleGestureDelegate: NSObject, UIGestureRecognizerDelegate {
    let zoom: ScaleZoom
    /// Fingers on the screen at a drag's last step, and when it last moved.
    var fingers = 0
    var lastMove: CFTimeInterval = 0

    init(zoom: ScaleZoom) {
        self.zoom = zoom
    }

    func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        recognizer is UIPinchGestureRecognizer || other.delegate is ScaleGestureDelegate
    }

    func gestureRecognizerShouldBegin(_ recognizer: UIGestureRecognizer) -> Bool {
        !(recognizer is UIPanGestureRecognizer) || zoom.scale > 1 || zoom.isPinching || recognizer.numberOfTouches > 1
    }

    func gestureRecognizer(_ recognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        zoom.touchDown()
        return true
    }
}
