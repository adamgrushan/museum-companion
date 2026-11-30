#if DEBUG
import SwiftUI
import UIKit

/// Debug-only ways in, for checking the redesigned screens without an account or a camera:
///
/// - `-GallerySkipSignIn YES`: the app's tabs while signed out (Search, My Artroom on this iPhone).
/// - `-GalleryFakeSignUp YES`: Create Account all the way through without making an account. It
///   opens on Welcome every launch, even when signed in; any username is available, the email and
///   password can be anything or left blank, and any 6-digit code confirms; then How collecting
///   works, the location step (every time, even where iOS has already asked), the gesture steps
///   and the tabs. Nothing is sent to Supabase. To see
///   iOS's own location alert, first run
///   `xcrun simctl privacy booted reset location com.adamgrushan.MuseumCompanion`.
/// - `-GalleryFakeCamera YES`: Identify acts as if the camera opened (black, with its controls),
///   for the Simulator, which has none. The shutter's photo fails, so it says "Not recognized".
/// - `-GalleryScreen <name>`: one screen with sample data, in the app's tab bar. Names:
///   `identify-result`, `saved`, `search`, `museum` (the Orangerie's page; download it first),
///   `activity` (likes and collects of the downloaded museums' works), `scale` (My Artroom with a
///   sample room, never sent to the account: the downloaded museums' first five works with sizes
///   in the Top 5 and the next six Liked, each with View at scale), `onboarding` (the gesture steps),
///   `collecting` (How collecting works, the walkthrough after signing up).
enum GalleryDebug {
    static var skipsSignIn: Bool { UserDefaults.standard.bool(forKey: "GallerySkipSignIn") }
    static var fakesSignUp: Bool { UserDefaults.standard.bool(forKey: "GalleryFakeSignUp") }
    /// Sample Activity: collects and likes by three people, from the downloaded museums' works.
    @MainActor static func sampleActivity(from catalog: ArtworkCatalog) -> [LikedArtwork] {
        let works = catalog.artworks.prefix(6).map(SavedArtwork.init)
        guard works.count >= 6 else { return [] }
        let people = ["jonas", "maya", "priya"].map { PersonSummary(id: UUID(), username: $0, photoPath: nil) }
        let now = Date.now
        let encoder = JSONEncoder(), decoder = JSONDecoder()
        encoder.dateEncodingStrategy = .iso8601
        decoder.dateDecodingStrategy = .iso8601
        func entry(_ person: Int, _ kind: LikedArtwork.Kind, _ work: Int, hoursAgo: Double) -> LikedArtwork? {
            let date = now.addingTimeInterval(-hoursAgo * 3600)
            let json = """
            {"id": "\(people[person].id)", "username": "\(people[person].username)", "kind": "\(kind.rawValue)",
             "entry": \(String(decoding: try! encoder.encode(Favorite(artwork: works[work], date: date)), as: UTF8.self)),
             "happened_at": "\(date.ISO8601Format())"}
            """
            return (try? decoder.decode(LikedArtwork.Row.self, from: Data(json.utf8))).flatMap(LikedArtwork.init)
        }
        return [entry(0, .collect, 0, hoursAgo: 1), entry(1, .like, 1, hoursAgo: 2), entry(1, .like, 2, hoursAgo: 2.5),
                entry(1, .like, 3, hoursAgo: 3), entry(2, .collect, 4, hoursAgo: 26), entry(2, .collect, 5, hoursAgo: 27)]
            .compactMap { $0 }
    }

    static var screen: String? {
        UserDefaults.standard.string(forKey: "GalleryScreen").flatMap { $0.isEmpty ? nil : $0 }
    }
}

/// The screen `-GalleryScreen` names, with sample data, in the app's tab bar.
struct GallerySampleScreen: View {
    let model: AppModel
    let name: String

    var body: some View {
        if name == "onboarding" {
            GestureStepsView {}
        } else if name == "collecting" {
            CollectingStepView(username: "demo") {}
        } else {
            sampleTabs
        }
    }

    private var sampleTabs: some View {
        TabView(selection: .constant(name == "saved" || name == "scale" ? 3 : name == "search" || name == "museum" ? 2 : name == "activity" ? 1 : 0)) {
            Tab("Identify", systemImage: "viewfinder", value: 0) {
                if name == "identify-result" { identifyResult }
            }
            Tab("Activity", systemImage: "person.2", value: 1) {
                if name == "activity" {
                    // Once the downloaded museums' works are in, for the sample's images.
                    if model.catalog.artworks.isEmpty {
                        LoadingMessage()
                            .task { await model.start() }
                    } else {
                        ActivityView(following: model.following, account: model.account, catalog: model.catalog,
                                     myMuseum: model.myMuseum, onFindPeople: {})
                    }
                }
            }
            Tab("Search", systemImage: "magnifyingglass", value: 2) {
                if name == "museum" {
                    NavigationStack {
                        MuseumDetailView(library: model.library, museumID: "musee-de-l-orangerie")
                    }
                } else if name == "search" {
                    SearchView(search: model.search, library: model.library, myMuseum: model.myMuseum,
                               account: model.account, following: model.following, catalog: model.catalog,
                               history: model.history)
                }
            }
            Tab("My Artroom", systemImage: "person.crop.circle", value: 3) {
                if name == "saved" { NavigationStack { saved } }
                if name == "scale" {
                    // Once the downloaded museums' works are in, for the room's works and sizes.
                    if model.catalog.artworks.isEmpty {
                        LoadingMessage().task { await model.start() }
                    } else {
                        MyMuseumView(model: model, sampleRoom: Sample.room(from: model.catalog))
                    }
                }
            }
        }
        .tabBarMinimizeBehavior(.never)
    }

    private var identifyResult: some View {
        ArtworkDetailView(artwork: Sample.milkmaid, catalog: .empty, capturedPhoto: nil, narrationText: "",
                          isSpeaking: true, chat: model.chat, myMuseum: model.myMuseum, history: model.history,
                          canAsk: true, onAsk: { _ in }, onReplay: {}, onStop: {}, onIdentify: {})
    }

    private var saved: some View {
        let artwork = Sample.milkmaid
        let visit = Sample.visit(to: artwork, in: model.history)
        return SavedArtworkView(item: SavedArtwork(artwork), visit: visit, narration: visit.narration, artwork: artwork,
                                myMuseum: model.myMuseum, notes: model.history, city: "Amsterdam")
    }

    private enum Sample {
        /// *The Milkmaid* as a pack would have it, with a color field for its image.
        static let milkmaid: Artwork = {
            let directory = URL.temporaryDirectory.appending(path: "GallerySample", directoryHint: .isDirectory)
            try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            let image = KitSample.colorField([0x6B6450, 0xD8C27E, 0x36507A, 0x8E8068], size: .init(heightCM: 45.5, widthCM: 41))
            try? image.pngData()?.write(to: directory.appending(path: "milkmaid.png"))
            let json = """
            {"id": "SK-A-2344", "title": "The Milkmaid", "image": "milkmaid.png", "artist": "Johannes Vermeer",
             "creatorInfo": "Johannes Vermeer, c. 1660", "details": "oil on canvas, height 45.5 cm x width 41 cm",
             "url": "https://www.rijksmuseum.nl/en/collection/SK-A-2344",
             "narration": "The Milkmaid, by Johannes Vermeer. \(KitSample.narration)"}
            """
            let record = try! JSONDecoder().decode(PackArtwork.self, from: Data(json.utf8))
            return Artwork(record, museum: PackMuseumInfo(id: "rijksmuseum", name: "Rijksmuseum", city: "Amsterdam"),
                           packDirectory: directory)
        }()

        @MainActor private static var sampleRoom: MyMuseum?

        /// A room of its own, made fresh each launch in a temporary folder and never sent to the
        /// account: the downloaded museums' first five works with sizes in the Top 5, the next six Liked.
        @MainActor static func room(from catalog: ArtworkCatalog) -> MyMuseum {
            if let sampleRoom { return sampleRoom }
            let directory = URL.temporaryDirectory.appending(path: "GallerySampleRoom", directoryHint: .isDirectory)
            try? FileManager.default.removeItem(at: directory)
            try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            let room = MyMuseum(directory: directory)
            let works = catalog.artworks.filter { TombstoneLabel($0).size != nil }.map(SavedArtwork.init)
            for (slot, work) in works.prefix(MyMuseum.topFiveCount).enumerated() {
                room.place(work, inTopFiveAt: slot)
            }
            for work in works.dropFirst(MyMuseum.topFiveCount).prefix(6).reversed() {
                room.setFavorite(true, work)
            }
            sampleRoom = room
            return room
        }

        /// A visit to `artwork` on 22 November, with its narration and a note, added once.
        @MainActor static func visit(to artwork: Artwork, in history: IdentificationHistory) -> HistoryEntry {
            if let visit = history.entries.first(where: { $0.artworkID == artwork.id }) { return visit }
            let date = Calendar.current.date(from: DateComponents(year: 2026, month: 11, day: 22, hour: 15, minute: 42))!
            let id = history.record(artwork, at: date)
            history.setNarration(artwork.narration ?? "", for: id)
            history.setNote("The bread looks wet with light. Stood with her for twenty minutes.", forArtwork: artwork.id)
            return history.entries.first { $0.id == id }!
        }
    }
}
#endif
