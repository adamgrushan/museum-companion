import SwiftUI

@main
struct MuseumCompanionApp: App {
    /// Museum downloads continue in the background, and iOS relaunches the app through it.
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            RootView(model: model)
                // A camera app on a dark backdrop: keep text and materials legible in any system appearance.
                .preferredColorScheme(.dark)
                .task { await model.start() }
        }
    }
}
