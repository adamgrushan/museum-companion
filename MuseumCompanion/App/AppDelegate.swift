import UIKit

/// What SwiftUI's app lifecycle doesn't cover: museum downloads in the background.
///
/// When a museum download finishes after iOS stopped the app, iOS relaunches it in the background
/// to deliver the result. The download session has to exist by then, so it's created here at
/// every launch, and the completion handler iOS passes for those events goes to it.
final class AppDelegate: NSObject, UIApplicationDelegate {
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
