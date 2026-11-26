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

    private var hasImage: Bool {
        source.preview != nil || source.fullSize != nil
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

/// An artwork's image full screen, on black, over everything: pinch, double-tap and pan to look
/// closer (`ZoomableImageView`). It shows the image its page showed at once, then the museum's
/// sharper one (`ArtworkImageSource.fullSize`) once downloaded, keeping the zoom; if that fails or
/// there's none, the first image stays. With neither, it says the image is unavailable. The ✕, a
/// drag down at fit or VoiceOver's escape gesture closes it; a tap hides or shows the ✕ and the
/// title. Unlike the rest of the app, it turns to landscape with the phone.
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
    @State private var hasFullSize: Bool
    /// The page's remote image is still downloading: it wasn't at hand when the viewer opened.
    @State private var isLoadingPreview: Bool
    /// The sharper image is being looked up or downloaded.
    @State private var isLoadingFullSize: Bool
    @State private var showsChrome = true
    @State private var dismissProgress: CGFloat = 0
    @State private var closer = ZoomableImageCloser()
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOverEnabled
    @Environment(CloudSearch.self) private var search: CloudSearch?

    init(source: ArtworkImageSource, sourceLocation: SourceImageLocation, sourceCornerRadius: CGFloat,
         onSourceHidden: @escaping (Bool) -> Void, onClose: @escaping () -> Void) {
        self.source = source
        self.sourceLocation = sourceLocation
        self.sourceCornerRadius = sourceCornerRadius
        self.onSourceHidden = onSourceHidden
        self.onClose = onClose
        // The sharper image straight away when it's still in memory from an earlier look.
        let preview = Self.previewOnHand(source.preview)
        let fullSize = source.fullSize.flatMap { RemoteImageCache.fullSize.image(for: Self.download($0, shapedLike: preview)) }
        _image = State(initialValue: fullSize ?? preview)
        _hasFullSize = State(initialValue: fullSize != nil)
        _isLoadingPreview = State(initialValue: fullSize == nil && preview == nil && source.preview?.isFileURL == false)
        _isLoadingFullSize = State(initialValue: fullSize == nil && (source.fullSize != nil || source.searchID != nil))
    }

    var body: some View {
        ZoomableImageView(image: image, label: source.title, sourceFrame: { sourceLocation.frameInWindow },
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
            .task(id: source.fullSize) { await loadFullSize() }
    }

    /// The ✕, the title, and a small spinner while the sharper image downloads.
    private var chrome: some View {
        HStack(spacing: 12) {
            Button("Close", systemImage: "xmark") { closer.close() }
                .labelStyle(.iconOnly)
                .font(.body.weight(.semibold))
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .controlSize(.large)
            Text(source.title)
                .font(.headline)
                .foregroundStyle(.white)
                .lineLimit(2)
                .shadow(color: .black.opacity(0.7), radius: 6)
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityHidden(true)
            if image != nil, isLoadingFullSize {
                ProgressView()
                    .tint(.white)
                    .accessibilityLabel("Loading a sharper image")
            }
        }
        .padding(.horizontal, 16)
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
                    ProgressView()
                        .controlSize(.large)
                        .tint(.white)
                } else {
                    VStack(spacing: 8) {
                        Image(systemName: "photo")
                            .font(.largeTitle)
                        Text("Image Unavailable")
                            .font(.headline)
                    }
                    .foregroundStyle(.white.opacity(0.6))
                    .accessibilityElement(children: .combine)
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
        if let preview, !hasFullSize { image = preview }
        isLoadingPreview = false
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
            hasFullSize = true
        }
    }
}

extension RemoteImageCache {
    /// Museums' large images, for the full-screen viewer (`ArtworkViewer`). Wikimedia asks apps to
    /// say who they are (the same as the narration's lookups). The downloads have a disk cache of
    /// their own, so that a few large images don't push the rows' small ones out of
    /// `URLCache.shared`.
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
