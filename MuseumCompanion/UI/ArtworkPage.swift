import SwiftUI

/// The one artwork page, shared by Identify's result, a work opened from Search and a saved work
/// (docs/design/prototypes/BRIEF.md, "One artwork page, one spacing"):
///
/// - the work, filling the text column at its true proportions; tap it to step closer (the viewer)
/// - 16 below: its label, lined up with the work's left edge
/// - 20 below: the action line, Like and the note
/// - 22 below: when and where you saw it; 16 below that: your note
/// - 24 below: the narration or the museum's description (`description`), then `footer`
///
/// It's the page's content: each page puts it in its own scroll view, with its own bars.
struct ArtworkPage<Description: View, Footer: View>: View {
    let work: HungWork.Source
    /// What the viewer opens.
    let viewer: ArtworkImageSource
    let label: TombstoneLabel
    /// When it was collected (identified at the museum where it hangs), if it was.
    var collectedOn: Date?
    /// What Like saves.
    let likeItem: SavedArtwork
    let myMuseum: MyMuseum
    var openArtist: (() -> Void)?
    var openMuseum: (() -> Void)?
    /// When and where the visitor last saw it, if they have.
    var visit: HistoryEntry?
    /// Where the visitor's notes are kept. Nil leaves notes off the page.
    var notes: IdentificationHistory?
    /// A graphite line under the label: why a work identified just now wasn't collected.
    var labelLine: LabelLine?
    @ViewBuilder var description: () -> Description
    @ViewBuilder var footer: () -> Footer

    @State private var isEditingNote = false
    /// Your Visits, for when you collected the work (on every artwork page, wherever it's opened).
    @Environment(IdentificationHistory.self) private var visits: IdentificationHistory?
    /// Take a Photo to Identify: while it's on, a work collected with a photo shows it (`PhotoStack`).
    @AppStorage(AppSettings.takesPhotoKey) private var showsPhotos = AppSettings.takesPhotoDefault

    /// Your photo of the work, when you collected it with one.
    private var photoURL: URL? {
        guard showsPhotos else { return nil }
        return visits?.collectedPhotoURL(for: likeItem.artworkID)
    }

    /// The work for View at scale, when its size is known.
    private var scaleWork: ScaleWork? {
        label.size.map { size in
            ScaleWork(id: likeItem.artworkID, label: label, size: size, source: work, artworkID: likeItem.artworkID,
                      collectedOn: collectedOn ?? visits?.collectedDate(for: likeItem.artworkID),
                      isLiked: myMuseum.isFavorite(likeItem.artworkID))
        }
    }

    var body: some View {
        let note = notes?.note(for: likeItem.artworkID)
        VStack(alignment: .leading, spacing: 0) {
            Group {
                if let photoURL, let photo = CollectedPhotos.image(at: photoURL) {
                    PhotoStack(work: work, aspectRatio: label.size?.aspectRatio, viewer: viewer,
                               photo: photo, photoURL: photoURL)
                } else {
                    // Our high-res copy as soon as the page opens: the work sharpens here, and the
                    // viewer and View at scale open with it already in hand.
                    HungWork(source: work, aspectRatio: label.size?.aspectRatio, hiResArtworkID: likeItem.artworkID)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        // The tap inside the press: an inner gesture wins, and the press's finger
                        // tracking ends on every touch, so outside it took the tap and the viewer
                        // never opened.
                        .opensArtworkViewer(viewer, cornerRadius: 0)
                }
            }
            .opensViewAtScale(scaleWork)
            .padding(.top, 16)
            // Collected just now: your photo joins the work once it's saved.
            .animation(.snappy, value: photoURL)

            Tombstone(label: label, collectedOn: collectedOn ?? visits?.collectedDate(for: likeItem.artworkID),
                      isLiked: myMuseum.isFavorite(likeItem.artworkID), openArtist: openArtist, openMuseum: openMuseum)
                .padding(.top, 16)
            if let labelLine {
                labelLine
                    .padding(.top, 10)
            }

            HStack(spacing: 26) {
                LikeButton(isLiked: myMuseum.isFavorite(likeItem.artworkID)) { myMuseum.toggleFavorite(likeItem) }
                if notes != nil {
                    Button { isEditingNote = true } label: {
                        HStack(spacing: 8) {
                            Image(systemName: "pencil")
                                .font(.system(size: 17))
                                .frame(width: 20, height: 20)
                            Text(note == nil ? "Add a note" : "Edit note")
                        }
                    }
                    .buttonStyle(.inkText)
                }
            }
            .padding(.top, 20)

            if let visit {
                VisitLine(visit: visit)
                    .padding(.top, 22)
            }
            if let note {
                NoteOnWall(note: note) { isEditingNote = true }
                    .padding(.top, visit == nil ? 22 : 16)
            }

            description()
                .padding(.top, 24)
            footer()
        }
        .padding(.horizontal, 24)
        .frame(maxWidth: .infinity, alignment: .leading)
        .sheet(isPresented: $isEditingNote) {
            if let notes {
                NoteEditor(original: note ?? "", artworkTitle: likeItem.title) { text in
                    notes.setNote(text, forArtwork: likeItem.artworkID)
                }
                .onAppear { notes.noteEditorOpened() }
                .onDisappear { notes.noteEditorClosed() }
            }
        }
    }
}

extension ArtworkPage where Footer == EmptyView {
    init(work: HungWork.Source, viewer: ArtworkImageSource, label: TombstoneLabel, collectedOn: Date? = nil,
         likeItem: SavedArtwork, myMuseum: MyMuseum, openArtist: (() -> Void)? = nil, openMuseum: (() -> Void)? = nil,
         visit: HistoryEntry? = nil, notes: IdentificationHistory? = nil, labelLine: LabelLine? = nil,
         @ViewBuilder description: @escaping () -> Description) {
        self.init(work: work, viewer: viewer, label: label, collectedOn: collectedOn, likeItem: likeItem,
                  myMuseum: myMuseum, openArtist: openArtist, openMuseum: openMuseum, visit: visit, notes: notes,
                  labelLine: labelLine, description: description, footer: { EmptyView() })
    }
}

/// One quiet graphite line under a label ("Not collected: you weren't at the Van Gogh Museum.
/// It's in your Visits."), ending with a Settings button when there's something to turn on.
struct LabelLine: View {
    let text: String
    var settings: (() -> Void)?

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Text(text)
                .font(.detail)
                .foregroundStyle(.graphite)
            if let settings {
                Button("Settings", action: settings)
                    .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                    .buttonStyle(.inkText)
            }
        }
    }
}

/// "Seen 22 November 2026, 15:42, at the Rijksmuseum": the visitor's record, with the label.
struct VisitLine: View {
    let visit: HistoryEntry

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "clock")
                .font(.system(size: 15))
                .accessibilityHidden(true)
            Text(Self.text(for: visit))
                .font(.newsreader(15, relativeTo: .subheadline))
        }
        .foregroundStyle(.graphite)
        .accessibilityElement(children: .combine)
    }

    static func text(for visit: HistoryEntry) -> String {
        let day = visit.date.formatted(Date.FormatStyle(date: .long, time: .omitted, locale: Locale(identifier: "en_GB")))
        let time = visit.date.formatted(date: .omitted, time: .shortened)
        let place = visit.museumName.map { ", at the \($0)" } ?? ""
        return "Seen \(day), \(time)\(place)"
    }
}

/// The visitor's note, on the wall under the label: "YOUR NOTE", then the note. Tap it to edit.
struct NoteOnWall: View {
    let note: String
    let edit: () -> Void

    var body: some View {
        Button(action: edit) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Your note").eyebrow()
                Text(note)
                    .font(.galleryBody)
                    .foregroundStyle(.ink)
                    .multilineTextAlignment(.leading)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
        .accessibilityHint("Edit your note")
    }
}

/// Wall text: narration or a museum's description, 19 pt. When it opens with the work's title
/// ("The Milkmaid, by Johannes Vermeer."), the title is in italics, as titles always are.
struct WallText: View {
    let text: String
    var title: String?

    var body: some View {
        Text(attributed)
            .font(.wallText)
            .foregroundStyle(.ink)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var attributed: AttributedString {
        var result = AttributedString(text)
        if let title, !title.isEmpty, text.hasPrefix(title), let range = result.range(of: title) {
            result[range].inlinePresentationIntent = .emphasized
        }
        return result
    }
}

// MARK: - Labels from today's data

extension TombstoneLabel {
    /// An artwork from a downloaded museum.
    init(_ artwork: Artwork, city: String? = nil) {
        self.init(title: artwork.title, artist: artwork.artist, creatorInfo: artwork.creatorInfo,
                  details: artwork.details, museum: artwork.museumName, city: city,
                  objectNumber: artwork.objectNumber)
        if let corrected = SizeCorrections.size(for: artwork.id) { size = corrected }
    }

    /// A saved artwork: from its museum's download while it's installed, else from what was saved with it.
    init(_ item: SavedArtwork, artwork: Artwork? = nil, city: String? = nil) {
        if let artwork {
            self.init(artwork, city: city)
        } else {
            self.init(title: item.title, creatorInfo: item.creatorInfo, details: nil, museum: item.museumName,
                      city: city, objectNumber: Self.objectNumber(inID: item.artworkID))
            size = SizeCorrections.size(for: item.artworkID) ?? item.size
        }
    }

    /// An artwork in Search, with its details once they've loaded.
    init(_ summary: CloudArtworkSummary, details: CloudArtworkDetails?, city: String? = nil) {
        self.init(title: summary.title, artist: summary.artist, creatorInfo: details?.creatorInfo,
                  details: details?.details, museum: summary.museumName, city: city,
                  objectNumber: Self.objectNumber(inID: summary.id))
        if date == nil { date = summary.year.map(String.init) }
        if let corrected = SizeCorrections.size(for: summary.id) { size = corrected }
    }

    /// "SK-C-5" out of "rijksmuseum/SK-C-5".
    private static func objectNumber(inID id: String) -> String? {
        guard let slash = id.firstIndex(of: "/") else { return nil }
        let number = id[id.index(after: slash)...]
        return number.isEmpty ? nil : String(number)
    }
}

extension ArtworkCatalog {
    /// The city of a downloaded museum, for labels ("Rijksmuseum, Amsterdam").
    func city(ofMuseum museumID: String) -> String? {
        museums.first { $0.id == museumID }?.city
    }

    /// The city of an artwork's museum, while it's downloaded.
    func city(of artwork: Artwork?) -> String? {
        artwork.flatMap { city(ofMuseum: $0.museumID) }
    }
}
