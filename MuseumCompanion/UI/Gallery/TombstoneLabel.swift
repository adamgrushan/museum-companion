import Foundation

/// What a work's label says, line by line, in the order a museum hangs it (BRIEF.md, "The tombstone"):
///
///     Johannes Vermeer                     artist
///     Dutch, 1632–1675                     about the artist
///     The Milkmaid, c. 1660                title (italic), date
///     Oil on canvas, 45.5 × 41 cm          medium, size (height × width)
///     Rijksmuseum, Amsterdam · SK-A-2344   museum, city · object number
///
/// Museum downloads don't have these as separate fields yet, so `init(title:creatorInfo:details:…)`
/// reads them out of the free text they do have ("Vincent van Gogh (1853 - 1890), Arles, June 1888",
/// "oil on canvas, height 190 cm x width 200 cm").
struct TombstoneLabel: Hashable, Sendable {
    var artist: String?
    /// Nationality and life dates, as far as they're known: "Dutch, 1632–1675".
    var aboutArtist: String?
    var title: String
    /// In the museum's own wording: "c. 1660", "1887–88".
    var date: String?
    /// "Oil on canvas"
    var medium: String?
    /// The work's size in centimeters, height × width, when the museum gives it.
    var size: Size?
    var museum: String?
    var city: String?
    var objectNumber: String?

    struct Size: Hashable, Sendable {
        var heightCM: Double
        var widthCM: Double

        /// Width over height, for hanging the work at its true proportions.
        var aspectRatio: CGFloat { CGFloat(widthCM / heightCM) }
    }

    init(artist: String? = nil, aboutArtist: String? = nil, title: String, date: String? = nil,
         medium: String? = nil, size: Size? = nil, museum: String? = nil, city: String? = nil,
         objectNumber: String? = nil) {
        self.artist = artist
        self.aboutArtist = aboutArtist
        self.title = title
        self.date = date
        self.medium = medium
        self.size = size
        self.museum = museum
        self.city = city
        self.objectNumber = objectNumber
    }

    /// A label read from a museum download's free text.
    /// - Parameters:
    ///   - artist: The artist's name on its own, when the download has it; else it's read from `creatorInfo`.
    ///   - creatorInfo: e.g. "Vincent van Gogh (1853 - 1890), Arles, June 1888" or "Frans Hals, c. 1637".
    ///   - details: e.g. "oil on canvas, 65 cm x 81.5 cm" or "canvas, oil paint; 73 cm × 56 cm".
    init(title: String, artist: String? = nil, creatorInfo: String?, details: String?,
         museum: String?, city: String? = nil, objectNumber: String? = nil) {
        let creator = Self.readCreator(creatorInfo, artist: artist)
        let work = Self.readDetails(details)
        self.init(artist: creator.artist, aboutArtist: creator.lifeDates, title: title, date: creator.date,
                  medium: work.medium, size: work.size, museum: museum, city: city, objectNumber: objectNumber)
    }

    // MARK: Lines

    /// "Oil on canvas, 45.5 × 41 cm"
    var mediumAndSize: String? {
        let parts = [medium, size.map(Self.format)].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: ", ")
    }

    /// "Rijksmuseum, Amsterdam · SK-A-2344", without the museum's name (it's drawn as a link).
    var afterMuseum: String? {
        var text = city.map { ", \($0)" } ?? ""
        if let objectNumber, !objectNumber.isEmpty {
            text += (museum == nil && city == nil ? "" : " · ") + objectNumber
        }
        return text.isEmpty ? nil : text
    }

    /// "Rembrandt van Rijn, 1642": the artist and the year, for one-line labels.
    var artistAndDate: String? {
        let parts = [artist, date].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: ", ")
    }

    static func format(_ size: Size) -> String {
        let number = FloatingPointFormatStyle<Double>.number.precision(.fractionLength(0...2)).locale(Locale(identifier: "en"))
        return "\(size.heightCM.formatted(number)) × \(size.widthCM.formatted(number)) cm"
    }

    // MARK: Reading free text

    /// The artist, their life dates and the work's date out of a creator line.
    static func readCreator(_ creatorInfo: String?, artist: String?) -> (artist: String?, lifeDates: String?, date: String?) {
        guard let info = creatorInfo?.trimmingCharacters(in: .whitespaces), !info.isEmpty else {
            return (artist, nil, nil)
        }
        var rest = info
        var lifeDates: String?
        var name = artist

        // "Vincent van Gogh (1853 - 1890), Arles, June 1888"
        if let open = info.firstIndex(of: "("), let close = info[open...].firstIndex(of: ")") {
            let inside = info[info.index(after: open)..<close]
            if inside.contains(where: \.isNumber) {
                lifeDates = dashed(String(inside))
                if name == nil { name = info[..<open].trimmingCharacters(in: .whitespaces) }
                rest = String(info[info.index(after: close)...])
            }
        } else if let artist, info.hasPrefix(artist) {
            rest = String(info.dropFirst(artist.count))
        } else if let comma = info.range(of: ", ", options: .backwards) {
            // "Frans Hals, c. 1637": the name is everything before the last part with a number in it.
            let tail = info[comma.upperBound...]
            if tail.contains(where: \.isNumber) {
                if name == nil { name = String(info[..<comma.lowerBound]) }
                rest = String(tail)
            } else {
                if name == nil { name = info }
                rest = ""
            }
        } else if !info.contains(where: \.isNumber) {
            if name == nil { name = info }
            rest = ""
        }

        // What's left is "Arles, June 1888" or "c. 1520 - c. 1524": the date is the last part with a number.
        let parts = rest.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }
        let date = parts.last(where: { $0.contains(where: \.isNumber) }).map(dashed)
        return (name.map { $0.trimmingCharacters(in: .whitespaces) }, lifeDates, date)
    }

    /// The medium and the size out of a details line: the first group of measurements ("197 × 80 cm",
    /// "60.7 x 45.2 x 3 cm", "190 cm x 200 cm", "H144×W561cm"), its unit applying to every number
    /// without one of its own, else the first two measurements with units ("0,794 m; 0,534 m").
    static func readDetails(_ details: String?) -> (medium: String?, size: Size?) {
        guard let details = details?.trimmingCharacters(in: .whitespaces), !details.isEmpty else { return (nil, nil) }
        // Labels before a number ("height 190 cm", "H144", "b. 59", "largeur 47.7") say nothing the order doesn't.
        // "1'150 cm" (a Swiss thousands separator) is 1150 cm.
        let grouped = details.replacing(/(\d)['’](\d{3})\b/) { "\($0.output.1)\($0.output.2)" }
        let text = grouped.replacing(/(?i)\b(?:height|width|depth|length|thickness|diameter|hoogte|breedte|diepte|hauteur|largeur|profondeur|höhe|breite|tiefe|højde|bredde|dybde|altezza|larghezza|profondità|h|w|d|b|t|l|p|ø|φ)\s*[:.]?\s*(?=\d)/, with: "")
        func centimeters(_ number: Substring, _ unit: Substring) -> Double? {
            guard let value = Double(number.replacingOccurrences(of: ",", with: ".")) else { return nil }
            switch unit {
            case "mm": return value / 10
            case "m": return value * 100
            default: return value
            }
        }

        var numbers: [Double] = []
        var start: String.Index?
        let group = /(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?\s*[x×X]\s*(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?(?:\s*[x×X]\s*(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?)?\b/
        // The first group with a unit: "22 1/2 x 15 3/4 in. (57.2 x 40 cm)" is read as 57.2 × 40.
        if let match = text.matches(of: group).first(where: { $0.output.6 ?? $0.output.4 ?? $0.output.2 != nil }),
           let unit = match.output.6 ?? match.output.4 ?? match.output.2 {
            let first = match.output.2 ?? match.output.4 ?? unit, second = match.output.4 ?? match.output.6 ?? unit
            numbers = [centimeters(match.output.1, first), centimeters(match.output.3, second)].compactMap { $0 }
            start = match.range.lowerBound
        } else {
            let measurements = text.matches(of: /(\d+(?:[.,]\d+)?)\s*(cm|mm|m)\b/).prefix(2)
            numbers = measurements.compactMap { centimeters($0.output.1, $0.output.2) }
            start = measurements.first?.range.lowerBound
        }
        var size = numbers.count == 2 && numbers.allSatisfy({ $0 > 0 })
            ? Size(heightCM: numbers[0], widthCM: numbers[1]) : nil
        // Some downloads give millimeters labeled as centimeters ("2345 cm × 3505 cm"): a side over
        // 20 m is read as millimeters. A stopgap until the downloads are fixed at the source.
        if let found = size, max(found.heightCM, found.widthCM) > 2_000 {
            size = Size(heightCM: found.heightCM / 10, widthCM: found.widthCM / 10)
        }

        // The medium is what comes before the measurements, without a qualifier like "overall:".
        var medium = start.map { String(text[..<$0]) } ?? text
        medium = medium.replacing(/(?i)(?:\b(?:overall|support|frame|framed|unframed|image|sheet|plate|mount|dimensions|size)\b\s*[:.]?\s*)+$/, with: "")
        medium = medium.trimmingCharacters(in: CharacterSet(charactersIn: " ,;:("))
        let capitalized = medium.isEmpty ? nil : medium.prefix(1).uppercased() + medium.dropFirst()
        return (capitalized, size)
    }

    /// "1853 - 1890" → "1853–1890", as labels set date ranges.
    private static func dashed(_ text: String) -> String {
        text.replacingOccurrences(of: " - ", with: "–").trimmingCharacters(in: .whitespaces)
    }
}
