import SwiftUI

/// The Activity tab: the artworks the people you follow have favorited, newest first. Likes in a
/// row by the same person on the same day show together. Each artwork opens with your own heart;
/// each person opens their museum.
struct ActivityView: View {
    let following: Following
    let account: Account
    let catalog: ArtworkCatalog
    let myMuseum: MyMuseum
    /// Goes to Search, to find people to follow.
    let onFindPeople: () -> Void

    /// Nil until the first page has loaded.
    @State private var likes: [LikedArtwork]?
    @State private var hasMore = false
    @State private var failure: String?
    @State private var loadedAt: Date?

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("Activity")
                .toolbar {
                    ToolbarItem(placement: .topBarTrailing) {
                        NavigationLink(value: PeopleRoute.following) {
                            Label("Following", systemImage: "person.2")
                        }
                    }
                }
                .peopleDestinations(account: account, following: following, catalog: catalog, myMuseum: myMuseum)
        }
        // At first, and whenever you follow or unfollow someone.
        .task(id: following.revision) { await load() }
        // Coming back to the tab after a while.
        .onAppear {
            if let loadedAt, loadedAt.timeIntervalSinceNow < -60 {
                Task { await load() }
            }
        }
    }

    @ViewBuilder
    private var content: some View {
        if let likes, !likes.isEmpty {
            feed(likes)
        } else if let failure {
            ContentUnavailableView {
                Label(failure, systemImage: "wifi.exclamationmark")
            } actions: {
                Button("Try Again") { Task { await load() } }
            }
        } else if likes == nil {
            ProgressView()
        } else if following.ids.isEmpty {
            ContentUnavailableView {
                Label("Follow people", systemImage: "person.2")
            } description: {
                Text("Find people on Search and follow them, to see the art they like here.")
            } actions: {
                Button("Find People", action: onFindPeople)
                    .buttonStyle(.borderedProminent)
            }
        } else {
            ContentUnavailableView("No likes yet", systemImage: "heart",
                                   description: Text("When people you follow favorite an artwork, it shows up here."))
        }
    }

    private func feed(_ likes: [LikedArtwork]) -> some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 32) {
                ForEach(ActivityGroup.groups(likes)) { group in
                    ActivityGroupView(group: group, account: account, catalog: catalog)
                }
                if hasMore {
                    ProgressView()
                        .frame(maxWidth: .infinity)
                        .task(id: likes.count) { await loadMore() }
                }
            }
            .padding(.vertical, 12)
        }
        .refreshable {
            await following.refresh()
            await load()
        }
    }

    // MARK: Loading

    private func load() async {
        do {
            let page = try await following.activity()
            likes = page
            hasMore = page.count == Following.activityPageSize
            failure = nil
            loadedAt = .now
        } catch {
            guard !Task.isCancelled, (error as? URLError)?.code != .cancelled else { return }
            // Keep what's shown; say so only when there's nothing.
            if likes?.isEmpty != false { failure = "Couldn't load activity." }
        }
    }

    private func loadMore() async {
        guard let cursor = likes?.last?.cursor else { return }
        do {
            let page = try await following.activity(olderThan: cursor)
            let shown = Set(likes?.map(\.id) ?? [])
            likes?.append(contentsOf: page.filter { !shown.contains($0.id) })
            hasMore = page.count == Following.activityPageSize
        } catch {
            guard !Task.isCancelled else { return }
            // Pull to refresh to try again.
            hasMore = false
        }
    }
}

/// Likes in a row by one person on one day, newest first.
private struct ActivityGroup: Identifiable {
    let person: PersonSummary
    var likes: [LikedArtwork]

    var id: String { likes[0].id }

    static func groups(_ likes: [LikedArtwork]) -> [ActivityGroup] {
        var groups: [ActivityGroup] = []
        for like in likes {
            if let last = groups.last, last.person.id == like.person.id,
               Calendar.current.isDate(last.likes[0].favorite.date, inSameDayAs: like.favorite.date) {
                groups[groups.count - 1].likes.append(like)
            } else {
                groups.append(ActivityGroup(person: like.person, likes: [like]))
            }
        }
        return groups
    }
}

/// "@cleo liked 3 artworks · 2 hours ago", then the artworks side by side.
private struct ActivityGroupView: View {
    let group: ActivityGroup
    let account: Account
    let catalog: ArtworkCatalog

    private static let tileWidth: CGFloat = 132

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            NavigationLink(value: PeopleRoute.person(group.person)) {
                HStack(spacing: 10) {
                    PersonAvatar(url: account.photoURL(group.person.photoPath), size: 36)
                    VStack(alignment: .leading, spacing: 1) {
                        headline
                            .font(.subheadline)
                            .lineLimit(2)
                        Text(group.likes[0].favorite.date, format: .relative(presentation: .named))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .padding(.horizontal, 20)

            ScrollView(.horizontal) {
                HStack(alignment: .top, spacing: 12) {
                    ForEach(group.likes) { like in
                        tile(like.favorite.artwork)
                    }
                }
            }
            .scrollIndicators(.hidden)
            .contentMargins(.horizontal, 20, for: .scrollContent)
        }
    }

    private var headline: Text {
        let name = Text(verbatim: "@\(group.person.username)").bold()
        if group.likes.count == 1 {
            return Text("\(name) liked \(Text(group.likes[0].favorite.artwork.title).italic())")
        }
        return Text("\(name) liked \(group.likes.count) artworks")
    }

    private func tile(_ item: SavedArtwork) -> some View {
        let artwork = catalog.artwork(withID: item.artworkID)
        return NavigationLink(value: PeopleRoute.artwork(item)) {
            VStack(alignment: .leading, spacing: 6) {
                ArtworkTile(item: item, artwork: artwork)
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.title)
                        .font(.footnote.weight(.semibold))
                        .lineLimit(2)
                    if let artist = artwork?.artist ?? item.creatorInfo {
                        Text(artist)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                }
                .multilineTextAlignment(.leading)
            }
            .frame(width: Self.tileWidth, alignment: .leading)
        }
        .buttonStyle(.plain)
    }
}
