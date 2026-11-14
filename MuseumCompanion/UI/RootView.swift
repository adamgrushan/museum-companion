import SwiftUI

/// The app's three tabs: Identify (camera and the recognized artwork), History, and Museums
/// (choosing which museums to download before a visit).
struct RootView: View {
    @Bindable var model: AppModel

    enum AppTab: Hashable {
        case identify
        case history
        case museums
    }

    @State private var tab: AppTab = .identify

    var body: some View {
        TabView(selection: $tab) {
            Tab("Identify", systemImage: "viewfinder", value: AppTab.identify) {
                // With no museums downloaded, Identify sends the visitor here to choose some.
                ContentView(model: model, onChooseMuseum: { tab = .museums })
            }
            Tab("History", systemImage: "clock.arrow.circlepath", value: AppTab.history) {
                HistoryView(history: model.history, catalog: model.catalog)
            }
            Tab("Museums", systemImage: "building.columns", value: AppTab.museums) {
                MuseumsView(library: model.library)
            }
        }
        // Always the full tab bar, even while scrolling a long narration.
        .tabBarMinimizeBehavior(.never)
        .onChange(of: tab) { _, tab in
            // Don't keep the camera running behind the other tabs.
            if tab != .identify, model.pipeline?.phase == .scanning {
                model.cancelScan()
            }
        }
    }
}
