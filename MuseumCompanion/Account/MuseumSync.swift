import Foundation
import Supabase

/// Where each account's data is kept on this iPhone: Application Support/accounts/<user id>/,
/// holding its My Museum (my-museum.json, profile-photo.jpg), history and notes. History and notes
/// stay on this iPhone; My Museum is also on the account (`MuseumSync`).
enum AccountData {
    static func directory(for userID: UUID) -> URL {
        URL.applicationSupportDirectory.appending(path: "accounts/\(userID.uuidString.lowercased())")
    }

    /// Nobody's: what the app holds while signed out (Welcome covers everything, so nothing is
    /// saved here in practice).
    static var signedOutDirectory: URL {
        URL.temporaryDirectory.appending(path: "signed-out")
    }

    /// Files saved before accounts, straight in Application Support.
    private static let legacyFiles = ["history.json", "notes.json", "my-museum.json", "profile-photo.jpg"]

    /// What this iPhone saved before accounts goes to the first account used on it.
    static func claimLegacyData(for userID: UUID) {
        let manager = FileManager.default
        let root = URL.applicationSupportDirectory
        let directory = directory(for: userID)
        let legacy = legacyFiles.filter { manager.fileExists(atPath: root.appending(path: $0).path(percentEncoded: false)) }
        guard !legacy.isEmpty, !manager.fileExists(atPath: directory.path(percentEncoded: false)) else { return }
        do {
            try manager.createDirectory(at: directory, withIntermediateDirectories: true)
            for name in legacy {
                try manager.moveItem(at: root.appending(path: name), to: directory.appending(path: name))
            }
        } catch {
            print("Couldn't move this iPhone's earlier data into the account: \(error)")
        }
    }

    /// Removes an account's data from this iPhone (once the account is deleted).
    static func remove(for userID: UUID) {
        try? FileManager.default.removeItem(at: directory(for: userID))
    }
}

/// Keeps the signed-in person's My Museum and their account's profile the same, so the museum
/// follows them to another iPhone and everyone else sees it: the Top 5, favorites, profile photo,
/// and Recent Activity (the last artworks identified, from the history on this iPhone).
///
/// The account's copy is fetched at sign-in and whenever the app comes back (`refresh()`);
/// changes here go up a second after they're made (`scheduleUpload()`). Changes made offline wait
/// in `MyMuseum` (`needsUpload`) for the next refresh. Nothing goes up before the account's copy
/// has been fetched, so a stale copy here can't overwrite a newer one.
@MainActor
final class MuseumSync {
    private let client: SupabaseClient
    private let user: Account.User
    private let myMuseum: MyMuseum
    /// The latest artworks identified, or nil while they can't be told yet (before the installed
    /// museums have loaded, entries can't be matched to their images).
    private let recent: () -> [SeenArtwork]?
    /// The works collected, or nil while they can't be told yet.
    private let collection: () -> [SeenArtwork]?

    /// Recent Activity as the account has it, once fetched.
    private var accountRecent: [SeenArtwork]?
    /// The Collection as last sent to the account (not fetched: this iPhone's Visits hold it).
    private var accountCollection: [SeenArtwork]?
    private var hasFetched = false
    private var fetchTask: Task<Void, Never>?
    private var uploadTask: Task<Void, Never>?
    /// A change came in during an upload: upload again after it.
    private var uploadsAgain = false
    private var isStopped = false

    init(client: SupabaseClient, user: Account.User, myMuseum: MyMuseum,
         collection: @escaping () -> [SeenArtwork]?, recent: @escaping () -> [SeenArtwork]?) {
        self.client = client
        self.user = user
        self.myMuseum = myMuseum
        self.collection = collection
        self.recent = recent
    }

    /// The person signed out: finish nothing more.
    func stop() {
        isStopped = true
        fetchTask?.cancel()
        uploadTask?.cancel()
    }

    /// Fetches the account's copy and brings this one up to date with it, then sends whatever
    /// here is newer.
    func refresh() {
        guard fetchTask == nil, !isStopped else { return }
        fetchTask = Task {
            do {
                try await fetch()
            } catch {
                if !Task.isCancelled { print("Couldn't fetch My Museum from the account: \(error)") }
            }
            fetchTask = nil
            scheduleUpload(after: .zero)
        }
    }

    /// Sends the changes here to the account shortly, gathering a burst of them into one upload.
    func scheduleUpload(after delay: Duration = .seconds(1)) {
        guard hasFetched, !isStopped else { return }
        if uploadTask != nil {
            uploadsAgain = true
            return
        }
        uploadTask = Task {
            try? await Task.sleep(for: delay)
            repeat {
                uploadsAgain = false
                guard !Task.isCancelled else { break }
                await upload()
            } while uploadsAgain
            uploadTask = nil
        }
    }

    // MARK: Fetching

    private struct Row: Decodable, Sendable {
        let topFive: [SavedArtwork?]?
        let favorites: [Favorite]?
        let recent: [SeenArtwork]?
        let photoPath: String?

        enum CodingKeys: String, CodingKey {
            case favorites, recent
            case topFive = "top_five"
            case photoPath = "photo_path"
        }
    }

    private func fetch() async throws {
        let row: Row = try await client.from("profiles")
            .select("top_five,favorites,recent,photo_path")
            .eq("id", value: user.id)
            .single()
            .execute()
            .value
        guard !Task.isCancelled else { return }
        await fetchWallColor()
        guard !Task.isCancelled else { return }
        let wasSynced = myMuseum.hasSynced
        myMuseum.adoptAccountCopy(topFive: row.topFive ?? [], favorites: row.favorites ?? [])
        accountRecent = row.recent ?? []
        hasFetched = true

        // A photo from before accounts gives way to one already on the account.
        if !wasSynced, row.photoPath != nil {
            myMuseum.discardPhotoUpload()
        }
        if !myMuseum.photoNeedsUpload, row.photoPath != myMuseum.photoPath {
            var jpeg: Data?
            if let path = row.photoPath {
                jpeg = try await downloadPhoto(path)
            }
            guard !Task.isCancelled else { return }
            myMuseum.adoptAccountPhoto(jpeg, path: row.photoPath)
        }
    }

    /// Fetches the wall color on its own: a profile without the column (until
    /// supabase/updates/2026-11-26-wall-color.sql runs) keeps the color picked here.
    private func fetchWallColor() async {
        struct WallRow: Decodable {
            let wallColor: String?
            enum CodingKeys: String, CodingKey { case wallColor = "wall_color" }
        }
        do {
            let row: WallRow = try await client.from("profiles").select("wall_color")
                .eq("id", value: user.id).single().execute().value
            myMuseum.adoptAccountWallColor(row.wallColor)
        } catch {
            if !Task.isCancelled { print("Couldn't fetch the wall color from the account: \(error)") }
        }
    }

    private func downloadPhoto(_ path: String) async throws -> Data {
        let url = try client.storage.from(Account.photoBucket).getPublicURL(path: path)
        let (data, response) = try await URLSession.shared.data(from: url)
        guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return data
    }

    // MARK: Uploading

    private struct Update: Encodable {
        var topFive: [SavedArtwork?]?
        var favorites: [Favorite]?
        var recent: [SeenArtwork]?

        var isEmpty: Bool { topFive == nil && favorites == nil && recent == nil }

        enum CodingKeys: String, CodingKey {
            case favorites, recent
            case topFive = "top_five"
        }
    }

    private struct PhotoUpdate: Encodable {
        let photoPath: String?

        enum CodingKeys: String, CodingKey {
            case photoPath = "photo_path"
        }

        func encode(to encoder: any Encoder) throws {
            var container = encoder.container(keyedBy: CodingKeys.self)
            // Null removes the photo, so it's sent even when nil.
            try container.encode(photoPath, forKey: .photoPath)
        }
    }

    private func upload() async {
        do {
            if myMuseum.photoNeedsUpload {
                try await uploadPhoto()
            }
            await uploadCollection()
            await uploadWallColor()
            var update = Update()
            let revision = myMuseum.revision
            if myMuseum.needsUpload {
                update.topFive = myMuseum.topFive
                update.favorites = myMuseum.favorites
            }
            if let recent = recent(), !Self.isSame(recent, accountRecent) {
                update.recent = recent
            }
            guard !update.isEmpty else { return }
            try await client.from("profiles").update(update).eq("id", value: user.id).execute()
            if update.favorites != nil {
                myMuseum.didUpload(revision: revision)
            }
            if let recent = update.recent {
                accountRecent = recent
            }
        } catch {
            if !Task.isCancelled { print("Couldn't send My Museum to the account: \(error)") }
        }
    }

    /// Sends the Collection on its own: a profile without the column (until
    /// supabase/updates/2026-11-26-collection.sql runs) mustn't stop the rest from syncing.
    private func uploadCollection() async {
        guard let collection = collection(), !Self.isSame(collection, accountCollection) else { return }
        struct CollectionUpdate: Encodable { let collection: [SeenArtwork] }
        do {
            try await client.from("profiles").update(CollectionUpdate(collection: collection))
                .eq("id", value: user.id).execute()
            accountCollection = collection
        } catch {
            if !Task.isCancelled { print("Couldn't send the Collection to the account: \(error)") }
        }
    }

    /// Sends the wall color on its own, like the Collection.
    private func uploadWallColor() async {
        guard myMuseum.wallColorNeedsUpload else { return }
        let wall = myMuseum.wallColor
        struct WallUpdate: Encodable {
            let wallColor: String
            enum CodingKeys: String, CodingKey { case wallColor = "wall_color" }
        }
        do {
            try await client.from("profiles").update(WallUpdate(wallColor: wall.rawValue))
                .eq("id", value: user.id).execute()
            myMuseum.didUploadWallColor(wall)
        } catch {
            if !Task.isCancelled { print("Couldn't send the wall color to the account: \(error)") }
        }
    }

    /// Puts the photo here on the account under a new name (so nobody sees a cached old one),
    /// points the profile at it, and removes the old one.
    private func uploadPhoto() async throws {
        let request = myMuseum.photoRequest
        let oldPath = myMuseum.photoPath
        let photos = client.storage.from(Account.photoBucket)
        var path: String?
        if let jpeg = myMuseum.profilePhotoData() {
            let newPath = "\(user.folder)/\(UUID().uuidString.lowercased()).jpg"
            try await photos.upload(newPath, data: jpeg,
                                    options: FileOptions(cacheControl: "31536000", contentType: "image/jpeg"))
            path = newPath
        }
        try await client.from("profiles").update(PhotoUpdate(photoPath: path)).eq("id", value: user.id).execute()
        myMuseum.didUploadPhoto(path: path, request: request)
        if let oldPath, oldPath != path {
            _ = try? await photos.remove(paths: [oldPath])
        }
    }

    /// Whether two Recent Activities are the same, to the second (dates come back from the
    /// account rounded).
    private static func isSame(_ a: [SeenArtwork], _ b: [SeenArtwork]?) -> Bool {
        guard let b, a.count == b.count else { return false }
        return zip(a, b).allSatisfy { $0.artwork == $1.artwork && abs($0.date.timeIntervalSince($1.date)) < 1 }
    }
}
