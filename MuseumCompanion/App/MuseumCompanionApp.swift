import SwiftUI

@main
struct MuseumCompanionApp: App {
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
