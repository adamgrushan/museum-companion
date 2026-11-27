import SwiftUI

/// Wall Color (docs/design/prototypes, group 3): the six walls, each a small wall hung with your
/// No. 1 so they compare like with like. Picking one repaints the room behind the sheet; Done keeps
/// it, Close puts the old one back.
struct WallColorSheet: View {
    /// The wall being tried, painted behind the sheet.
    @Binding var choice: RoomWall
    /// The work on every sample wall: your No. 1, else your newest collected or liked work.
    let sample: SavedArtwork?
    let catalog: ArtworkCatalog
    let onDone: () -> Void
    let onClose: () -> Void

    private let columns = [GridItem(.flexible(), spacing: 16, alignment: .top),
                           GridItem(.flexible(), spacing: 16, alignment: .top)]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    Text("Your whole Artroom hangs on this color. Visitors see it too.")
                        .font(.newsreader(15, relativeTo: .subheadline))
                        .foregroundStyle(.graphite)
                    LazyVGrid(columns: columns, spacing: 20) {
                        ForEach(RoomWall.allCases) { wall in
                            swatch(wall)
                        }
                    }
                    .padding(.top, 20)
                }
                .padding(.horizontal, 24)
                .padding(.top, 2)
                .padding(.bottom, 24)
            }
            .navigationTitle("Wall Color")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close", systemImage: "xmark", action: onClose)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done", systemImage: "checkmark", action: onDone)
                }
            }
            .roomWall(.galleryWhite)
        }
    }

    private func swatch(_ wall: RoomWall) -> some View {
        let isOn = wall == choice
        return Button {
            withAnimation(.easeInOut(duration: 0.25)) { choice = wall }
        } label: {
            VStack(alignment: .leading, spacing: 2) {
                SampleWall(wall: wall, sample: sample, catalog: catalog)
                    .frame(height: 92)
                    // The chosen one is outlined in ink, a little way out from the wall.
                    .overlay {
                        if isOn {
                            Rectangle().stroke(.ink, lineWidth: 2).padding(-4)
                        }
                    }
                    .padding(.bottom, 8)
                HStack(spacing: 6) {
                    Text(wall.name)
                        .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                    if isOn {
                        Image(systemName: "checkmark")
                            .font(.system(size: 13, weight: .semibold))
                    }
                }
                Text(wall.note)
                    .font(.detail)
                    .foregroundStyle(.graphite)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(wall.name), \(wall.note)")
        .accessibilityAddTraits(isOn ? [.isButton, .isSelected] : .isButton)
    }
}

/// A small wall in one of the six colors, with the sample work hung in the middle.
private struct SampleWall: View {
    let wall: RoomWall
    let sample: SavedArtwork?
    let catalog: ArtworkCatalog

    @Environment(\.systemColorScheme) private var systemColorScheme
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        ZStack {
            Rectangle().fill(.wall)
            if let sample {
                RoomWork(item: sample, catalog: catalog, size: .area(44 * 49, maxHeight: 64))
            } else {
                // The Milkmaid's colors, until there's a work of your own to hang.
                ColorField(colors: [0x6B6450, 0xD8C27E, 0x36507A, 0x8E8068])
                    .frame(width: 44, height: 44 * 45.5 / 41)
            }
        }
        .overlay { Rectangle().strokeBorder(.hairline, lineWidth: 1) }
        .environment(\.roomWall, wall)
        .environment(\.colorScheme, wall.fixedColorScheme ?? systemColorScheme ?? colorScheme)
    }
}
