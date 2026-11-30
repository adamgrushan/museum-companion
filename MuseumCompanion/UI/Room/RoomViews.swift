import SwiftUI

// The pieces of an Artroom, yours or anyone's (docs/design/prototypes, group 3): the header, the
// Top 5 hung in one line on a wall you scroll sideways, the Collection and Liked sections, each
// with a heading and one line saying how a work gets there while it's empty.

/// A saved artwork on the wall: its pack image while its museum is downloaded, else the image
/// saved with it. In a section with View at scale (`ScaleSection`), it notes where it is and steps
/// aside while its copy is on the wall.
struct RoomWork: View {
    let item: SavedArtwork
    let catalog: ArtworkCatalog
    var size: HungWork.Size = .fill
    var shadow: HungWork.Shadow = .small

    @Environment(ScaleSection.self) private var section: ScaleSection?

    var body: some View {
        HungWork(source: source, aspectRatio: TombstoneLabel(item, artwork: artwork).size?.aspectRatio,
                 shadow: shadow, size: size)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { [item, section] frame in
                section?.frames[item.artworkID] = frame
            }
            .opacity(section?.lifted.contains(item.artworkID) == true ? 0 : 1)
    }

    private var artwork: Artwork? { catalog.artwork(withID: item.artworkID) }

    private var source: HungWork.Source {
        if let artwork { return .artwork(artwork, remoteWidth: 600) }
        return .remote(item.imageURL.flatMap { MuseumImageURL.image(from: $0, pixels: 600) })
    }
}

/// The top of a room: the photo, "@samr" and a line of context, with an action at the end (Follow).
struct RoomHeader<Avatar: View, Trailing: View>: View {
    let username: String
    var context: String?
    @ViewBuilder var avatar: () -> Avatar
    @ViewBuilder var trailing: () -> Trailing

    var body: some View {
        HStack(spacing: 14) {
            avatar()
                .frame(width: 56, height: 56)
            VStack(alignment: .leading, spacing: 2) {
                if !username.isEmpty {
                    Text(verbatim: "@\(username)")
                        .font(.newsreader(19, weight: .medium, relativeTo: .title3))
                }
                if let context {
                    Text(context)
                        .font(.newsreader(15, relativeTo: .subheadline))
                        .foregroundStyle(.graphite)
                }
            }
            Spacer(minLength: 0)
            trailing()
        }
    }
}

/// A section heading in a room, with its mark ("COLLECTION ●", "LIKED ★") and an action across from it.
struct RoomHeading<Mark: View, Trailing: View>: View {
    let title: String
    @ViewBuilder var mark: () -> Mark
    @ViewBuilder var trailing: () -> Trailing

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            HStack(spacing: 8) {
                Text(title).eyebrow()
                mark()
            }
            Spacer(minLength: 0)
            trailing()
                .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                .buttonStyle(.inkText)
        }
        .frame(minHeight: 22)
    }
}

extension RoomHeading where Trailing == EmptyView {
    init(title: String, @ViewBuilder mark: @escaping () -> Mark) {
        self.init(title: title, mark: mark) { EmptyView() }
    }
}

/// One graphite line in an empty section: how a work gets there.
struct RoomEmptyLine: View {
    let text: String

    var body: some View {
        Text(text)
            .font(.newsreader(15, relativeTo: .subheadline))
            .foregroundStyle(.graphite)
            .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// The Top 5, hung in one line at true proportions on a wall you scroll sideways: every work with
/// the same weight on one center line, "No. 1" to "No. 5" under each. Empty slots are dashed
/// outlines with their nails.
struct TopFiveWall<Route: Hashable, Menu: View>: View {
    let slots: [SavedArtwork?]
    let catalog: ArtworkCatalog
    /// Where a work opens.
    let route: (SavedArtwork) -> Route
    /// Choosing a work for an empty slot, or replacing one (your own room only).
    var choose: ((Int) -> Void)?
    /// Editing (your own room): Replace and Remove under each work.
    var isEditing = false
    var remove: ((Int) -> Void)?
    /// What a long-press on a work offers (your own room: Replace, Remove from Top 5).
    @ViewBuilder var menu: (Int) -> Menu

    /// About as much wall as the prototype's works take, and the height of the center line's band.
    private static var area: CGFloat { 42_000 }
    private static var band: CGFloat { 235 }

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(alignment: .top, spacing: 40) {
                ForEach(slots.indices, id: \.self) { slot in
                    VStack(alignment: .leading, spacing: 16) {
                        hook(for: slot)
                            .frame(height: Self.band)
                        label(for: slot)
                    }
                }
            }
            .padding(.horizontal, 24)
        }
        .scrollClipDisabled()
    }

    @ViewBuilder private func hook(for slot: Int) -> some View {
        if let item = slots[slot] {
            NavigationLink(value: route(item)) {
                RoomWork(item: item, catalog: catalog, size: .area(Self.area, maxHeight: Self.band))
            }
            .buttonStyle(.plain)
            .contextMenu { menu(slot) }
            .accessibilityLabel("Number \(slot + 1): \(item.title)")
        } else {
            Button { choose?(slot) } label: {
                EmptySlot(width: 168, height: 205)
            }
            .buttonStyle(.plain)
            .disabled(choose == nil)
            .accessibilityLabel(choose == nil ? "Empty" : "Choose number \(slot + 1) of your Top 5")
        }
    }

    @ViewBuilder private func label(for slot: Int) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            Text("No. \(slot + 1)")
                .font(.newsreader(12, weight: .medium, relativeTo: .caption))
                .tracking(0.6)
                .monospacedDigit()
                .foregroundStyle(slots[slot] == nil ? AnyShapeStyle(.graphite) : AnyShapeStyle(.ink))
            if let item = slots[slot] {
                let label = TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID))
                Text(item.title)
                    .font(.newsreader(15, italic: true, relativeTo: .subheadline))
                    .foregroundStyle(.ink)
                if let artist = label.artist {
                    Text(artist)
                        .font(.detail)
                        .foregroundStyle(.graphite)
                }
                if isEditing {
                    HStack(spacing: 16) {
                        Button("Replace") { choose?(slot) }
                        Button("Remove") { remove?(slot) }
                    }
                    .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                    .buttonStyle(.inkText)
                    .padding(.top, 8)
                }
            }
        }
        .frame(width: labelWidth(for: slot), alignment: .leading)
    }

    /// The label is as wide as the work above it.
    private func labelWidth(for slot: Int) -> CGFloat {
        guard let item = slots[slot] else { return 168 }
        let ratio = TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)).size?.aspectRatio ?? 0.8
        return min((Self.area / ratio).squareRoot(), Self.band) * ratio
    }
}

/// Where a work will hang: a dashed outline, and the nail above it.
struct EmptySlot: View {
    let width: CGFloat
    let height: CGFloat

    var body: some View {
        Rectangle()
            .strokeBorder(.graphite, style: StrokeStyle(lineWidth: 1.2, dash: [4, 5]))
            .frame(width: width, height: height)
            .overlay(alignment: .top) {
                Circle().fill(.graphite).frame(width: 5, height: 5).offset(y: -12)
            }
            .contentShape(Rectangle())
    }
}

/// A new room's Top 5: five small outlines with their nails, "No. 1" to "No. 5" under them.
struct EmptyTopFive: View {
    let choose: ((Int) -> Void)?

    private let shapes: [CGSize] = [.init(width: 50, height: 62), .init(width: 64, height: 50), .init(width: 46, height: 60),
                                    .init(width: 64, height: 50), .init(width: 50, height: 62)]

    var body: some View {
        HStack(alignment: .top) {
            ForEach(shapes.indices, id: \.self) { slot in
                Button { choose?(slot) } label: {
                    VStack(alignment: .leading, spacing: 16) {
                        EmptySlot(width: shapes[slot].width, height: shapes[slot].height)
                            .frame(height: 66)
                        Text("No. \(slot + 1)")
                            .font(.newsreader(12, weight: .medium, relativeTo: .caption))
                            .tracking(0.6)
                            .foregroundStyle(.graphite)
                    }
                }
                .buttonStyle(.plain)
                .disabled(choose == nil)
                .accessibilityLabel("Choose number \(slot + 1) of your Top 5")
                if slot < shapes.count - 1 { Spacer(minLength: 0) }
            }
        }
    }
}

/// Works hung on one center line, all the same height, scrolling sideways when there are more
/// than fit: the start of Liked in a room.
struct CenterLineRow<Route: Hashable>: View {
    let items: [SavedArtwork]
    let catalog: ArtworkCatalog
    var height: CGFloat = 118
    let route: (SavedArtwork) -> Route

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(alignment: .center, spacing: 12) {
                ForEach(items, id: \.artworkID) { item in
                    NavigationLink(value: route(item)) {
                        RoomWork(item: item, catalog: catalog, size: .height(height))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(item.title)
                }
            }
            .padding(.horizontal, 24)
        }
        .scrollClipDisabled()
    }
}

/// "All 12 liked works →": a text button to a section's full page.
struct RoomMoreLink<Route: Hashable>: View {
    let title: String
    let route: Route

    var body: some View {
        NavigationLink(value: route) {
            HStack(spacing: 6) {
                Text(title)
                Image(systemName: "chevron.right")
                    .font(.system(size: 12, weight: .semibold))
            }
        }
        .buttonStyle(.inkText)
    }
}

/// A salon hang: works in rows that fill the width, every work at its true proportions, the
/// rows' heights following from that. Newest first. Tap a work for its page.
struct SalonHang<Route: Hashable>: View {
    let items: [SavedArtwork]
    let catalog: ArtworkCatalog
    let route: (SavedArtwork) -> Route

    var body: some View {
        SalonLayout(spacing: 8, rowHeight: 112) {
            ForEach(items, id: \.artworkID) { item in
                NavigationLink(value: route(item)) {
                    RoomWork(item: item, catalog: catalog)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(item.title)
                .layoutValue(key: WorkAspectRatio.self,
                             value: TombstoneLabel(item, artwork: catalog.artwork(withID: item.artworkID)).size?.aspectRatio ?? 0.8)
            }
        }
    }
}

/// A work's width over height, for `SalonLayout`.
private struct WorkAspectRatio: LayoutValueKey {
    static let defaultValue: CGFloat = 0.8
}

/// Rows of works, each row scaled so it exactly fills the width (the last row keeps `rowHeight`).
private struct SalonLayout: Layout {
    var spacing: CGFloat
    var rowHeight: CGFloat

    private struct Row {
        var indices: [Int] = []
        var height: CGFloat = 0
    }

    private func rows(width: CGFloat, subviews: Subviews) -> [Row] {
        var rows: [Row] = []
        var row = Row()
        var aspects: CGFloat = 0
        for index in subviews.indices {
            let aspect = max(subviews[index][WorkAspectRatio.self], 0.1)
            row.indices.append(index)
            aspects += aspect
            let gaps = spacing * CGFloat(row.indices.count - 1)
            if aspects * rowHeight + gaps >= width {
                row.height = (width - gaps) / aspects
                rows.append(row)
                row = Row()
                aspects = 0
            }
        }
        if !row.indices.isEmpty {
            let gaps = spacing * CGFloat(row.indices.count - 1)
            row.height = min(rowHeight, (width - gaps) / aspects)
            rows.append(row)
        }
        return rows
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? 342
        let rows = rows(width: width, subviews: subviews)
        let height = rows.reduce(0) { $0 + $1.height } + spacing * CGFloat(max(rows.count - 1, 0))
        return CGSize(width: width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var y = bounds.minY
        for row in rows(width: bounds.width, subviews: subviews) {
            var x = bounds.minX
            for index in row.indices {
                let width = row.height * max(subviews[index][WorkAspectRatio.self], 0.1)
                subviews[index].place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(width: width, height: row.height))
                x += width + spacing
            }
            y += row.height + spacing
        }
    }
}

/// A room's Collection: the heading with its red dot (once: every work here is collected), the works
/// hung salon style (the newest dozen) and a link to all of them. No line on what it holds: the
/// walkthrough after signing up (`CollectingStepView`) teaches it.
struct CollectionSection<Route: Hashable>: View {
    let works: [SavedArtwork]
    let catalog: ArtworkCatalog
    let route: (SavedArtwork) -> Route
    let allRoute: Route
    let emptyLine: String
    /// When each work was collected, for the labels at scale.
    var collected: [String: Date] = [:]

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            RoomHeading(title: "Collection") { RedDot() } trailing: {
                if !works.isEmpty {
                    ViewAtScaleLink(title: "Collection", items: works, catalog: catalog, collected: collected)
                }
            }
            if works.isEmpty {
                RoomEmptyLine(text: emptyLine)
                    .padding(.top, 12)
            } else {
                SalonHang(items: Array(works.prefix(12)), catalog: catalog, route: route)
                    .padding(.top, 16)
                RoomMoreLink(title: works.count == 1 ? "1 work" : "All \(works.count) works", route: allRoute)
                    .padding(.top, 22)
            }
        }
        .padding(.horizontal, 24)
        .padding(.top, 32)
        .viewAtScaleSection()
    }
}
