import SwiftUI

/// The History tab: every artwork identified, newest first, grouped by day and timestamped.
struct HistoryView: View {
    let history: IdentificationHistory
    /// The installed museums' artworks, for each entry's image and details. An entry whose museum
    /// was removed still shows the title, artist and narration saved with it.
    let catalog: ArtworkCatalog?

    @State private var confirmsClear = false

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
            .navigationDestination(for: HistoryEntry.self) { entry in
                HistoryDetailView(entry: entry, artwork: catalog?.artwork(withID: entry.artworkID))
            }
            .toolbar {
                if !history.entries.isEmpty {
                    Button("Clear") { confirmsClear = true }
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
                        NavigationLink(value: entry) {
                            HistoryRow(entry: entry, artwork: catalog?.artwork(withID: entry.artworkID))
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
            }
            Spacer(minLength: 8)
            Text(entry.date, format: .dateTime.hour().minute())
                .font(.caption.monospacedDigit())
                .foregroundStyle(.secondary)
        }
        .padding(.vertical, 2)
    }
}

/// A past identification: the artwork, when it was seen, and the narration from that visit.
private struct HistoryDetailView: View {
    let entry: HistoryEntry
    /// Nil when its museum isn't installed (any more).
    let artwork: Artwork?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let artwork {
                    ArtworkImageView(artwork: artwork)
                        .frame(maxWidth: .infinity)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }

                VStack(alignment: .leading, spacing: 6) {
                    Text(entry.title)
                        .font(.title.weight(.bold))
                    if let creator = entry.creatorInfo {
                        Text(creator).font(.headline).foregroundStyle(.secondary)
                    }
                    if let details {
                        Text(details).font(.subheadline).foregroundStyle(.secondary)
                    }
                    Label(entry.date.formatted(date: .complete, time: .shortened), systemImage: "clock")
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .padding(.top, 2)
                }

                if let text = entry.narration ?? artwork?.narration ?? artwork?.writeup {
                    Text(text)
                        .font(.body)
                        .lineSpacing(3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }

                if let artwork, let url = artwork.url {
                    Link(destination: url) {
                        Label("View on the \(artwork.museumName) website", systemImage: "arrow.up.right.square")
                            .font(.footnote)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 24)
        }
        .navigationBarTitleDisplayMode(.inline)
    }

    /// Medium and size, and the museum (saved with the entry, so it's known even once removed).
    private var details: String? {
        let parts = [artwork?.details, artwork?.museumName ?? entry.museumName].compactMap { $0 }.filter { !$0.isEmpty }
        return parts.isEmpty ? nil : parts.joined(separator: " · ")
    }
}
