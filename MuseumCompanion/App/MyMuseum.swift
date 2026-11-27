import Foundation
import ImageIO
import Observation
import SwiftUI
import UIKit

/// An artwork as kept in My Museum: its ID and what's needed to show it when its museum isn't on
/// this device (any more).
struct SavedArtwork: Identifiable, Codable, Hashable, Sendable {
    /// `Artwork.id` (`<museum-id>/<object-number>`), or a bare object number from a history entry
    /// saved before museum packs, until its museum is installed (`MyMuseum.resolveLegacyIDs(in:)`).
    var artworkID: String
    let title: String
    let creatorInfo: String?
    let museumName: String?
    /// The museum's remote image (e.g. IIIF), to show once the museum is removed from this device.
    /// Nil for artworks saved from history while their museum wasn't installed.
    var imageURL: URL?
    /// The work's size in centimeters, when known: for View at scale, in this Artroom and in
    /// everyone else's view of it. Nil in works saved before sizes were kept.
    var heightCM: Double?
    var widthCM: Double?

    var id: String { artworkID }

    /// The size as a label has it.
    var size: TombstoneLabel.Size? {
        guard let heightCM, let widthCM, heightCM > 0, widthCM > 0 else { return nil }
        return TombstoneLabel.Size(heightCM: heightCM, widthCM: widthCM)
    }

    init(_ artwork: Artwork) {
        artworkID = artwork.id
        title = artwork.title
        creatorInfo = artwork.creatorInfo
        museumName = artwork.museumName
        imageURL = artwork.imageURL
        setSize(TombstoneLabel(artwork).size)
    }

    mutating func setSize(_ size: TombstoneLabel.Size?) {
        heightCM = size?.heightCM
        widthCM = size?.widthCM
    }

    /// - Parameter artwork: The entry's artwork, if its museum is installed. Its ID replaces the
    ///   bare object number that entries saved before museum packs hold.
    init(_ entry: HistoryEntry, artwork: Artwork?) {
        artworkID = artwork?.id ?? entry.artworkID
        title = entry.title
        creatorInfo = entry.creatorInfo
        museumName = artwork?.museumName ?? entry.museumName
        imageURL = artwork?.imageURL
        setSize(artwork.flatMap { TombstoneLabel($0).size })
    }
}

/// An artwork the visitor favorited, and when.
struct Favorite: Identifiable, Codable, Hashable, Sendable {
    let artwork: SavedArtwork
    let date: Date

    var id: String { artwork.artworkID }
}

/// The visitor's own museum: the profile photo, their Top 5 artworks, every artwork they've
/// favorited and the wall color. Saved on this device in the account's folder (`AccountData`: my-museum.json and
/// profile-photo.jpg) and on the account's profile, which `MuseumSync` keeps up to date.
@MainActor @Observable
final class MyMuseum {
    nonisolated static let topFiveCount = 5
    /// Artworks in Recent Activity, here and on the profile.
    nonisolated static let recentCount = 5

    /// Newest first.
    private(set) var favorites: [Favorite] = []
    /// Always `topFiveCount` slots, in order; nil is an empty slot.
    private(set) var topFive: [SavedArtwork?] = Array(repeating: nil, count: MyMuseum.topFiveCount)
    private(set) var profilePhoto: UIImage?
    /// The color the whole Artroom hangs on, for you and everyone who visits.
    private(set) var wallColor: RoomWall = .galleryWhite

    @ObservationIgnored private let fileURL: URL
    @ObservationIgnored private let photoURL: URL
    /// Bumped by every profile photo change, so a slow earlier one can't overwrite a later one.
    @ObservationIgnored private(set) var photoRequest = 0

    // Syncing with the account (`MuseumSync`).

    /// This copy has been synced with the account at least once. Until it has (a museum made
    /// before accounts), the account's copy is merged into it rather than replacing it.
    @ObservationIgnored private(set) var hasSynced = false
    /// Favorites or Top 5 changed since they were last sent to the account.
    @ObservationIgnored private(set) var needsUpload = false
    /// Bumped by every change to favorites or the Top 5, so an upload that finishes after a newer
    /// change doesn't mark it as sent.
    @ObservationIgnored private(set) var revision = 0
    /// The photo's path on the account that the photo here matches; nil with no photo.
    @ObservationIgnored private(set) var photoPath: String?
    /// The photo changed since it was last sent to the account.
    @ObservationIgnored private(set) var photoNeedsUpload = false
    /// The wall color changed since it was last sent to the account.
    @ObservationIgnored private(set) var wallColorNeedsUpload = false
    /// Called after every change the visitor makes.
    @ObservationIgnored var onChange: (() -> Void)?

    private struct Saved: Codable {
        var favorites: [Favorite]
        var topFive: [SavedArtwork?]
        // Absent in files saved before accounts.
        var hasSynced: Bool?
        var needsUpload: Bool?
        var photoPath: String?
        var photoNeedsUpload: Bool?
        // Absent in files saved before wall colors; a name this version doesn't know reads as Gallery White.
        var wallColor: String?
        var wallColorNeedsUpload: Bool?
    }

    init(directory: URL) {
        fileURL = directory.appending(path: "my-museum.json")
        photoURL = directory.appending(path: "profile-photo.jpg")
        let saved = (try? Data(contentsOf: fileURL)).flatMap { try? JSONDecoder().decode(Saved.self, from: $0) }
        if let saved {
            favorites = saved.favorites
            topFive = Self.slots(saved.topFive)
        }
        profilePhoto = UIImage(contentsOfFile: photoURL.path(percentEncoded: false))
        wallColor = saved?.wallColor.flatMap(RoomWall.init(rawValue:)) ?? .galleryWhite
        wallColorNeedsUpload = saved?.wallColorNeedsUpload ?? false
        hasSynced = saved?.hasSynced ?? false
        if hasSynced {
            needsUpload = saved?.needsUpload ?? false
            photoPath = saved?.photoPath
            photoNeedsUpload = saved?.photoNeedsUpload ?? false
        } else {
            // Made before accounts (or never synced): everything here is still to be sent.
            needsUpload = !favorites.isEmpty || topFive.contains { $0 != nil }
            photoNeedsUpload = profilePhoto != nil
        }
    }

    // MARK: Favorites

    func isFavorite(_ artworkID: String) -> Bool {
        favorites.contains { $0.artwork.artworkID == artworkID }
    }

    func toggleFavorite(_ artwork: SavedArtwork) {
        setFavorite(!isFavorite(artwork.artworkID), artwork)
    }

    func setFavorite(_ isFavorite: Bool, _ artwork: SavedArtwork) {
        if isFavorite {
            guard !self.isFavorite(artwork.artworkID) else { return }
            favorites.insert(Favorite(artwork: artwork, date: .now), at: 0)
        } else {
            favorites.removeAll { $0.artwork.artworkID == artwork.artworkID }
        }
        changed()
    }

    // MARK: Top 5

    /// The artwork's place in the Top 5 (1 to 5), if it's there.
    func topFiveRank(of artworkID: String) -> Int? {
        topFive.firstIndex { $0?.artworkID == artworkID }.map { $0 + 1 }
    }

    /// Puts an artwork in a Top 5 slot. One already in another slot moves, and whatever was in
    /// this slot takes its old place.
    func place(_ artwork: SavedArtwork, inTopFiveAt slot: Int) {
        guard topFive.indices.contains(slot) else { return }
        if let current = topFive.firstIndex(where: { $0?.artworkID == artwork.artworkID }) {
            topFive.swapAt(current, slot)
        } else {
            topFive[slot] = artwork
        }
        changed()
    }

    func removeFromTopFive(at slot: Int) {
        guard topFive.indices.contains(slot) else { return }
        topFive[slot] = nil
        changed()
    }

    // MARK: Wall color

    func setWallColor(_ wall: RoomWall) {
        guard wall != wallColor else { return }
        wallColor = wall
        wallColorNeedsUpload = true
        save()
        onChange?()
    }

    // MARK: Profile photo

    /// Sets the profile photo from a photo's data (any format UIImage reads), cropped to a square;
    /// nil removes it. The image work runs off the main thread.
    func setProfilePhoto(from data: Data?) async {
        photoRequest += 1
        let request = photoRequest
        guard let data else {
            profilePhoto = nil
            try? FileManager.default.removeItem(at: photoURL)
            photoChanged()
            return
        }
        guard let jpeg = await Task.detached(priority: .userInitiated, operation: { Self.squareJPEG(from: data) }).value,
              let image = UIImage(data: jpeg),
              request == photoRequest else { return }
        do {
            try FileManager.default.createDirectory(at: photoURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            try jpeg.write(to: photoURL, options: .atomic)
            profilePhoto = image
            photoChanged()
        } catch {
            print("Couldn't save the profile photo: \(error)")
        }
    }

    private func photoChanged() {
        photoNeedsUpload = true
        save()
        onChange?()
    }

    /// The photo's centre square, at most 1,024 px a side, upright, as JPEG.
    nonisolated private static func squareJPEG(from data: Data) -> Data? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: 1024,
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        let side = min(image.width, image.height)
        let square = CGRect(x: (image.width - side) / 2, y: (image.height - side) / 2, width: side, height: side)
        guard let cropped = image.cropping(to: square) else { return nil }
        return UIImage(cgImage: cropped).jpegData(compressionQuality: 0.85)
    }

    // MARK: IDs

    /// Brings saved artworks up to date with the installed museums: one saved from a history entry
    /// made before museum packs (a bare object number) gets its full ID, merging any that turn out
    /// to be the same work, and one saved without the museum's remote image gets it, for when the
    /// museum is removed. The history's entries get the same IDs (`IdentificationHistory.resolveLegacyIDs(in:)`).
    func refreshSavedArtworks(in catalog: ArtworkCatalog) {
        var changed = false
        func resolved(_ item: SavedArtwork) -> SavedArtwork {
            guard let artwork = catalog.artwork(withID: item.artworkID) else { return item }
            var updated = item
            updated.artworkID = artwork.id
            updated.imageURL = item.imageURL ?? artwork.imageURL
            if item.size == nil { updated.setSize(TombstoneLabel(artwork).size) }
            if updated != item { changed = true }
            return updated
        }

        var seen = Set<String>()
        var favorites: [Favorite] = []
        for favorite in self.favorites {
            let item = resolved(favorite.artwork)
            if seen.insert(item.artworkID).inserted {
                favorites.append(Favorite(artwork: item, date: favorite.date))
            } else {
                changed = true
            }
        }

        // The higher place wins.
        var placed = Set<String>()
        let topFive = self.topFive.map { slot -> SavedArtwork? in
            guard let slot else { return nil }
            let item = resolved(slot)
            guard placed.insert(item.artworkID).inserted else {
                changed = true
                return nil
            }
            return item
        }

        guard changed else { return }
        self.favorites = favorites
        self.topFive = topFive
        self.changed()
    }

    // MARK: Syncing (MuseumSync)

    /// The photo as saved here (JPEG), to send to the account.
    func profilePhotoData() -> Data? {
        try? Data(contentsOf: photoURL)
    }

    /// The account's copy, fetched at sign-in or when the app comes back. It replaces this one,
    /// unless this one has changes not yet sent (they win, and go up next), or this one has never
    /// been synced: then the two are merged (every favorite from both, and the account's Top 5
    /// unless it's empty), and the result goes up if it differs.
    func adoptAccountCopy(topFive accountTopFive: [SavedArtwork?], favorites accountFavorites: [Favorite]) {
        let accountTopFive = Self.slots(accountTopFive)
        if !hasSynced {
            let known = Set(accountFavorites.map(\.id))
            let merged = (accountFavorites + favorites.filter { !known.contains($0.id) }).sorted { $0.date > $1.date }
            let mergedTopFive = accountTopFive.contains { $0 != nil } ? accountTopFive : topFive
            needsUpload = merged != accountFavorites || mergedTopFive != accountTopFive
            favorites = merged
            topFive = mergedTopFive
            revision += 1
        } else if !needsUpload {
            favorites = accountFavorites
            topFive = accountTopFive
        }
        hasSynced = true
        save()
    }

    /// The favorites and Top 5 as of `revision` are on the account.
    func didUpload(revision: Int) {
        if revision == self.revision { needsUpload = false }
        save()
    }

    /// The account's photo, when it isn't the one here. Ignored while a newer one here is still
    /// to be sent.
    func adoptAccountPhoto(_ jpeg: Data?, path: String?) {
        guard !photoNeedsUpload else { return }
        photoRequest += 1
        if let jpeg, let image = UIImage(data: jpeg) {
            do {
                try FileManager.default.createDirectory(at: photoURL.deletingLastPathComponent(), withIntermediateDirectories: true)
                try jpeg.write(to: photoURL, options: .atomic)
                profilePhoto = image
            } catch {
                print("Couldn't save the profile photo: \(error)")
                return
            }
        } else {
            profilePhoto = nil
            try? FileManager.default.removeItem(at: photoURL)
        }
        photoPath = path
        save()
    }

    /// The account's wall color (nil: the profile has none yet). Ignored while one picked here is
    /// still to be sent.
    func adoptAccountWallColor(_ name: String?) {
        guard !wallColorNeedsUpload, let name else { return }
        wallColor = RoomWall(rawValue: name) ?? .galleryWhite
        save()
    }

    /// The wall color picked here is on the account.
    func didUploadWallColor(_ wall: RoomWall) {
        if wall == wallColor { wallColorNeedsUpload = false }
        save()
    }

    /// A photo from before accounts gives way to the one already on the account.
    func discardPhotoUpload() {
        photoNeedsUpload = false
        photoPath = nil
        save()
    }

    /// The photo as of `request` is on the account at `path` (nil: none).
    func didUploadPhoto(path: String?, request: Int) {
        photoPath = path
        if request == photoRequest { photoNeedsUpload = false }
        save()
    }

    // MARK: Saving

    private func changed() {
        revision += 1
        needsUpload = true
        save()
        onChange?()
    }

    /// Exactly `topFiveCount` slots, whatever was saved.
    nonisolated static func slots(_ saved: [SavedArtwork?]) -> [SavedArtwork?] {
        let kept = Array(saved.prefix(topFiveCount))
        return kept + Array(repeating: nil, count: topFiveCount - kept.count)
    }

    private func save() {
        do {
            try FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            let saved = Saved(favorites: favorites, topFive: topFive, hasSynced: hasSynced, needsUpload: needsUpload,
                              photoPath: photoPath, photoNeedsUpload: photoNeedsUpload,
                              wallColor: wallColor.rawValue, wallColorNeedsUpload: wallColorNeedsUpload)
            try JSONEncoder().encode(saved).write(to: fileURL, options: .atomic)
        } catch {
            print("Couldn't save My Museum: \(error)")
        }
    }
}

extension IdentificationHistory {
    /// The artworks identified, newest first, each once (at its latest visit).
    func seenArtworks(in catalog: ArtworkCatalog, limit: Int = .max) -> [(artwork: SavedArtwork, visit: HistoryEntry)] {
        var seen = Set<String>()
        var result: [(artwork: SavedArtwork, visit: HistoryEntry)] = []
        for entry in entries where result.count < limit {
            let item = SavedArtwork(entry, artwork: catalog.artwork(withID: entry.artworkID))
            if seen.insert(item.artworkID).inserted {
                result.append((item, entry))
            }
        }
        return result
    }

    /// The latest time this artwork was identified, if it's still in the history.
    func latestVisit(to artworkID: String, in catalog: ArtworkCatalog) -> HistoryEntry? {
        entries.first { (catalog.artwork(withID: $0.artworkID)?.id ?? $0.artworkID) == artworkID }
    }

    /// The narration heard at the latest visit that saved one (a visit cut short saves none).
    func latestNarration(for artworkID: String, in catalog: ArtworkCatalog) -> String? {
        entries.first {
            $0.narration != nil && (catalog.artwork(withID: $0.artworkID)?.id ?? $0.artworkID) == artworkID
        }?.narration
    }
}

