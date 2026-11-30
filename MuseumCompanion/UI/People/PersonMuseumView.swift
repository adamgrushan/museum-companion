import SwiftUI

/// Where links to people and their museums go, on Search's and Activity's navigation stacks
/// (`peopleDestinations`).
enum PeopleRoute: Hashable {
    case person(PersonSummary)
    /// Everyone matching a search.
    case people(query: String)
    /// A work from someone's Artroom: its page, with your own Like.
    case artwork(SavedArtwork)
    case favorites(PublicProfile)
    case collection(PublicProfile)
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
            case .collection(let profile):
                LikedWall(items: profile.collection.map(\.artwork), catalog: catalog,
                          collected: Dictionary(profile.collection.map { ($0.artwork.artworkID, $0.date) },
                                                uniquingKeysWith: { first, _ in first }),
                          emptyTitle: "Nothing collected yet",
                          emptyMessage: "@\(profile.username) hasn't collected any works yet.",
                          route: { PeopleRoute.artwork($0) }, wall: profile.wallColor, scaleTitle: "Collection")
            case .following:
                FollowingListView(following: following, account: account)
            }
        }
    }
}

/// Someone else's Artroom, as they see theirs (the shared room pieces): their photo, Top 5,
/// Collection and Liked, with Follow. Read-only; the works open with your own Like.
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
            VStack(alignment: .leading, spacing: 0) {
                RoomHeader(username: person.username, context: followFailure ?? collectedLine) {
                    PersonAvatar(url: account.photoURL(profile?.photoPath ?? person.photoPath), size: 56)
                } trailing: {
                    followButton
                }
                .padding(.horizontal, 24)
                .padding(.top, 16)

                if let profile {
                    topFive(profile)
                    collection(profile)
                    liked(profile)
                } else if let failure {
                    ErrorMessage(title: failure, message: "Check your connection and try again.") {
                        Task { await load() }
                    }
                    .padding(.top, 64)
                } else {
                    LoadingMessage(text: "Opening the room…")
                        .padding(.top, 64)
                }
            }
            .padding(.bottom, 32)
        }
        .navigationTitle(Text(verbatim: "@\(person.username)"))
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .refreshable { await load() }
        // Their wall color, once their room has loaded.
        .roomWall(profile?.wallColor ?? .galleryWhite)
        .animation(.easeInOut(duration: 0.3), value: profile?.wallColor)
    }

    /// "34 works collected since March".
    private var collectedLine: String? {
        guard let profile, let first = profile.collection.last?.date else { return nil }
        let count = profile.collection.count
        return "\(count) \(count == 1 ? "work" : "works") collected since \(first.formatted(.dateTime.month(.wide)))"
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

    /// "Follow" / "Following": a plain text button.
    private var followButton: some View {
        let isFollowing = following.isFollowing(person.id)
        return Button(isFollowing ? "Following" : "Follow") { toggleFollow() }
            .buttonStyle(.inkText)
            .disabled(following.pending.contains(person.id))
            .accessibilityHint(isFollowing ? "Unfollow @\(person.username)" : "See the works @\(person.username) likes in Activity")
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
        VStack(alignment: .leading, spacing: 0) {
            RoomHeading(title: "Top 5") { EmptyView() } trailing: {
                if profile.topFive.contains(where: { $0 != nil }) {
                    ViewAtScaleLink(title: "Top 5", items: profile.topFive.compactMap { $0 }, catalog: catalog,
                                    collected: collectedDates(profile))
                }
            }
            .padding(.horizontal, 24)
            .padding(.top, 32)
            if profile.topFive.allSatisfy({ $0 == nil }) {
                RoomEmptyLine(text: "@\(profile.username) hasn't picked a Top 5 yet.")
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
            } else {
                TopFiveWall(slots: profile.topFive, catalog: catalog, route: { PeopleRoute.artwork($0) }) { _ in
                    EmptyView()
                }
                .padding(.top, 18)
            }
        }
        .viewAtScaleSection()
    }

    /// The works they identified at the museum where each hangs, salon style.
    private func collection(_ profile: PublicProfile) -> some View {
        CollectionSection(works: profile.collection.map(\.artwork), catalog: catalog, route: { PeopleRoute.artwork($0) },
                          allRoute: PeopleRoute.collection(profile),
                          emptyLine: "@\(profile.username) hasn't collected any works yet.",
                          collected: collectedDates(profile))
    }

    /// When each of their collected works was collected, by artwork ID.
    private func collectedDates(_ profile: PublicProfile) -> [String: Date] {
        Dictionary(profile.collection.map { ($0.artwork.artworkID, $0.date) }, uniquingKeysWith: { first, _ in first })
    }

    private func liked(_ profile: PublicProfile) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            RoomHeading(title: "Liked") { LikedMark() } trailing: {
                if !profile.favorites.isEmpty {
                    ViewAtScaleLink(title: "Liked", items: profile.favorites.map(\.artwork), catalog: catalog,
                                    collected: collectedDates(profile))
                }
            }
            .padding(.horizontal, 24)
            if profile.favorites.isEmpty {
                RoomEmptyLine(text: "@\(profile.username) hasn't liked any works yet.")
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
            } else {
                CenterLineRow(items: profile.favorites.prefix(8).map(\.artwork), catalog: catalog) { PeopleRoute.artwork($0) }
                    .padding(.top, 16)
                RoomMoreLink(title: profile.favorites.count == 1 ? "1 liked work" : "All \(profile.favorites.count) liked works",
                             route: PeopleRoute.favorites(profile))
                    .padding(.horizontal, 24)
                    .padding(.top, 20)
            }
        }
        .padding(.top, 32)
        .viewAtScaleSection()
    }
}

/// Someone's liked works, pushed from their Artroom.
struct PersonFavoritesView: View {
    let profile: PublicProfile
    let catalog: ArtworkCatalog

    var body: some View {
        LikedWall(items: profile.favorites.map(\.artwork), catalog: catalog,
                  collected: Dictionary(profile.collection.map { ($0.artwork.artworkID, $0.date) },
                                        uniquingKeysWith: { first, _ in first }),
                  emptyTitle: "No liked works yet.",
                  emptyMessage: "@\(profile.username) hasn't liked any works yet.",
                  route: { PeopleRoute.artwork($0) }, wall: profile.wallColor)
    }
}

/// A profile photo in a circle, or a person symbol when there's none.
struct PersonAvatar: View {
    let url: URL?
    var size: CGFloat = 48

    var body: some View {
        RemoteImage(url: url) {
            VisitorAvatar(size: size)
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
            PersonAvatar(url: account.photoURL(person.photoPath), size: 40)
            Text(verbatim: "@\(person.username)")
                .font(.galleryBody)
        }
        .padding(.vertical, 4)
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
                    // Ink, not red: unfollowing is easy to undo.
                    Button("Unfollow") { unfollow(person) }
                        .tint(.galleryInk)
                }
                .listRowBackground(Color.clear)
            }
            if let failure {
                Text(failure)
                    .foregroundStyle(.graphite)
                    .listRowBackground(Color.clear)
            }
        }
        .listStyle(.plain)
        .overlay {
            if following.people == nil {
                LoadingMessage(text: "Loading…")
            } else if following.people?.isEmpty == true {
                EmptyRoom(title: "Not following anyone", message: "Find people on Search, then tap Follow on their Artroom.")
            }
        }
        .roomWall(.galleryWhite)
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
