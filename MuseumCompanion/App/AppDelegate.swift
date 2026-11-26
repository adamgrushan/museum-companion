import UIKit

/// What SwiftUI's app lifecycle doesn't cover: museum downloads in the background, and which ways
/// the interface may turn (`InterfaceOrientations`).
///
/// When a museum download finishes after iOS stopped the app, iOS relaunches it in the background
/// to deliver the result. The download session has to exist by then, so it's created here at
/// every launch, and the completion handler iOS passes for those events goes to it.
final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     supportedInterfaceOrientationsFor window: UIWindow?) -> UIInterfaceOrientationMask {
        InterfaceOrientations.allowed
    }

    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        _ = PackDownloader.shared
        return true
    }

    func application(_ application: UIApplication, handleEventsForBackgroundURLSession identifier: String,
                     completionHandler: @escaping () -> Void) {
        guard identifier == PackDownloader.sessionIdentifier else {
            completionHandler()  // Not a session this app makes.
            return
        }
        PackDownloader.shared.handleEventsForBackgroundURLSession(completionHandler: completionHandler)
    }
}

/// Which ways the interface may turn: upright, except while the full-screen artwork viewer is open
/// (`ZoomingImageView`), which turns to landscape with the phone. Info.plist lists the landscape
/// orientations too, as iOS won't turn to one it doesn't; `AppDelegate` answers with `allowed`.
@MainActor
enum InterfaceOrientations {
    private(set) static var allowed: UIInterfaceOrientationMask = .portrait

    /// Lets the interface turn to landscape with the phone (turning now if the phone is on its
    /// side), or turns it back upright.
    static func allowLandscape(_ allow: Bool) {
        let mask: UIInterfaceOrientationMask = allow ? .allButUpsideDown : .portrait
        guard mask != allowed else { return }
        allowed = mask
        for case let scene as UIWindowScene in UIApplication.shared.connectedScenes {
            for window in scene.windows {
                var controller = window.rootViewController
                while let current = controller {
                    current.setNeedsUpdateOfSupportedInterfaceOrientations()
                    controller = current.presentedViewController
                }
            }
        }
    }
}
