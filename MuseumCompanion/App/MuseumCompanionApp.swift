import SwiftUI

@main
struct MuseumCompanionApp: App {
    /// Museum downloads continue in the background, and iOS relaunches the app through it.
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @State private var model = AppModel()

    init() {
        // Room for Search's artwork images, so rows scroll back without downloading them again.
        URLCache.shared = URLCache(memoryCapacity: 32 * 1024 * 1024, diskCapacity: 512 * 1024 * 1024)
    }

    var body: some Scene {
        WindowGroup {
            RootView(model: model)
                // The full-screen viewer looks up an artwork's sharper image in Search's details.
                .environment(model.search)
                // A camera app on a dark backdrop: keep text and materials legible in any system appearance.
                .preferredColorScheme(.dark)
                .task { await model.start() }
        }
    }
}
