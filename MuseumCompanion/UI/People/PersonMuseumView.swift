import SwiftUI

/// Where links to people and their museums go, on Search's and Activity's navigation stacks
/// (`peopleDestinations`).
enum PeopleRoute: Hashable {
    case person(PersonSummary)
    /// Everyone matching a search.
    case people(query: String)
    /// An artwork from someone's museum: its page, with your own heart.
    case artwork(SavedArtwork)
    case favorites(PublicProfile)
    /// Everyone you follow.
    case following
}

extension View {
    /// Opens `PeopleRoute`s pushed on this navigation stack.
    func peopleDestinations(account: Account, following: Following, catalog: ArtworkCatalog,
                            myMuseum: MyMuseum) -> some View {
        navigationDestination(for: PeopleRoute.self) { route in
            switch route {
            case .person(let person):
                PersonMuseumView(person: person, account: account, following: following, catalog: catalog)
            case .people(let query):
                PeopleResultsView(query: query, account: account)
            case .artwork(let item):
                let artwork = catalog.artwork(withID: item.artworkID)
                SavedArtworkView(item: item, visit: nil, narration: nil, artwork: artwork, myMuseum: myMuseum,
                                 city: catalog.city(of: artwork))
            case .favorites(let profile):
                PersonFavoritesView(profile: profile, catalog: catalog)
            case .following:
                FollowingListView(following: following, account: account)
            }
        }
    }
}

/// Someone else's My Museum, as they'd see theirs: their photo, Top 5, recent activity and
/// favorites, with a button to follow them. Read-only; the artworks open with your own heart, to
/// add them to your museum.
struct PersonMuseumView: View {
    let person: PersonSummary
    let account: Account
    let following: Following
    let catalog: ArtworkCatalog

    @State private var profile: PublicProfile?
    @State private var failure: String?
    @State private var followFailure: String?

    var body: some View {
        ScrollView {
            VStack(spacing: 32) {
                VStack(spacing: 12) {
                    PersonAvatar(url: account.photoURL(profile?.photoPath ?? person.photoPath), size: 112)
                    Text(verbatim: "@\(person.username)")
                        .font(.title2.weight(.bold))
                    followButton
                }
                .frame(maxWidth: .infinity)

                if let profile {
                    topFive(profile)
                    recentActivity(profile)
                    favoritesLink(profile)
                } else if let failure {
                    VStack(spacing: 12) {
                        Label(failure, systemImage: "wifi.exclamationmark")
                            .foregroundStyle(.secondary)
                        Button("Try Again") { Task { await load() } }
                    }
                } else {
                    ProgressView()
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .navigationTitle(Text(verbatim: "@\(person.username)"))
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .refreshable { await load() }
    }

    private func load() async {
        do {
            profile = try await account.profile(person.id)
            failure = nil
        } catch {
            guard !Task.isCancelled, (error as? URLError)?.code != .cancelled else { return }
            failure = profile == nil ? "Couldn't load @\(person.username)'s Artroom." : nil
        }
    }

    // MARK: Follow

    @ViewBuilder
    private var followButton: some View {
        let isFollowing = following.isFollowing(person.id)
        VStack(spacing: 6) {
            Group {
                if isFollowing {
                    Button { toggleFollow() } label: { followLabel("Following", systemImage: "checkmark") }
                        .buttonStyle(.bordered)
                        .accessibilityHint("Unfollow @\(person.username)")
                } else {
                    Button { toggleFollow() } label: { followLabel("Follow", systemImage: "plus") }
                        .buttonStyle(.borderedProminent)
                        .accessibilityHint("See the artworks @\(person.username) likes in Activity")
                }
            }
            .buttonBorderShape(.capsule)
            .disabled(following.pending.contains(person.id))
            if let followFailure {
                Text(followFailure)
                    .font(.footnote)
                    .foregroundStyle(.red)
            }
        }
        .padding(.top, 4)
    }

    private func followLabel(_ title: LocalizedStringKey, systemImage: String) -> some View {
        Label(title, systemImage: systemImage)
            .font(.subheadline.weight(.semibold))
            .frame(minWidth: 112)
    }

    private func toggleFollow() {
        let isFollowing = following.isFollowing(person.id)
        followFailure = nil
        Task {
            do {
                if isFollowing {
                    try await following.unfollow(person)
                } else {
                    try await following.follow(person)
                }
            } catch {
                followFailure = isFollowing ? "Couldn't unfollow. Check your connection." : "Couldn't follow. Check your connection."
            }
        }
    }

    // MARK: Sections

    private func topFive(_ profile: PublicProfile) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            ProfileSectionHeader(title: "Top 5") { EmptyView() }
            if profile.topFive.allSatisfy({ $0 == nil }) {
                Text(verbatim: "@\(profile.username) hasn't picked a Top 5 yet.")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(spacing: 8) {
                    ForEach(0..<MyMuseum.topFiveCount, id: \.self) { slot in
                        Group {
                            if let item = profile.topFive[slot] {
                                link(item)
                                    .accessibilityLabel("Number \(slot + 1): \(item.title)")
                            } else {
                                RoundedRectangle(cornerRadius: 8, style: .continuous)
                                    .fill(.secondary.opacity(0.1))
                                    .aspectRatio(3 / 4, contentMode: .fit)
                                    .accessibilityHidden(true)
                            }
                        }
                        .frame(maxWidth: .infinity)
                    }
                }
            }
        }
    }

    private func recentActivity(_ profile: PublicProfile) -> some View {
        let recent = Array(profile.recent.prefix(MyMuseum.recentCount))
        return VStack(alignment: .leading, spacing: 12) {
            ProfileSectionHeader(title: "Recent Additions to Artroom") { EmptyView() }
            if recent.isEmpty {
                Text(verbatim: "@\(profile.username) hasn't identified any artworks yet.")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(alignment: .top, spacing: 8) {
                    ForEach(recent, id: \.artwork.artworkID) { seen in
                        link(seen.artwork)
                            .frame(maxWidth: .infinity)
                            .accessibilityLabel(seen.artwork.title)
                            .accessibilityHint(Text("Seen \(seen.date.formatted(.relative(presentation: .named)))"))
                    }
                    // Keep the tiles the Top 5's size when fewer than five have been seen.
                    ForEach(recent.count..<MyMuseum.recentCount, id: \.self) { _ in
                        Color.clear.frame(maxWidth: .infinity)
                    }
                }
            }
        }
    }

    private func favoritesLink(_ profile: PublicProfile) -> some View {
        NavigationLink(value: PeopleRoute.favorites(profile)) {
            HStack(spacing: 12) {
                Image(systemName: "heart.fill")
                    .foregroundStyle(.favorite)
                Text("Favorites")
                    .font(.headline)
                Spacer()
                Text(profile.favorites.count, format: .number)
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

    private func link(_ item: SavedArtwork) -> some View {
        NavigationLink(value: PeopleRoute.artwork(item)) {
            ArtworkTile(item: item, artwork: catalog.artwork(withID: item.artworkID), showsTitle: true)
        }
        .buttonStyle(.plain)
    }
}

/// Someone's favorites, pushed from their museum.
struct PersonFavoritesView: View {
    let profile: PublicProfile
    let catalog: ArtworkCatalog

    var body: some View {
        FavoritesGrid(favorites: profile.favorites, catalog: catalog,
                      emptyMessage: "@\(profile.username) hasn't favorited any artworks yet.",
                      route: { PeopleRoute.artwork($0) })
            .navigationTitle("Favorites")
            .navigationBarTitleDisplayMode(.inline)
    }
}

/// A profile photo in a circle, or a person symbol when there's none.
struct PersonAvatar: View {
    let url: URL?
    var size: CGFloat = 48

    var body: some View {
        RemoteImage(url: url) {
            Image(systemName: "person.fill")
                .font(.system(size: size * 0.46))
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color.secondary.opacity(0.2))
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
        .accessibilityHidden(true)
    }
}

/// Someone in search results: their photo and username.
struct PersonRow: View {
    let person: PersonSummary
    let account: Account

    var body: some View {
        HStack(spacing: 12) {
            PersonAvatar(url: account.photoURL(person.photoPath), size: 48)
            Text(verbatim: "@\(person.username)")
                .font(.headline)
        }
        .padding(.vertical, 2)
    }
}

/// Everyone matching a search.
struct PeopleResultsView: View {
    let query: String
    let account: Account

    @State private var people: [PersonSummary]?
    @State private var failure: String?

    var body: some View {
        List(people ?? []) { person in
            NavigationLink(value: PeopleRoute.person(person)) {
                PersonRow(person: person, account: account)
            }
        }
        .overlay {
            if people == nil, failure == nil {
                ProgressView()
            } else if let failure {
                ContentUnavailableView(failure, systemImage: "wifi.exclamationmark")
            } else if people?.isEmpty == true {
                ContentUnavailableView.search(text: query)
            }
        }
        .navigationTitle("People")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            do {
                people = try await account.searchPeople(query)
            } catch {
                failure = "Couldn't search for people."
            }
        }
    }
}

/// Everyone you follow, by username. Swipe to unfollow. Only you can see this list.
struct FollowingListView: View {
    let following: Following
    let account: Account

    @State private var failure: String?

    var body: some View {
        List {
            ForEach(following.people ?? []) { person in
                NavigationLink(value: PeopleRoute.person(person)) {
                    PersonRow(person: person, account: account)
                }
                .swipeActions {
                    Button("Unfollow", role: .destructive) { unfollow(person) }
                }
            }
            if let failure {
                Label(failure, systemImage: "wifi.exclamationmark")
                    .foregroundStyle(.secondary)
            }
        }
        .overlay {
            if following.people == nil {
                ProgressView()
            } else if following.people?.isEmpty == true {
                ContentUnavailableView("Not following anyone", systemImage: "person.2",
                                       description: Text("Find people on Search, then tap Follow on their Artroom."))
            }
        }
        .navigationTitle("Following")
        .navigationBarTitleDisplayMode(.inline)
        .task { await following.refresh() }
        .refreshable { await following.refresh() }
    }

    private func unfollow(_ person: PersonSummary) {
        failure = nil
        Task {
            do {
                try await following.unfollow(person)
            } catch {
                failure = "Couldn't unfollow @\(person.username). Check your connection."
            }
        }
    }
}
