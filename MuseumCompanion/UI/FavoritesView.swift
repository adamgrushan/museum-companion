import SwiftUI

/// Every artwork you've favorited, newest first, as a grid. Pushed from My Museum, whose
/// navigation stack opens each artwork's page.
struct FavoritesView: View {
    let myMuseum: MyMuseum
    let catalog: ArtworkCatalog

    var body: some View {
        FavoritesGrid(favorites: myMuseum.favorites, catalog: catalog,
                      emptyMessage: "Tap the heart on an artwork's page to add it here.",
                      route: { MyMuseumRoute.artwork($0) },
                      onRemove: { item in withAnimation(.snappy) { myMuseum.setFavorite(false, item) } })
            .navigationTitle("Favorites")
            .navigationBarTitleDisplayMode(.inline)
    }
}

/// Favorited artworks, newest first, as a grid of tiles that link to `route`. Yours (with
/// `onRemove`, from each tile's menu) or someone else's.
struct FavoritesGrid<Route: Hashable>: View {
    let favorites: [Favorite]
    let catalog: ArtworkCatalog
    let emptyMessage: LocalizedStringKey
    let route: (SavedArtwork) -> Route
    var onRemove: ((SavedArtwork) -> Void)? = nil

    private let columns = [GridItem(.adaptive(minimum: 100), spacing: 12, alignment: .top)]

    var body: some View {
        if favorites.isEmpty {
            ContentUnavailableView("No favorites yet", systemImage: "heart", description: Text(emptyMessage))
        } else {
            ScrollView {
                LazyVGrid(columns: columns, spacing: 20) {
                    ForEach(favorites) { favorite in
                        cell(favorite.artwork)
                    }
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 12)
            }
        }
    }

    private func cell(_ item: SavedArtwork) -> some View {
        NavigationLink(value: route(item)) {
            VStack(alignment: .leading, spacing: 6) {
                ArtworkTile(item: item, artwork: catalog.artwork(withID: item.artworkID))
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.title)
                        .font(.footnote.weight(.semibold))
                        .lineLimit(2)
                    if let artist = catalog.artwork(withID: item.artworkID)?.artist ?? item.creatorInfo {
                        Text(artist)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                }
                .multilineTextAlignment(.leading)
            }
        }
        .buttonStyle(.plain)
        .contextMenu {
            if let onRemove {
                Button("Remove from Favorites", systemImage: "heart.slash", role: .destructive) {
                    onRemove(item)
                }
            }
        }
    }
}
