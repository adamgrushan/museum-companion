import Foundation

/// Where an artwork's picture comes from: the small image its page shows at once, and a larger one
/// to zoom into in the full-screen viewer (`ArtworkViewer`): our own high-res copy when there is one
/// (`HiResImages`), else the museum's own.
struct ArtworkImageSource: Hashable, Sendable {
    /// Long edge to ask a museum's server for, for the viewer: enough to zoom into, while
    /// downloading in a second or two.
    static let zoomPixels = 3840
    /// Long edge to ask for to fill a phone's width, on a page without a downloaded image.
    static let screenPixels = 1280

    /// For VoiceOver and the viewer's caption.
    let title: String
    /// What the artwork's page shows: the pack's image on this device (long edge 512 px), or a
    /// remote image (kept in `RemoteImageCache` once loaded).
    let preview: URL?
    /// The museum's own image at a size to zoom into. Nil when the museum has none, gives only a
    /// web page showing it, or offers just the one size `preview` already is.
    let fullSize: URL?
    /// Set when `fullSize` is still to be found in the artwork's Search details
    /// (`CloudSearch.details(for:)`): an artwork favorited from Search, whose museum isn't
    /// downloaded, was saved with Search's small image only.
    let searchID: String?
    /// "Rembrandt van Rijn, 1642": the viewer's one-line label under the title.
    var byline: String?
    /// `Artwork.id` (`<museum-id>/<object-number>`): to find the high-res copy (`HiResImages`).
    var artworkID: String? = nil
}

extension ArtworkImageSource {
    /// An artwork from a downloaded museum: its pack image, else (an image missing from the pack)
    /// the museum's remote image, as `ArtworkImageView` shows them.
    init(_ artwork: Artwork) {
        let preview = artwork.localImageURL ?? artwork.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: Self.screenPixels) }
        self.init(title: artwork.title, preview: preview,
                  fullSize: Self.sharper(artwork.imageURL, than: preview), searchID: nil,
                  byline: TombstoneLabel(artwork).artistAndDate, artworkID: artwork.id)
    }

    /// A saved artwork: from its pack while its museum is downloaded, else from the image saved
    /// with it: the museum's own, or Search's small image for one favorited from Search.
    init(_ item: SavedArtwork, artwork: Artwork?) {
        if let artwork {
            self.init(artwork)
            return
        }
        let preview = item.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: Self.screenPixels) }
        let fullSize = Self.sharper(item.imageURL, than: preview)
        self.init(title: item.title, preview: preview, fullSize: fullSize,
                  searchID: fullSize == nil ? item.artworkID : nil, byline: TombstoneLabel(item).artistAndDate,
                  artworkID: item.artworkID)
    }

    /// An artwork in Search: its small image, and the museum's own once its details have loaded,
    /// or at once from its pack's record (`artwork`) while its museum is downloaded.
    init(_ summary: CloudArtworkSummary, details: CloudArtworkDetails?, artwork: Artwork?) {
        self.init(title: summary.title, preview: summary.imageURL,
                  fullSize: Self.sharper(details?.imageURL ?? artwork?.imageURL, than: summary.imageURL), searchID: nil,
                  byline: summary.byline, artworkID: summary.id)
    }

    /// The museum's image at the viewer's size, unless it is the preview itself.
    static func sharper(_ museumImage: URL?, than preview: URL?) -> URL? {
        guard let url = museumImage.flatMap({ MuseumImageURL.image(from: $0, pixels: zoomPixels) }),
              url != preview else { return nil }
        return url
    }
}

/// Museums' own image URLs (`imageURL` in the packs and in Search's details) as images of about a
/// chosen size. Most are images at the one size the museum offers and are used as they are; these
/// are rewritten:
/// - Wikimedia Commons file pages (`/wiki/File:…`) are web pages. Special:FilePath redirects to the
///   image, as a thumbnail at one of Commons' standard widths (the original when that's smaller).
/// - IIIF images (`…/<region>/<size>/<rotation>/default.jpg`) are asked for at the size wanted, up
///   to `iiifPixels`.
/// - SMK's download links serve the full-resolution original (80 MB for a painting); the IIIF URL
///   inside them is asked for at the size wanted instead.
/// - A URL ending in a slash is a web page showing the image (the Dahesh Museum's portfolio
///   pages): there's no image to show.
/// - The Art Institute of Chicago's image server answers apps with a bot check (a web page) rather
///   than the image: no image to show either.
enum MuseumImageURL {
    /// Widths Commons renders thumbnails at; it serves other widths at the next one up.
    static let commonsWidths = [250, 330, 500, 960, 1280, 1920, 3840]
    /// The largest IIIF size asked for. The National Gallery of Art's own links ask for 3,000 px,
    /// and the Rijksmuseum's, the V&A's and SMK's servers serve it; a larger size risks a server's
    /// limit.
    static let iiifPixels = 3000

    /// The image at `url` at about `pixels` on its long edge (on its width, from Commons), or at
    /// the museum's one size; nil when there's no image to be had from it (a web page, or the Art
    /// Institute of Chicago's bot check).
    static func image(from url: URL, pixels: Int) -> URL? {
        guard let host = url.host()?.lowercased(),
              let components = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return url }
        let path = components.percentEncodedPath
        if host == "commons.wikimedia.org", path.hasPrefix("/wiki/File:") {
            let name = path.dropFirst("/wiki/File:".count)
            let width = commonsWidths.first { $0 >= pixels } ?? commonsWidths[commonsWidths.count - 1]
            return URL(string: "https://commons.wikimedia.org/wiki/Special:FilePath/\(name)?width=\(width)")
        }
        if host == "api.smk.dk", let original = smkImage(inDownloadPath: path) {
            return iiif(original, pixels: pixels) ?? original
        }
        if path.hasSuffix("/") || host.hasSuffix("artic.edu") { return nil }
        return iiif(url, pixels: pixels) ?? url
    }

    /// `url` (from `image(from:pixels:)`) for an image `aspect` wide (width ÷ height): a Commons
    /// thumbnail at the widest of Commons' widths at which it's at most `pixels` tall as well, as a
    /// portrait would otherwise download larger than the app keeps it. Other URLs are unchanged.
    static func image(_ url: URL, fitting pixels: Int, aspect: Double) -> URL {
        guard url.host()?.lowercased() == "commons.wikimedia.org", aspect > 0,
              var components = URLComponents(url: url, resolvingAgainstBaseURL: false),
              let width = components.queryItems?.first(where: { $0.name == "width" })?.value.flatMap({ Int($0) }),
              let fitting = commonsWidths.last(where: { $0 <= width && Double($0) / aspect <= Double(pixels) }),
              fitting != width else { return url }
        components.queryItems = [URLQueryItem(name: "width", value: String(fitting))]
        return components.url ?? url
    }

    /// A IIIF image URL with its size set to fit in `pixels` (at most `iiifPixels`) a side; nil
    /// when `url` isn't a IIIF image URL.
    private static func iiif(_ url: URL, pixels: Int) -> URL? {
        guard var components = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return nil }
        var segments = components.percentEncodedPath.split(separator: "/", omittingEmptySubsequences: false).map(String.init)
        guard segments.count >= 5,
              segments[segments.count - 1].wholeMatch(of: /[a-z]+\.(jpg|jpeg|png|webp)/) != nil,
              segments[segments.count - 2].wholeMatch(of: /!?\d+(\.\d+)?/) != nil,
              segments[segments.count - 3].removingPercentEncoding?.wholeMatch(of: /\^?(full|max|!?\d*,\d*|pct:[\d.]+)/) != nil
        else { return nil }
        let side = min(pixels, iiifPixels)
        segments[segments.count - 3] = "!\(side),\(side)"
        components.percentEncodedPath = segments.joined(separator: "/")
        return components.url
    }

    /// The image inside an SMK download link (`/api/v1/download/<base64 JSON>/<name>.jpg`, the
    /// JSON a list of `{"img_url": …}`).
    private static func smkImage(inDownloadPath path: String) -> URL? {
        struct Item: Decodable { let img_url: String }
        let segments = path.split(separator: "/")
        guard let index = segments.firstIndex(of: "download"), index + 1 < segments.count else { return nil }
        let token = String(segments[index + 1])
        var base64 = (token.removingPercentEncoding ?? token)
            .replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        base64 += String(repeating: "=", count: (4 - base64.count % 4) % 4)
        guard let data = Data(base64Encoded: base64),
              let items = try? JSONDecoder().decode([Item].self, from: data) else { return nil }
        return items.first.flatMap { URL(string: $0.img_url) }
    }
}
