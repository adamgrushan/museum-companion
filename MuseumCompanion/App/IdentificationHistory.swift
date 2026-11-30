import Foundation
import Observation
import UIKit

/// One time an artwork was identified.
struct HistoryEntry: Identifiable, Codable, Hashable, Sendable {
    var id = UUID()
    /// `Artwork.id` (`<museum-id>/<object-number>`). Entries saved before museum packs hold a bare
    /// object number until their museum is installed (`resolveLegacyIDs(in:)`);
    /// `ArtworkCatalog.artwork(withID:)` resolves both.
    var artworkID: String
    let date: Date
    /// Kept with the entry so the list still reads well when the catalog changes or the museum
    /// is removed from this device.
    let title: String
    let creatorInfo: String?
    /// Nil in entries saved before museum packs.
    let museumName: String?
    /// The narration as heard, once it's finished.
    var narration: String?
    /// Only in history saved by builds that kept a note per visit: moved to the artwork's note
    /// (`IdentificationHistory.notes`) at launch.
    var note: String?
    /// Identified with the camera at the museum where it hangs: the red dot.
    var collected: Bool?
    /// Whether the visitor was at the museum (true), away from it (false), or it isn't known
    /// (nil: location off, or a visit from before collecting). Visits groups by it.
    var atMuseum: Bool?
    /// The visitor's own photo of the work, for a visit that collected it with a photo taken on
    /// Identify (Take a Photo to Identify): its file's name in the photos folder.
    var photo: String?
}

/// The visitor's own note on an artwork: one per artwork, shown on every visit to it.
struct ArtworkNote: Codable, Hashable, Sendable {
    var text: String
    var updated: Date
}

/// Every artwork identified, newest first, and the visitor's notes on them, saved on this device
/// only, in the account's folder (`AccountData`: history.json, notes.json, and photos/ for the
/// photos that collected works).
@MainActor @Observable
final class IdentificationHistory {
    private(set) var entries: [HistoryEntry] = []
    /// By artwork ID (as in `HistoryEntry.artworkID`).
    private(set) var notes: [String: ArtworkNote] = [:]

    /// Note editors open now. While one is, the camera doesn't open by itself (it would close
    /// the editor and lose the draft).
    @ObservationIgnored private(set) var openNoteEditors = 0

    @ObservationIgnored private let fileURL: URL
    @ObservationIgnored private let notesURL: URL
    @ObservationIgnored private let photosURL: URL
    /// Called whenever the entries change (Recent Activity on the profile follows them).
    @ObservationIgnored var onChange: (() -> Void)?

    init(directory: URL) {
        self.fileURL = directory.appending(path: "history.json")
        self.notesURL = directory.appending(path: "notes.json")
        self.photosURL = directory.appending(path: "photos", directoryHint: .isDirectory)
        if let data = try? Data(contentsOf: fileURL),
           let saved = try? JSONDecoder().decode([HistoryEntry].self, from: data) {
            entries = saved
        }
        if let data = try? Data(contentsOf: notesURL),
           let saved = try? JSONDecoder().decode([String: ArtworkNote].self, from: data) {
            notes = saved
        }
        moveVisitNotesToArtworks()
        matchBareIDsToHistory()
    }

    /// Adds an entry for an artwork identified just now and returns its ID.
    @discardableResult
    func record(_ artwork: Artwork, at date: Date = .now) -> HistoryEntry.ID {
        let entry = HistoryEntry(artworkID: artwork.id, date: date, title: artwork.title,
                                 creatorInfo: artwork.creatorInfo, museumName: artwork.museumName)
        entries.insert(entry, at: 0)
        save()
        return entry.id
    }

    // MARK: Collecting

    /// What the location check found for a visit just recorded.
    func setCollect(_ result: CollectResult, for id: HistoryEntry.ID) {
        guard let index = entries.firstIndex(where: { $0.id == id }) else { return }
        switch result {
        case .collected:
            entries[index].collected = true
            entries[index].atMuseum = true
        case .fromPhoto:
            entries[index].atMuseum = true
        case .away:
            entries[index].atMuseum = false
        case .needsPrecise, .unknown:
            return
        }
        save()
    }

    /// Keeps the visitor's photo with a visit that collected the work: a JPEG, its long edge at
    /// most 2048 px, in the photos folder.
    func setPhoto(_ image: UIImage, for id: HistoryEntry.ID) async {
        let url = photosURL.appending(path: "\(id.uuidString).jpg")
        let photos = photosURL
        let saved = await Task.detached(priority: .utility) {
            guard let data = image.jpegData(compressionQuality: 0.85) else { return false }
            do {
                try FileManager.default.createDirectory(at: photos, withIntermediateDirectories: true)
                try data.write(to: url, options: .atomic)
                return true
            } catch {
                print("Couldn't save the photo: \(error)")
                return false
            }
        }.value
        // The visit may have been deleted while the photo was being written.
        guard saved, let index = entries.firstIndex(where: { $0.id == id }) else {
            try? FileManager.default.removeItem(at: url)
            return
        }
        entries[index].photo = url.lastPathComponent
        save()
    }

    /// The visitor's photo of a work they collected, from the latest visit that collected it with one.
    func collectedPhotoURL(for artworkID: String) -> URL? {
        guard let name = entries.first(where: { $0.artworkID == artworkID && $0.collected == true && $0.photo != nil })?.photo
        else { return nil }
        return photosURL.appending(path: name)
    }

    /// When the work was first collected, if it was.
    func collectedDate(for artworkID: String) -> Date? {
        entries.last { $0.collected == true && $0.artworkID == artworkID }?.date
    }

    /// Every work collected, newest first, each once, with the day it was first collected.
    func collection(in catalog: ArtworkCatalog) -> [SeenArtwork] {
        var seen = Set<String>()
        var works: [SeenArtwork] = []
        for entry in entries.reversed() where entry.collected == true {
            let item = SavedArtwork(entry, artwork: catalog.artwork(withID: entry.artworkID))
            if seen.insert(item.artworkID).inserted {
                works.append(SeenArtwork(artwork: item, date: entry.date))
            }
        }
        return works.reversed()
    }

    // MARK: Notes

    /// The visitor's note on an artwork, if they've written one.
    func note(for artworkID: String) -> String? {
        notes[artworkID]?.text
    }

    /// Sets the visitor's note on an artwork, trimmed. An empty note removes it.
    func setNote(_ text: String, forArtwork artworkID: String) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            guard notes[artworkID] != nil else { return }
            notes[artworkID] = nil
        } else {
            guard notes[artworkID]?.text != trimmed else { return }
            notes[artworkID] = ArtworkNote(text: trimmed, updated: .now)
        }
        saveNotes()
    }

    func noteEditorOpened() { openNoteEditors += 1 }
    func noteEditorClosed() { openNoteEditors = max(0, openNoteEditors - 1) }

    /// Notes written per visit (an earlier build) become their artwork's note; several visits'
    /// notes on one artwork are kept, newest first, a blank line apart.
    private func moveVisitNotesToArtworks() {
        var gathered: [String: [String]] = [:]
        for index in entries.indices {
            guard let note = entries[index].note else { continue }
            gathered[entries[index].artworkID, default: []].append(note)
            entries[index].note = nil
        }
        guard !gathered.isEmpty else { return }
        for (artworkID, texts) in gathered {
            mergeNote(texts.joined(separator: "\n\n"), into: artworkID)
        }
        saveNotes()
        save()
    }

    /// Adds `text` to an artwork's note, unless the note already says it.
    private func mergeNote(_ text: String, into artworkID: String) {
        if let existing = notes[artworkID]?.text, !existing.isEmpty {
            guard !existing.contains(text) else { return }
            notes[artworkID] = ArtworkNote(text: existing + "\n\n" + text, updated: .now)
        } else {
            notes[artworkID] = ArtworkNote(text: text, updated: .now)
        }
    }

    /// Notes go with the history: once no visit to an artwork is left, its note goes too. Only
    /// the artworks whose visits were just deleted are checked, so a note written after its
    /// visits were deleted (from a result still on screen) isn't swept up by an unrelated delete.
    private func removeNotesLeftWithoutVisits(_ artworkIDs: Set<String>) {
        let remaining = Set(entries.map(\.artworkID))
        let orphaned = artworkIDs.subtracting(remaining).filter { notes[$0] != nil }
        guard !orphaned.isEmpty else { return }
        for artworkID in orphaned { notes[artworkID] = nil }
        saveNotes()
    }

    /// A bare object number that exactly one full ID in the history ends with ("SK-C-5" and
    /// "rijksmuseum/SK-C-5") is the same artwork, even while its museum isn't installed to say so:
    /// those entries take the full ID, and their note joins its note.
    private func matchBareIDsToHistory() {
        var fullIDs: [String: Set<String>] = [:]
        for entry in entries {
            guard let slash = entry.artworkID.lastIndex(of: "/") else { continue }
            fullIDs[String(entry.artworkID[entry.artworkID.index(after: slash)...]), default: []].insert(entry.artworkID)
        }
        var changed = false
        var notesChanged = false
        for index in entries.indices where !entries[index].artworkID.contains("/") {
            let bare = entries[index].artworkID
            guard let matches = fullIDs[bare], matches.count == 1, let full = matches.first else { continue }
            entries[index].artworkID = full
            changed = true
            if let note = notes.removeValue(forKey: bare) {
                mergeNote(note.text, into: full)
                notesChanged = true
            }
        }
        if changed { save() }
        if notesChanged { saveNotes() }
    }

    // MARK: Entries

    func setNarration(_ narration: String, for id: HistoryEntry.ID) {
        guard let index = entries.firstIndex(where: { $0.id == id }), !narration.isEmpty else { return }
        entries[index].narration = narration
        save()
    }

    /// Gives entries saved before museum packs (a bare object number) their artwork's full ID once
    /// its museum is installed, so every record of an artwork, here and in My Museum, has one ID.
    func resolveLegacyIDs(in catalog: ArtworkCatalog) {
        var changed = false
        var notesChanged = false
        for index in entries.indices where !entries[index].artworkID.contains("/") {
            let bare = entries[index].artworkID
            if let id = catalog.artwork(withID: bare)?.id {
                entries[index].artworkID = id
                changed = true
                // Its note follows it to the full ID.
                if let note = notes.removeValue(forKey: bare) {
                    mergeNote(note.text, into: id)
                    notesChanged = true
                }
            }
        }
        if changed { save() }
        if notesChanged { saveNotes() }
    }

    func remove(_ ids: Set<HistoryEntry.ID>) {
        let removed = entries.filter { ids.contains($0.id) }
        entries.removeAll { ids.contains($0.id) }
        save()
        removeNotesLeftWithoutVisits(Set(removed.map(\.artworkID)))
        // Photos go with their visits.
        for name in removed.compactMap(\.photo) {
            try? FileManager.default.removeItem(at: photosURL.appending(path: name))
        }
    }

    /// Clears the history, and with it every note and photo.
    func removeAll() {
        entries = []
        save()
        try? FileManager.default.removeItem(at: photosURL)
        if !notes.isEmpty {
            notes = [:]
            saveNotes()
        }
    }

    private func save() {
        do {
            try FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            try JSONEncoder().encode(entries).write(to: fileURL, options: .atomic)
        } catch {
            print("Couldn't save history: \(error)")
        }
        onChange?()
    }

    private func saveNotes() {
        do {
            try FileManager.default.createDirectory(at: notesURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            try JSONEncoder().encode(notes).write(to: notesURL, options: .atomic)
        } catch {
            print("Couldn't save notes: \(error)")
        }
    }
}
