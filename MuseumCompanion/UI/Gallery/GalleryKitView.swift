#if DEBUG
import SwiftUI
import UIKit

/// Every piece of the gallery language on one screen, for checking the redesign against the
/// prototypes (docs/design/prototypes/screens.html). Debug builds only: launch with
/// `-GalleryKit YES` (and `-GalleryKitTab 0…3` to open on a tab).
///
/// It sits in the app's own chrome, a tab bar and navigation bars, to check that they're in
/// Newsreader too.
struct GalleryKitView: View {
    @State private var tab = UserDefaults.standard.integer(forKey: "GalleryKitTab")
    @State private var query = ""

    var body: some View {
        TabView(selection: $tab) {
            Tab("Identify", systemImage: "viewfinder", value: 0) {
                NavigationStack { KitArtworkPage().navigationTitle("Gallery Kit") }
            }
            Tab("Activity", systemImage: "person.2", value: 1) {
                NavigationStack { KitWallsPage().navigationTitle("Wall Colors") }
            }
            Tab("Search", systemImage: "magnifyingglass", value: 2) {
                NavigationStack {
                    KitTypePage()
                        .navigationTitle("Type")
                        .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always),
                                    prompt: "Works, artists, museums or people")
                }
            }
            Tab("My Artroom", systemImage: "person.crop.circle", value: 3) {
                NavigationStack { KitPiecesPage().navigationTitle("Pieces") }
            }
        }
        .tabBarMinimizeBehavior(.never)
    }
}

// MARK: - Samples

private enum KitSample {
    static let milkmaid = TombstoneLabel(
        artist: "Johannes Vermeer", aboutArtist: "Dutch, 1632–1675", title: "The Milkmaid", date: "c. 1660",
        medium: "Oil on canvas", size: .init(heightCM: 45.5, widthCM: 41),
        museum: "Rijksmuseum", city: "Amsterdam", objectNumber: "SK-A-2344")
    static let nightWatch = TombstoneLabel(
        artist: "Rembrandt van Rijn", aboutArtist: "Dutch, 1606–1669", title: "The Night Watch", date: "1642",
        medium: "Oil on canvas", size: .init(heightCM: 379.5, widthCM: 453.5),
        museum: "Rijksmuseum", city: "Amsterdam", objectNumber: "SK-C-5")
    static let sunflowers = TombstoneLabel(
        artist: "Vincent van Gogh", aboutArtist: "Dutch, 1853–1890", title: "Sunflowers", date: "1889",
        medium: "Oil on canvas", size: .init(heightCM: 95, widthCM: 73), museum: "Van Gogh Museum", city: "Amsterdam")
    static let wheatfield = TombstoneLabel(
        artist: "Vincent van Gogh", title: "Wheatfield with Crows", date: "1890",
        size: .init(heightCM: 50.5, widthCM: 103))
    /// Read from a pack's free text, as the app will.
    static let fromPack = TombstoneLabel(
        title: "Self-Portrait", artist: "Vincent van Gogh",
        creatorInfo: "Vincent van Gogh (1853 - 1890), Paris, September-October 1887",
        details: "oil on cardboard, height 42 cm x width 34 cm", museum: "Rijksmuseum", city: "Amsterdam",
        objectNumber: "SK-A-3262")

    static let narration = "Vermeer gives a kitchen maid pouring milk the stillness of a saint. Up close, the crust of the bread is a scatter of small bright dots, his way of painting light on a rough surface."

    // Color fields standing in for the works (as in the prototypes), at each work's proportions.
    static let milkmaidImage = colorField([0x6B6450, 0xD8C27E, 0x36507A, 0x8E8068], size: milkmaid.size!)
    static let nightWatchImage = colorField([0x22180F, 0x5A3D1E, 0xC2934A, 0x3A2815], size: nightWatch.size!)
    static let sunflowersImage = colorField([0xA9781A, 0xF2C53D, 0x7D5112, 0xE1A52C], size: sunflowers.size!)
    static let wheatfieldImage = colorField([0x1F3A6B, 0x2B4E8A, 0xD2A83A, 0xB8902E], size: wheatfield.size!)

    /// The kit's `.cf` color field: bands of four colors, with the edge color glowing in.
    static func colorField(_ colors: [UInt32], size: TombstoneLabel.Size) -> UIImage {
        let pixels = CGSize(width: 600, height: 600 / size.aspectRatio)
        return UIGraphicsImageRenderer(size: pixels).image { context in
            let cg = context.cgContext
            let ui = colors.map { UIColor(Color.hex($0)) }
            let stops: [(CGFloat, UIColor)] = [(0, ui[0]), (0.05, ui[0]), (0.11, ui[1]), (0.49, ui[1]), (0.56, ui[2]),
                                               (0.65, ui[2]), (0.72, ui[3]), (0.92, ui[3]), (0.97, ui[0]), (1, ui[0])]
            let gradient = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB),
                                      colors: stops.map(\.1.cgColor) as CFArray, locations: stops.map(\.0))!
            cg.drawLinearGradient(gradient, start: .zero, end: CGPoint(x: 0, y: pixels.height), options: [])
            let edge = ui[0].cgColor
            cg.setStrokeColor(edge)
            for inset in stride(from: 0, to: 18, by: 2) {
                cg.setAlpha(0.5 - Double(inset) / 40)
                cg.stroke(CGRect(origin: .zero, size: pixels).insetBy(dx: CGFloat(inset) + 1, dy: CGFloat(inset) + 1), width: 2)
            }
        }
    }
}

// MARK: - Pages

/// The artwork page's spacing (BRIEF.md, fourth review): work, label 16 below, actions 20 below,
/// wall text 24 below.
private struct KitArtworkPage: View {
    @State private var isLiked = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                HungWork(source: .image(KitSample.milkmaidImage), aspectRatio: KitSample.milkmaid.size?.aspectRatio)
                    .padding(.top, 16)
                Tombstone(label: KitSample.milkmaid, collectedOn: .now, isLiked: isLiked,
                          openArtist: {}, openMuseum: {})
                    .padding(.top, 16)
                HStack(spacing: 26) {
                    LikeButton(isLiked: isLiked) { isLiked.toggle() }
                    Button {} label: {
                        Label("Add a note", systemImage: "square.and.pencil")
                    }
                    .buttonStyle(.inkText)
                }
                .padding(.top, 20)
                Text(KitSample.narration)
                    .font(.wallText)
                    .padding(.top, 24)

                SectionHeading("Labels")
                    .padding(.top, 32)
                Tombstone(label: KitSample.fromPack)
                    .padding(.top, 16)
                Tombstone(label: KitSample.nightWatch, form: .short, collectedOn: .now, isLiked: true)
                    .padding(.top, 20)
                Tombstone(label: KitSample.sunflowers, form: .short, isLiked: true)
                    .padding(.top, 20)
                TombstoneLine(label: KitSample.wheatfield)
                    .padding(.top, 20)
                Text("Collected line, earlier: \(CollectedLine.text(for: .now.addingTimeInterval(-4 * 86_400)))")
                    .font(.detail)
                    .foregroundStyle(.graphite)
                    .padding(.top, 20)
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 120)
        }
        .roomWall(.galleryWhite)
    }
}

/// Each wall color, with works hung on a center line and their short labels.
private struct KitWallsPage: View {
    var body: some View {
        ScrollView {
            VStack(spacing: 0) {
                ForEach(RoomWall.allCases) { wall in
                    VStack(alignment: .leading, spacing: 12) {
                        Text(wall.name).eyebrow()
                        HStack(alignment: .center, spacing: 18) {
                            HungWork(source: .image(KitSample.milkmaidImage), shadow: .small)
                                .frame(width: 70)
                            HungWork(source: .image(KitSample.sunflowersImage), shadow: .small)
                                .frame(width: 84)
                            HungWork(source: .image(KitSample.wheatfieldImage), shadow: .small)
                                .frame(width: 130)
                        }
                        .padding(.vertical, 8)
                        Tombstone(label: KitSample.milkmaid, form: .short, collectedOn: .now, isLiked: true)
                    }
                    .padding(.horizontal, 24)
                    .padding(.vertical, 24)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .roomWall(wall)
                }
            }
            .padding(.bottom, 100)
        }
        .roomWall(.galleryWhite)
    }
}

/// The type scale, and a check that Newsreader's medium and italic resolve.
private struct KitTypePage: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text("My Artroom").font(.wallTitle)
                Text("34 works collected since March").font(.wallText).foregroundStyle(.graphite)
                Text("The Milkmaid").font(.workTitle)
                Text(KitSample.narration).font(.wallText)
                Text("Body: Download museums before your visit.").font(.galleryBody)
                Text("Headline: Rijksmuseum").font(.galleryHeadline)
                Text("Artist: Johannes Vermeer").font(.labelArtist)
                Text("Detail: 1632–1675 · 45.5 × 41 cm · 0123456789").font(.detail).foregroundStyle(.graphite)
                Text("Top 5").eyebrow()
                Text("Default font, no modifier: Ready for your visit")
                HStack(spacing: 16) {
                    Text("Regular").font(.newsreader(20))
                    Text("Medium").font(.newsreader(20, weight: .medium))
                    Text("Italic").font(.newsreader(20, italic: true))
                    Text("Medium italic").font(.newsreader(20, weight: .medium, italic: true))
                }
                HStack(spacing: 16) {
                    Text("Optical size").font(.newsreader(9))
                    Text("Optical size").font(.newsreader(40))
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 120)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .roomWall(.galleryWhite)
    }
}

/// The smaller pieces: headings, the visitor, states, buttons, the confirmation sheet, colors.
private struct KitPiecesPage: View {
    @State private var isConfirming = false
    @State private var collectsAtMuseums = true

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                SectionHeading(title: "Top 5") { ViewAtScaleButton {} }
                    .padding(.top, 16)
                HStack(spacing: 16) {
                    VisitorAvatar(size: 40)
                    VisitorAvatar(size: 64)
                    VisitorAvatar(size: 112)
                    Spacer()
                    VisitorShape().fill(.figure).frame(width: 144 / 366 * 112, height: 112)
                }
                .padding(.top, 16)

                SectionHeading("Empty room").padding(.top, 32)
                EmptyRoom(title: "No liked works yet.", message: "Tap Like on a work to hang it here.") {
                    Button("Find Works") {}
                }
                .padding(.top, 16)

                SectionHeading("Loading and errors").padding(.top, 32)
                LoadingMessage().padding(.top, 20)
                ErrorMessage(title: "Couldn't load art.", message: "Check your connection and try again.") {}
                    .padding(.top, 24)
                HStack(spacing: 20) {
                    ProgressRing(progress: 0.37)
                    Text("37%").font(.detail).foregroundStyle(.ink)
                    GallerySpinner()
                    Text("Installing…").font(.detail).foregroundStyle(.graphite)
                }
                .padding(.top, 24)

                SectionHeading("Buttons").padding(.top, 32)
                Toggle("Collect at Museums", isOn: $collectsAtMuseums)
                    .toggleStyle(.gallery)
                    .padding(.top, 12)
                Toggle("Play Narration Automatically", isOn: .constant(false))
                    .toggleStyle(.gallery)
                    .padding(.top, 12)
                HStack(spacing: 26) {
                    Button("Follow") {}
                    Button("Try Again") {}
                    Button("Disabled") {}.disabled(true)
                }
                .buttonStyle(.inkText)
                .padding(.top, 16)
                Button("Sign Out…") { isConfirming = true }
                    .buttonStyle(.inkFill)
                    .padding(.top, 20)

                SectionHeading("Colors").padding(.top, 32)
                swatches.padding(.top, 12)
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 120)
        }
        .roomWall(.galleryWhite)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) { Button("Done") {} }
        }
        .confirmSheet(isPresented: $isConfirming, title: "Sign out?",
                      message: "Your Artroom stays on your account. Your Visits stay on this iPhone for when you sign back in.",
                      actionTitle: "Sign Out") {}
    }

    private var swatches: some View {
        let tokens: [(String, GalleryColor)] = [
            ("wall", .wall), ("ink", .ink), ("graphite", .graphite), ("hairline", .hairline),
            ("floor", .floor), ("figure", .figure), ("red dot", .redDot),
        ]
        return HStack(spacing: 8) {
            ForEach(tokens, id: \.0) { name, color in
                VStack(spacing: 4) {
                    Rectangle().fill(color).frame(height: 36)
                        .overlay { Rectangle().stroke(.hairline) }
                    Text(name).font(.newsreader(10)).foregroundStyle(.graphite).lineLimit(1)
                }
            }
        }
    }
}

#Preview {
    GalleryKitView()
        .font(.galleryBody)
        .onAppear(perform: GalleryAppearance.apply)
}
#endif
