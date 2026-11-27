import Foundation
import SQLite3

/// The downloaded full-text index of every artwork and artist in the cloud (`search.sqlite`, see
/// docs/search.md), opened read-only. Queries take a few milliseconds; an actor keeps them off the
/// main thread and gives the connection one owner.
actor SearchDatabase {
    enum DatabaseError: LocalizedError {
        case open(String)
        case query(String)

        var errorDescription: String? {
            switch self {
            case .open(let message): "Couldn't open the search index: \(message)"
            case .query(let message): "Couldn't search: \(message)"
            }
        }
    }

    private nonisolated(unsafe) let connection: OpaquePointer
    /// Where images are: index.json's `images`, resolved.
    private let imageBase: URL
    /// Museum names by ID.
    private var museumNames: [String: String] = [:]
    /// The index has works' sizes (built since 2026-11-27, docs/search.md "Sizes").
    private let hasSizes: Bool

    static let artworkLimit = 30
    static let artistLimit = 5

    init(file: URL, imageBase: URL) throws {
        var connection: OpaquePointer?
        let flags = SQLITE_OPEN_READONLY | SQLITE_OPEN_NOMUTEX
        guard sqlite3_open_v2(file.path(percentEncoded: false), &connection, flags, nil) == SQLITE_OK, let connection else {
            let message = connection.map { String(cString: sqlite3_errmsg($0)) } ?? "no connection"
            sqlite3_close(connection)
            throw DatabaseError.open(message)
        }
        self.connection = connection
        self.imageBase = imageBase
        // Fail now, not on the first search, if the file isn't a search index.
        let names = try Self.rows(connection, "SELECT id, name FROM museums") { row in
            (row.text(0) ?? "", row.text(1) ?? "")
        }
        museumNames = Dictionary(names, uniquingKeysWith: { first, _ in first })
        hasSizes = try Self.rows(connection, "SELECT name FROM pragma_table_info('artworks')") { $0.text(0) }
            .contains("height_cm")
    }

    deinit {
        sqlite3_close(connection)
    }

    /// The artists and artworks matching every word typed (each as a prefix), most popular first.
    func search(_ text: String) throws -> SearchResults {
        guard let match = Self.matchExpression(for: text) else { return .empty }
        let artists = try Self.rows(connection, """
            WITH hits AS (SELECT rowid FROM artists_fts WHERE artists_fts MATCH ?1 ORDER BY rowid LIMIT ?2)
            SELECT a.id, a.name, a.born, a.died, a.portrait, a.work_count
            FROM hits JOIN artists a ON a.rank = hits.rowid ORDER BY a.rank
            """, bind: [.text(match), .int(Self.artistLimit)], map: Self.artistSummary)
        let artworks = try Self.rows(connection, """
            WITH hits AS (SELECT rowid FROM artworks_fts WHERE artworks_fts MATCH ?1 ORDER BY rowid LIMIT ?2)
            \(artworkSelect) FROM hits JOIN artworks w ON w.rank = hits.rowid
            LEFT JOIN artists a ON a.rank = w.artist_rank ORDER BY w.rank
            """, bind: [.text(match), .int(Self.artworkLimit)], map: artworkSummary)
        return SearchResults(artists: artists, artworks: artworks)
    }

    /// An artist's page: who they are and their five most popular and five latest works.
    func artist(id: String) throws -> CloudArtist? {
        let found = try Self.rows(connection, """
            SELECT id, name, born, died, portrait, work_count, bio, bio_url, portrait_credit, portrait_page, popular, recent
            FROM artists WHERE id = ?1
            """, bind: [.text(id)]) { row in
            (summary: Self.artistSummary(row), bio: row.text(6), bioURL: row.text(7).flatMap(URL.init(string:)),
             credit: row.text(8), page: row.text(9).flatMap(URL.init(string:)),
             popular: Self.ranks(row.text(10)), recent: Self.ranks(row.text(11)))
        }
        guard let artist = found.first else { return nil }
        let summary = artist.summary
        return CloudArtist(id: summary.id, name: summary.name, born: summary.born, died: summary.died,
                           portraitURL: summary.portraitURL, workCount: summary.workCount,
                           bio: artist.bio, bioURL: artist.bioURL, portraitCredit: artist.credit, portraitPage: artist.page,
                           popular: try artworks(ranks: artist.popular), recent: try artworks(ranks: artist.recent))
    }

    /// A museum's best-known works, most popular first: its museum page's highlights. Rows are in
    /// rank order, so the scan stops at the limit (a few milliseconds even for the least-known museum).
    func highlights(ofMuseum museumID: String, limit: Int) throws -> [CloudArtworkSummary] {
        try Self.rows(connection, """
            \(artworkSelect) FROM artworks w LEFT JOIN artists a ON a.rank = w.artist_rank
            WHERE w.museum_id = ?1 ORDER BY w.rank LIMIT ?2
            """, bind: [.text(museumID), .int(limit)], map: artworkSummary)
    }

    /// Artworks by rank, in the order given.
    private func artworks(ranks: [Int]) throws -> [CloudArtworkSummary] {
        guard !ranks.isEmpty else { return [] }
        let placeholders = ranks.indices.map { "?\($0 + 1)" }.joined(separator: ",")
        let found = try Self.rows(connection, """
            \(artworkSelect), w.rank FROM artworks w LEFT JOIN artists a ON a.rank = w.artist_rank
            WHERE w.rank IN (\(placeholders))
            """, bind: ranks.map { .int($0) }) { row in
            (rank: row.int(9) ?? 0, artwork: artworkSummary(row))
        }
        let byRank = Dictionary(found.map { ($0.rank, $0.artwork) }, uniquingKeysWith: { first, _ in first })
        return ranks.compactMap { byRank[$0] }
    }

    // MARK: Rows

    /// The columns `artworkSummary` reads, in order (artworks `w`, artists `a`): nine, the last two
    /// the size (nulls from an index without sizes).
    private var artworkSelect: String {
        "SELECT w.id, w.title, w.artist, a.id, w.museum_id, w.year, w.image, "
            + (hasSizes ? "w.height_cm, w.width_cm" : "NULL, NULL")
    }

    /// Sizes by artwork ID, for works listed outside the index (browse rows).
    func sizes(for ids: [String]) throws -> [String: TombstoneLabel.Size] {
        guard hasSizes, !ids.isEmpty else { return [:] }
        let placeholders = ids.indices.map { "?\($0 + 1)" }.joined(separator: ",")
        let found = try Self.rows(connection, """
            SELECT id, height_cm, width_cm FROM artworks WHERE id IN (\(placeholders)) AND height_cm > 0 AND width_cm > 0
            """, bind: ids.map { .text($0) }) { row -> (String, TombstoneLabel.Size)? in
            guard let id = row.text(0), let height = row.double(1), let width = row.double(2) else { return nil }
            return (id, TombstoneLabel.Size(heightCM: height, widthCM: width))
        }
        return Dictionary(found.compactMap { $0 }, uniquingKeysWith: { first, _ in first })
    }

    private func artworkSummary(_ row: Row) -> CloudArtworkSummary {
        let museumID = row.text(4) ?? ""
        let image = row.text(6) ?? ""
        let id = row.text(0) ?? ""
        var size: TombstoneLabel.Size?
        if let height = row.double(7), let width = row.double(8), height > 0, width > 0 {
            size = TombstoneLabel.Size(heightCM: height, widthCM: width)
        }
        return CloudArtworkSummary(id: id, title: row.text(1) ?? "", artist: row.text(2), artistID: row.text(3),
                                   museumID: museumID, museumName: museumNames[museumID] ?? museumID, year: row.int(5),
                                   imageURL: imageBase.appending(path: image + ".jpg"),
                                   size: SizeCorrections.size(for: id) ?? size)
    }

    private static func artistSummary(_ row: Row) -> CloudArtistSummary {
        CloudArtistSummary(id: row.text(0) ?? "", name: row.text(1) ?? "", born: row.int(2), died: row.int(3),
                           portraitURL: row.text(4).flatMap(URL.init(string:)), workCount: row.int(5) ?? 0)
    }

    /// "12,55,301" → [12, 55, 301].
    private static func ranks(_ text: String?) -> [Int] {
        (text ?? "").split(separator: ",").compactMap { Int($0.trimmingCharacters(in: .whitespaces)) }
    }

    /// Every word (letters and digits) as a quoted prefix term, all required: "night wat" →
    /// `"night"* "wat"*`. Nil when there are no words.
    static func matchExpression(for text: String) -> String? {
        let words = text.split { !($0.isLetter || $0.isNumber) }.prefix(8)
        guard !words.isEmpty else { return nil }
        return words.map { "\"\($0)\"*" }.joined(separator: " ")
    }

    // MARK: SQLite

    enum Value {
        case text(String)
        case int(Int)
    }

    struct Row {
        let statement: OpaquePointer

        func text(_ column: Int32) -> String? {
            guard sqlite3_column_type(statement, column) != SQLITE_NULL, let text = sqlite3_column_text(statement, column) else { return nil }
            return String(cString: text)
        }

        func double(_ column: Int32) -> Double? {
            guard sqlite3_column_type(statement, column) != SQLITE_NULL else { return nil }
            return sqlite3_column_double(statement, column)
        }

        func int(_ column: Int32) -> Int? {
            guard sqlite3_column_type(statement, column) != SQLITE_NULL else { return nil }
            return Int(sqlite3_column_int64(statement, column))
        }
    }

    private static func rows<T>(_ connection: OpaquePointer, _ sql: String, bind values: [Value] = [],
                                map: (Row) throws -> T) throws -> [T] {
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(connection, sql, -1, &statement, nil) == SQLITE_OK, let statement else {
            throw DatabaseError.query(String(cString: sqlite3_errmsg(connection)))
        }
        defer { sqlite3_finalize(statement) }
        let transient = unsafeBitCast(-1, to: sqlite3_destructor_type.self)
        for (index, value) in values.enumerated() {
            let position = Int32(index + 1)
            switch value {
            case .text(let text): sqlite3_bind_text(statement, position, text, -1, transient)
            case .int(let number): sqlite3_bind_int64(statement, position, Int64(number))
            }
        }
        var results: [T] = []
        while true {
            switch sqlite3_step(statement) {
            case SQLITE_ROW: results.append(try map(Row(statement: statement)))
            case SQLITE_DONE: return results
            default: throw DatabaseError.query(String(cString: sqlite3_errmsg(connection)))
            }
        }
    }
}
