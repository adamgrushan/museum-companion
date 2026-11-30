import SwiftUI
import UIKit.UIGestureRecognizerSubclass

extension View {
    /// Press and hold the work for View at scale (docs/design/prototypes, group 1, "Long-press the
    /// art"): a ring fills under the finger, then the work settles from here to its true size beside
    /// the visitor. Nothing happens for a work whose size isn't known.
    func opensViewAtScale(_ work: ScaleWork?) -> some View {
        modifier(ViewAtScaleOnPress(work: work))
    }
}

private struct ViewAtScaleOnPress: ViewModifier {
    let work: ScaleWork?

    @State private var isPressing = false
    @State private var location: CGPoint = .zero
    @State private var frame: CGRect = .zero
    @State private var isPresented = false

    func body(content: Content) -> some View {
        if let work {
            content
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { frame = $0 }
                .overlay(alignment: .topLeading) {
                    if isPressing {
                        PressRing()
                            .position(location)
                            .allowsHitTesting(false)
                    }
                }
                .onLongPressGesture(minimumDuration: 0.6, maximumDistance: 12) {
                    isPressing = false
                    setPresented(true)
                } onPressingChanged: { pressing in
                    isPressing = pressing
                }
                // Where the finger came down, for the ring. Not a SwiftUI drag: one from the first
                // touch took it from the scroll view, so a swipe that started on the work never
                // scrolled the page (most of the screen, for a tall work).
                .gesture(TouchDown { location = $0 })
                .accessibilityAction(named: "View at scale") { setPresented(true) }
                .fullScreenCover(isPresented: $isPresented) {
                    ScaleView(works: [work], from: frame) { setPresented(false) }
                        .presentationBackground(.clear)
                }
        } else {
            content
        }
    }

    /// Without the system's slide: the view animates itself.
    private func setPresented(_ presented: Bool) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { isPresented = presented }
    }
}

/// Notes where a finger comes down, then steps aside: it never recognizes, so it takes nothing from
/// the scroll view, the press or the tap.
private struct TouchDown: UIGestureRecognizerRepresentable {
    let action: (CGPoint) -> Void

    func makeUIGestureRecognizer(context: Context) -> Recognizer {
        let recognizer = Recognizer()
        recognizer.cancelsTouchesInView = false
        updateUIGestureRecognizer(recognizer, context: context)
        return recognizer
    }

    func updateUIGestureRecognizer(_ recognizer: Recognizer, context: Context) {
        let converter = context.converter
        recognizer.onTouchDown = { [action] in action(converter.localLocation) }
    }

    final class Recognizer: UIGestureRecognizer {
        var onTouchDown: (() -> Void)?

        override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
            onTouchDown?()
            state = .failed
        }
    }
}

/// The ring that fills under the finger while it presses.
private struct PressRing: View {
    @State private var progress: CGFloat = 0

    var body: some View {
        ZStack {
            Circle().fill(.wall.opacity(0.55))
            Circle().stroke(.hairline, lineWidth: 3)
            Circle()
                .trim(from: 0, to: progress)
                .stroke(.ink, style: StrokeStyle(lineWidth: 3, lineCap: .round))
                .rotationEffect(.degrees(-90))
        }
        .frame(width: 52, height: 52)
        .onAppear {
            withAnimation(.linear(duration: 0.6)) { progress = 1 }
        }
    }
}

/// Where a room section's works are on screen, by artwork ID, for View at scale: its wall of works
/// settles from there and goes back there. While the wall is up, the section's own copies of those
/// works step aside, so none is on screen twice. One per section (`viewAtScaleSection()`), shared
/// by the section's `ViewAtScaleLink` and its works (`RoomWork`).
@Observable final class ScaleSection {
    /// Each work's frame in screen coordinates, kept up to date without redrawing anything.
    @ObservationIgnored var frames: [String: CGRect] = [:]
    /// The works on View at scale's wall right now.
    var lifted: Set<String> = []
}

extension View {
    /// A room section whose works fly to View at scale's wall and back (`ScaleSection`). Put it on
    /// the view that holds both the section's `ViewAtScaleLink` and its works.
    func viewAtScaleSection() -> some View {
        modifier(ViewAtScaleSectionScope())
    }
}

private struct ViewAtScaleSectionScope: ViewModifier {
    @State private var section = ScaleSection()

    func body(content: Content) -> some View {
        content.environment(section)
    }
}

/// "View at scale" across from a room's section heading (or, `iconOnly`, at the top right of the
/// full Collection and Liked pages): that section's works on one wall at true scale.
struct ViewAtScaleLink: View {
    /// The section's name, at the top of the view.
    let title: String
    let items: [SavedArtwork]
    let catalog: ArtworkCatalog
    /// When each collected work was collected, for the labels' red dots.
    var collected: [String: Date] = [:]
    var iconOnly = false

    @Environment(ScaleSection.self) private var section: ScaleSection?
    @State private var isPresented = false

    var body: some View {
        Group {
            if iconOnly {
                Button { setPresented(true) } label: {
                    ScaleIcon().frame(width: 22, height: 22)
                }
                .accessibilityLabel("View at scale")
            } else {
                ViewAtScaleButton { setPresented(true) }
            }
        }
        .fullScreenCover(isPresented: $isPresented) {
            ViewAtScaleWall(title: title, items: items, catalog: catalog, collected: collected, section: section) {
                setPresented(false)
            }
            .presentationBackground(.clear)
        }
    }

    /// Without the system's slide: the view animates itself. Closing, the section's works come back
    /// as the wall's copies land on them.
    private func setPresented(_ presented: Bool) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) {
            isPresented = presented
            if !presented { section?.lifted = [] }
        }
    }
}

/// A room section's works at true scale: each one's size from its museum's download, from what was
/// saved with it, or else from Search's details. Works whose size isn't known stay off the wall.
/// Each work on screen in the section flies from its place there to the wall, and back on Close.
private struct ViewAtScaleWall: View {
    let title: String
    let items: [SavedArtwork]
    let catalog: ArtworkCatalog
    let collected: [String: Date]
    let section: ScaleSection?
    let onClose: () -> Void

    @Environment(CloudSearch.self) private var search: CloudSearch?
    @State private var works: [ScaleWork]?
    /// Measuring is taking a while (looking sizes up in Search): say so.
    @State private var isSlow = false

    var body: some View {
        // Measuring usually takes a moment: nothing shows until then, so the works fly from the room.
        ZStack {
            if let works, !works.isEmpty {
                ScaleView(title: title, works: works, fromRoom: section?.frames ?? [:], onClose: onClose)
            } else if works != nil || isSlow {
                VStack(spacing: 16) {
                    if works == nil {
                        LoadingMessage(text: "Measuring the wall…")
                    } else {
                        ErrorMessage(title: "No sizes yet", message: "None of these works has a known size.")
                    }
                    Button("Close", action: onClose)
                        .buttonStyle(.inkText)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background { Rectangle().fill(.wall).ignoresSafeArea() }
            }
        }
        .task { await measure() }
        .task {
            try? await Task.sleep(for: .milliseconds(300))
            isSlow = true
        }
    }

    private func measure() async {
        guard works == nil else { return }
        let sizes = await ScaleWork.sizes(of: items, catalog: catalog, search: search)
        let works = items.compactMap { item in
            sizes[item.artworkID].map { ScaleWork(item, size: $0, catalog: catalog, collectedOn: collected[item.artworkID]) }
        }
        self.works = works
        // The wall's copies take their places: the room's step aside in the same moment.
        if let section {
            section.lifted = Set(works.map(\.id).filter { section.frames[$0] != nil })
        }
    }
}

extension ScaleWork {
    /// Each work's size, by artwork ID: from its museum's download (with the size corrections), from
    /// what was saved with it, or else from Search's details, a few at a time. Works whose size isn't
    /// known are left out.
    @MainActor
    static func sizes(of items: [SavedArtwork], catalog: ArtworkCatalog,
                      search: CloudSearch?) async -> [String: TombstoneLabel.Size] {
        var sizes: [String: TombstoneLabel.Size] = [:]
        var missing: [String] = []
        for item in items where sizes[item.artworkID] == nil {
            if let size = TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)).size ?? item.size {
                sizes[item.artworkID] = size
            } else if !missing.contains(item.artworkID) {
                missing.append(item.artworkID)
            }
        }
        guard let search, !missing.isEmpty else { return sizes }
        await withTaskGroup(of: (String, TombstoneLabel.Size?).self) { group in
            var next = missing.makeIterator()
            func add() {
                guard let id = next.next() else { return }
                group.addTask {
                    let details = try? await search.details(for: id)
                    return (id, TombstoneLabel.readDetails(details?.details).size)
                }
            }
            for _ in 0..<6 { add() }
            for await (id, size) in group {
                if let size { sizes[id] = size }
                add()
            }
        }
        return sizes
    }

    /// A saved work hung at `size`: from its museum's download while it's installed, else from its
    /// saved image. `id` tells apart the same work twice on one wall (Activity).
    @MainActor
    init(_ item: SavedArtwork, id: String? = nil, size: TombstoneLabel.Size, catalog: ArtworkCatalog,
         collectedOn: Date? = nil, note: Text? = nil, noteDetail: String? = nil) {
        let artwork = catalog.artwork(withID: item.artworkID)
        var label = TombstoneLabel(item, artwork: artwork, city: catalog.city(of: artwork))
        label.size = size
        let source: HungWork.Source = artwork.map { .artwork($0) }
            ?? .remote(item.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: ArtworkImageSource.screenPixels) })
        self.init(id: id ?? item.artworkID, label: label, size: size, source: source, artworkID: item.artworkID,
                  collectedOn: collectedOn, note: note, noteDetail: noteDetail)
    }
}
