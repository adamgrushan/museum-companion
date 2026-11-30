import PhotosUI
import SwiftUI

/// Where My Museum's links go.
enum MyMuseumRoute: Hashable {
    /// An artwork's page, at its latest visit.
    case artwork(SavedArtwork)
    case favorites
    case collection
}

/// The My Artroom tab, a profile in the spirit of Letterboxd's: your photo and username, your Top 5
/// artworks, the last five you identified, and every artwork you've favorited. Everyone signed in
/// can see it (`PersonMuseumView`), and find you in Search. Its toolbar opens Settings; the Visits
/// row at the bottom opens your full History.
struct MyMuseumView: View {
    let model: AppModel
    /// A room of its own in place of the signed-in person's, never sent to the account: the
    /// `-GalleryScreen scale` sample (GalleryScreens.swift).
    var sampleRoom: MyMuseum?

    // The signed-in person's: replaced when someone else signs in.
    private var myMuseum: MyMuseum { sampleRoom ?? model.myMuseum }
    private var history: IdentificationHistory { model.history }
    private var catalog: ArtworkCatalog { model.catalog }

    /// The Top 5 slot being chosen for.
    @State private var choosingSlot: TopFiveSlot?
    @State private var isEditingTopFive = false
    @State private var showsPhotoPicker = false
    @State private var pickedPhoto: PhotosPickerItem?
    @State private var showsSettings = false
    @State private var showsHistory = false
    @State private var showsWallColor = false
    /// The wall being tried in the Wall Color sheet, painted behind it until Done or Close.
    @State private var wallChoice: RoomWall?

    /// The room's wall: yours, or the one being tried.
    private var wall: RoomWall { wallChoice ?? myMuseum.wallColor }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    RoomHeader(username: model.account.user?.username ?? "", context: context) {
                        profilePhoto
                    } trailing: {
                        EmptyView()
                    }
                    .padding(.horizontal, 24)
                    .padding(.top, 16)

                    topFive
                    collection
                    liked
                    VStack(spacing: 0) {
                        visitsRow
                        wallColorRow
                    }
                    .overlay(alignment: .top) { Rectangle().fill(.hairline).frame(height: 1) }
                    .padding(.horizontal, 24)
                    .padding(.top, 36)
                }
                .padding(.bottom, 32)
            }
            .navigationTitle("My Artroom")
            .toolbarTitleDisplayMode(.inlineLarge)
            .toolbar {
                ToolbarItem(placement: .largeTitle) {
                    WallTitleRow(title: "My Artroom") {
                        titleButtons
                    }
                }
            }
            .navigationDestination(for: MyMuseumRoute.self) { route in
                switch route {
                case .artwork(let item):
                    let artwork = catalog.artwork(withID: item.artworkID)
                    SavedArtworkView(item: item, visit: history.latestVisit(to: item.artworkID, in: catalog),
                                     narration: history.latestNarration(for: item.artworkID, in: catalog),
                                     artwork: artwork, myMuseum: myMuseum, city: catalog.city(of: artwork))
                case .favorites:
                    FavoritesView(myMuseum: myMuseum, catalog: catalog, history: history)
                case .collection:
                    let collection = history.collection(in: catalog)
                    LikedWall(items: collection.map(\.artwork), catalog: catalog,
                              collected: Dictionary(collection.map { ($0.artwork.artworkID, $0.date) },
                                                    uniquingKeysWith: { first, _ in first }),
                              emptyTitle: "Nothing collected yet",
                              emptyMessage: "Identify a work at the museum where it hangs, and it joins your Collection.",
                              route: { MyMuseumRoute.artwork($0) }, wall: myMuseum.wallColor, scaleTitle: "Collection")
                }
            }
            .roomWall(wall)
        }
        .sheet(isPresented: $showsSettings) {
            SettingsView(model: model)
        }
        .sheet(isPresented: $showsHistory) {
            HistoryView(history: history, catalog: catalog, myMuseum: myMuseum)
        }
        .sheet(isPresented: $showsWallColor, onDismiss: {
            withAnimation(.easeInOut(duration: 0.25)) { wallChoice = nil }
        }) {
            WallColorSheet(choice: Binding(get: { wall }, set: { wallChoice = $0 }), sample: wallSample, catalog: catalog) {
                myMuseum.setWallColor(wall)
                showsWallColor = false
            } onClose: {
                showsWallColor = false
            }
            .presentationDetents([.fraction(0.82)])
        }
        .sheet(item: $choosingSlot) { slot in
            TopFivePicker(slot: slot.index, myMuseum: myMuseum, history: history, catalog: catalog)
        }
        .photosPicker(isPresented: $showsPhotoPicker, selection: $pickedPhoto, matching: .images)
        .onChange(of: pickedPhoto) { _, item in
            guard let item else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self) {
                    await myMuseum.setProfilePhoto(from: data)
                }
                pickedPhoto = nil
            }
        }
    }

    /// "34 works collected since March": the room's line of context (before anything's collected,
    /// what's been identified).
    private var context: String? {
        let collection = history.collection(in: catalog)
        if let first = collection.last?.date {
            let count = collection.count
            return "\(count) \(count == 1 ? "work" : "works") collected since \(first.formatted(.dateTime.month(.wide)))"
        }
        let seen = history.seenArtworks(in: catalog).count
        guard seen > 0, let first = history.entries.last?.date else { return nil }
        let since = first.formatted(.dateTime.month(.wide))
        return "\(seen) \(seen == 1 ? "work" : "works") identified since \(since)"
    }

    /// Settings in a glass capsule, across from the title. (Visits is a row at the bottom.)
    private var titleButtons: some View {
        Button("Settings", systemImage: "gearshape") { showsSettings = true }
            .labelStyle(.iconOnly)
            .buttonStyle(TitleIconButtonStyle())
            .glassEffect(.regular.interactive(), in: .capsule)
    }

    // MARK: Profile photo

    /// Tap to choose a photo; once there is one, tap to change or remove it.
    @ViewBuilder
    private var profilePhoto: some View {
        Group {
            if myMuseum.profilePhoto == nil {
                Button { showsPhotoPicker = true } label: { avatar }
                    .accessibilityLabel("Add a profile photo")
            } else {
                Menu {
                    Button("Choose Photo", systemImage: "photo.on.rectangle") { showsPhotoPicker = true }
                    Button("Remove Photo", systemImage: "trash", role: .destructive) {
                        Task { await myMuseum.setProfilePhoto(from: nil) }
                    }
                } label: {
                    avatar
                }
                .accessibilityLabel("Profile photo")
                .accessibilityHint("Change or remove your photo")
            }
        }
        .buttonStyle(.plain)
    }

    /// Your photo, or the visitor's head and shoulders until you choose one.
    @ViewBuilder
    private var avatar: some View {
        if let photo = myMuseum.profilePhoto {
            Image(uiImage: photo).resizable().scaledToFill()
                .frame(width: 56, height: 56)
                .clipShape(Circle())
        } else {
            VisitorAvatar(size: 56)
        }
    }

    // MARK: Top 5

    private var topFive: some View {
        let hasAny = myMuseum.topFive.contains { $0 != nil }
        return VStack(alignment: .leading, spacing: 0) {
            RoomHeading(title: "Top 5") {
                EmptyView()
            } trailing: {
                if hasAny {
                    HStack(alignment: .firstTextBaseline, spacing: 20) {
                        Button(isEditingTopFive ? "Done" : "Edit") {
                            withAnimation(.snappy) { isEditingTopFive.toggle() }
                        }
                        ViewAtScaleLink(title: "Top 5", items: myMuseum.topFive.compactMap { $0 }, catalog: catalog,
                                        collected: collectedDates)
                    }
                }
            }
            .padding(.horizontal, 24)
            .padding(.top, 32)

            if hasAny {
                TopFiveWall(slots: myMuseum.topFive, catalog: catalog, route: { MyMuseumRoute.artwork($0) },
                            choose: { choosingSlot = TopFiveSlot(index: $0) }, isEditing: isEditingTopFive,
                            remove: { slot in withAnimation(.snappy) { myMuseum.removeFromTopFive(at: slot) } }) { slot in
                    Button("Replace", systemImage: "arrow.triangle.2.circlepath") {
                        choosingSlot = TopFiveSlot(index: slot)
                    }
                    Button("Remove from Top 5", systemImage: "minus.circle", role: .destructive) {
                        myMuseum.removeFromTopFive(at: slot)
                    }
                }
                .padding(.top, 18)
            } else {
                EmptyTopFive { choosingSlot = TopFiveSlot(index: $0) }
                    .padding(.horizontal, 24)
                    .padding(.top, 30)
                RoomEmptyLine(text: "Tap an outline to hang a work there.")
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
            }
        }
        .onChange(of: hasAny) { _, hasAny in
            if !hasAny { isEditingTopFive = false }
        }
        .viewAtScaleSection()
    }

    // MARK: Collection and Liked

    /// Works identified at the museum where they hang, salon style, newest first.
    private var collection: some View {
        let works = history.collection(in: catalog).map(\.artwork)
        return CollectionSection(works: works, catalog: catalog, route: { MyMuseumRoute.artwork($0) },
                                 allRoute: MyMuseumRoute.collection,
                                 emptyLine: "Identify a work at the museum where it hangs, and it joins your Collection.",
                                 collected: collectedDates)
    }

    /// When each collected work was collected, by artwork ID.
    private var collectedDates: [String: Date] {
        Dictionary(history.collection(in: catalog).map { ($0.artwork.artworkID, $0.date) }, uniquingKeysWith: { first, _ in first })
    }

    private var liked: some View {
        let favorites = myMuseum.favorites
        return VStack(alignment: .leading, spacing: 0) {
            RoomHeading(title: "Liked") { LikedMark() } trailing: {
                if !favorites.isEmpty {
                    ViewAtScaleLink(title: "Liked", items: favorites.map(\.artwork), catalog: catalog, collected: collectedDates)
                }
            }
            .padding(.horizontal, 24)
            if favorites.isEmpty {
                RoomEmptyLine(text: "Tap Like on a work to hang it here.")
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
            } else {
                CenterLineRow(items: favorites.prefix(8).map(\.artwork), catalog: catalog) { MyMuseumRoute.artwork($0) }
                    .padding(.top, 16)
                RoomMoreLink(title: favorites.count == 1 ? "1 liked work" : "All \(favorites.count) liked works",
                             route: MyMuseumRoute.favorites)
                    .padding(.horizontal, 24)
                    .padding(.top, 20)
            }
        }
        .padding(.top, 32)
        .viewAtScaleSection()
    }

    // MARK: Visits

    /// Every work you've identified, newest first: "Last at the Rijksmuseum, Saturday".
    private var visitsRow: some View {
        Button { showsHistory = true } label: {
            HStack(spacing: 12) {
                Image(systemName: "clock")
                    .font(.system(size: 17))
                    .frame(width: 22)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Visits")
                        .font(.galleryBody)
                    if let last = history.entries.first {
                        Text(Self.lastVisit(last))
                            .font(.detail)
                            .foregroundStyle(.graphite)
                    }
                }
                Spacer()
                if history.entries.isEmpty {
                    Text("None yet")
                        .font(.newsreader(15, relativeTo: .subheadline))
                        .foregroundStyle(.graphite)
                }
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(.graphite)
            }
            .padding(.vertical, 10)
            .frame(minHeight: 56)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .overlay(alignment: .bottom) { Rectangle().fill(.hairline).frame(height: 1) }
    }

    // MARK: Wall color

    /// "Wall color … Gallery White": opens the Wall Color sheet.
    private var wallColorRow: some View {
        Button { showsWallColor = true } label: {
            HStack(spacing: 12) {
                Image(systemName: "circle.lefthalf.filled")
                    .font(.system(size: 17))
                    .frame(width: 22)
                Text("Wall color")
                    .font(.galleryBody)
                Spacer()
                Text(wall.name)
                    .font(.newsreader(15, relativeTo: .subheadline))
                    .foregroundStyle(.graphite)
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(.graphite)
            }
            .padding(.vertical, 10)
            .frame(minHeight: 56)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .overlay(alignment: .bottom) { Rectangle().fill(.hairline).frame(height: 1) }
    }

    /// The work hung on the Wall Color sheet's sample walls: your No. 1, else your newest collected
    /// or liked work.
    private var wallSample: SavedArtwork? {
        myMuseum.topFive.compactMap { $0 }.first
            ?? history.collection(in: catalog).first?.artwork
            ?? myMuseum.favorites.first?.artwork
    }

    /// "Last at the Rijksmuseum, Saturday" (the day, never the time).
    private static func lastVisit(_ entry: HistoryEntry) -> String {
        let calendar = Calendar.current
        let day: String
        if calendar.isDateInToday(entry.date) {
            day = "today"
        } else if calendar.isDateInYesterday(entry.date) {
            day = "yesterday"
        } else if let days = calendar.dateComponents([.day], from: entry.date, to: .now).day, days < 7 {
            day = entry.date.formatted(.dateTime.weekday(.wide))
        } else {
            day = entry.date.formatted(Date.FormatStyle(date: .long, time: .omitted, locale: Locale(identifier: "en_GB")))
        }
        guard let museum = entry.museumName else { return "Last \(day)" }
        return "Last at the \(museum), \(day)"
    }
}

/// A Top 5 slot to choose an artwork for (0 to 4).
private struct TopFiveSlot: Identifiable {
    let index: Int
    var id: Int { index }
}

/// An icon in the glass capsule across from My Artroom's title: toolbar-sized, in ink. (Also the
/// collecting walkthrough's copy of the room, `CollectingStepView`.)
struct TitleIconButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 19, weight: .medium))
            .foregroundStyle(.ink)
            .frame(width: 48, height: 44)
            .contentShape(Rectangle())
            .opacity(configuration.isPressed ? 0.45 : 1)
    }
}
