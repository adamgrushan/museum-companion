import Foundation
import Supabase

/// An artwork identified recently, as shown in Recent Activity: the artwork and when it was seen.
struct SeenArtwork: Codable, Hashable, Sendable {
    let artwork: SavedArtwork
    let date: Date
}

/// Someone in people search: enough for a row.
struct PersonSummary: Decodable, Hashable, Identifiable, Sendable {
    let id: UUID
    let username: String
    let photoPath: String?

    enum CodingKeys: String, CodingKey {
        case id, username
        case photoPath = "photo_path"
    }
}

/// Someone's museum as everyone signed in sees it: their profile row (supabase/schema.sql).
struct PublicProfile: Decodable, Hashable, Sendable {
    let id: UUID
    let username: String
    let photoPath: String?
    /// `MyMuseum.topFiveCount` slots, nil for an empty one.
    let topFive: [SavedArtwork?]
    /// Newest first.
    let favorites: [Favorite]
    /// The last artworks identified, newest first.
    let recent: [SeenArtwork]
    /// Works collected (identified at the museum where each hangs), newest first, with the day each
    /// was collected. Empty until the account's profile has the column (supabase/updates).
    let collection: [SeenArtwork]
    /// The color their Artroom hangs on. Gallery White until the profile has the column.
    let wallColor: RoomWall

    var summary: PersonSummary { PersonSummary(id: id, username: username, photoPath: photoPath) }

    enum CodingKeys: String, CodingKey {
        case id, username, favorites, recent, collection
        case photoPath = "photo_path"
        case topFive = "top_five"
        case wallColor = "wall_color"
    }

    init(from decoder: any Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(UUID.self, forKey: .id)
        username = try container.decode(String.self, forKey: .username)
        photoPath = try container.decodeIfPresent(String.self, forKey: .photoPath)
        topFive = MyMuseum.slots(try container.decodeIfPresent([SavedArtwork?].self, forKey: .topFive) ?? [])
        favorites = try container.decodeIfPresent([Favorite].self, forKey: .favorites) ?? []
        recent = try container.decodeIfPresent([SeenArtwork].self, forKey: .recent) ?? []
        collection = (try? container.decodeIfPresent([SeenArtwork].self, forKey: .collection)) ?? []
        wallColor = (try? container.decodeIfPresent(String.self, forKey: .wallColor)).flatMap { $0 }
            .flatMap(RoomWall.init(rawValue:)) ?? .galleryWhite
    }
}

extension Account {
    /// People whose username contains the text, best matches first. Never the person searching.
    func searchPeople(_ text: String) async throws -> [PersonSummary] {
        try await client.rpc("search_profiles", params: ["query": text]).execute().value
    }

    /// Someone's museum.
    func profile(_ id: UUID) async throws -> PublicProfile {
        try await client.from("profiles")
            // Every column: the Collection comes along once the profile has it.
            .select("*")
            .eq("id", value: id)
            .single()
            .execute()
            .value
    }
}
