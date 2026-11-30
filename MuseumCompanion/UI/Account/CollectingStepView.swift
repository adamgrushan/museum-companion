import CoreMotion
import SwiftUI

/// The first step after signing up, before the location step: collecting, tried in a copy of the app
/// (docs/design/prototypes/BRIEF.md, "Collect vs. like"). It opens on My Artroom with an empty
/// Collection. Tap Search: it finds the Rijksmuseum, whose download comes first, since works are
/// identified on the iPhone, only in museums downloaded ahead. Then tap Identify, and the camera
/// shows a gallery wall that moves as you turn the phone (or drag it, where there's no motion, as
/// in the Simulator); point at *The Milkmaid* until it's inside the corners and take the photo,
/// and Identify's real result page shows her collected. A spotlight (`Spotlight`) shows "Collected
/// today" and the red dot, then the My Artroom tab; tapped, My Artroom shows its Top 5, its
/// Collection with the Milkmaid in it and Liked, one at a time, and Continue. There's no skipping:
/// each step goes on when it's done, and the spotlight's Next (Continue at the end) is at the top
/// right. Nothing is downloaded or saved (the page's Like and note go to a folder of their own,
/// `WalkthroughSample`), and no camera or location is used. Shown once. Debug: `-GalleryScreen collecting`.
struct CollectingStepView: View {
    /// For My Artroom's header: the account's, just made.
    let username: String
    let onContinue: () -> Void

    init(username: String = "", onContinue: @escaping () -> Void) {
        self.username = username
        self.onContinue = onContinue
    }

    private enum Phase {
        /// My Artroom, its Collection empty: tap Search.
        case room
        /// Search finds the Rijksmuseum: download it, then tap Identify.
        case search
        /// The camera: point at the work, then take the photo.
        case aiming
        /// The photo taken, being identified.
        case identifying
        /// Identify's result page, the work collected: "Collected today", then tap My Artroom.
        case collected
        /// My Artroom with the work in its Collection: Top 5, Collection, Liked, then Continue.
        case myArtroom
    }

    /// What the spotlight shows on the result page: "Collected today" (0), then the My Artroom tab (1).
    @State private var resultStep = 0
    /// What it shows in My Artroom: Top 5 (0), Collection (1), Liked (2).
    @State private var roomStep = 0
    /// The spotlight waits a moment on each screen, so the screen is seen first.
    @State private var isSpotlightShown = false

    @State private var phase = Phase.room
    /// What's typed in Search so far.
    @State private var query = ""
    /// The museum's download: nil until it starts.
    @State private var downloadFraction: Double?
    @State private var isDownloaded = false
    /// The Milkmaid and the result page's own Liked, Visits and chat: made when the photo is taken.
    @State private var sample: WalkthroughSample?
    @State private var pan = CameraPan()
    /// The middle of the aim corners, in global coordinates.
    @State private var aimCenter: CGPoint?
    @State private var isOnTarget = false
    @State private var flash = 0.0
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOverEnabled

    private var onCamera: Bool { phase == .aiming || phase == .identifying }
    /// The work is inside the corners. With VoiceOver there's no aiming, so it always is.
    private var isLocked: Bool { isOnTarget || voiceOverEnabled }

    /// The tab showing.
    private var tab: WalkthroughTabBar.Tab {
        switch phase {
        case .room, .myArtroom: .myArtroom
        case .search: .search
        case .aiming, .identifying, .collected: .identify
        }
    }

    /// The tab to tap now, if it's a tab.
    private var hintedTab: WalkthroughTabBar.Tab? {
        switch phase {
        case .room: .search
        case .search: isDownloaded ? .identify : nil
        case .collected: resultStep == 1 ? .myArtroom : nil
        case .aiming, .identifying, .myArtroom: nil
        }
    }

    var body: some View {
        ZStack {
            switch phase {
            case .room:
                artroomScreen(nil).transition(.opacity)
            case .search:
                searchScreen.transition(.opacity)
            case .aiming, .identifying:
                cameraScreen.transition(.opacity)
            case .collected:
                if let sample {
                    resultScreen(sample).transition(.opacity)
                }
            case .myArtroom:
                artroomScreen(sample).transition(.opacity)
            }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            WalkthroughTabBar(selected: tab, hint: hintedTab) { tab in
                withAnimation(.easeInOut(duration: 0.3)) {
                    switch tab {
                    case .search: phase = .search
                    case .identify: phase = .aiming
                    case .myArtroom: phase = .myArtroom
                    case .activity: break
                    }
                }
            }
            // Where the app's tab bar is: 22 points above the screen's edge, partly over the home
            // indicator's space.
            .padding(.bottom, -12)
        }
        .overlayPreferenceValue(WalkthroughSpotsKey.self) { spots in
            if isSpotlightShown, let step = spotlight, let anchor = spots[step.spot] {
                GeometryReader { proxy in
                    Spotlight(hole: proxy[anchor], step: step)
                }
                .ignoresSafeArea()
                .transition(.opacity)
            }
        }
        .overlay(alignment: .topTrailing) {
            if isSpotlightShown, let title = spotlight?.button {
                nextButton(title)
                    .transition(.opacity)
            }
        }
        .task(id: phase) {
            // A moment to see the screen before the spotlight dims it.
            isSpotlightShown = false
            guard !onCamera else { return }
            try? await Task.sleep(for: .milliseconds(900))
            guard !Task.isCancelled else { return }
            withAnimation(.easeInOut(duration: 0.3)) { isSpotlightShown = true }
        }
        .sensoryFeedback(.impact(weight: .light), trigger: isOnTarget) { _, now in now }
        .sensoryFeedback(.success, trigger: phase) { _, now in now == .collected }
    }

    /// The spotlight's way on, at the top right: Next, or Continue at the end. White on the dim.
    private func nextButton(_ title: String) -> some View {
        Button(action: advanceSpotlight) {
            Text(title)
                .font(.textButton)
                .foregroundStyle(.black)
                .padding(.horizontal, 20)
                .padding(.vertical, 9)
                .background(Capsule().fill(.white))
        }
        .buttonStyle(.plain)
        .frame(minHeight: 44)
        .padding(.trailing, 16)
        // Centered on a tab's title, as its controls are.
        .padding(.top, phase == .myArtroom ? 13 : 0)
    }

    // MARK: - The spotlight

    /// What's in the spotlight now, and what it says.
    private var spotlight: SpotlightStep? {
        switch phase {
        case .room:
            return SpotlightStep(spot: .searchTab, title: "How collecting works",
                                 line: "Works you identify at a museum join your Collection. First, find the museum: tap Search.")
        case .search:
            // Once the name's typed.
            guard query == Self.museumQuery else { return nil }
            if isDownloaded {
                return SpotlightStep(spot: .identifyTab, title: "Ready for your visit",
                                     line: "Identify now works at the Rijksmuseum, even offline. Tap Identify.")
            }
            if downloadFraction != nil {
                return SpotlightStep(spot: .museumRow, title: "Download the museum", line: "Downloading the Rijksmuseum…")
            }
            return SpotlightStep(spot: .museumRow, title: "Download the museum",
                                 line: "Artroom identifies works on your iPhone, so download a museum before your visit. Tap the arrow.")
        case .collected:
            if resultStep == 0 {
                return SpotlightStep(spot: .collectedLine, title: "Collected today",
                                     line: "You identified it at the museum where it hangs, so it has the red dot.",
                                     button: "Next")
            }
            return SpotlightStep(spot: .myArtroomTab, title: "It's in your Artroom", line: "Tap My Artroom to see it.")
        case .myArtroom:
            switch roomStep {
            case 0:
                return SpotlightStep(spot: .topFive, title: "Your Top 5",
                                     line: "Hang the five works you love most here, from everything you've identified or liked.",
                                     button: "Next")
            case 1:
                return SpotlightStep(spot: .collection, title: "Your Collection",
                                     line: "Every work you collect hangs here. *The Milkmaid* is the first.",
                                     button: "Next")
            default:
                return SpotlightStep(spot: .liked, title: "Liked",
                                     line: "Tap Like on a work's page, and it hangs here, wherever you saw it.",
                                     button: "Continue")
            }
        case .aiming, .identifying:
            return nil
        }
    }

    /// Next, from the button at the top right; Continue at the end.
    private func advanceSpotlight() {
        switch phase {
        case .collected:
            withAnimation(.easeInOut(duration: 0.25)) { resultStep = 1 }
        case .myArtroom:
            if roomStep < 2 {
                withAnimation(.easeInOut(duration: 0.3)) { roomStep += 1 }
            } else {
                onContinue()
            }
        case .room, .search, .aiming, .identifying:
            break
        }
    }

    // MARK: - A tab's title

    /// As a tab's title row (`WallTitleRow`, which Activity, Search and My Artroom put in the bar's top
    /// row): just under the status bar, 16 points in from each side. Drawn here rather than in a bar,
    /// so the spotlight can find what's under it.
    private func titleRow<Trailing: View>(_ title: String, @ViewBuilder trailing: @escaping () -> Trailing) -> some View {
        WallTitleRow(title: title, trailing: trailing)
            .padding(.horizontal, 16)
    }

    // MARK: - Search

    static let museumQuery = "Rijksmuseum"

    /// As the Search tab: its title row and field. The field types the museum's name, its row comes
    /// up with the download's size, and the download runs to "Ready for your visit".
    private var searchScreen: some View {
        let showsResult = query.count >= 5
        return VStack(alignment: .leading, spacing: 0) {
            titleRow("Search") {
                ScaleSwitch(isScale: .constant(false))
                    .allowsHitTesting(false)
            }
            searchField
                .padding(.horizontal, 16)
                // Where the tab's field is, under the bar.
                .padding(.top, 9)
            VStack(alignment: .leading, spacing: 8) {
                Text("Museums")
                    .eyebrow()
                museumRow
                    .walkthroughSpot(.museumRow)
            }
            .padding(.horizontal, 24)
            .padding(.top, 30)
            .opacity(showsResult ? 1 : 0)
            .animation(.easeOut(duration: 0.25), value: showsResult)
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .roomWall(.galleryWhite)
        .task { await typeQuery() }
        .sensoryFeedback(.success, trigger: isDownloaded) { _, now in now }
    }

    /// As Search's field, with what's typed so far and the cursor after it.
    private var searchField: some View {
        HStack(spacing: 10) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 17, weight: .medium))
                .foregroundStyle(.ink)
            if query.isEmpty {
                Text("Artworks, artists, museums or people")
                    .foregroundStyle(.graphite)
                    .lineLimit(1)
            } else {
                HStack(spacing: 1) {
                    Text(query)
                        .foregroundStyle(.ink)
                    Rectangle()
                        .fill(.ink)
                        .frame(width: 1.5, height: 22)
                }
            }
            Spacer(minLength: 0)
        }
        .font(.newsreader(17, relativeTo: .body))
        .padding(.horizontal, 14)
        .frame(height: 44)
        .background(Capsule().fill(.ink.opacity(0.07)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(query.isEmpty ? "Search" : "Search: \(query)")
    }

    /// As a museum's row in Search: its name and city, and the download on the trailing edge.
    private var museumRow: some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Rijksmuseum")
                        .font(.galleryHeadline)
                        .foregroundStyle(.ink)
                    Text("Amsterdam, Netherlands")
                        .font(.detail)
                        .foregroundStyle(.graphite)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                downloadControl
            }
            .padding(.vertical, 8)
            Rectangle()
                .fill(.hairline)
                .frame(height: 1)
        }
    }

    /// The size and the arrow, then the progress ring, then "Ready for your visit".
    @ViewBuilder private var downloadControl: some View {
        if isDownloaded {
            HStack(spacing: 6) {
                Image(systemName: "checkmark")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(.ink)
                Text("Ready for your visit")
                    .font(.detail)
                    .foregroundStyle(.graphite)
            }
            .frame(minHeight: 44)
            .accessibilityElement(children: .combine)
        } else if let downloadFraction {
            HStack(spacing: 8) {
                Text("\(Int((downloadFraction * 100).rounded()))%")
                    .font(.detail)
                    .monospacedDigit()
                    .foregroundStyle(.ink)
                MuseumDownloadRing(fraction: downloadFraction)
                    .tint(.galleryInk)
            }
            .frame(minWidth: 44, minHeight: 44)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Downloading, \(Int((downloadFraction * 100).rounded())) percent")
        } else {
            Button(action: download) {
                HStack(spacing: 6) {
                    Text("41.9 MB")
                        .font(.detail)
                    Image(systemName: "arrow.down")
                        .font(.system(size: 16, weight: .medium))
                }
                .foregroundStyle(.ink)
                .frame(minHeight: 44)
                .contentShape(.rect)
            }
            .buttonStyle(.borderless)
            .overlay(alignment: .trailing) {
                // Around the arrow.
                TapHint(style: .ink, diameter: 32)
                    .offset(x: 8)
            }
            .accessibilityLabel("Download, 41.9 MB")
        }
    }

    /// Types the museum's name into the field a letter at a time, as someone would.
    private func typeQuery() async {
        guard query.isEmpty else { return }
        try? await Task.sleep(for: .milliseconds(600))
        for letter in Self.museumQuery {
            guard !Task.isCancelled else { return }
            if query.count == Self.museumQuery.count - 1 {
                // The last letter brings the spotlight: fade it in.
                withAnimation(.easeInOut(duration: 0.3)) { query.append(letter) }
            } else {
                query.append(letter)
            }
            try? await Task.sleep(for: .milliseconds(90))
        }
    }

    /// The download, quickly: nothing is fetched.
    private func download() {
        guard downloadFraction == nil else { return }
        withAnimation(.easeInOut(duration: 0.2)) { downloadFraction = 0 }
        Task {
            while let fraction = downloadFraction, fraction < 1 {
                try? await Task.sleep(for: .milliseconds(60))
                downloadFraction = min(fraction + 0.035, 1)
            }
            try? await Task.sleep(for: .milliseconds(250))
            withAnimation(.easeInOut(duration: 0.25)) { isDownloaded = true }
        }
    }

    // MARK: - Identify

    /// As Identify's camera (`ContentView`): the corners, the shutter, the mode pill and Identify a
    /// photo, over a gallery wall instead of the camera.
    private var cameraScreen: some View {
        VStack(spacing: 0) {
            Spacer(minLength: 16)
            AimCorners(color: .white.opacity(isLocked ? 1 : 0.62))
                .frame(width: 250, height: 284)
                .scaleEffect(isLocked ? 0.96 : 1)
                .animation(.snappy, value: isLocked)
                .onGeometryChange(for: CGPoint.self) { proxy in
                    let frame = proxy.frame(in: .global)
                    return CGPoint(x: frame.midX, y: frame.midY)
                } action: { aimCenter = $0 }
            Spacer(minLength: 16)
            Color.clear
                .frame(height: 34)
                .padding(.bottom, 14)
            ShutterButton(isBusy: phase == .identifying, action: takePhoto)
                .disabled(!isLocked || phase != .aiming)
                .overlay {
                    if isLocked && phase == .aiming { TapHint(style: .white, diameter: 100) }
                }
                .frame(height: 76)
            modeRow
                .padding(.top, 14)
        }
        .padding(.bottom, 14)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .overlay(alignment: .top) { cameraInstruction }
        .background {
            ZStack {
                Color.black
                GeometryReader { proxy in
                    GalleryWallFeed(workCenter: workCenter(in: proxy))
                }
                // The edges a little darker, as through a lens, and the top darker still, under the
                // white words.
                RadialGradient(colors: [.clear, .black.opacity(0.35)], center: .center, startRadius: 220, endRadius: 560)
                    .allowsHitTesting(false)
                LinearGradient(stops: [.init(color: .black.opacity(0.55), location: 0),
                                       .init(color: .black.opacity(0.35), location: 0.16),
                                       .init(color: .clear, location: 0.3)],
                               startPoint: .top, endPoint: .bottom)
                    .allowsHitTesting(false)
                Color.white
                    .opacity(flash)
                    .allowsHitTesting(false)
            }
            .ignoresSafeArea()
        }
        .contentShape(Rectangle())
        .gesture(
            DragGesture(minimumDistance: 2)
                .onChanged { value in
                    if phase == .aiming { pan.drag(value.translation) }
                }
                .onEnded { _ in pan.endDrag() }
        )
        .onAppear { pan.start() }
        .onDisappear { pan.stop() }
        .onChange(of: pan.offset) { _, offset in
            // On target within 30 points of the middle; off again past 54, so it doesn't flicker.
            let distance = (offset.width * offset.width + offset.height * offset.height).squareRoot()
            if !isOnTarget, distance < 30 {
                isOnTarget = true
            } else if isOnTarget, distance > 54 {
                isOnTarget = false
            }
        }
    }

    /// What to do now, over the top of the camera.
    private var cameraInstruction: some View {
        VStack(alignment: .leading, spacing: 6) {
            Group {
                if phase == .identifying {
                    Text("Identifying…")
                } else if isLocked {
                    Text("Take the photo.")
                } else {
                    Text("Point at \(Text("The Milkmaid").italic()).")
                }
            }
            .font(.wallText)
            if phase == .aiming {
                Text(isLocked ? "Tap the shutter."
                     : pan.usesMotion ? "Turn your phone until it's inside the corners." : "Drag until it's inside the corners.")
                    .font(.newsreader(15, relativeTo: .subheadline))
                    .opacity(0.85)
            }
        }
        .foregroundStyle(.white)
        .shadow(color: .black.opacity(0.55), radius: 6, y: 1)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 24)
        .padding(.top, 52)
        .animation(.easeInOut(duration: 0.2), value: isLocked)
        .accessibilityElement(children: .combine)
    }

    /// The mode pill, set to Photo, with Identify a photo at the left: there to look at, not to use.
    private var modeRow: some View {
        ZStack {
            ModePill(usesShutter: true) { _ in }
            HStack {
                Button {} label: {
                    Image(systemName: "photo")
                        .font(.system(size: 17))
                        .frame(width: 44, height: 44)
                }
                .buttonStyle(.glass)
                .buttonBorderShape(.circle)
                .foregroundStyle(.white)
                Spacer()
            }
            .padding(.horizontal, 28)
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    /// Where the work's middle is in the feed: the corners' middle, moved by the pan.
    private func workCenter(in proxy: GeometryProxy) -> CGPoint {
        let frame = proxy.frame(in: .global)
        let aim = aimCenter.map { CGPoint(x: $0.x - frame.minX, y: $0.y - frame.minY) }
            ?? CGPoint(x: frame.width / 2, y: frame.height * 0.4)
        return CGPoint(x: aim.x + pan.offset.width, y: aim.y + pan.offset.height)
    }

    /// The flash, a moment with the shutter spinning, then the work's page.
    private func takePhoto() {
        guard phase == .aiming else { return }
        phase = .identifying
        pan.stop()
        if sample == nil { sample = WalkthroughSample() }
        flash = 1
        Task {
            try? await Task.sleep(for: .milliseconds(40))
            withAnimation(.easeOut(duration: 0.4)) { flash = 0 }
            try? await Task.sleep(for: .seconds(1.2))
            withAnimation(.easeInOut(duration: 0.35)) { phase = .collected }
        }
    }

    // MARK: - The result

    /// Identify's result screen (`ContentView`): the sign with the photo, then the real artwork page
    /// (`ArtworkDetailView`), collected, with "Collected today" and the red dot (its `CollectedLine`
    /// marks itself for the spotlight). The page's Identify goes back to the camera, as in the app.
    private func resultScreen(_ sample: WalkthroughSample) -> some View {
        VStack(spacing: 0) {
            HStack {
                HStack(spacing: 8) {
                    if let photo = Milkmaid.image {
                        Image(uiImage: photo)
                            .resizable()
                            .scaledToFill()
                            .frame(width: 24, height: 32)
                            .clipShape(RoundedRectangle(cornerRadius: 3))
                            .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(.hairline, lineWidth: 0.5))
                            .accessibilityLabel("Your photo")
                    }
                    Text("Identified")
                        .font(.eyebrow)
                        .tracking(1.1)
                        .textCase(.uppercase)
                        .lineLimit(1)
                }
                .foregroundStyle(.ink)
                .accessibilityElement(children: .combine)
                .accessibilityAddTraits(.isHeader)
                // Next is over the right, where Identify a photo would be.
                Spacer()
            }
            .frame(height: 52)
            .padding(.leading, 24)
            .padding(.trailing, 16)
            ArtworkDetailView(artwork: sample.artwork, catalog: .empty, capturedPhoto: nil, narrationText: "",
                              isSpeaking: false, chat: sample.chat, myMuseum: sample.myMuseum, history: sample.history,
                              canAsk: false, onAsk: { _ in }, onReplay: {}, onStop: {}, onIdentify: identifyAgain,
                              collectResult: .collected)
                // Its own Visits, so a photo you collected the Milkmaid with doesn't hang here.
                .environment(sample.history)
        }
        .roomWall(.galleryWhite)
    }

    /// The page's Identify: back to the camera, the wall where it started.
    private func identifyAgain() {
        isOnTarget = false
        resultStep = 0
        pan.reset()
        withAnimation(.easeInOut(duration: 0.3)) { phase = .aiming }
    }

    // MARK: - My Artroom

    /// As the My Artroom tab (`MyMuseumView`), from the room's own pieces: the title row with Settings,
    /// the header, the empty Top 5, the Collection and Liked. At the start the Collection is empty
    /// (the room's own empty `CollectionSection`); at the end (with `sample`) the Milkmaid hangs in it
    /// as the salon hang hangs one work, and in Liked too if she was liked on her page. Each section
    /// marks itself for the spotlight, which the room scrolls to.
    private func artroomScreen(_ sample: WalkthroughSample?) -> some View {
        let isCollected = phase == .myArtroom && sample != nil
        let isLiked = sample.map { $0.myMuseum.isFavorite($0.artwork.id) } ?? false
        return ScrollViewReader { scroller in
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    titleRow("My Artroom") {
                        // Settings, until Next takes its place at the top right.
                        if spotlight?.button == nil || !isSpotlightShown {
                            Button("Settings", systemImage: "gearshape") {}
                                .labelStyle(.iconOnly)
                                .buttonStyle(TitleIconButtonStyle())
                                .glassEffect(.regular.interactive(), in: .capsule)
                                .allowsHitTesting(false)
                                .transition(.opacity)
                        }
                    }
                    RoomHeader(username: username,
                               context: isCollected ? "1 work collected since \(Date.now.formatted(.dateTime.month(.wide)))" : nil) {
                        VisitorAvatar(size: 56)
                    } trailing: {
                        EmptyView()
                    }
                    .padding(.horizontal, 24)
                    // Where the tab's header is, under the bar.
                    .padding(.top, 26)

                    VStack(alignment: .leading, spacing: 0) {
                        RoomHeading(title: "Top 5") { EmptyView() }
                        EmptyTopFive { _ in }
                            .padding(.top, 30)
                        RoomEmptyLine(text: "Tap an outline to hang a work there.")
                            .padding(.top, 12)
                    }
                    .walkthroughSpot(.topFive)
                    .padding(.horizontal, 24)
                    .padding(.top, 32)
                    .id(0)

                    if let sample, isCollected {
                        VStack(alignment: .leading, spacing: 0) {
                            RoomHeading(title: "Collection") { RedDot() } trailing: {
                                ViewAtScaleLink(title: "Collection", items: [SavedArtwork(sample.artwork)], catalog: .empty,
                                                collected: [sample.artwork.id: .now])
                                    .allowsHitTesting(false)
                            }
                            Milkmaid.hung(width: 112 * Milkmaid.size.aspectRatio)
                                .padding(.top, 16)
                            // As the room's "1 work" link (`RoomMoreLink`), which needs a navigation stack.
                            HStack(spacing: 6) {
                                Text("1 work")
                                Image(systemName: "chevron.right")
                                    .font(.system(size: 12, weight: .semibold))
                            }
                            .font(.textButton)
                            .foregroundStyle(.ink)
                            .padding(.top, 22)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .walkthroughSpot(.collection)
                        .padding(.horizontal, 24)
                        .padding(.top, 32)
                        .id(1)
                    } else {
                        CollectionSection(works: [], catalog: .empty, route: { _ in 0 }, allRoute: 0,
                                          emptyLine: "Identify a work at the museum where it hangs, and it joins your Collection.")
                            .id(1)
                    }

                    VStack(alignment: .leading, spacing: 0) {
                        RoomHeading(title: "Liked") { LikedMark() }
                        if isLiked {
                            Milkmaid.hung(width: 118 * Milkmaid.size.aspectRatio)
                                .padding(.top, 16)
                        } else {
                            RoomEmptyLine(text: "Tap Like on a work to hang it here.")
                                .padding(.top, 12)
                        }
                    }
                    .walkthroughSpot(.liked)
                    .padding(.horizontal, 24)
                    .padding(.top, 32)
                    .id(2)
                }
                .padding(.bottom, 32)
            }
            .onChange(of: roomStep) { _, step in
                withAnimation(.easeInOut(duration: 0.3)) { scroller.scrollTo(step, anchor: .center) }
            }
        }
        .roomWall(.galleryWhite)
    }
}

/// *The Milkmaid* as a downloaded museum would have her, for the walkthrough's result page, with a
/// Liked list, Visits and chat of its own in a folder of its own: Like or a note tried on the page
/// stays there, never reaching yours or the account. The narration is written here.
@MainActor
private final class WalkthroughSample {
    let artwork: Artwork
    let myMuseum: MyMuseum
    let history: IdentificationHistory
    let chat: FollowUpChat

    init() {
        let folder = URL.temporaryDirectory.appending(path: "CollectingWalkthrough", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let record: [String: String] = [
            "id": "SK-A-2344",
            "title": "The Milkmaid",
            "image": "milkmaid.jpg",
            "artist": "Johannes Vermeer",
            "creatorInfo": "Johannes Vermeer, c. 1660",
            "details": "oil on canvas, height 45.5 cm x width 41 cm",
            "url": "https://www.rijksmuseum.nl/en/collection/SK-A-2344",
            "narration": """
                The Milkmaid, by Johannes Vermeer, painted around 1660. A kitchen maid pours milk into \
                an earthenware bowl, so slowly that the stream seems to stand still. Light from the \
                window at the left falls across her yellow bodice and blue apron. Vermeer dotted the \
                bread and the basket with small points of light, so the crust seems to glisten. Behind \
                her, on the floor, is a foot warmer, and on the bare wall a nail and its shadow: he \
                left nothing out.
                """,
        ]
        let data = (try? JSONSerialization.data(withJSONObject: record)) ?? Data()
        // The keys are a pack's own (`PackArtwork`), so this always decodes.
        let pack = try! JSONDecoder().decode(PackArtwork.self, from: data)
        artwork = Artwork(pack, museum: PackMuseumInfo(id: "rijksmuseum", name: "Rijksmuseum", city: "Amsterdam"),
                          packDirectory: Milkmaid.url?.deletingLastPathComponent() ?? folder)
        myMuseum = MyMuseum(directory: folder)
        history = IdentificationHistory(directory: folder)
        chat = FollowUpChat(answerer: NoAnswers(), storyteller: Storyteller())
    }

    /// The walkthrough takes no questions.
    private struct NoAnswers: QuestionAnswerer {
        var name: String { "None" }
        var isAvailable: Bool { false }

        func answer(_ question: String, about artwork: Artwork, sources: [InfoSource],
                    narration: String, history: [ChatTurn]) -> AsyncThrowingStream<String, Error> {
            AsyncThrowingStream { $0.finish() }
        }
    }
}

// MARK: - The camera's view

/// Where the gallery wall is, from turning the phone (the gyroscope) and dragging. `offset` is
/// where the work is from the middle of the aim corners; it starts up and to the right, partly in
/// view.
@MainActor @Observable
private final class CameraPan {
    private(set) var offset = CameraPan.start

    /// The phone reports its turning; the Simulator doesn't.
    var usesMotion: Bool { motion.isDeviceMotionAvailable }

    @ObservationIgnored private let motion = CMMotionManager()
    /// From turning and from finished drags.
    @ObservationIgnored private var base = CameraPan.start
    /// The drag under way.
    @ObservationIgnored private var dragging = CGSize.zero

    private static let start = CGSize(width: 150, height: -150)
    /// How far the wall can move either way.
    private static let limit: CGFloat = 320
    /// How far the wall moves for a turn of the phone: 650 points a radian, about 11 a degree.
    private static let pointsPerRadian: CGFloat = 650

    func start() {
        guard motion.isDeviceMotionAvailable, !motion.isDeviceMotionActive else { return }
        let interval = 1.0 / 60
        motion.deviceMotionUpdateInterval = interval
        motion.startDeviceMotionUpdates(to: .main) { [weak self] data, _ in
            guard let rate = data?.rotationRate else { return }
            MainActor.assumeIsolated {
                self?.turn(x: rate.x, y: rate.y, over: interval)
            }
        }
    }

    func stop() {
        motion.stopDeviceMotionUpdates()
    }

    /// Back where it started, for another go.
    func reset() {
        base = Self.start
        dragging = .zero
        update()
    }

    /// The wall follows the finger.
    func drag(_ translation: CGSize) {
        dragging = translation
        update()
    }

    func endDrag() {
        base = Self.clamped(CGSize(width: base.width + dragging.width, height: base.height + dragging.height))
        dragging = .zero
        update()
    }

    /// The camera is on the back, so the wall slides against the turn: turned left (y above 0),
    /// it slides right; tipped up (x above 0), it slides down.
    private func turn(x: Double, y: Double, over interval: Double) {
        base = Self.clamped(CGSize(width: base.width + y * interval * Self.pointsPerRadian,
                                   height: base.height + x * interval * Self.pointsPerRadian))
        update()
    }

    private func update() {
        offset = Self.clamped(CGSize(width: base.width + dragging.width, height: base.height + dragging.height))
    }

    private static func clamped(_ size: CGSize) -> CGSize {
        CGSize(width: min(max(size.width, -limit), limit), height: min(max(size.height, -limit), limit))
    }
}

/// What the camera sees: a gallery wall with *The Milkmaid*, her label beside her, a work on either
/// side and the floor below. Drawn on a canvas larger than the screen, placed so her middle is at
/// `workCenter`.
private struct GalleryWallFeed: View {
    let workCenter: CGPoint

    private static let size = CGSize(width: 1500, height: 1500)
    /// The Milkmaid's middle on the canvas.
    private static let work = CGPoint(x: 750, y: 640)
    private static let workWidth: CGFloat = 200
    private static let floorY: CGFloat = 1010

    var body: some View {
        let workHeight = Self.workWidth / Milkmaid.size.aspectRatio
        ZStack(alignment: .topLeading) {
            // A white wall as a camera sees it, exposed for the paintings: a little gray.
            LinearGradient(colors: [.hex(0xD8D3C8), .hex(0xC6BFB2)], startPoint: .top, endPoint: .bottom)
            VStack(spacing: 0) {
                Rectangle().fill(Color.hex(0xC4BCAE)).frame(height: 12)
                LinearGradient(colors: [.hex(0x907F6B), .hex(0x6B5C4C)], startPoint: .top, endPoint: .bottom)
            }
            .frame(width: Self.size.width, height: Self.size.height - Self.floorY)
            .offset(y: Self.floorY)
            ColorField(colors: [0x3E4A3A, 0x6F7A5A, 0xA49A72, 0x4A4234])
                .frame(width: 300, height: 210)
                .shadow(color: .black.opacity(0.25), radius: 6, x: 3, y: 5)
                .offset(x: Self.work.x - 470 - 150, y: Self.work.y - 105)
            ColorField(colors: [0x5A2A22, 0xA4553A, 0xD8B48A, 0x3B2A24])
                .frame(width: 150, height: 196)
                .shadow(color: .black.opacity(0.25), radius: 6, x: 3, y: 5)
                .offset(x: Self.work.x + 330, y: Self.work.y - 98)
            Milkmaid.hung(width: Self.workWidth)
                .offset(x: Self.work.x - Self.workWidth / 2, y: Self.work.y - workHeight / 2)
            WallLabel()
                .offset(x: Self.work.x + Self.workWidth / 2 + 28, y: Self.work.y + workHeight / 2 - 40)
        }
        .frame(width: Self.size.width, height: Self.size.height, alignment: .topLeading)
        .position(x: workCenter.x + Self.size.width / 2 - Self.work.x,
                  y: workCenter.y + Self.size.height / 2 - Self.work.y)
        .accessibilityElement()
        .accessibilityLabel("A gallery wall with The Milkmaid by Johannes Vermeer")
    }
}

/// The museum's small label beside a work: a card with three lines of print, too far to read.
private struct WallLabel: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Capsule().frame(width: 34, height: 3)
            Capsule().frame(width: 44, height: 3)
            Capsule().frame(width: 26, height: 3)
        }
        .foregroundStyle(Color.hex(0x8C877E))
        .padding(9)
        .frame(width: 62, height: 42, alignment: .topLeading)
        .background(Color.hex(0xF7F5F0))
        .shadow(color: .black.opacity(0.12), radius: 1, y: 1)
    }
}

// MARK: - Pieces

/// The app's tab bar, drawn: Identify, Activity, Search and My Artroom on glass. Only the tab to
/// tap now (`hint`, with a ring) does anything.
private struct WalkthroughTabBar: View {
    enum Tab: CaseIterable {
        case identify, activity, search, myArtroom

        var title: String {
            switch self {
            case .identify: "Identify"
            case .activity: "Activity"
            case .search: "Search"
            case .myArtroom: "My Artroom"
            }
        }

        var icon: String {
            switch self {
            case .identify: "viewfinder"
            case .activity: "person.2.fill"
            case .search: "magnifyingglass"
            case .myArtroom: "person.crop.circle.fill"
            }
        }

        /// For the spotlight, when it's the tab to tap.
        var spot: WalkthroughSpot? {
            switch self {
            case .identify: .identifyTab
            case .search: .searchTab
            case .myArtroom: .myArtroomTab
            case .activity: nil
            }
        }
    }

    let selected: Tab
    let hint: Tab?
    let onTap: (Tab) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(Tab.allCases, id: \.self) { tab in
                item(tab)
            }
        }
        .padding(4)
        .glassEffect(.regular, in: Capsule())
        .padding(.horizontal, 21)
    }

    private func item(_ tab: Tab) -> some View {
        VStack(spacing: 3) {
            Image(systemName: tab.icon)
                .font(.system(size: 20, weight: .medium))
                .frame(height: 24)
            Text(tab.title)
                .font(.newsreader(13, relativeTo: .caption2))
                .lineLimit(1)
        }
        .foregroundStyle(.ink)
        .frame(maxWidth: .infinity)
        .padding(.vertical, 8)
        .background {
            if tab == selected { Capsule().fill(.ink.opacity(0.08)) }
        }
        .overlay {
            if tab == hint { TapHint(style: .ink, diameter: 56) }
        }
        .walkthroughSpot(tab.spot)
        .contentShape(Capsule())
        .onTapGesture {
            if tab == hint { onTap(tab) }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(tab == hint ? .isButton : [])
        .accessibilityAddTraits(tab == selected ? .isSelected : [])
    }
}

/// Where to tap: a ring that spreads and fades, again and again (still, with Reduce Motion).
private struct TapHint<Style: ShapeStyle>: View {
    let style: Style
    let diameter: CGFloat
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Group {
            if reduceMotion {
                Circle().stroke(style, lineWidth: 2).opacity(0.7)
            } else {
                Circle()
                    .stroke(style, lineWidth: 2)
                    .phaseAnimator([false, true]) { ring, spread in
                        ring
                            .scaleEffect(spread ? 1.3 : 0.8)
                            .opacity(spread ? 0 : 0.9)
                    } animation: { spread in
                        spread ? .easeOut(duration: 1.1) : nil
                    }
            }
        }
        .frame(width: diameter, height: diameter)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// One stop of the spotlight: what it shows (`WalkthroughSpot`), and its words.
private struct SpotlightStep {
    let spot: WalkthroughSpot
    let title: String
    /// Markdown, for an italic title.
    let line: LocalizedStringKey
    /// The button at the top right (Next, or Continue). Nil when what's in the spotlight is what to tap.
    var button: String?
}

/// Everything dimmed but one thing, ringed, with words beside it: above it when it's low on the
/// screen, below when it's high. The dim takes no taps; only the thing in the spotlight does (it
/// shows through the hole), or the button at the top right.
private struct Spotlight: View {
    /// What to show, in this view's coordinates.
    let hole: CGRect
    let step: SpotlightStep

    var body: some View {
        GeometryReader { proxy in
            let cut = hole.insetBy(dx: -12, dy: -10)
            let dim = SpotlightShape(hole: cut, radius: 14)
            let wordsBelow = cut.midY < proxy.size.height * 0.45
            ZStack(alignment: .topLeading) {
                dim
                    .fill(.black.opacity(0.8), style: FillStyle(eoFill: true))
                    .contentShape(dim, eoFill: true)
                    // Takes the taps, so only the hole's thing can be tapped.
                    .onTapGesture {}
                    .accessibilityHidden(true)
                RoundedRectangle(cornerRadius: 14)
                    .stroke(.white.opacity(0.9), lineWidth: 1.5)
                    .frame(width: cut.width, height: cut.height)
                    .offset(x: cut.minX, y: cut.minY)
                    .allowsHitTesting(false)
                VStack(alignment: .leading, spacing: 0) {
                    if wordsBelow {
                        Color.clear.frame(height: cut.maxY + 24)
                        words
                        Spacer(minLength: 0)
                    } else {
                        Spacer(minLength: 0)
                        words
                        Color.clear.frame(height: proxy.size.height - cut.minY + 24)
                    }
                }
                .padding(.horizontal, 24)
                .frame(width: proxy.size.width, height: proxy.size.height)
            }
        }
    }

    private var words: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(step.title)
                .font(.newsreader(28, weight: .medium, relativeTo: .title2))
            Text(step.line)
                .font(.wallText)
                .opacity(0.9)
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(.white)
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .contain)
    }
}

/// A rectangle with a rounded hole in it, filled even-odd so the hole stays clear.
private struct SpotlightShape: Shape {
    let hole: CGRect
    let radius: CGFloat

    func path(in rect: CGRect) -> Path {
        var path = Path(rect)
        path.addRoundedRect(in: hole, cornerSize: CGSize(width: radius, height: radius))
        return path
    }
}
