import SwiftUI

/// A work's label, as a museum hangs it: left-aligned under the work, lined up with its left edge,
/// 16 pt below it. Never in a box, card or pill.
///
/// The full form is for a work's own page; the short form (artist, then *Title*, date) for rows and
/// walls of works. A collected work's full label ends "Collected 22 November 2026" and the red dot;
/// the short form puts the dot, and the star for a liked work, after the title.
struct Tombstone: View {
    enum Form {
        case full
        case short
    }

    let label: TombstoneLabel
    var form: Form = .full
    /// When the work was collected (identified at the museum where it hangs), if it was.
    var collectedOn: Date?
    var isLiked = false
    /// Makes the artist's name a link (to their page in Search). Drawn like the rest of the label.
    var openArtist: (() -> Void)?
    /// Makes the museum's name a link (to its page).
    var openMuseum: (() -> Void)?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let artist = label.artist {
                linked(artist, to: .artist)
                    .font(.labelArtist)
                    .foregroundStyle(.ink)
            }
            if form == .full, let aboutArtist = label.aboutArtist {
                Text(aboutArtist).detailStyle()
            }
            titleLine
                .padding(.top, form == .full ? 6 : 2)
            if form == .full {
                if let mediumAndSize = label.mediumAndSize {
                    Text(mediumAndSize).detailStyle()
                        .padding(.top, 6)
                }
                museumLine
                if let collectedOn {
                    CollectedLine(date: collectedOn)
                        .padding(.top, 6)
                }
            }
        }
        .multilineTextAlignment(.leading)
        .environment(\.openURL, OpenURLAction { url in
            switch url {
            case LabelLink.artist.url: openArtist?()
            case LabelLink.museum.url: openMuseum?()
            default: return .systemAction
            }
            return .handled
        })
    }

    /// "*The Milkmaid*, c. 1660", then the marks the work carries.
    private var titleLine: some View {
        HStack(alignment: .firstTextBaseline, spacing: 7) {
            Text(label.titleAndDate)
                .font(.labelTitle)
                .foregroundStyle(.ink)
            if form == .short, collectedOn != nil {
                RedDot()
                    .alignmentGuide(.firstTextBaseline) { $0[.bottom] }
            }
            if isLiked {
                LikedMark()
                    .alignmentGuide(.firstTextBaseline) { $0[.bottom] - 1.5 }
            }
        }
    }

    /// "Rijksmuseum, Amsterdam · SK-A-2344"
    @ViewBuilder private var museumLine: some View {
        if let museum = label.museum {
            linked(museum, to: .museum, then: label.afterMuseum).detailStyle()
        } else if let afterMuseum = label.afterMuseum {
            Text(afterMuseum).detailStyle()
        }
    }

    private enum LabelLink: String {
        case artist
        case museum

        var url: URL { URL(string: "artroom-label://\(rawValue)")! }
    }

    /// `text`, as a link when there's somewhere for it to go, followed by `rest`. A link inside the
    /// text rather than a button beside it, so a long museum line still wraps like one line of text.
    private func linked(_ text: String, to link: LabelLink, then rest: String? = nil) -> Text {
        var attributed = AttributedString(text)
        let hasDestination = (link == .artist ? openArtist : openMuseum) != nil
        if hasDestination { attributed.link = link.url }
        if let rest { attributed += AttributedString(rest) }
        return Text(attributed)
    }
}

/// "Collected 22 November 2026", and the red dot.
struct CollectedLine: View {
    let date: Date

    var body: some View {
        HStack(spacing: 7) {
            Text(Self.text(for: date)).detailStyle()
            RedDot()
        }
        .accessibilityElement(children: .combine)
        // For the collecting walkthrough's spotlight; nothing else reads it.
        .walkthroughSpot(.collectedLine)
    }

    /// "Collected today", else "Collected 22 November 2026" (day, month, year, as museums write it).
    static func text(for date: Date, now: Date = .now, calendar: Calendar = .current) -> String {
        if calendar.isDate(date, inSameDayAs: now) { return "Collected today" }
        let style = Date.FormatStyle(date: .long, time: .omitted, locale: Locale(identifier: "en_GB"), calendar: calendar)
        return "Collected \(date.formatted(style))"
    }
}

/// The one-line label: "*The Night Watch*  Rembrandt van Rijn, 1642", wrapping like one line of text.
struct TombstoneLine: View {
    let title: String
    /// The artist and the year.
    let byline: String?

    init(label: TombstoneLabel) {
        self.init(title: label.title, byline: label.artistAndDate)
    }

    init(title: String, byline: String?) {
        self.title = title
        self.byline = byline
    }

    var body: some View {
        let title = Text(title).italic().font(.labelTitle).foregroundStyle(.ink)
        if let byline {
            Text("\(title)\u{2002}\(Text(byline).font(.detail).foregroundStyle(.graphite))")
        } else {
            title
        }
    }
}

extension TombstoneLabel {
    /// "*The Milkmaid*, c. 1660", with the title in italics.
    var titleAndDate: AttributedString {
        var line = AttributedString(title)
        line.inlinePresentationIntent = .emphasized
        if let date { line += AttributedString(", \(date)") }
        return line
    }
}

private extension Text {
    /// Label details: 13 pt graphite, tabular figures. Links in them are graphite too, with no underline.
    func detailStyle() -> some View {
        font(.detail)
            .foregroundStyle(.graphite)
            .tint(GalleryColor(token: .graphite))
    }
}

#Preview {
    let milkmaid = TombstoneLabel(artist: "Johannes Vermeer", aboutArtist: "Dutch, 1632–1675", title: "The Milkmaid",
                                  date: "c. 1660", medium: "Oil on canvas", size: .init(heightCM: 45.5, widthCM: 41),
                                  museum: "Rijksmuseum", city: "Amsterdam", objectNumber: "SK-A-2344")
    VStack(alignment: .leading, spacing: 32) {
        Tombstone(label: milkmaid, collectedOn: .now, openArtist: {}, openMuseum: {})
        Tombstone(label: milkmaid, form: .short, collectedOn: .now, isLiked: true)
        TombstoneLine(label: milkmaid)
    }
    .padding(24)
    .roomWall(.galleryWhite)
    .onAppear(perform: Newsreader.register)
}
