import PhotosUI
import SwiftUI

/// Where My Museum's links go.
enum MyMuseumRoute: Hashable {
    /// An artwork's page, at its latest visit.
    case artwork(SavedArtwork)
    case favorites
}

/// The My Artroom tab, a profile in the spirit of Letterboxd's: your photo and username, your Top 5
/// artworks, the last five you identified, and every artwork you've favorited. Everyone signed in
/// can see it (`PersonMuseumView`), and find you in Search. Its toolbar opens your full History
/// and Settings.
struct MyMuseumView: View {
    let model: AppModel

    // The signed-in person's: replaced when someone else signs in.
    private var myMuseum: MyMuseum { model.myMuseum }
    private var history: IdentificationHistory { model.history }
    private var catalog: ArtworkCatalog { model.catalog }

    /// The Top 5 slot being chosen for.
    @State private var choosingSlot: TopFiveSlot?
    @State private var isEditingTopFive = false
    @State private var showsPhotoPicker = false
    @State private var pickedPhoto: PhotosPickerItem?
    @State private var showsSettings = false
    @State private var showsHistory = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 32) {
                    VStack(spacing: 12) {
                        profilePhoto
                        if let username = model.account.user?.username, !username.isEmpty {
                            Text(verbatim: "@\(username)")
                                .font(.title2.weight(.bold))
                        }
                    }
                    topFive
                    recentActivity
                    favoritesLink
                }
                .padding(.horizontal, 20)
                .padding(.top, 8)
                .padding(.bottom, 24)
            }
            .navigationTitle("My Artroom")
            .toolbar {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button("History", systemImage: "clock.arrow.circlepath") { showsHistory = true }
                    Button("Settings", systemImage: "gearshape") { showsSettings = true }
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
                    FavoritesView(myMuseum: myMuseum, catalog: catalog)
                }
            }
        }
        .sheet(isPresented: $showsSettings) {
            SettingsView(model: model)
        }
        .sheet(isPresented: $showsHistory) {
            HistoryView(history: history, catalog: catalog, myMuseum: myMuseum)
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
        .frame(maxWidth: .infinity)
    }

    private var avatar: some View {
        Group {
            if let photo = myMuseum.profilePhoto {
                Image(uiImage: photo).resizable().scaledToFill()
            } else {
                Image(systemName: "person.fill")
                    .font(.system(size: 52))
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(Color.secondary.opacity(0.2))
            }
        }
        .frame(width: 112, height: 112)
        .clipShape(Circle())
        .overlay(alignment: .bottomTrailing) {
            Image(systemName: myMuseum.profilePhoto == nil ? "plus" : "pencil")
                .font(.footnote.weight(.bold))
                .foregroundStyle(.white)
                .frame(width: 30, height: 30)
                .background(Color.accentColor, in: Circle())
                .overlay(Circle().stroke(Color(uiColor: .systemBackground), lineWidth: 3))
        }
        .contentShape(Circle())
    }

    // MARK: Top 5

    private var topFive: some View {
        VStack(alignment: .leading, spacing: 12) {
            ProfileSectionHeader(title: "Top 5") {
                if myMuseum.topFive.contains(where: { $0 != nil }) {
                    Button(isEditingTopFive ? "Done" : "Edit") {
                        withAnimation(.snappy) { isEditingTopFive.toggle() }
                    }
                    .font(.subheadline.weight(.semibold))
                }
            }
            HStack(spacing: 8) {
                ForEach(0..<MyMuseum.topFiveCount, id: \.self) { slot in
                    topFiveTile(slot)
                        .frame(maxWidth: .infinity)
                }
            }
        }
        .onChange(of: myMuseum.topFive.contains { $0 != nil }) { _, hasAny in
            if !hasAny { isEditingTopFive = false }
        }
    }

    @ViewBuilder
    private func topFiveTile(_ slot: Int) -> some View {
        if let item = myMuseum.topFive[slot] {
            let tile = ArtworkTile(item: item, artwork: catalog.artwork(withID: item.artworkID), showsTitle: true)
                .accessibilityLabel("Number \(slot + 1): \(item.title)")
            Group {
                if isEditingTopFive {
                    // Editing: tap to replace, the badge to remove.
                    Button { choosingSlot = TopFiveSlot(index: slot) } label: { tile }
                        .accessibilityHint("Choose another artwork")
                        .overlay(alignment: .topTrailing) {
                            Button {
                                withAnimation(.snappy) { myMuseum.removeFromTopFive(at: slot) }
                            } label: {
                                Image(systemName: "minus.circle.fill")
                                    .symbolRenderingMode(.palette)
                                    .foregroundStyle(.white, .red)
                                    .font(.title3)
                                    // A full-size target, centred where the badge was drawn.
                                    .frame(width: 44, height: 44)
                                    .contentShape(Rectangle())
                            }
                            .offset(x: 17, y: -17)
                            .accessibilityLabel("Remove \(item.title) from your Top 5")
                        }
                } else {
                    NavigationLink(value: MyMuseumRoute.artwork(item)) { tile }
                }
            }
            .buttonStyle(.plain)
            .contextMenu {
                Button("Replace", systemImage: "arrow.triangle.2.circlepath") {
                    choosingSlot = TopFiveSlot(index: slot)
                }
                Button("Remove from Top 5", systemImage: "minus.circle", role: .destructive) {
                    myMuseum.removeFromTopFive(at: slot)
                }
            }
        } else {
            Button { choosingSlot = TopFiveSlot(index: slot) } label: {
                RoundedRectangle(cornerRadius: 8, style: .continuous)
                    .strokeBorder(.secondary.opacity(0.5), style: StrokeStyle(lineWidth: 1.5, dash: [5, 4]))
                    .aspectRatio(3 / 4, contentMode: .fit)
                    .overlay {
                        Image(systemName: "plus")
                            .font(.title3.weight(.medium))
                            .foregroundStyle(.secondary)
                    }
                    .contentShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Add number \(slot + 1) to your Top 5")
        }
    }

    // MARK: Recent activity

    private var recentActivity: some View {
        let recent = history.seenArtworks(in: catalog, limit: MyMuseum.recentCount)
        let showsHearts = recent.contains { myMuseum.isFavorite($0.artwork.artworkID) }
        return VStack(alignment: .leading, spacing: 12) {
            ProfileSectionHeader(title: "Recent Additions to Artroom") { EmptyView() }
            if recent.isEmpty {
                Text("The artworks you identify will show up here.")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            } else {
                HStack(alignment: .top, spacing: 8) {
                    ForEach(recent, id: \.artwork.artworkID) { seen in
                        let item = seen.artwork
                        NavigationLink(value: MyMuseumRoute.artwork(item)) {
                            VStack(spacing: 6) {
                                ArtworkTile(item: item, artwork: catalog.artwork(withID: item.artworkID), showsTitle: true)
                                if showsHearts {
                                    Image(systemName: "heart.fill")
                                        .font(.caption2)
                                        .foregroundStyle(.favorite)
                                        .opacity(myMuseum.isFavorite(item.artworkID) ? 1 : 0)
                                }
                            }
                        }
                        .buttonStyle(.plain)
                        .frame(maxWidth: .infinity)
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel(item.title)
                        .accessibilityValue(myMuseum.isFavorite(item.artworkID) ? "Favorite" : "")
                        .accessibilityHint(Text("Seen \(seen.visit.date.formatted(.relative(presentation: .named)))"))
                        .accessibilityAddTraits(.isLink)
                    }
                    // Keep the tiles the Top 5's size when fewer than five have been seen.
                    ForEach(recent.count..<MyMuseum.recentCount, id: \.self) { _ in
                        Color.clear.frame(maxWidth: .infinity)
                    }
                }
            }
        }
    }

    // MARK: Favorites

    private var favoritesLink: some View {
        NavigationLink(value: MyMuseumRoute.favorites) {
            HStack(spacing: 12) {
                Image(systemName: "heart.fill")
                    .foregroundStyle(.favorite)
                Text("Favorites")
                    .font(.headline)
                Spacer()
                Text(myMuseum.favorites.count, format: .number)
                    .foregroundStyle(.secondary)
                Image(systemName: "chevron.right")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.tertiary)
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 14)
            .background(Color(uiColor: .secondarySystemBackground), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
        .buttonStyle(.plain)
    }
}

/// A Top 5 slot to choose an artwork for (0 to 4).
private struct TopFiveSlot: Identifiable {
    let index: Int
    var id: Int { index }
}

/// A small uppercase heading over a rule, as on a Letterboxd profile, with an optional control.
/// Also on artists' pages.
struct ProfileSectionHeader<Trailing: View>: View {
    let title: LocalizedStringKey
    @ViewBuilder let trailing: Trailing

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.footnote.weight(.semibold))
                .tracking(0.8)
                .textCase(.uppercase)
                .foregroundStyle(.secondary)
                .accessibilityAddTraits(.isHeader)
                .frame(maxWidth: .infinity, alignment: .leading)
                // An overlay, so the heading's height stays the same when the control comes and goes.
                .overlay(alignment: .trailing) { trailing }
            Divider()
        }
    }
}
