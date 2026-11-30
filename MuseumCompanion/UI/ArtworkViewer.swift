import SwiftUI
import UIKit

extension View {
    /// Opens the full-screen viewer (`ArtworkViewer`) when this artwork image is tapped: the image
    /// flies from here to fill the screen, and back here when the viewer closes.
    /// - Parameter cornerRadius: The image's own corner radius here, for the flight to match.
    func opensArtworkViewer(_ source: ArtworkImageSource, cornerRadius: CGFloat) -> some View {
        modifier(ArtworkViewerOpener(source: source, cornerRadius: cornerRadius))
    }
}

/// Presents `ArtworkViewer` over everything, with no system animation (the viewer animates
/// itself), on a clear background so the page shows through as the viewer fades.
private struct ArtworkViewerOpener: ViewModifier {
    let source: ArtworkImageSource
    let cornerRadius: CGFloat

    @State private var isPresented = false
    /// Hidden while the viewer's image stands in for it, so it doesn't show twice.
    @State private var isHidden = false
    @State private var location = SourceImageLocation()

    /// Something to show: the page's image, the museum's, or our high-res copy (a work saved
    /// without an image, whose page shows the copy).
    private var hasImage: Bool {
        source.preview != nil || source.fullSize != nil || HiResImages.shared.hasImage(forArtwork: source.artworkID)
    }

    func body(content: Content) -> some View {
        content
            .opacity(isHidden ? 0 : 1)
            .background(SourceImageAnchor(location: location))
            .contentShape(Rectangle())
            .onTapGesture {
                if hasImage { setPresented(true) }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(source.title)
            .accessibilityAddTraits(hasImage ? [.isImage, .isButton] : .isImage)
            .accessibilityHint(hasImage ? "Shows the image full screen, to zoom in." : "")
            .accessibilityAction {
                if hasImage { setPresented(true) }
            }
            .fullScreenCover(isPresented: $isPresented) {
                ArtworkViewer(source: source, sourceLocation: location, sourceCornerRadius: cornerRadius,
                              onSourceHidden: { hidden in withoutAnimation { isHidden = hidden } },
                              onClose: { setPresented(false) })
                    .presentationBackground(.clear)
            }
    }

    private func setPresented(_ presented: Bool) {
        withoutAnimation {
            isPresented = presented
            if !presented { isHidden = false }
        }
    }

    private func withoutAnimation(_ change: () -> Void) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction, change)
    }
}

/// Where the tapped image is on screen, read from UIKit when the viewer opens and closes: in the
/// window's coordinates (the viewer's too, wherever the image is, a sheet included), and current
/// after a rotation.
@MainActor
final class SourceImageLocation {
    fileprivate weak var view: UIView?

    /// The image's frame in window coordinates; nil once it's off the window.
    var frameInWindow: CGRect? {
        guard let view, view.window != nil else { return nil }
        return view.convert(view.bounds, to: nil)
    }
}

/// An empty view behind the tapped image, the same size, that `SourceImageLocation` measures.
private struct SourceImageAnchor: UIViewRepresentable {
    let location: SourceImageLocation

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        location.view = view
        return view
    }

    func updateUIView(_ view: UIView, context: Context) {
        location.view = view
    }
}

/// An artwork's image full screen, on the wall color, over everything ("step closer"): pinch,
/// double-tap and pan to look closer (`ZoomableImageView`). It shows the image its page showed at
/// once, then a sharper one once downloaded, keeping the zoom: our own high-res copy when there is
/// one (`HiResImages`), else the museum's (`ArtworkImageSource.fullSize`); if that fails or there's
/// none, the first image stays. With neither, it says the image is unavailable. The ✕, a drag down
/// at fit or VoiceOver's escape gesture closes it; a tap hides or shows the ✕ and the label. Unlike
/// the rest of the app, it turns to landscape with the phone.
struct ArtworkViewer: View {
    let source: ArtworkImageSource
    /// The tapped image, to open from and close onto.
    let sourceLocation: SourceImageLocation
    let sourceCornerRadius: CGFloat
    let onSourceHidden: (Bool) -> Void
    let onClose: () -> Void

    /// The longest side the viewer's images are kept at: more than twice an iPhone screen's long
    /// edge in pixels, room to zoom in on.
    static let maxPixelSize = 4096

    /// Viewers open now. While one is, the camera doesn't open by itself when the app comes back
    /// ("Open Camera Automatically"): it would replace the result or switch tabs under the viewer.
    static private(set) var openCount = 0

    @State private var image: UIImage?
    /// Which image `image` is.
    @State private var sharpness: Sharpness
    /// The page's remote image is still downloading: it wasn't at hand when the viewer opened.
    @State private var isLoadingPreview: Bool
    /// A sharper image is being looked up or downloaded.
    @State private var isLoadingFullSize: Bool
    @State private var showsChrome = true
    @State private var dismissProgress: CGFloat = 0
    @State private var closer = ZoomableImageCloser()
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOverEnabled
    @Environment(CloudSearch.self) private var search: CloudSearch?
    @Environment(\.galleryPalette) private var palette

    init(source: ArtworkImageSource, sourceLocation: SourceImageLocation, sourceCornerRadius: CGFloat,
         onSourceHidden: @escaping (Bool) -> Void, onClose: @escaping () -> Void) {
        self.source = source
        self.sourceLocation = sourceLocation
        self.sourceCornerRadius = sourceCornerRadius
        self.onSourceHidden = onSourceHidden
        self.onClose = onClose
        // The sharpest image straight away when it's still in memory from an earlier look.
        let preview = Self.previewOnHand(source.preview)
        let hiRes = HiResImages.shared.cachedImage(forArtwork: source.artworkID)
        let fullSize = hiRes != nil ? nil
            : source.fullSize.flatMap { RemoteImageCache.fullSize.image(for: Self.download($0, shapedLike: preview)) }
        _image = State(initialValue: hiRes ?? fullSize ?? preview)
        _sharpness = State(initialValue: hiRes != nil ? .hiRes : fullSize != nil ? .fullSize : .preview)
        _isLoadingPreview = State(initialValue: hiRes == nil && fullSize == nil && preview == nil && source.preview?.isFileURL == false)
        let mayHaveHiRes = source.artworkID.flatMap(HiResImages.museumID(of:)) != nil
        _isLoadingFullSize = State(initialValue: hiRes == nil
            && (mayHaveHiRes || (fullSize == nil && (source.fullSize != nil || source.searchID != nil))))
    }

    /// The image on screen, from least to most sharp.
    private enum Sharpness: Comparable {
        /// What the artwork's page shows.
        case preview
        /// The museum's own larger image.
        case fullSize
        /// Our high-res copy.
        case hiRes
    }

    var body: some View {
        ZoomableImageView(image: image, backdropColor: UIColor(palette.wall), label: source.title,
                          sourceFrame: { sourceLocation.frameInWindow },
                          sourceCornerRadius: sourceCornerRadius, reduceMotion: reduceMotion, closer: closer,
                          onTap: toggleChrome,
                          onDismissProgress: setDismissProgress,
                          onSourceHidden: onSourceHidden,
                          onClosed: onClose)
            .ignoresSafeArea()
            .overlay { placeholder }
            .overlay(alignment: .top) { chrome }
            .statusBarHidden()
            .persistentSystemOverlays(.hidden)
            .accessibilityAction(.escape) { closer.close() }
            .onAppear { Self.openCount += 1 }
            .onDisappear { Self.openCount -= 1 }
            .task { await loadPreview() }
            .task(id: source) { await loadSharper() }
    }

    /// The ✕, the work's one-line label, and a small spinner while the sharper image downloads.
    private var chrome: some View {
        HStack(spacing: 12) {
            Button("Close", systemImage: "xmark") { closer.close() }
                .labelStyle(.iconOnly)
                .font(.body.weight(.semibold))
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .controlSize(.large)
            TombstoneLine(title: source.title, byline: source.byline)
                .lineLimit(2)
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityHidden(true)
            if image != nil, isLoadingFullSize {
                GallerySpinner()
                    .accessibilityLabel("Loading a sharper image")
            }
        }
        .padding(.horizontal, 24)
        .padding(.top, 8)
        .opacity(showsChrome ? 1 - dismissProgress : 0)
        .allowsHitTesting(showsChrome && dismissProgress == 0)
        .animation(.easeInOut(duration: 0.2), value: showsChrome)
        .animation(.easeInOut(duration: 0.2), value: isLoadingFullSize)
    }

    /// Until there's an image: a spinner while one is on its way, else that there's none.
    @ViewBuilder
    private var placeholder: some View {
        if image == nil {
            Group {
                if isLoadingPreview || isLoadingFullSize {
                    GallerySpinner(size: 28)
                } else {
                    Text("Image unavailable")
                        .font(.galleryBody)
                        .foregroundStyle(.graphite)
                }
            }
            .opacity(1 - dismissProgress)
            .allowsHitTesting(false)
        }
    }

    private func toggleChrome() {
        // VoiceOver needs the ✕ on screen, and so does anyone looking at a screen with no image.
        guard !voiceOverEnabled, image != nil else { return }
        showsChrome.toggle()
    }

    /// Follows a drag down as it goes. Back to 0 (the image springing back), the ✕ and the title
    /// fade in with the image rather than at once.
    private func setDismissProgress(_ progress: CGFloat) {
        if progress == 0, dismissProgress != 0 {
            withAnimation(.easeOut(duration: 0.3)) { dismissProgress = 0 }
        } else {
            dismissProgress = progress
        }
    }

    /// The page's image, when it's at hand without waiting: the pack's file, or a remote image
    /// already loaded.
    private static func previewOnHand(_ url: URL?) -> UIImage? {
        guard let url else { return nil }
        if url.isFileURL { return UIImage(contentsOfFile: url.path(percentEncoded: false)) }
        return RemoteImageCache.shared.image(for: url)
    }

    /// What to download for the sharper image at `url`, given the image on hand: a portrait's
    /// Commons thumbnail no taller than the viewer keeps it.
    private static func download(_ url: URL, shapedLike image: UIImage?) -> URL {
        guard let image, image.size.width > 0, image.size.height > 0 else { return url }
        return MuseumImageURL.image(url, fitting: maxPixelSize, aspect: image.size.width / image.size.height)
    }

    /// The page's remote image, when it wasn't loaded yet (waiting for the page's own download if
    /// that's still going).
    private func loadPreview() async {
        guard isLoadingPreview, let url = source.preview else { return }
        let preview = await RemoteImageCache.shared.load(url)
        guard !Task.isCancelled else { return }
        if let preview, sharpness == .preview { image = preview }
        isLoadingPreview = false
    }

    /// The sharpest image there is: our high-res copy, else the museum's own.
    private func loadSharper() async {
        guard sharpness < .hiRes else {
            isLoadingFullSize = false
            return
        }
        isLoadingFullSize = true
        let hiRes = await HiResImages.shared.image(forArtwork: source.artworkID)
        guard !Task.isCancelled else { return }
        if let hiRes {
            image = hiRes
            sharpness = .hiRes
            isLoadingFullSize = false
        } else if sharpness < .fullSize {
            await loadFullSize()
        } else {
            isLoadingFullSize = false
        }
    }

    /// The museum's sharper image, looked up first in Search's details when that's where it is.
    private func loadFullSize() async {
        var url = source.fullSize
        if url == nil, let id = source.searchID, let search {
            isLoadingFullSize = true
            let details = try? await search.details(for: id)
            url = ArtworkImageSource.sharper(details?.imageURL, than: source.preview)
        }
        guard let url, !Task.isCancelled else {
            isLoadingFullSize = false
            return
        }
        isLoadingFullSize = true
        let fullSize = await RemoteImageCache.fullSize.load(Self.download(url, shapedLike: image))
        guard !Task.isCancelled else { return }
        isLoadingFullSize = false
        if let fullSize {
            image = fullSize
            sharpness = .fullSize
        }
    }
}

extension RemoteImageCache {
    /// Museums' large images, and our high-res copies from disk (`HiResImages`), for the
    /// full-screen viewer (`ArtworkViewer`). Wikimedia asks apps to say who they are (the same as the
    /// narration's lookups). The downloads have a disk cache of their own, so that a few large images
    /// don't push the rows' small ones out of `URLCache.shared`.
    static let fullSize: RemoteImageCache = {
        let configuration = URLSessionConfiguration.default
        configuration.httpAdditionalHeaders = ["User-Agent": "MuseumCompanion/0.1 (iOS prototype)"]
        configuration.timeoutIntervalForRequest = 30
        configuration.urlCache = URLCache(memoryCapacity: 0, diskCapacity: 300 * 1024 * 1024,
                                          directory: URL.cachesDirectory.appending(path: "FullSizeImages", directoryHint: .isDirectory))
        return RemoteImageCache(maxPixelSize: ArtworkViewer.maxPixelSize, costLimit: 100 * 1024 * 1024,
                                session: URLSession(configuration: configuration))
    }()
}
