import SwiftUI

/// Every work you've liked, newest first. Pushed from My Artroom ("All 12 liked works"), whose
/// navigation stack opens each work's page.
struct FavoritesView: View {
    let myMuseum: MyMuseum
    let catalog: ArtworkCatalog
    /// Your Visits: a red dot marks works you also collected.
    let history: IdentificationHistory

    var body: some View {
        LikedWall(items: myMuseum.favorites.map(\.artwork), catalog: catalog,
                  collected: Dictionary(history.collection(in: catalog).map { ($0.artwork.artworkID, $0.date) },
                                        uniquingKeysWith: { first, _ in first }),
                  emptyTitle: "No liked works yet.", emptyMessage: "Tap Like on a work to hang it here.",
                  route: { MyMuseumRoute.artwork($0) }, wall: myMuseum.wallColor,
                  onRemove: { item in withAnimation(.snappy) { myMuseum.setFavorite(false, item) } })
    }
}

/// Works, newest first, hung in pairs on center lines, each with its short label (and the red dot
/// for a collected one), linking to `route`: Liked or Collection, yours (with `onRemove`, from each
/// work's long-press menu) or someone else's.
struct LikedWall<Route: Hashable>: View {
    let items: [SavedArtwork]
    let catalog: ArtworkCatalog
    /// When each collected work was collected, by artwork ID.
    var collected: [String: Date] = [:]
    let emptyTitle: String
    let emptyMessage: String
    let route: (SavedArtwork) -> Route
    /// The room's wall color: its owner's.
    var wall: RoomWall = .galleryWhite
    var onRemove: ((SavedArtwork) -> Void)? = nil
    /// The page's name, its title and View at scale's ("Liked", "Collection").
    var scaleTitle = "Liked"

    private let columns = [GridItem(.flexible(), spacing: 24, alignment: .top),
                           GridItem(.flexible(), spacing: 24, alignment: .top)]

    var body: some View {
        Group {
            if items.isEmpty {
                EmptyRoom(title: emptyTitle, message: emptyMessage)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollView {
                    LazyVGrid(columns: columns, spacing: 36) {
                        ForEach(items, id: \.artworkID) { item in
                            cell(item)
                        }
                    }
                    .padding(.horizontal, 24)
                    .padding(.vertical, 20)
                }
            }
        }
        .toolbar {
            if !items.isEmpty {
                ToolbarItem(placement: .topBarTrailing) {
                    ViewAtScaleLink(title: scaleTitle, items: items, catalog: catalog, collected: collected, iconOnly: true)
                }
            }
        }
        .navigationTitle(scaleTitle)
        .navigationBarTitleDisplayMode(.inline)
        .roomWall(wall)
        .viewAtScaleSection()
    }

    private func cell(_ item: SavedArtwork) -> some View {
        NavigationLink(value: route(item)) {
            VStack(alignment: .leading, spacing: 16) {
                // A band of wall the same height in every row: the pair hangs on its center line.
                RoomWork(item: item, catalog: catalog)
                    .frame(maxWidth: .infinity, maxHeight: 150, alignment: .leading)
                    .frame(height: 150)
                Tombstone(label: TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)), form: .short,
                          collectedOn: collected[item.artworkID])
            }
        }
        .buttonStyle(.plain)
        .contextMenu {
            if let onRemove {
                Button("Remove from Liked", systemImage: "star.slash", role: .destructive) {
                    onRemove(item)
                }
            }
        }
    }
}
