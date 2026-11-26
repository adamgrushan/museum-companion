#if DEBUG
import SwiftUI
import UIKit

/// Debug-only ways in, for checking the redesigned screens without an account or a camera:
///
/// - `-GallerySkipSignIn YES`: the app's tabs while signed out (Search, My Artroom on this iPhone).
/// - `-GalleryScreen <name>`: one screen with sample data, in the app's tab bar. Names:
///   `identify-result`, `saved`, `search`, `museum` (the Orangerie's page; download it first).
enum GalleryDebug {
    static var skipsSignIn: Bool { UserDefaults.standard.bool(forKey: "GallerySkipSignIn") }
    static var screen: String? {
        UserDefaults.standard.string(forKey: "GalleryScreen").flatMap { $0.isEmpty ? nil : $0 }
    }
}

/// The screen `-GalleryScreen` names, with sample data, in the app's tab bar.
struct GallerySampleScreen: View {
    let model: AppModel
    let name: String

    var body: some View {
        sampleTabs
    }

    private var sampleTabs: some View {
        TabView(selection: .constant(name == "saved" ? 3 : name == "search" || name == "museum" ? 2 : 0)) {
            Tab("Identify", systemImage: "viewfinder", value: 0) {
                if name == "identify-result" { identifyResult }
            }
            Tab("Activity", systemImage: "person.2", value: 1) { Color.clear }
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
