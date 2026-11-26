import SwiftUI

/// Visits: every work identified, newest first, grouped by day and timestamped. Opened as a sheet
/// from My Artroom (the clock, or the Visits row).
struct HistoryView: View {
    let history: IdentificationHistory
    /// The installed museums' artworks, for each entry's image and details. An entry whose museum
    /// was removed still shows the title, artist and narration saved with it.
    let catalog: ArtworkCatalog?
    /// For the stars on liked works, and liking from an entry's page.
    let myMuseum: MyMuseum

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Group {
                if history.entries.isEmpty {
                    EmptyRoom(title: "No visits yet", message: "Works you identify show up here, with the time you saw them.")
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    list
                }
            }
            .navigationTitle("Visits")
            .roomWall(.galleryWhite)
            .navigationDestination(for: HistoryEntry.self) { pushed in
                // The entry as it is now (its ID may have been resolved, its narration saved since).
                let entry = history.entries.first { $0.id == pushed.id } ?? pushed
                let artwork = catalog?.artwork(withID: entry.artworkID)
                SavedArtworkView(item: SavedArtwork(entry, artwork: artwork), visit: entry, narration: entry.narration,
                                 artwork: artwork, myMuseum: myMuseum, notes: history, city: catalog?.city(of: artwork))
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }

    private var list: some View {
        List {
            Text("Every work you've identified, newest first.")
                .font(.wallText)
                .foregroundStyle(.graphite)
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            ForEach(groups, id: \.id) { group in
                Section {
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
                    .listRowBackground(Color.clear)
                    .listRowSeparatorTint(Color(uiColor: .separator).opacity(0.5))
                } header: {
                    VStack(alignment: .leading, spacing: 2) {
                        if let place = group.place {
                            Text(place)
                                .font(.galleryHeadline)
                                .foregroundStyle(.ink)
                        }
                        Text("\(Self.title(for: group.day)) · \(group.entries.count == 1 ? "1 work" : "\(group.entries.count) works")")
                            .font(.detail)
                            .foregroundStyle(.graphite)
                    }
                    .textCase(nil)
                    .padding(.top, 16)
                }
            }
        }
        .listStyle(.plain)
    }

    /// Visits grouped like a guestbook, by place and day, newest first (entries are already newest
    /// first): the museum where you were, "Away from a museum", or no place for visits from before
    /// collecting.
    private var groups: [(id: String, place: String?, day: Date, entries: [HistoryEntry])] {
        var groups: [(id: String, place: String?, day: Date, entries: [HistoryEntry])] = []
        for entry in history.entries {
            let day = Calendar.current.startOfDay(for: entry.date)
            let place: String? = switch entry.atMuseum {
            case true?: entry.museumName ?? "At a museum"
            case false?: "Away from a museum"
            case nil: nil
            }
            if let last = groups.last, last.day == day, last.place == place {
                groups[groups.count - 1].entries.append(entry)
            } else {
                groups.append(("\(entry.id)", place, day, [entry]))
            }
        }
        return groups
    }

    /// "Saturday 22 November", with the year when it isn't this one.
    private static func title(for day: Date) -> String {
        let sameYear = Calendar.current.isDate(day, equalTo: .now, toGranularity: .year)
        let style = sameYear ? Date.FormatStyle.dateTime.weekday(.wide).day().month(.wide)
                             : Date.FormatStyle.dateTime.weekday(.wide).day().month(.wide).year()
        return day.formatted(style.locale(Locale(identifier: "en_GB")))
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
        HStack(alignment: .top, spacing: 14) {
            Group {
                if let artwork {
                    HungWork(source: .artwork(artwork, remoteWidth: 200), shadow: .small)
                } else {
                    Rectangle().fill(.floor.opacity(0.45)).aspectRatio(0.8, contentMode: .fit)
                }
            }
            .frame(width: 48, height: 48)

            VStack(alignment: .leading, spacing: 0) {
                Tombstone(label: TombstoneLabel(title: entry.title, artist: artwork?.artist, creatorInfo: entry.creatorInfo,
                                                details: nil, museum: entry.museumName),
                          form: .short, collectedOn: entry.collected == true ? entry.date : nil, isLiked: isFavorite)
                if let note {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Image(systemName: "pencil")
                            .font(.system(size: 12))
                        Text(note)
                            .font(.newsreader(14, italic: true, relativeTo: .footnote))
                            .lineLimit(2)
                    }
                    .foregroundStyle(.graphite)
                    .padding(.top, 4)
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel("Your note: \(note)")
                }
            }
            Spacer(minLength: 8)
            Text(entry.date, format: .dateTime.hour().minute())
                .font(.detail)
                .foregroundStyle(.graphite)
                .padding(.top, 3)
        }
        .padding(.vertical, 4)
    }
}
