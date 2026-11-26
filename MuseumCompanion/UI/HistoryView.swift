import SwiftUI

/// Every artwork identified, newest first, grouped by day and timestamped. Opened as a sheet from
/// the History button on My Artroom.
struct HistoryView: View {
    let history: IdentificationHistory
    /// The installed museums' artworks, for each entry's image and details. An entry whose museum
    /// was removed still shows the title, artist and narration saved with it.
    let catalog: ArtworkCatalog?
    /// For the hearts on favorited artworks, and favoriting from an entry's page.
    let myMuseum: MyMuseum

    @State private var confirmsClear = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Group {
                if history.entries.isEmpty {
                    ContentUnavailableView("No artworks yet", systemImage: "clock",
                                           description: Text("Artworks you identify appear here, with the time you saw them."))
                } else {
                    list
                }
            }
            .navigationTitle("History")
            .navigationDestination(for: HistoryEntry.self) { pushed in
                // The entry as it is now (its ID may have been resolved, its narration saved since).
                let entry = history.entries.first { $0.id == pushed.id } ?? pushed
                let artwork = catalog?.artwork(withID: entry.artworkID)
                SavedArtworkView(item: SavedArtwork(entry, artwork: artwork), visit: entry, narration: entry.narration,
                                 artwork: artwork, myMuseum: myMuseum, notes: history, city: catalog?.city(of: artwork))
            }
            .toolbar {
                if !history.entries.isEmpty {
                    ToolbarItem(placement: .topBarLeading) {
                        Button("Clear") { confirmsClear = true }
                    }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .confirmationDialog("Clear your history?", isPresented: $confirmsClear, titleVisibility: .visible) {
                Button("Clear All", role: .destructive) { history.removeAll() }
            } message: {
                Text("This removes every artwork from your history. It can't be undone.")
            }
        }
    }

    private var list: some View {
        List {
            ForEach(days, id: \.day) { group in
                Section(Self.title(for: group.day)) {
                    ForEach(group.entries) { entry in
                        let artwork = catalog?.artwork(withID: entry.artworkID)
                        NavigationLink(value: entry) {
                            HistoryRow(entry: entry, artwork: artwork,
                                       isFavorite: myMuseum.isFavorite(artwork?.id ?? entry.artworkID),
                                       note: history.note(for: entry.artworkID))
                        }
                    }
                    .onDelete { offsets in
                        history.remove(Set(offsets.map { group.entries[$0].id }))
                    }
                }
            }
        }
    }

    /// Entries grouped by calendar day, newest day first (entries are already newest first).
    private var days: [(day: Date, entries: [HistoryEntry])] {
        var groups: [(day: Date, entries: [HistoryEntry])] = []
        for entry in history.entries {
            let day = Calendar.current.startOfDay(for: entry.date)
            if groups.last?.day == day {
                groups[groups.count - 1].entries.append(entry)
            } else {
                groups.append((day, [entry]))
            }
        }
        return groups
    }

    private static func title(for day: Date) -> String {
        let calendar = Calendar.current
        if calendar.isDateInToday(day) { return "Today" }
        if calendar.isDateInYesterday(day) { return "Yesterday" }
        let sameYear = calendar.isDate(day, equalTo: .now, toGranularity: .year)
        return day.formatted(sameYear ? .dateTime.weekday(.wide).day().month(.wide)
                                      : .dateTime.weekday(.wide).day().month(.wide).year())
    }
}

private struct HistoryRow: View {
    let entry: HistoryEntry
    /// Nil when its museum isn't installed (any more).
    let artwork: Artwork?
    let isFavorite: Bool
    /// The visitor's note on the artwork (the same on every visit to it).
    let note: String?

    var body: some View {
        HStack(spacing: 12) {
            Group {
                if let artwork {
                    ArtworkImageView(artwork: artwork, remoteWidth: 200, contentMode: .fill)
                } else {
                    Color.secondary.opacity(0.15)
                }
            }
            .frame(width: 56, height: 56)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))

            VStack(alignment: .leading, spacing: 2) {
                Text(entry.title)
                    .font(.headline)
                    .lineLimit(2)
                if let creator = entry.creatorInfo {
                    Text(creator)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                if let museum = artwork?.museumName ?? entry.museumName {
                    Text(museum)
                        .font(.caption)
                        .foregroundStyle(.tertiary)
                }
                if let note {
                    // The icon inline, so the note wraps under it rather than beside it.
                    Text("\(Image(systemName: "note.text")) \(Text(note).italic())")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                        .padding(.top, 3)
                        .accessibilityLabel("Your note: \(note)")
                }
            }
            Spacer(minLength: 8)
            VStack(alignment: .trailing, spacing: 6) {
                Text(entry.date, format: .dateTime.hour().minute())
                    .font(.caption.monospacedDigit())
                    .foregroundStyle(.secondary)
                if isFavorite {
                    Image(systemName: "heart.fill")
                        .font(.caption)
                        .foregroundStyle(.favorite)
                        .accessibilityLabel("Favorite")
                }
            }
        }
        .padding(.vertical, 2)
    }
}
