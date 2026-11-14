import Foundation
import Translation

/// One piece of source material for the narration.
struct InfoSource: Sendable {
    enum Kind: Sendable {
        /// Title, artist, date, medium: the identification label.
        case record
        /// About this artwork itself.
        case work
        /// About a person, story or event shown in the work.
        case subject
        /// About the artist.
        case artist
    }

    /// e.g. "Wikipedia: The Night Watch", "Rijksmuseum gallery text".
    let name: String
    let text: String
    var kind: Kind = .work
}

extension InfoSource {
    /// Source material gathered ahead of time, from the museum's pack.
    init(_ source: PackSource) {
        let kind: Kind = switch source.kind {
        case .record: .record
        case .work: .work
        case .subject: .subject
        case .artist: .artist
        }
        self.init(name: source.name, text: source.text, kind: kind)
    }
}

/// What the gatherer came back with, and how long it took.
struct GatheredInfo: Sendable {
    let sources: [InfoSource]
    let elapsed: Duration
    /// Web requests that didn't finish within the time budget.
    let timedOut: [String]
}

/// Collects material about an artwork: the museum's own texts plus, when the museum's pack has
/// them, the sources gathered ahead of time in the cloud (instant, offline). Without those it
/// goes to the open web: every request is fired at once, and whatever has arrived when the time
/// budget runs out is used. The intro (title and artist) plays meanwhile.
///
/// Sources (all free, no API key):
/// - the museum's record, gallery wall text, description and provenance (from the pack, instant)
/// - the artwork's Wikipedia article: English, else Dutch translated on device
/// - Wikidata: what the work depicts, its genre, who commissioned it, the artist's teachers and
///   pupils; plus the Wikipedia summaries of the people and stories it shows
/// - the artist's Wikipedia article: English, else Dutch translated on device
struct ArtworkInfoGatherer: Sendable {
    /// Total time allowed for web requests.
    var budget: Duration = .seconds(5)
    /// Most characters taken from the artwork's own article, and from the artist's.
    var maxArticleCharacters = 6000
    var maxArtistCharacters = 2500
    /// Most people/stories shown in the work to look up.
    var maxSubjects = 3

    static let session: URLSession = {
        let configuration = URLSessionConfiguration.default
        configuration.timeoutIntervalForRequest = 4
        configuration.requestCachePolicy = .returnCacheDataElseLoad
        configuration.httpAdditionalHeaders = ["User-Agent": "MuseumCompanion/0.1 (iOS prototype)"]
        return URLSession(configuration: configuration)
    }()

    func gather(for artwork: Artwork) async -> GatheredInfo {
        let start = ContinuousClock.now
        var sources = Self.museumSources(for: artwork)

        // Gathered ahead of time and shipped in the pack: no web requests. Same order as the
        // web's (the work, then what it shows, then the artist), since the writer's character
        // budget is given out in source order.
        if !artwork.sources.isEmpty {
            let packed = artwork.sources.map(InfoSource.init)
            for kind in [InfoSource.Kind.record, .work, .subject, .artist] {
                sources += packed.filter { $0.kind == kind }
            }
            return GatheredInfo(sources: sources, elapsed: .now - start, timedOut: [])
        }

        // Fire every web request at once. Stop when they've all answered or the budget runs out,
        // whichever comes first. Stragglers are cancelled and not waited for (a translation, for
        // one, can't be interrupted).
        let (articleLimit, artistLimit, subjects) = (maxArticleCharacters, maxArtistCharacters, maxSubjects)
        let (results, sink) = AsyncStream.makeStream(of: (String, [InfoSource])?.self)
        var launched: [String] = []
        var tasks: [Task<Void, Never>] = []
        func launch(_ key: String, _ job: @escaping @Sendable () async -> [InfoSource]) {
            launched.append(key)
            tasks.append(Task { sink.yield((key, await job())) })
        }

        if let title = artwork.wikipediaTitle {
            launch("artwork article") { await Self.wikipediaArticle(title: title, label: "Wikipedia: \(title)", limit: articleLimit).asArray }
        } else if let title = artwork.dutchWikipediaTitle {
            launch("artwork article (Dutch)") { await Self.dutchArticle(title: title, label: "Dutch Wikipedia: \(title) (translated)", limit: articleLimit).asArray }
        } else if artwork.wikidataID == nil {
            // No Wikidata item means no known article; search, but only trust a hit that is
            // about a work in this museum (a search for "Self-portrait" finds the wrong one).
            launch("artwork search") { await Self.searchedArticle(for: artwork, limit: articleLimit).asArray }
        }
        if let id = artwork.wikidataID {
            launch("wikidata") { await Self.wikidataSources(for: artwork, id: id, maxSubjects: subjects) }
        }
        if let title = artwork.artistWikipediaTitle {
            launch("artist article") { await Self.wikipediaArticle(title: title, label: "Wikipedia: \(title) (the artist)", limit: artistLimit, kind: .artist).asArray }
        } else if let title = artwork.artistDutchWikipediaTitle {
            launch("artist article (Dutch)") { await Self.dutchArticle(title: title, label: "Dutch Wikipedia: \(title) (the artist, translated)", limit: artistLimit, kind: .artist).asArray }
        }
        let budget = budget
        tasks.append(Task {
            try? await Task.sleep(for: budget)
            sink.yield(nil) // deadline
        })

        var answered: [(String, [InfoSource])] = []
        if !launched.isEmpty {
            for await result in results {
                guard let result else { break } // budget spent
                answered.append(result)
                if answered.count == launched.count { break }
            }
        }
        sink.finish()
        tasks.forEach { $0.cancel() }

        // Keep a stable order: the work first, then what it shows, then the artist.
        let web = answered.flatMap(\.1)
        sources += web.filter { $0.kind == .work } + web.filter { $0.kind == .subject } + web.filter { $0.kind == .artist }
        let timedOut = launched.filter { key in !answered.contains { $0.0 == key } }
        return GatheredInfo(sources: sources, elapsed: .now - start, timedOut: timedOut)
    }

    // MARK: Museum (from the pack, instant)

    static func museumSources(for artwork: Artwork) -> [InfoSource] {
        let museum = artwork.museumName
        var facts = ["Title: \(artwork.title)"]
        if let creator = artwork.creatorInfo { facts.append("Artist and date: \(creator)") }
        // Measurements make awkward narration ("weighing 337 kilograms and 170 kilograms"): keep the medium only.
        if let medium = artwork.details?.split(separator: ",")
            .filter({ !$0.contains("cm") && !$0.contains("kg") }).joined(separator: ","), !medium.isEmpty {
            facts.append("Medium: \(medium.trimmingCharacters(in: .whitespaces))")
        }
        facts.append("Museum: \(museum)")
        var sources = [InfoSource(name: "\(museum) catalogue record", text: facts.joined(separator: "\n"), kind: .record)]
        // The curators' wall text: short, but chosen to be the most interesting thing to say.
        if let gallery = artwork.galleryText, !gallery.isEmpty {
            sources.append(InfoSource(name: "\(museum) gallery text", text: gallery))
        }
        // English when there is any (translated ahead of time when the museum writes in another
        // language): the small writer model leaves foreign words in its output when it translates
        // while writing.
        if let english = artwork.writeup, !english.isEmpty {
            let label = artwork.writeupDutch == nil ? "description" : "description (translated)"
            sources.append(InfoSource(name: "\(museum) \(label)", text: english))
        } else if let original = artwork.writeupDutch, !original.isEmpty {
            sources.append(InfoSource(name: "\(museum) description (not in English)", text: original))
        }
        if let provenance = artwork.provenance, !provenance.isEmpty {
            sources.append(InfoSource(name: "\(museum) ownership history", text: trimmed(provenance, to: 1500)))
        }
        return sources
    }

    // MARK: Wikipedia

    /// Plain-text article, cut to `limit` characters at a paragraph boundary.
    static func wikipediaArticle(title: String, label: String, limit: Int, kind: InfoSource.Kind = .work, host: String = "en.wikipedia.org") async -> InfoSource? {
        var components = URLComponents(string: "https://\(host)/w/api.php")!
        components.queryItems = [
            .init(name: "action", value: "query"), .init(name: "format", value: "json"),
            .init(name: "formatversion", value: "2"), .init(name: "prop", value: "extracts"),
            .init(name: "explaintext", value: "1"), .init(name: "exsectionformat", value: "plain"),
            .init(name: "redirects", value: "1"), .init(name: "titles", value: title),
        ]
        guard let url = components.url,
              let (data, _) = try? await session.data(from: url),
              let response = try? JSONDecoder().decode(ExtractResponse.self, from: data),
              let extract = response.query.pages.first?.extract, !extract.isEmpty else { return nil }
        return InfoSource(name: label, text: trimmed(withoutReferenceSections(extract), to: limit), kind: kind)
    }

    /// A Dutch Wikipedia article translated to English on device. Nothing if Dutch → English
    /// isn't downloaded (the writer leaves Dutch words in its output when it translates itself).
    /// Translation takes about 0.4 s per paragraph, so only the start of the article is used.
    static func dutchArticle(title: String, label: String, limit: Int, kind: InfoSource.Kind = .work) async -> InfoSource? {
        guard let dutch = await wikipediaArticle(title: title, label: label, limit: min(limit, 2000), kind: kind, host: "nl.wikipedia.org"),
              let english = await DutchTranslator.translate(dutch.text) else { return nil }
        return InfoSource(name: label, text: english, kind: kind)
    }

    /// The short lead summary of an article.
    static func wikipediaSummary(title: String, label: String, kind: InfoSource.Kind) async -> InfoSource? {
        let path = title.replacingOccurrences(of: " ", with: "_")
            .addingPercentEncoding(withAllowedCharacters: .urlPathAllowed.subtracting(CharacterSet(charactersIn: "/"))) ?? title
        guard let url = URL(string: "https://en.wikipedia.org/api/rest_v1/page/summary/\(path)"),
              let (data, _) = try? await session.data(from: url),
              let summary = try? JSONDecoder().decode(SummaryResponse.self, from: data),
              !summary.extract.isEmpty else { return nil }
        return InfoSource(name: label, text: summary.extract, kind: kind)
    }

    /// No known article: search Wikipedia, and only use the top hit if its title is plausibly
    /// this artwork and the article mentions this museum.
    static func searchedArticle(for artwork: Artwork, limit: Int) async -> InfoSource? {
        var components = URLComponents(string: "https://en.wikipedia.org/w/api.php")!
        components.queryItems = [
            .init(name: "action", value: "query"), .init(name: "format", value: "json"),
            .init(name: "formatversion", value: "2"), .init(name: "list", value: "search"),
            .init(name: "srlimit", value: "1"), .init(name: "srsearch", value: "\(artwork.title) \(artwork.artist ?? "")"),
        ]
        guard let url = components.url,
              let (data, _) = try? await session.data(from: url),
              let response = try? JSONDecoder().decode(SearchResponse.self, from: data),
              let hit = response.query.search.first,
              titleMatches(hit.title, artwork.title),
              let article = await wikipediaArticle(title: hit.title, label: "Wikipedia: \(hit.title)", limit: limit),
              article.text.contains(artwork.museumName) else { return nil }
        return article
    }

    /// Most of the artwork title's significant words appear in the article title.
    static func titleMatches(_ candidate: String, _ title: String) -> Bool {
        let stop: Set<String> = ["the", "a", "an", "of", "with", "and", "in", "on", "at", "to", "de", "het", "een"]
        func words(_ s: String) -> Set<String> {
            Set(s.lowercased().split { !$0.isLetter }.map(String.init).filter { $0.count > 2 && !stop.contains($0) })
        }
        let wanted = words(title)
        guard !wanted.isEmpty else { return false }
        return Double(wanted.intersection(words(candidate)).count) / Double(wanted.count) >= 0.6
    }

    /// Plain-text extracts end with lists of references and links: no story there.
    static func withoutReferenceSections(_ text: String) -> String {
        let endings = ["\nSee also\n", "\nReferences\n", "\nNotes\n", "\nFurther reading\n", "\nExternal links\n", "\nSources\n",
                       "\nZie ook\n", "\nReferenties\n", "\nNoten\n", "\nLiteratuur\n", "\nExterne link"]
        let cut = endings.compactMap { text.range(of: $0)?.lowerBound }.min()
        return cut.map { String(text[..<$0]) } ?? text
    }

    static func trimmed(_ text: String, to limit: Int) -> String {
        guard text.count > limit else { return text }
        let cut = text.prefix(limit)
        if let paragraph = cut.range(of: "\n", options: .backwards), cut.distance(from: cut.startIndex, to: paragraph.lowerBound) > limit / 2 {
            return String(cut[..<paragraph.lowerBound])
        }
        if let sentence = cut.range(of: ". ", options: .backwards) {
            return String(cut[..<sentence.lowerBound]) + "."
        }
        return String(cut)
    }

    private struct ExtractResponse: Decodable {
        struct Query: Decodable { let pages: [Page] }
        struct Page: Decodable { let extract: String? }
        let query: Query
    }

    private struct SummaryResponse: Decodable { let extract: String }

    private struct SearchResponse: Decodable {
        struct Query: Decodable { let search: [Hit] }
        struct Hit: Decodable { let title: String }
        let query: Query
    }

    // MARK: Wikidata

    /// Wikidata properties worth telling, in the order they're listed.
    static let workProperties: [(id: String, label: String)] = [
        ("P921", "Main subject"), ("P180", "Depicts"), ("P144", "Based on"), ("P88", "Commissioned by"),
        ("P1071", "Made in"), ("P793", "Significant events"), ("P136", "Genre"), ("P135", "Movement"),
    ]
    static let artistProperties: [(id: String, label: String)] = [
        ("P1066", "The artist was a student of"), ("P802", "The artist's students"),
        ("P135", "The artist's movement"), ("P19", "The artist was born in"), ("P20", "The artist died in"),
    ]

    /// Facts about the work and its artist, plus Wikipedia summaries of the people and stories
    /// it shows (e.g. the sitter of a portrait, the biblical episode, the battle).
    static func wikidataSources(for artwork: Artwork, id: String, maxSubjects: Int) async -> [InfoSource] {
        let ids = [id] + (artwork.artistWikidataID.map { [$0] } ?? [])
        guard let claims = await wikidataEntities(ids: ids, props: "claims")?.entities else { return [] }
        func items(_ entity: String?, _ property: String) -> [String] {
            guard let entity else { return [] }
            return (claims[entity]?.claims?[property] ?? []).compactMap { $0.mainsnak.datavalue?.value.id }
        }
        let workItems = workProperties.map { ($0.label, items(id, $0.id)) }
        let artistItems = artistProperties.map { ($0.label, items(artwork.artistWikidataID, $0.id)) }
        let referenced = Array(Set((workItems + artistItems).flatMap(\.1)).prefix(50))
        guard !referenced.isEmpty,
              let named = await wikidataEntities(ids: referenced, props: "labels|sitelinks")?.entities else { return [] }
        func label(_ item: String) -> String? { named[item]?.labels?["en"]?.value }

        var lines: [String] = []
        for (name, values) in workItems + artistItems {
            let labels = values.compactMap(label)
            if !labels.isEmpty { lines.append("\(name): \(labels.joined(separator: ", "))") }
        }
        var sources: [InfoSource] = []
        if !lines.isEmpty {
            sources.append(InfoSource(name: "Wikidata facts", text: lines.joined(separator: "\n")))
        }

        // The people and stories shown: main subject first, then what it depicts and is based on.
        // Wikidata's English labels for generic things are lowercase ("dog", "windmill"), for
        // specific people, places and stories capitalised ("Frans Banninck Cocq", "Isaac").
        let shown = (items(id, "P921") + items(id, "P180") + items(id, "P144") + items(id, "P793"))
        var seen = Set<String>()
        let subjects = shown.filter { seen.insert($0).inserted && $0 != artwork.artistWikidataID }
            .compactMap { item -> String? in
                guard let name = label(item), name.first?.isUppercase == true else { return nil }
                return named[item]?.sitelinks?["enwiki"]?.title
            }
            .prefix(maxSubjects)
        let summaries = await withTaskGroup(of: (Int, InfoSource?).self) { group in
            for (index, title) in subjects.enumerated() {
                group.addTask { (index, await wikipediaSummary(title: title, label: "Wikipedia: \(title) (shown in the work)", kind: .subject)) }
            }
            var results: [(Int, InfoSource?)] = []
            for await result in group { results.append(result) }
            return results.sorted { $0.0 < $1.0 }.compactMap(\.1)
        }
        return sources + summaries
    }

    static func wikidataEntities(ids: [String], props: String) async -> WikidataResponse? {
        var components = URLComponents(string: "https://www.wikidata.org/w/api.php")!
        components.queryItems = [
            .init(name: "action", value: "wbgetentities"), .init(name: "format", value: "json"),
            .init(name: "ids", value: ids.joined(separator: "|")), .init(name: "props", value: props),
            .init(name: "languages", value: "en"), .init(name: "sitefilter", value: "enwiki"),
        ]
        guard let url = components.url, let (data, _) = try? await session.data(from: url) else { return nil }
        return try? JSONDecoder().decode(WikidataResponse.self, from: data)
    }

    struct WikidataResponse: Decodable {
        struct Entity: Decodable {
            let claims: [String: [Claim]]?
            let labels: [String: Text]?
            let sitelinks: [String: Sitelink]?
        }
        struct Claim: Decodable {
            struct Snak: Decodable { let datavalue: DataValue? }
            struct DataValue: Decodable { let value: ItemReference }
            let mainsnak: Snak
        }
        /// Item-valued claims carry `{"id": "Q…"}`; other value types decode to nil.
        struct ItemReference: Decodable {
            let id: String?
            init(from decoder: Decoder) throws {
                id = try? decoder.container(keyedBy: Key.self).decode(String.self, forKey: .id)
            }
            enum Key: String, CodingKey { case id }
        }
        struct Text: Decodable { let value: String }
        struct Sitelink: Decodable { let title: String }
        let entities: [String: Entity]
    }
}

private extension Optional where Wrapped == InfoSource {
    var asArray: [InfoSource] { map { [$0] } ?? [] }
}

/// Dutch → English with Apple's on-device Translation framework, when that language pair has
/// been downloaded (Settings › Apps › Translate on iPhone; Language & Region on the Mac).
enum DutchTranslator {
    static func translate(_ text: String) async -> String? {
        let dutch = Locale.Language(identifier: "nl"), english = Locale.Language(identifier: "en")
        guard await LanguageAvailability().status(from: dutch, to: english) == .installed else { return nil }
        let session = TranslationSession(installedSource: dutch, target: english)
        return try? await session.translate(text).targetText
    }
}
