import SwiftUI

@main
struct MuseumCompanionApp: App {
    /// Museum downloads continue in the background, and iOS relaunches the app through it.
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @State private var model = AppModel()

    init() {
        // Room for Search's artwork images, so rows scroll back without downloading them again.
        URLCache.shared = URLCache(memoryCapacity: 32 * 1024 * 1024, diskCapacity: 512 * 1024 * 1024)
        // Newsreader, before anything draws text, and in the chrome UIKit draws (bars, tab labels).
        GalleryAppearance.apply()
    }

    var body: some Scene {
        WindowGroup {
            app
                // Newsreader for everything Artroom draws. The app follows the device's appearance
                // (white walls by day, After Hours in dark mode); the accent color is ink.
                .font(.galleryBody)
                .tint(.galleryInk)
                .keepsSystemColorScheme()
        }
    }

    @ViewBuilder private var app: some View {
        #if DEBUG
        if UserDefaults.standard.bool(forKey: "GalleryKit") {
            GalleryKitView()
        } else if let screen = GalleryDebug.screen {
            GallerySampleScreen(model: model, name: screen)
                .environment(model.search)
                .environment(model.history)
        } else {
            root
        }
        #else
        root
        #endif
    }

    private var root: some View {
        RootView(model: model)
            // The full-screen viewer looks up an artwork's sharper image in Search's details.
            .environment(model.search)
            // Artwork pages show when you collected a work, wherever they're opened.
            .environment(model.history)
            .task { await model.start() }
    }
}
