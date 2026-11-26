import Foundation
import Supabase

/// Whom the signed-in person follows, and what those people have favorited lately (the Activity
/// tab). Following is one tap on someone's museum, with no approval, and the list is private:
/// nobody else can see it (`follows` in supabase/schema.sql). One per account (`AppModel`).
@MainActor @Observable
final class Following {
    @ObservationIgnored private let client: SupabaseClient

    /// Everyone followed, by username. Nil until first loaded.
    private(set) var people: [PersonSummary]?
    /// Their IDs, for Follow buttons. Changed at once on a tap, before the server answers.
    private(set) var ids: Set<UUID> = []
    /// Being followed or unfollowed right now.
    private(set) var pending: Set<UUID> = []
    /// Goes up whenever whom you follow changes on the server, from here or another iPhone: the
    /// activity reloads. (Only once the server has the change, or it'd reload what was there.)
    private(set) var revision = 0

    init(client: SupabaseClient) {
        self.client = client
    }

    func isFollowing(_ id: UUID) -> Bool {
        ids.contains(id)
    }

    /// Fetches whom you follow (at sign-in and whenever the app comes back).
    func refresh() async {
        guard SupabaseConfig.isConfigured,
              let people: [PersonSummary] = try? await client.rpc("following").execute().value else { return }
        let ids = Set(people.map(\.id))
        // A tap since the fetch started wins.
        guard pending.isEmpty else { return }
        self.people = people
        if ids != self.ids {
            self.ids = ids
            revision += 1
        }
    }

    func follow(_ person: PersonSummary) async throws {
        guard !ids.contains(person.id), !pending.contains(person.id) else { return }
        pending.insert(person.id)
        defer { pending.remove(person.id) }
        set(person, following: true)
        do {
            try await client.from("follows").insert(["followee": person.id]).execute()
        } catch let error as PostgrestError where error.code == "23505" {
            // Already followed, from another iPhone.
        } catch {
            set(person, following: false)
            throw error
        }
        revision += 1
    }

    func unfollow(_ person: PersonSummary) async throws {
        guard ids.contains(person.id), !pending.contains(person.id) else { return }
        pending.insert(person.id)
        defer { pending.remove(person.id) }
        set(person, following: false)
        do {
            try await client.from("follows").delete().eq("followee", value: person.id).execute()
        } catch {
            set(person, following: true)
            throw error
        }
        revision += 1
    }

    /// Shows the change at once, before the server has it.
    private func set(_ person: PersonSummary, following: Bool) {
        if following {
            ids.insert(person.id)
            people = ((people ?? []).filter { $0.id != person.id } + [person]).sorted { $0.username < $1.username }
        } else {
            ids.remove(person.id)
            people?.removeAll { $0.id == person.id }
        }
    }

    // MARK: Activity

    /// How many entries `activity(olderThan:)` returns at most (the activity functions' limit).
    nonisolated static let activityPageSize = 60

    /// What the people you follow liked and collected, newest first: the first page, or the entries
    /// before `cursor` (the last `LikedArtwork.cursor` shown). Likes only until the project has
    /// `friend_activity_with_collects` (supabase/updates/2026-11-26-activity-collects.sql).
    func activity(olderThan cursor: String? = nil) async throws -> [LikedArtwork] {
        let params = cursor.map { ["older_than": $0] } ?? [:]
        do {
            let rows: [LikedArtwork.Row] = try await client.rpc("friend_activity_with_collects", params: params).execute().value
            return rows.compactMap(LikedArtwork.init)
        } catch {
            guard !Task.isCancelled, (error as? URLError) == nil else { throw error }
            let rows: [LikedArtwork.Row] = try await client.rpc("friend_activity", params: params).execute().value
            return rows.compactMap(LikedArtwork.init)
        }
    }
}

/// A work someone you follow liked or collected, and when.
struct LikedArtwork: Identifiable, Hashable, Sendable {
    enum Kind: String, Hashable, Sendable {
        case like
        /// Identified at the museum where it hangs: the red dot.
        case collect
    }

    let person: PersonSummary
    let kind: Kind
    /// The work and when (a collected work's artwork names the museum where it was collected).
    let favorite: Favorite
    /// The entry's date as the server sorts it, to fetch the entries before this one.
    let cursor: String

    var id: String { "\(person.id)/\(kind.rawValue)/\(favorite.artwork.artworkID)" }

    /// A row of `friend_activity_with_collects` (or of `friend_activity`, likes only). An entry the
    /// app can't read (written by a newer version, say) is skipped rather than failing the page.
    struct Row: Decodable {
        let person: PersonSummary
        /// Nil for a kind this version doesn't know (skipped). Likes only from `friend_activity`.
        let kind: Kind?
        let favorite: Favorite?
        let cursor: String?

        enum CodingKeys: String, CodingKey {
            case kind, entry, favorite
            case happenedAt = "happened_at"
            case likedAt = "liked_at"
        }

        init(from decoder: any Decoder) throws {
            person = try PersonSummary(from: decoder)
            let container = try decoder.container(keyedBy: CodingKeys.self)
            if let name = try? container.decode(String.self, forKey: .kind) {
                kind = Kind(rawValue: name)
            } else {
                kind = .like
            }
            favorite = (try? container.decode(Favorite.self, forKey: .entry)) ?? (try? container.decode(Favorite.self, forKey: .favorite))
            cursor = (try? container.decode(String.self, forKey: .happenedAt)) ?? (try? container.decode(String.self, forKey: .likedAt))
        }
    }

    init?(_ row: Row) {
        guard let kind = row.kind, let favorite = row.favorite, let cursor = row.cursor else { return nil }
        person = row.person
        self.kind = kind
        self.favorite = favorite
        self.cursor = cursor
    }
}
