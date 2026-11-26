import ImageIO
import SwiftUI
import UIKit

/// An image from the web, kept in memory once loaded so rows of artworks scroll back without
/// reloading. Responses are also kept on disk by `URLCache.shared` (enlarged at launch).
struct RemoteImage<Placeholder: View>: View {
    let url: URL?
    var contentMode: ContentMode = .fill
    @ViewBuilder var placeholder: () -> Placeholder

    @State private var image: UIImage?

    var body: some View {
        Group {
            if let image {
                Image(uiImage: image).resizable().aspectRatio(contentMode: contentMode)
            } else {
                placeholder()
            }
        }
        .task(id: url) {
            guard let url else {
                image = nil
                return
            }
            if let cached = RemoteImageCache.shared.image(for: url) {
                image = cached
                return
            }
            image = nil
            image = await RemoteImageCache.shared.load(url)
        }
    }
}

extension RemoteImage where Placeholder == Color {
    init(url: URL?, contentMode: ContentMode = .fill) {
        self.init(url: url, contentMode: contentMode) { Color.secondary.opacity(0.15) }
    }
}

/// Decoded images by URL, in memory (evicted under memory pressure), each at most `maxPixelSize`
/// on its long side. Views asking for an image that's already downloading wait for that download
/// rather than starting another; it's cancelled once every one of them has stopped waiting.
@MainActor
final class RemoteImageCache {
    /// Images for rows and pages: up to 2,560 px, more than a phone's or an iPad's width needs.
    static let shared = RemoteImageCache(maxPixelSize: 2560, costLimit: 96 * 1024 * 1024, session: .shared)

    private let maxPixelSize: Int
    private let session: URLSession
    private let cache = NSCache<NSURL, UIImage>()
    private var downloads: [URL: Download] = [:]

    private struct Download {
        let task: Task<UIImage?, Never>
        /// Callers waiting for it.
        var waiting: Int
    }

    init(maxPixelSize: Int, costLimit: Int, session: URLSession) {
        self.maxPixelSize = maxPixelSize
        self.session = session
        cache.totalCostLimit = costLimit
    }

    func image(for url: URL) -> UIImage? {
        cache.object(forKey: url as NSURL)
    }

    /// The image at `url`, or nil when it can't be had (or every caller waiting for it was cancelled).
    func load(_ url: URL) async -> UIImage? {
        if let cached = image(for: url) { return cached }
        let task: Task<UIImage?, Never>
        if let download = downloads[url] {
            task = download.task
            downloads[url]?.waiting += 1
        } else {
            task = Task { await download(url) }
            downloads[url] = Download(task: task, waiting: 1)
        }
        let image = await withTaskCancellationHandler {
            await task.value
        } onCancel: {
            Task { @MainActor in self.stopWaiting(for: url, task: task) }
        }
        if downloads[url]?.task == task { downloads[url] = nil }
        return image
    }

    private func stopWaiting(for url: URL, task: Task<UIImage?, Never>) {
        guard var download = downloads[url], download.task == task else { return }
        download.waiting -= 1
        if download.waiting > 0 {
            downloads[url] = download
        } else {
            downloads[url] = nil
            task.cancel()
        }
    }

    private func download(_ url: URL) async -> UIImage? {
        do {
            let (data, response) = try await session.data(from: url)
            if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) { return nil }
            // Decode off the main thread: a full row of images would stutter the scroll otherwise.
            let maxPixelSize = maxPixelSize
            let decoded = await Task.detached(priority: .userInitiated) {
                Self.decode(data, maxPixelSize: maxPixelSize)
            }.value
            guard let decoded, let cgImage = decoded.cgImage else { return nil }
            cache.setObject(decoded, forKey: url as NSURL, cost: cgImage.bytesPerRow * cgImage.height)
            return decoded
        } catch {
            return nil
        }
    }

    /// `data`'s image, decoded now (not when first drawn) and upright, at most `maxPixelSize` on its
    /// long side. A larger image is decoded at a half, a quarter… of its size, which ImageIO's JPEG
    /// decoder produces directly; any other size would decode the whole image first (an 8,000 px
    /// original takes 250 MB for a moment) and then shrink it.
    nonisolated private static func decode(_ data: Data, maxPixelSize: Int) -> UIImage? {
        let sourceOptions = [kCGImageSourceShouldCache: false] as CFDictionary
        guard let source = CGImageSourceCreateWithData(data as CFData, sourceOptions),
              let properties = CGImageSourceCopyPropertiesAtIndex(source, 0, sourceOptions) as? [CFString: Any],
              let width = properties[kCGImagePropertyPixelWidth] as? Int,
              let height = properties[kCGImagePropertyPixelHeight] as? Int else { return nil }
        var side = max(width, height)
        let isUpright = (properties[kCGImagePropertyOrientation] as? Int).map { $0 == 1 } ?? true
        if side <= maxPixelSize, isUpright {
            // Small enough as it is: decoded whole, which takes far less memory on the way than the
            // thumbnail call below.
            let options = [kCGImageSourceShouldCacheImmediately: true] as CFDictionary
            return CGImageSourceCreateImageAtIndex(source, 0, options).map { UIImage(cgImage: $0) }
        }
        while side > maxPixelSize { side = (side + 1) / 2 }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true,
            kCGImageSourceThumbnailMaxPixelSize: side,
        ]
        return CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary).map { UIImage(cgImage: $0) }
    }
}
