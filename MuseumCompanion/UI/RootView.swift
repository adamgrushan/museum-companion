import SwiftUI

/// The app's two tabs: Identify (camera and the recognized artwork) and History.
struct RootView: View {
    @Bindable var model: AppModel

    enum AppTab: Hashable {
        case identify
        case history
    }

    @State private var tab: AppTab = .identify

    var body: some View {
        TabView(selection: $tab) {
            Tab("Identify", systemImage: "viewfinder", value: AppTab.identify) {
                ContentView(model: model)
            }
            Tab("History", systemImage: "clock.arrow.circlepath", value: AppTab.history) {
                HistoryView(history: model.history, catalog: model.catalog)
            }
        }
        // Always the full Identify / History bar, even while scrolling a long narration.
        .tabBarMinimizeBehavior(.never)
        .onChange(of: tab) { _, tab in
            // Don't keep the camera running behind the History tab.
            if tab != .identify, model.pipeline?.phase == .scanning {
                model.cancelScan()
            }
        }
    }
}
