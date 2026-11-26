import SwiftUI

/// Every work you've liked, newest first. Pushed from My Artroom ("All 12 liked works"), whose
/// navigation stack opens each work's page.
struct FavoritesView: View {
    let myMuseum: MyMuseum
    let catalog: ArtworkCatalog

    var body: some View {
        LikedWall(favorites: myMuseum.favorites, catalog: catalog,
                  emptyTitle: "No liked works yet.", emptyMessage: "Tap Like on a work to hang it here.",
                  route: { MyMuseumRoute.artwork($0) },
                  onRemove: { item in withAnimation(.snappy) { myMuseum.setFavorite(false, item) } })
            .navigationTitle("Liked")
            .navigationBarTitleDisplayMode(.inline)
    }
}

/// Liked works, newest first, hung in pairs on center lines, each with its short label, linking to
/// `route`. Yours (with `onRemove`, from each work's long-press menu) or someone else's.
struct LikedWall<Route: Hashable>: View {
    let favorites: [Favorite]
    let catalog: ArtworkCatalog
    let emptyTitle: String
    let emptyMessage: String
    let route: (SavedArtwork) -> Route
    var onRemove: ((SavedArtwork) -> Void)? = nil

    private let columns = [GridItem(.flexible(), spacing: 24, alignment: .top),
                           GridItem(.flexible(), spacing: 24, alignment: .top)]

    var body: some View {
        Group {
            if favorites.isEmpty {
                EmptyRoom(title: emptyTitle, message: emptyMessage)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollView {
                    LazyVGrid(columns: columns, spacing: 36) {
                        ForEach(favorites) { favorite in
                            cell(favorite.artwork)
                        }
                    }
                    .padding(.horizontal, 24)
                    .padding(.vertical, 20)
                }
            }
        }
        .roomWall(.galleryWhite)
    }

    private func cell(_ item: SavedArtwork) -> some View {
        NavigationLink(value: route(item)) {
            VStack(alignment: .leading, spacing: 16) {
                // A band of wall the same height in every row: the pair hangs on its center line.
                RoomWork(item: item, catalog: catalog)
                    .frame(maxWidth: .infinity, maxHeight: 150, alignment: .leading)
                    .frame(height: 150)
                Tombstone(label: TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)), form: .short)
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
