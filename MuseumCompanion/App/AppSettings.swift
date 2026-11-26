import Foundation

/// The visitor's settings (the gear on the My Artroom tab), saved in UserDefaults. Views bind to them
/// with `@AppStorage(key)`.
enum AppSettings {
    /// Start identifying whenever the app opens or comes back, without tapping Identify, for a
    /// visitor going from artwork to artwork. Off by default.
    static let opensCameraAutomaticallyKey = "opensCameraAutomatically"

    static var opensCameraAutomatically: Bool {
        UserDefaults.standard.bool(forKey: opensCameraAutomaticallyKey)
    }
}
