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

    var summary: PersonSummary { PersonSummary(id: id, username: username, photoPath: photoPath) }

    enum CodingKeys: String, CodingKey {
        case id, username, favorites, recent
        case photoPath = "photo_path"
        case topFive = "top_five"
    }

    init(from decoder: any Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(UUID.self, forKey: .id)
        username = try container.decode(String.self, forKey: .username)
        photoPath = try container.decodeIfPresent(String.self, forKey: .photoPath)
        topFive = MyMuseum.slots(try container.decodeIfPresent([SavedArtwork?].self, forKey: .topFive) ?? [])
        favorites = try container.decodeIfPresent([Favorite].self, forKey: .favorites) ?? []
        recent = try container.decodeIfPresent([SeenArtwork].self, forKey: .recent) ?? []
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
            .select("id,username,photo_path,top_five,favorites,recent")
            .eq("id", value: id)
            .single()
            .execute()
            .value
    }
}
