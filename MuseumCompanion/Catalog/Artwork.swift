import Foundation

/// One artwork from an installed museum pack (see docs/cloud-data.md and `PackArtwork`).
struct Artwork: Identifiable, Hashable, Sendable {
    /// Unique across museums: `<museum-id>/<object-number>`, e.g. "rijksmuseum/SK-C-5".
    let id: String
    /// The museum's own object number, e.g. "s0005V1962" or "SK-C-5". Unique within its museum.
    let objectNumber: String
    /// The museum's slug, e.g. "rijksmuseum".
    let museumID: String
    /// e.g. "Rijksmuseum", "Van Gogh Museum".
    let museumName: String
    let title: String
    let artist: String?
    /// e.g. "Vincent van Gogh (1853 - 1890), Arles, January 1889" or "Rembrandt van Rijn, 1642".
    let creatorInfo: String?
    /// e.g. "oil on canvas, 82 cm x 114 cm"
    let details: String?
    /// The museum's own English text, when it has one.
    let writeup: String?
    /// A description in the museum's own language when there's no English one (field name is historical).
    let writeupDutch: String?
    /// The work's page on the museum's website.
    let url: URL?
    /// The pack's image of the work (long edge 512 px), on this device.
    let localImageURL: URL?
    /// A larger remote image (e.g. the museum's IIIF server), if the museum has one.
    let imageURL: URL?
    let onView: Bool
    /// Pre-resolved English Wikipedia article about this artwork, if one exists.
    let wikipediaTitle: String?
    /// Pre-resolved English Wikipedia article about the artist.
    let artistWikipediaTitle: String?
    /// The museum's gallery wall text, in English.
    let galleryText: String?
    /// Ownership history from the museum's record, archive citations removed, in English.
    let provenance: String?
    /// Wikidata item for this artwork, e.g. "Q219831".
    let wikidataID: String?
    /// Wikidata item for the artist.
    let artistWikidataID: String?
    /// Pre-resolved Dutch Wikipedia articles (used when there's no English one).
    let dutchWikipediaTitle: String?
    let artistDutchWikipediaTitle: String?
    /// The narration written ahead of time in the cloud: spoken after the title and artist, with no
    /// live writing. Nil means the narration is written live from `sources` or the open web.
    let narration: String?
    /// Source material gathered ahead of time (Wikipedia, Wikidata, …). When non-empty it's used
    /// instead of live web requests, for the narration and for follow-up questions.
    let sources: [PackSource]

    static func globalID(museumID: String, objectNumber: String) -> String {
        "\(museumID)/\(objectNumber)"
    }

    /// Whether the narration was written ahead of time (spoken as is) rather than written live.
    var hasStoredNarration: Bool {
        guard let narration else { return false }
        return !narration.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    /// An artwork from a pack's `artworks.json`, with its image resolved inside the pack folder.
    init(_ record: PackArtwork, museum: PackMuseumInfo, packDirectory: URL) {
        id = Self.globalID(museumID: museum.id, objectNumber: record.id)
        objectNumber = record.id
        museumID = museum.id
        museumName = museum.name
        title = record.title
        artist = record.artist
        creatorInfo = record.creatorInfo
        details = record.details
        writeup = record.writeup
        writeupDutch = record.writeupDutch
        url = record.url.flatMap { URL(string: $0) }
        localImageURL = PackPath.resolve(record.image, in: packDirectory)
        imageURL = record.imageURL.flatMap { URL(string: $0) }
        onView = record.onView ?? true
        wikipediaTitle = record.wikipediaTitle
        artistWikipediaTitle = record.artistWikipediaTitle
        galleryText = record.galleryText
        provenance = record.provenance
        wikidataID = record.wikidataID
        artistWikidataID = record.artistWikidataID
        dutchWikipediaTitle = record.dutchWikipediaTitle
        artistDutchWikipediaTitle = record.artistDutchWikipediaTitle
        narration = record.narration
        sources = record.sources ?? []
    }
}
