import Foundation
import Observation

/// One time an artwork was identified.
struct HistoryEntry: Identifiable, Codable, Hashable, Sendable {
    var id = UUID()
    let artworkID: String
    let date: Date
    /// Kept with the entry so the list still reads well if the catalog changes.
    let title: String
    let creatorInfo: String?
    /// The narration as written, once it's finished (for Rijksmuseum works, generated text).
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
        let entry = HistoryEntry(artworkID: artwork.id, date: date, title: artwork.title, creatorInfo: artwork.creatorInfo)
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
