import SwiftUI

/// How works hang in View at scale: centered at eye level, 150 cm up, never lower than 60 cm off the
/// floor, beside a visitor 170 cm tall.
enum Hanging {
    static let visitorHeight: CGFloat = 170
    static let visitorWidth: CGFloat = 170 * 144 / 366
    static let eyeLevel: CGFloat = 150
    static let lowestBottom: CGFloat = 60

    /// How high the work's bottom edge hangs, in centimeters.
    static func bottom(of size: TombstoneLabel.Size) -> CGFloat {
        max(eyeLevel - CGFloat(size.heightCM) / 2, lowestBottom)
    }

    /// From the floor to the work's top edge, in centimeters.
    static func top(of size: TombstoneLabel.Size) -> CGFloat {
        bottom(of: size) + CGFloat(size.heightCM)
    }

    /// One scale for a screen of rows (Search, an artist's page), in points per centimeter: the
    /// tallest work (or the visitor) fits `wall` points of wall. Rows scroll sideways, so width is no
    /// limit. `typical` fits the work taller than nine in ten instead (Search's browse rows, where an
    /// installation 15 m high would make every painting a dot): a row with a taller work gets a
    /// taller wall, at the same scale.
    static func scale(for sizes: [TombstoneLabel.Size], wall: CGFloat = 210, typical: Bool = false) -> CGFloat {
        let tops = sizes.map(top(of:)).sorted()
        let fitted = typical ? tops.isEmpty ? 0 : tops[Int((Double(tops.count - 1) * 0.9).rounded())] : tops.last ?? 0
        return wall / max(fitted, visitorHeight)
    }
}

/// Search's works at true scale (docs/design/prototypes, group 2, "Scale"): a short wall with a floor,
/// every work hung at the screen's one scale, its title on the floor under it, scrolling sideways.
/// The visitor stands at the start (the screen's first row) or, `walks`, between works, walking
/// along as you scroll. Each work opens its page.
struct ScaleRow: View {
    struct Item: Identifiable {
        let work: CloudArtworkSummary
        let size: TombstoneLabel.Size
        var id: String { work.id }
    }

    let items: [Item]
    /// Points per centimeter, the same for every row on the screen.
    let scale: CGFloat
    var visitorAtStart = false
    var walks = false

    /// The work the visitor stands after, walking along as you scroll.
    @State private var current = 0

    private static let floorHeight: CGFloat = 52
    private static let labelWidth: CGFloat = 96

    var body: some View {
        let wall = wallHeight
        let gap = walks ? max(28, visitorWidth + 24) : 28
        let columns = items.map { max(width(of: $0), Self.labelWidth) }
        let starts = columns.indices.map { index in columns[..<index].reduce(0) { $0 + $1 + gap } }
        ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: gap) {
                if visitorAtStart && !walks {
                    visitor
                        .frame(height: wall, alignment: .bottom)
                }
                ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                    column(item, width: columns[index], wall: wall)
                }
            }
            .padding(.horizontal, 24)
            // Walking along, in the gap after the first work in view.
            .overlay(alignment: .topLeading) {
                if walks, items.indices.contains(current) {
                    visitor
                        .offset(x: 24 + starts[current] + width(of: items[current]) + (gap - visitorWidth) / 2,
                                y: wall - visitorHeight)
                        .animation(.easeInOut(duration: 0.4), value: current)
                        .allowsHitTesting(false)
                }
            }
        }
        .scrollIndicators(.hidden)
        // The visitor stands after the first work at least half in view.
        .onScrollGeometryChange(for: Int.self) { geometry in
            let offset = geometry.contentOffset.x + geometry.contentInsets.leading
            return columns.indices.first { 24 + starts[$0] + columns[$0] / 2 >= offset } ?? max(items.count - 1, 0)
        } action: { _, index in
            if walks, items.indices.contains(index) { current = index }
        }
        .background(alignment: .topLeading) { floor(at: wall) }
        .frame(height: wall + Self.floorHeight)
    }

    /// The work hung on its wall, the visitor beside it when they're there, and its title on the floor.
    private func column(_ item: Item, width: CGFloat, wall: CGFloat) -> some View {
        NavigationLink(value: SearchRoute.artwork(item.work)) {
            VStack(alignment: .leading, spacing: 10) {
                HungWork(source: .remote(item.work.imageURL), aspectRatio: item.size.aspectRatio, shadow: .small)
                    .frame(width: self.width(of: item), height: height(of: item))
                    .padding(.bottom, Hanging.bottom(of: item.size) * scale)
                    .frame(width: width, height: wall, alignment: .bottomLeading)
                Text(item.work.title)
                    .font(.newsreader(13, italic: true, relativeTo: .footnote))
                    .foregroundStyle(.ink)
                    .lineLimit(2)
                    .frame(width: width, alignment: .leading)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(item.work.byline.map { "\(item.work.title), \($0)" } ?? item.work.title)
    }

    private var visitor: some View {
        VisitorShape()
            .fill(.figure)
            .frame(width: visitorWidth, height: visitorHeight)
            .accessibilityHidden(true)
    }

    /// The floor, edge to edge, from the wall's foot down under the titles.
    private func floor(at wall: CGFloat) -> some View {
        VStack(spacing: 0) {
            Rectangle().fill(.floorLine).frame(height: 1.5)
            Rectangle().fill(.floor)
                .overlay {
                    Rectangle().fill(.floorDeep)
                        .mask(LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom))
                }
        }
        .frame(height: Self.floorHeight + 1.5)
        .offset(y: wall - 1.5)
    }

    private var visitorWidth: CGFloat { Hanging.visitorWidth * scale }
    private var visitorHeight: CGFloat { Hanging.visitorHeight * scale }
    private func width(of item: Item) -> CGFloat { CGFloat(item.size.widthCM) * scale }
    private func height(of item: Item) -> CGFloat { CGFloat(item.size.heightCM) * scale }

    /// The tallest thing on this wall, with a little room above.
    private var wallHeight: CGFloat {
        let tallest = items.map { Hanging.top(of: $0.size) }.max() ?? 0
        let visitor = visitorAtStart || walks ? Hanging.visitorHeight : 0
        return max(tallest, visitor) * scale + 12
    }
}
