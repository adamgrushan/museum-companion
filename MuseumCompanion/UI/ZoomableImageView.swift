import SwiftUI
import UIKit

/// The full-screen viewer's image on the wall, zoomable as in Photos (`ZoomingImageView`).
struct ZoomableImageView: UIViewRepresentable {
    let image: UIImage?
    /// `image` is our high-res copy (`HiResImages`), which zooms to 10×.
    let isHiRes: Bool
    /// What the image is seen against: the wall color, not black (the gallery's "step closer").
    let backdropColor: UIColor
    /// VoiceOver's name for the image: the artwork's title.
    let label: String
    /// Where the tapped image is now, in window coordinates, to open from and close onto. Nil
    /// (it's gone): fade.
    let sourceFrame: () -> CGRect?
    let sourceCornerRadius: CGFloat
    /// Fade in and out rather than fly from and back to the tapped image.
    let reduceMotion: Bool
    /// Closes it from the ✕ and VoiceOver's escape gesture.
    let closer: ZoomableImageCloser
    let onTap: () -> Void
    /// How far a drag down has gone towards closing, from 0 to 1; 1 once closing.
    let onDismissProgress: (CGFloat) -> Void
    /// Whether the tapped image should be hidden, while this one stands in for it on screen.
    let onSourceHidden: (Bool) -> Void
    let onClosed: () -> Void

    func makeUIView(context: Context) -> ZoomingImageView {
        let view = ZoomingImageView()
        closer.view = view
        return view
    }

    func updateUIView(_ view: ZoomingImageView, context: Context) {
        view.onTap = onTap
        view.onDismissProgress = onDismissProgress
        view.onSourceHidden = onSourceHidden
        view.onClosed = onClosed
        view.sourceFrame = sourceFrame
        view.sourceCornerRadius = sourceCornerRadius
        view.reduceMotion = reduceMotion
        view.label = label
        view.backdropColor = backdropColor
        view.display(image, isHiRes: isHiRes)
    }
}

/// Closes a `ZoomableImageView` straight from a button's action: the image goes back, then
/// `onClosed`. Closing calls back into SwiftUI state, which it mustn't do from within a view update,
/// as it would if a state change asked for it.
@MainActor
final class ZoomableImageCloser {
    fileprivate weak var view: ZoomingImageView?

    func close() {
        view?.close()
    }
}

/// An image fitted to the screen in a scroll view. Pinch zooms (bouncing at the limits), from fit
/// up to 10× for our high-res copy, else twice the image's own pixels (at least 3× fit), and always
/// enough to fill the screen; a double tap zooms into the tapped point, and again back to fit; a
/// drag pans while zoomed in. At fit, a drag down moves and shrinks the image as the black fades:
/// let go far or fast enough and it closes, else it springs back. Swapping in a sharper image keeps the zoom and the spot in view.
/// Once open, it turns to landscape with the phone (the rest of the app stays upright,
/// `InterfaceOrientations`), refitting the image and keeping the zoom and the spot in view; closing
/// turns it back upright.
final class ZoomingImageView: UIView, UIScrollViewDelegate, UIGestureRecognizerDelegate {
    var onTap: () -> Void = {}
    var onDismissProgress: (CGFloat) -> Void = { _ in }
    var onSourceHidden: (Bool) -> Void = { _ in }
    var onClosed: () -> Void = {}
    var sourceFrame: () -> CGRect? = { nil }
    var sourceCornerRadius: CGFloat = 0
    var reduceMotion = false
    var label = "" {
        didSet { imageView.accessibilityLabel = label }
    }

    private let backdrop = UIView()
    /// The color that fades in behind the image.
    var backdropColor: UIColor {
        get { backdrop.backgroundColor ?? .black }
        set { backdrop.backgroundColor = newValue }
    }
    private let scrollView = UIScrollView()
    private let imageView = UIImageView()
    private lazy var dismissPan = UIPanGestureRecognizer(target: self, action: #selector(dismissPanned(_:)))

    /// How far our high-res copy zooms in, from fit.
    static let hiResMaxZoom: CGFloat = 10

    /// The image's size at zoom scale 1: fitted to the screen.
    private var baseSize = CGSize.zero
    /// The image handed over as our high-res copy, on screen or waiting in `pendingImage`.
    private var hiResImage: UIImage?
    /// A sharper image with another shape, waiting for a pinch or pan to end before it replaces
    /// the one on screen (which needs a new layout).
    private var pendingImage: UIImage?
    private var hasAppeared = false
    private var isClosing = false
    /// A double tap's zoom is animating.
    private var isAnimatingZoom = false
    /// Where a drag down took hold of the image, from the screen's center.
    private var grabPoint = CGPoint.zero

    init() {
        super.init(frame: .zero)
        backgroundColor = .clear
        backdrop.backgroundColor = .black
        backdrop.alpha = 0
        addSubview(backdrop)

        scrollView.delegate = self
        scrollView.showsHorizontalScrollIndicator = false
        scrollView.showsVerticalScrollIndicator = false
        scrollView.contentInsetAdjustmentBehavior = .never
        scrollView.decelerationRate = .fast
        scrollView.bouncesZoom = true
        scrollView.minimumZoomScale = 1
        scrollView.maximumZoomScale = 3
        addSubview(scrollView)

        imageView.contentMode = .scaleAspectFill
        imageView.clipsToBounds = true
        imageView.layer.cornerCurve = .continuous
        // A sharp image is drawn at a third of its size or less at fit: mipmapped, its fine lines
        // (hatching, canvas weave) don't shimmer.
        imageView.layer.minificationFilter = .trilinear
        imageView.isAccessibilityElement = true
        imageView.accessibilityTraits = .image
        scrollView.addSubview(imageView)

        let doubleTap = UITapGestureRecognizer(target: self, action: #selector(doubleTapped(_:)))
        doubleTap.numberOfTapsRequired = 2
        scrollView.addGestureRecognizer(doubleTap)
        let singleTap = UITapGestureRecognizer(target: self, action: #selector(singleTapped))
        singleTap.require(toFail: doubleTap)
        scrollView.addGestureRecognizer(singleTap)

        dismissPan.maximumNumberOfTouches = 1
        dismissPan.delegate = self
        scrollView.addGestureRecognizer(dismissPan)
        // Panning a zoomed-in image waits for the drag down to decline, which it does at once
        // unless the image is at fit.
        scrollView.panGestureRecognizer.require(toFail: dismissPan)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    // MARK: Layout

    override func layoutSubviews() {
        super.layoutSubviews()
        backdrop.frame = bounds
        // Bounds and center, not frame: the scroll view carries a transform while opening,
        // closing and being dragged down.
        scrollView.center = CGPoint(x: bounds.midX, y: bounds.midY)
        if scrollView.bounds.size != bounds.size {
            scrollView.bounds.size = bounds.size
            layoutImage(keepingPosition: hasAppeared)
        }
        if !hasAppeared, window != nil, bounds.width > 0, bounds.height > 0 {
            hasAppeared = true
            appear()
        }
    }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        // Gone without closing (the page under it went away): the app goes back to upright.
        if window == nil { InterfaceOrientations.allowLandscape(false) }
    }

    /// Shows `image`: at once the first time, then (a sharper one) cross-dissolved in, keeping
    /// the zoom and the spot in view. Our high-res copy (`isHiRes`) zooms further.
    func display(_ image: UIImage?, isHiRes: Bool) {
        hiResImage = isHiRes ? image : nil
        guard !isClosing, let image, image !== imageView.image, image !== pendingImage else { return }
        guard let current = imageView.image else {
            imageView.image = image
            layoutImage(keepingPosition: false)
            if hasAppeared {
                imageView.alpha = 0
                UIView.animate(withDuration: 0.2) { self.imageView.alpha = 1 }
            }
            return
        }
        if abs(Self.aspect(image) / Self.aspect(current) - 1) < 0.01 {
            UIView.transition(with: imageView, duration: 0.25, options: [.transitionCrossDissolve, .allowUserInteraction]) {
                self.imageView.image = image
            }
            updateZoomLimits()
        } else if isInteracting {
            pendingImage = image
        } else {
            imageView.image = image
            layoutImage(keepingPosition: true)
        }
    }

    private static func aspect(_ image: UIImage) -> CGFloat {
        image.size.height > 0 ? image.size.width / image.size.height : 1
    }

    /// A pinch, a pan, a double tap's zoom or a drag down is under way (a finger merely resting
    /// isn't, as nothing would end it to bring in a waiting image).
    private var isInteracting: Bool {
        scrollView.isDragging || scrollView.isDecelerating || scrollView.isZooming || scrollView.isZoomBouncing
            || isAnimatingZoom || dismissPan.state == .began || dismissPan.state == .changed
    }

    /// Fits the image to the screen at zoom scale 1, then puts back the zoom and the spot that
    /// was in the middle of the screen (after a rotation or a sharper image of another shape).
    private func layoutImage(keepingPosition: Bool) {
        let size = scrollView.bounds.size
        guard let image = imageView.image, size.width > 0, size.height > 0,
              image.size.width > 0, image.size.height > 0 else { return }
        let anchor = keepingPosition ? visibleCenter() : CGPoint(x: 0.5, y: 0.5)
        let zoom = keepingPosition ? scrollView.zoomScale : 1
        scrollView.zoomScale = 1
        let fit = min(size.width / image.size.width, size.height / image.size.height)
        baseSize = CGSize(width: image.size.width * fit, height: image.size.height * fit)
        imageView.frame = CGRect(origin: .zero, size: baseSize)
        scrollView.contentSize = baseSize
        updateZoomLimits()
        scrollView.zoomScale = min(max(zoom, 1), scrollView.maximumZoomScale)
        centerImage()
        show(anchor)
    }

    /// Our high-res copy: 10× fit. Any other image: up to twice its own pixels, at least 3× fit so
    /// that even a small image zooms. Either way, enough to fill the screen (a panorama or a
    /// handscroll as tall as the screen).
    private func updateZoomLimits() {
        guard let image = imageView.image, baseSize.width > 0, baseSize.height > 0 else { return }
        let size = scrollView.bounds.size
        let fill = max(size.width / baseSize.width, size.height / baseSize.height)
        if image === hiResImage {
            scrollView.maximumZoomScale = max(Self.hiResMaxZoom, fill)
            return
        }
        let nativeScale = image.size.width * image.scale / (baseSize.width * traitCollection.displayScale)
        scrollView.maximumZoomScale = max(3, fill, nativeScale * 2)
    }

    /// Insets that keep the image centered while it's smaller than the screen.
    private func centerImage() {
        let size = scrollView.bounds.size
        let content = scrollView.contentSize
        let x = max(0, (size.width - content.width) / 2)
        let y = max(0, (size.height - content.height) / 2)
        scrollView.contentInset = UIEdgeInsets(top: y, left: x, bottom: y, right: x)
    }

    /// The point of the image in the middle of the screen, as fractions of its width and height.
    private func visibleCenter() -> CGPoint {
        let content = scrollView.contentSize
        guard content.width > 0, content.height > 0 else { return CGPoint(x: 0.5, y: 0.5) }
        let size = scrollView.bounds.size
        return CGPoint(x: (scrollView.contentOffset.x + size.width / 2) / content.width,
                       y: (scrollView.contentOffset.y + size.height / 2) / content.height)
    }

    /// Scrolls so that `anchor` (as from `visibleCenter()`) is as near the middle as it can be.
    private func show(_ anchor: CGPoint) {
        let size = scrollView.bounds.size
        let content = scrollView.contentSize
        let inset = scrollView.contentInset
        let x = anchor.x * content.width - size.width / 2
        let y = anchor.y * content.height - size.height / 2
        scrollView.contentOffset = CGPoint(
            x: min(max(x, -inset.left), max(-inset.left, content.width + inset.right - size.width)),
            y: min(max(y, -inset.top), max(-inset.top, content.height + inset.bottom - size.height)))
    }

    private func applyPendingImage() {
        guard let image = pendingImage, !isInteracting else { return }
        pendingImage = nil
        imageView.image = image
        layoutImage(keepingPosition: true)
    }

    // MARK: UIScrollViewDelegate

    func viewForZooming(in scrollView: UIScrollView) -> UIView? {
        imageView
    }

    func scrollViewDidZoom(_ scrollView: UIScrollView) {
        centerImage()
    }

    func scrollViewDidEndZooming(_ scrollView: UIScrollView, with view: UIView?, atScale scale: CGFloat) {
        isAnimatingZoom = false
        applyPendingImage()
    }

    func scrollViewDidEndDragging(_ scrollView: UIScrollView, willDecelerate decelerate: Bool) {
        if !decelerate { applyPendingImage() }
    }

    func scrollViewDidEndDecelerating(_ scrollView: UIScrollView) {
        applyPendingImage()
    }

    // MARK: Taps

    @objc private func singleTapped() {
        onTap()
    }

    /// At fit: zoom in on the tapped point, enough to fill the screen (at least 2.5×). Zoomed in:
    /// back to fit.
    @objc private func doubleTapped(_ recognizer: UITapGestureRecognizer) {
        guard imageView.image != nil, !isClosing else { return }
        isAnimatingZoom = true
        if scrollView.zoomScale > scrollView.minimumZoomScale + 0.01 {
            scrollView.setZoomScale(scrollView.minimumZoomScale, animated: true)
            return
        }
        let size = scrollView.bounds.size
        let fill = max(size.width / baseSize.width, size.height / baseSize.height)
        let scale = min(scrollView.maximumZoomScale, max(2.5, fill))
        let point = recognizer.location(in: imageView)
        let width = size.width / scale
        let height = size.height / scale
        scrollView.zoom(to: CGRect(x: point.x - width / 2, y: point.y - height / 2, width: width, height: height),
                        animated: true)
    }

    // MARK: Drag down to close

    /// Both UIView's and, for `dismissPan`, its delegate's: the drag down starts only at fit, and
    /// only downwards.
    override func gestureRecognizerShouldBegin(_ recognizer: UIGestureRecognizer) -> Bool {
        guard recognizer === dismissPan else { return super.gestureRecognizerShouldBegin(recognizer) }
        guard !isClosing, imageView.image != nil,
              scrollView.zoomScale <= scrollView.minimumZoomScale + 0.01 else { return false }
        let velocity = dismissPan.velocity(in: self)
        return velocity.y > abs(velocity.x)
    }

    @objc private func dismissPanned(_ recognizer: UIPanGestureRecognizer) {
        let translation = recognizer.translation(in: self)
        switch recognizer.state {
        case .began, .changed:
            if recognizer.state == .began {
                let location = recognizer.location(in: self)
                grabPoint = CGPoint(x: location.x - translation.x - bounds.midX,
                                    y: location.y - translation.y - bounds.midY)
            }
            let progress = dismissProgress(for: translation)
            let scale = 1 - progress * 0.3
            // Shrunk about the screen's center, and moved so that the point taken hold of stays
            // under the finger.
            scrollView.transform = CGAffineTransform(translationX: translation.x + grabPoint.x * (1 - scale),
                                                     y: translation.y + grabPoint.y * (1 - scale))
                .scaledBy(x: scale, y: scale)
            backdrop.alpha = 1 - progress
            onDismissProgress(progress)
        case .ended:
            let velocity = recognizer.velocity(in: self)
            if (translation.y > 100 && velocity.y > -100) || velocity.y > 1000 {
                close(releaseVelocity: velocity.y)
            } else {
                springBack(releaseVelocity: velocity.y)
            }
        default:
            springBack(releaseVelocity: 0)
        }
    }

    private func dismissProgress(for translation: CGPoint) -> CGFloat {
        min(1, max(0, translation.y / max(1, bounds.height * 0.5)))
    }

    /// Back to fit, carrying on from the finger's `releaseVelocity` (points a second, downwards).
    private func springBack(releaseVelocity: CGFloat) {
        onDismissProgress(0)
        UIView.animate(springDuration: 0.35, bounce: 0.15,
                       initialSpringVelocity: springVelocity(releaseVelocity, towards: .identity),
                       options: [.allowUserInteraction, .beginFromCurrentState]) {
            self.scrollView.transform = .identity
        } completion: { _ in
            self.applyPendingImage()
        }
        UIView.animate(springDuration: 0.35, bounce: 0, options: [.allowUserInteraction, .beginFromCurrentState]) {
            self.backdrop.alpha = 1
        }
    }

    /// A spring's initial velocity, as a share of the distance to go each second, that carries on
    /// the image's vertical `velocity` on its way to the transform `target`.
    private func springVelocity(_ velocity: CGFloat, towards target: CGAffineTransform) -> CGFloat {
        let distance = target.ty - scrollView.transform.ty
        return abs(distance) < 1 ? 0 : velocity / distance
    }

    // MARK: Opening and closing

    /// The tapped image's frame in this view, when it's on screen.
    private var visibleSourceFrame: CGRect? {
        guard let sourceFrame = sourceFrame(), window != nil else { return nil }
        let frame = convert(sourceFrame, from: nil)
        return frame.width > 1 && frame.height > 1 && frame.intersects(bounds) ? frame : nil
    }

    /// The scroll view's transform that puts the fitted image (at zoom scale 1) on a frame, and
    /// the image's corner radius that, scaled with it, matches the tapped image's.
    private struct Placement {
        let transform: CGAffineTransform
        let cornerRadius: CGFloat
    }

    private func placement(onto frame: CGRect) -> Placement? {
        guard baseSize.width > 0, baseSize.height > 0 else { return nil }
        // The image fitted inside the tapped one's frame (its placeholder may be another shape).
        let fit = min(frame.width / baseSize.width, frame.height / baseSize.height)
        // The fitted image is centered on the screen, and the transform scales about the center.
        let offset = CGPoint(x: frame.midX - bounds.midX, y: frame.midY - bounds.midY)
        let transform = CGAffineTransform(translationX: offset.x, y: offset.y).scaledBy(x: fit, y: fit)
        return Placement(transform: transform, cornerRadius: sourceCornerRadius / fit)
    }

    /// Flies the image from the tapped one to fit the screen as the black fades in, or (Reduce
    /// Motion, or nothing to fly from) fades in; then lets it turn with the phone (turning at once
    /// if the phone is on its side), so the flight starts from where the tapped image is upright.
    private func appear() {
        guard !reduceMotion, imageView.image != nil, let frame = visibleSourceFrame,
              let start = placement(onto: frame) else {
            scrollView.alpha = 0
            UIView.animate(withDuration: 0.25, delay: 0, options: [.allowUserInteraction]) {
                self.scrollView.alpha = 1
                self.backdrop.alpha = 1
            } completion: { _ in
                guard !self.isClosing else { return }
                // Under the black by now; hidden, it doesn't show twice as the black fades in a
                // drag down.
                self.onSourceHidden(true)
                self.allowLandscapeIfOpen()
            }
            return
        }
        scrollView.transform = start.transform
        imageView.layer.cornerRadius = start.cornerRadius
        UIView.animate(springDuration: 0.4, bounce: 0.1, options: [.allowUserInteraction]) {
            self.scrollView.transform = .identity
            self.imageView.layer.cornerRadius = 0
            self.backdrop.alpha = 1
        } completion: { _ in
            self.allowLandscapeIfOpen()
        }
        onSourceHidden(true)
    }

    /// Lets the app turn with the phone, unless the viewer is closing or already gone (removed
    /// mid-flight, after `didMoveToWindow` turned the app back upright).
    private func allowLandscapeIfOpen() {
        guard !isClosing, window != nil else { return }
        InterfaceOrientations.allowLandscape(true)
    }

    /// Flies the image back onto the tapped one as the black fades out, or (zoomed in, Reduce
    /// Motion, landscape, or the tapped image is gone) fades out; then `onClosed`. A drag down's
    /// `releaseVelocity` (points a second, downwards) carries on into the flight. In landscape, the
    /// app turns back upright as it fades: the page under it, laid out sideways for now, would put
    /// the tapped image somewhere else once upright.
    func close(releaseVelocity: CGFloat = 0) {
        guard !isClosing else { return }
        isClosing = true
        isUserInteractionEnabled = false
        onDismissProgress(1)
        let isLandscape = bounds.width > bounds.height
        InterfaceOrientations.allowLandscape(false)
        let atFit = scrollView.zoomScale <= scrollView.minimumZoomScale + 0.01
        guard !reduceMotion, atFit, !isLandscape, imageView.image != nil, let frame = visibleSourceFrame,
              let end = placement(onto: frame) else {
            onSourceHidden(false)
            UIView.animate(withDuration: 0.25, delay: 0, options: [.beginFromCurrentState]) {
                self.scrollView.alpha = 0
                self.backdrop.alpha = 0
            } completion: { _ in
                self.onClosed()
            }
            return
        }
        UIView.animate(springDuration: 0.35, bounce: 0,
                       initialSpringVelocity: springVelocity(releaseVelocity, towards: end.transform),
                       options: [.beginFromCurrentState]) {
            self.scrollView.transform = end.transform
        } completion: { _ in
            self.onClosed()
        }
        UIView.animate(springDuration: 0.35, bounce: 0, options: [.beginFromCurrentState]) {
            self.imageView.layer.cornerRadius = end.cornerRadius
            self.backdrop.alpha = 0
        }
    }
}
