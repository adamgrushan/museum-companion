import Foundation
import Observation

/// One time an artwork was identified.
struct HistoryEntry: Identifiable, Codable, Hashable, Sendable {
    var id = UUID()
    /// `Artwork.id` (`<museum-id>/<object-number>`). Entries saved before museum packs hold a bare
    /// object number; `ArtworkCatalog.artwork(withID:)` resolves both.
    let artworkID: String
    let date: Date
    /// Kept with the entry so the list still reads well when the catalog changes or the museum
    /// is removed from this device.
    let title: String
    let creatorInfo: String?
    /// Nil in entries saved before museum packs.
    let museumName: String?
    /// The narration as heard, once it's finished.
    var narration: String?
}

/// Every artwork identified, newest first, saved on device (Application Support/history.json).
@MainActor @Observable
final class IdentificationHistory {
    private(set) var entries: [HistoryEntry] = []

    @ObservationIgnored private let fileURL: URL

    init(fileURL: URL = IdentificationHistory.defaultFileURL) {
        self.fileURL = fileURL
        if let data = try? Data(contentsOf: fileURL),
           let saved = try? JSONDecoder().decode([HistoryEntry].self, from: data) {
            entries = saved
        }
    }

    static var defaultFileURL: URL {
        URL.applicationSupportDirectory.appending(path: "history.json")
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

    func setNarration(_ narration: String, for id: HistoryEntry.ID) {
        guard let index = entries.firstIndex(where: { $0.id == id }), !narration.isEmpty else { return }
        entries[index].narration = narration
        save()
    }

    func remove(_ ids: Set<HistoryEntry.ID>) {
        entries.removeAll { ids.contains($0.id) }
        save()
    }

    func removeAll() {
        entries = []
        save()
    }

    private func save() {
        do {
            try FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            try JSONEncoder().encode(entries).write(to: fileURL, options: .atomic)
        } catch {
            print("Couldn't save history: \(error)")
        }
    }
}
