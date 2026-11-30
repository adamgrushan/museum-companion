import SwiftUI

/// The Activity tab: what the people you follow liked and collected, newest first, by day. Entries
/// in a row by the same person on the same day are one sentence ("@maya liked *The Milkmaid* ★",
/// "@jonas collected *The Night Watch* at the Rijksmuseum ●") with the works hung small under it.
/// Each work opens with your own Like; each person, their Artroom. Following and Find People are in
/// the menu on the title. Scale, across from it, turns the feed into a View at scale wall.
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
    @State private var showsFollowing = false
    /// Proportions / Scale: the feed, or its works one by one at true scale beside the visitor.
    @State private var isScale = false
    @Environment(CloudSearch.self) private var search: CloudSearch?

    var body: some View {
        NavigationStack {
            Group {
                if isScale, let likes, !likes.isEmpty {
                    // In a scroll view that's exactly its size, so it doesn't move: with the inline-large
                    // title mode the bar shows the title row only over a scroll view, and without it
                    // Proportions, the way back to the feed, is gone.
                    ScrollView {
                        ActivityScaleWall(likes: likes, catalog: catalog, search: search)
                            .containerRelativeFrame([.horizontal, .vertical])
                    }
                    .scrollBounceBehavior(.basedOnSize, axes: .vertical)
                } else {
                    content
                }
            }
                .roomWall(.galleryWhite)
                .navigationTitle("Activity")
                .toolbarTitleDisplayMode(.inlineLarge)
                .toolbar {
                    // In the bar's large-title row, like Search's and My Artroom's titles.
                    ToolbarItem(placement: .largeTitle) {
                        WallTitleRow {
                            titleMenu
                        } trailing: {
                            ScaleSwitch(isScale: $isScale)
                        }
                    }
                }
                .navigationDestination(isPresented: $showsFollowing) {
                    FollowingListView(following: following, account: account)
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

    /// "Activity ⌄": the title, with Following and Find People in its menu.
    private var titleMenu: some View {
        Menu {
            Button("Following", systemImage: "person.2") { showsFollowing = true }
            Button("Find People", systemImage: "magnifyingglass", action: onFindPeople)
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                WallTitle("Activity")
                Image(systemName: "chevron.down")
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundStyle(.graphite)
            }
        }
        .accessibilityLabel("Activity")
        .accessibilityHint("Shows Following and Find People")
    }

    @ViewBuilder
    private var content: some View {
        if let likes, !likes.isEmpty {
            feed(likes)
        } else if let failure {
            ErrorMessage(title: failure, message: "Check your connection and try again.") { Task { await load() } }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if likes == nil {
            LoadingMessage(text: "Loading activity…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if following.ids.isEmpty {
            EmptyRoom(title: "Follow people", message: "See the works they collect and like here.") {
                Button("Find People", action: onFindPeople)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            EmptyRoom(title: "Nothing new yet", message: "Works they collect or like show up here.")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func feed(_ likes: [LikedArtwork]) -> some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                ForEach(ActivityDay.days(ActivityGroup.groups(likes))) { day in
                    Text(day.title).eyebrow()
                        .padding(.horizontal, 24)
                        .padding(.top, 32)
                    ForEach(day.groups) { group in
                        ActivityGroupView(group: group, account: account, catalog: catalog)
                            .padding(.top, 20)
                    }
                }
                if hasMore {
                    GallerySpinner()
                        .frame(maxWidth: .infinity)
                        .padding(.top, 24)
                        .task(id: likes.count) { await loadMore() }
                }
            }
            .padding(.bottom, 32)
            .background { RefreshControlTapThrough() }
        }
        .refreshable {
            await following.refresh()
            await load()
        }
    }

    // MARK: Loading

    private func load() async {
        #if DEBUG
        if GalleryDebug.screen == "activity" {
            likes = GalleryDebug.sampleActivity(from: catalog)
            return
        }
        #endif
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

/// Entries in a row by one person on one day, of one kind (and, for collects, at one museum), newest first.
private struct ActivityGroup: Identifiable {
    let person: PersonSummary
    var likes: [LikedArtwork]

    var id: String { likes[0].id }

    var isCollect: Bool { likes[0].kind == .collect }

    /// The red dot for a collect, the ink star for a like.
    var mark: Text {
        isCollect
            ? Text(Image(systemName: "circle.fill")).font(.system(size: 9)).foregroundStyle(.redDot).baselineOffset(1)
            : Text(Image(systemName: "star.fill")).font(.system(size: 12)).foregroundStyle(.ink)
    }

    /// "@maya liked *The Milkmaid*, *The Little Street* and *Woman Reading a Letter*", "@jonas
    /// collected *The Night Watch* at the Rijksmuseum", or the count when there are more than three.
    var sentence: Text {
        let name = Text(verbatim: "@\(person.username)").fontWeight(.medium)
        let verb = isCollect ? "collected" : "liked"
        let titles = likes.map { Text($0.favorite.artwork.title).italic() }
        var works: Text
        if titles.count > 3 {
            works = Text(verbatim: "\(titles.count) works")
        } else {
            works = titles[0]
            for (index, title) in titles.enumerated().dropFirst() {
                works = Text("\(works)\(index == titles.count - 1 ? " and " : ", ")\(title)")
            }
        }
        if isCollect, let museum = likes[0].favorite.artwork.museumName {
            return Text("\(name) \(verb) \(works) at \(CollectResult.withArticle(museum))")
        }
        return Text("\(name) \(verb) \(works)")
    }

    /// The sentence with its mark right after the last word, as on a label.
    var sentenceWithMark: Text { Text("\(sentence)\u{00A0}\u{2009}\(mark)") }

    static func groups(_ likes: [LikedArtwork]) -> [ActivityGroup] {
        var groups: [ActivityGroup] = []
        for like in likes {
            if let last = groups.last, last.person.id == like.person.id, last.likes[0].kind == like.kind,
               like.kind == .like || last.likes[0].favorite.artwork.museumName == like.favorite.artwork.museumName,
               Calendar.current.isDate(last.likes[0].favorite.date, inSameDayAs: like.favorite.date) {
                groups[groups.count - 1].likes.append(like)
            } else {
                groups.append(ActivityGroup(person: like.person, likes: [like]))
            }
        }
        return groups
    }
}

/// Activity on one day, for its room marker: "Today", "Yesterday", "Saturday", "22 November".
private struct ActivityDay: Identifiable {
    let day: Date
    var groups: [ActivityGroup]

    var id: Date { day }

    var title: String { Self.title(for: day) }

    static func title(for day: Date) -> String {
        let calendar = Calendar.current
        if calendar.isDateInToday(day) { return "Today" }
        if calendar.isDateInYesterday(day) { return "Yesterday" }
        if let days = calendar.dateComponents([.day], from: day, to: .now).day, days < 7 {
            return day.formatted(.dateTime.weekday(.wide))
        }
        return day.formatted(.dateTime.day().month(.wide).locale(Locale(identifier: "en_GB")))
    }

    static func days(_ groups: [ActivityGroup]) -> [ActivityDay] {
        var days: [ActivityDay] = []
        for group in groups {
            let day = Calendar.current.startOfDay(for: group.likes[0].favorite.date)
            if days.last?.day == day {
                days[days.count - 1].groups.append(group)
            } else {
                days.append(ActivityDay(day: day, groups: [group]))
            }
        }
        return days
    }
}

/// "@maya liked *The Milkmaid* and *The Little Street* ★" (or collected, with the red dot), then the works hung small on a center
/// line, and their artist. The sentence opens their Artroom; each work, its page.
private struct ActivityGroupView: View {
    let group: ActivityGroup
    let account: Account
    let catalog: ArtworkCatalog

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            NavigationLink(value: PeopleRoute.person(group.person)) {
                PersonAvatar(url: account.photoURL(group.person.photoPath), size: 40)
            }
            .buttonStyle(.plain)
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 10) {
                NavigationLink(value: PeopleRoute.person(group.person)) {
                    // The mark right after the last word, as on a label.
                    group.sentenceWithMark
                        .font(.galleryBody)
                        .foregroundStyle(.ink)
                        .multilineTextAlignment(.leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .contentShape(Rectangle())
                        .accessibilityLabel(Text("\(sentence), \(isCollect ? "collected" : "liked")"))
                }
                .buttonStyle(.plain)

                ScrollView(.horizontal) {
                    HStack(alignment: .center, spacing: 10) {
                        ForEach(group.likes) { like in
                            NavigationLink(value: PeopleRoute.artwork(like.favorite.artwork)) {
                                RoomWork(item: like.favorite.artwork, catalog: catalog, size: .height(84))
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(like.favorite.artwork.title)
                        }
                    }
                    .padding(.vertical, 6)
                }
                .scrollIndicators(.hidden)
                .scrollClipDisabled()

                if let byline {
                    Text(byline)
                        .font(.detail)
                        .foregroundStyle(.graphite)
                }
            }
        }
        .padding(.horizontal, 24)
    }

    private var isCollect: Bool { group.isCollect }
    private var mark: Text { group.mark }
    private var sentence: Text { group.sentence }

    /// The artist (and the year, for one work), when every work is by the same artist.
    private var byline: String? {
        let labels = group.likes.map { TombstoneLabel($0.favorite.artwork, artwork: catalog.artwork(withID: $0.favorite.artwork.artworkID)) }
        guard let artist = labels.first?.artist, labels.allSatisfy({ $0.artist == artist }) else { return nil }
        return labels.count == 1 ? labels[0].artistAndDate : artist
    }
}

/// Activity with Scale on: each entry's work, newest first, one at a time at true scale beside the
/// visitor, on one scale for the whole feed, with the full label and, under it, who collected or
/// liked it and the day. Works whose size isn't known stay off the wall.
private struct ActivityScaleWall: View {
    let likes: [LikedArtwork]
    let catalog: ArtworkCatalog
    let search: CloudSearch?

    @State private var works: [ScaleWork]?

    var body: some View {
        Group {
            if let works, !works.isEmpty {
                ScaleView(works: works)
            } else if works == nil {
                LoadingMessage(text: "Measuring the wall…")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                EmptyRoom(title: "No sizes yet", message: "None of these works has a known size.")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .task(id: likes.map(\.id)) { await measure() }
    }

    private func measure() async {
        let sizes = await ScaleWork.sizes(of: likes.map(\.favorite.artwork), catalog: catalog, search: search)
        guard !Task.isCancelled else { return }
        works = likes.compactMap { like in
            guard let size = sizes[like.favorite.artwork.artworkID] else { return nil }
            let group = ActivityGroup(person: like.person, likes: [like])
            return ScaleWork(like.favorite.artwork, id: like.id, size: size, catalog: catalog,
                             note: group.sentenceWithMark, noteDetail: ActivityDay.title(for: like.favorite.date))
        }
    }
}

/// Lets taps through to the title row over Activity's feed. With the inline-large title mode the
/// title row scrolls with the page, under the navigation bar, but iOS moves the page's pull-to-refresh
/// control into the bar, in a container as wide as the bar that takes every tap on the row beneath it
/// (the title's menu, Proportions / Scale), even while the control is hidden. Pulling the page drives
/// the control, not tapping it, so its container stops taking taps. Goes in the scroll view's content.
private struct RefreshControlTapThrough: UIViewRepresentable {
    func makeUIView(context: Context) -> FinderView {
        let view = FinderView()
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ view: FinderView, context: Context) {}

    final class FinderView: UIView {
        /// Checks left, a tenth of a second apart.
        private var checksLeft = 0

        // The bar takes the control a moment after the page appears, not at once (later still when the
        // page comes back from Scale, after the switch's animation), so look for two seconds each time
        // the page appears: at first, back from Scale, and back from a page pushed over it.
        override func didMoveToWindow() {
            super.didMoveToWindow()
            guard window != nil else { return }
            let isChecking = checksLeft > 0
            checksLeft = 20
            if !isChecking { check() }
        }

        private func check() {
            // Off screen (another page pushed over it): stop, and start again when it's back.
            guard window != nil else {
                checksLeft = 0
                return
            }
            letTapsThrough()
            guard checksLeft > 0 else { return }
            checksLeft -= 1
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { [weak self] in self?.check() }
        }

        private func letTapsThrough() {
            var view = superview
            while let current = view, !(current is UIScrollView) { view = current.superview }
            // Only the container in the bar: otherwise the control's parent is the scroll view itself.
            guard let container = (view as? UIScrollView)?.refreshControl?.superview,
                  container.superview is UINavigationBar else { return }
            container.isUserInteractionEnabled = false
        }
    }
}
