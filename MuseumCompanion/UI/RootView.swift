import SwiftUI

/// Welcome until you've signed in, then the app's four tabs: Identify (camera and the recognized
/// artwork), Activity (what the people you follow have liked), Search (every artwork, artist and
/// museum in the cloud, and people) and My Artroom (your profile, Top 5, favorites and History).
struct RootView: View {
    @Bindable var model: AppModel

    enum AppTab: Hashable {
        case identify
        case activity
        case search
        case myMuseum
    }

    @State private var tab: AppTab = .identify
    /// "Collect what you see in person" has been shown on this iPhone (after signing up or in).
    @AppStorage(AppSettings.locationStepShownKey) private var locationStepShown = false
    /// The gesture steps are still to show, after signing up on this iPhone.
    @AppStorage(AppSettings.gestureStepsPendingKey) private var gestureStepsPending = false
    @Environment(\.scenePhase) private var scenePhase
    /// The app went to the background since it was last active: becoming active again is
    /// "opening the app" (pulling down Notification Center isn't).
    @State private var wasInBackground = false

    /// Opens the camera on Identify, unless the setting is off or a narration is still playing.
    private func openCameraAutomatically() {
        guard model.shouldOpenCameraAutomatically else { return }
        tab = .identify
        model.openCameraAutomatically()
    }

    var body: some View {
        Group {
            switch model.account.state {
            case .restoring:
                // A moment at launch, while the saved session is read.
                Color(uiColor: .systemBackground).ignoresSafeArea()
            case .signedOut:
                #if DEBUG
                if GalleryDebug.skipsSignIn { signedIn } else { WelcomeView(account: model.account) }
                #else
                WelcomeView(account: model.account)
                #endif
            case .signedIn:
                signedIn
            }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { model.refreshAccountData() }
        }
        .onChange(of: model.account.user?.id) { _, _ in
            // Someone else's app now: start them on Identify.
            tab = .identify
        }
    }

    /// The location step once, on an iPhone where iOS hasn't asked yet; after signing up, the
    /// gesture steps; then the tabs, on Identify.
    @ViewBuilder private var signedIn: some View {
        if !locationStepShown, model.locator.access == .notAsked {
            LocationStepView(locator: model.locator) { locationStepShown = true }
        } else if gestureStepsPending {
            GestureStepsView {
                tab = .identify
                gestureStepsPending = false
            }
        } else {
            tabs
        }
    }

    private var tabs: some View {
        TabView(selection: $tab) {
            Tab("Identify", systemImage: "viewfinder", value: AppTab.identify) {
                // With no museums downloaded, Identify sends the visitor to Search to find some.
                ContentView(model: model, onChooseMuseum: { tab = .search })
            }
            Tab("Activity", systemImage: "person.2", value: AppTab.activity) {
                ActivityView(following: model.following, account: model.account, catalog: model.catalog,
                             myMuseum: model.myMuseum, onFindPeople: { tab = .search })
            }
            Tab("Search", systemImage: "magnifyingglass", value: AppTab.search) {
                SearchView(search: model.search, library: model.library, myMuseum: model.myMuseum,
                           account: model.account, following: model.following, catalog: model.catalog,
                           history: model.history)
            }
            Tab("My Artroom", systemImage: "person.crop.circle", value: AppTab.myMuseum) {
                MyMuseumView(model: model)
            }
        }
        // Always the full tab bar, even while scrolling a long narration.
        .tabBarMinimizeBehavior(.never)
        .onChange(of: tab) { _, tab in
            // Don't keep the camera running behind the other tabs.
            if tab != .identify {
                model.leftIdentify()
            }
        }
        // "Open Camera Automatically" (Settings): at launch, once the app has loaded, unless the
        // visitor has already gone to another tab…
        .onChange(of: model.hasStarted) { _, started in
            if started, scenePhase == .active, !wasInBackground, tab == .identify { openCameraAutomatically() }
        }
        // …and whenever the visitor comes back to it. `initial` catches a launch in the background
        // (iOS relaunches the app for museum downloads), so opening it afterwards counts.
        .onChange(of: scenePhase, initial: true) { _, phase in
            switch phase {
            case .background:
                wasInBackground = true
            case .active where wasInBackground:
                wasInBackground = false
                if model.hasStarted { openCameraAutomatically() }
                // Back from Settings, say, with camera access turned on: Identify's camera opens.
                model.becameActive()
            default:
                break
            }
        }
    }
}
