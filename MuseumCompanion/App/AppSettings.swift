import Foundation

/// The visitor's settings (the gear on the My Artroom tab), saved in UserDefaults. Views bind to them
/// with `@AppStorage(key)`.
enum AppSettings {
    /// Start identifying whenever the app opens or comes back, without tapping Identify, for a
    /// visitor going from artwork to artwork. Off by default.
    static let opensCameraAutomaticallyKey = "opensCameraAutomatically"

    /// Play Narration Automatically: read an identified work's narration aloud as soon as it's
    /// identified. Off by default: the narration shows as text, and Play reads it.
    static let playsNarrationAutomaticallyKey = "playsNarrationAutomatically"

    static var playsNarrationAutomatically: Bool {
        UserDefaults.standard.bool(forKey: playsNarrationAutomaticallyKey)
    }

    /// Collect at Museums: identifying a work at the museum where it hangs collects it. Takes effect
    /// only while Location is allowed with Precise on; on by default, so allowing Location turns it on.
    static let collectsAtMuseumsKey = "collectsAtMuseums"

    static var collectsAtMuseums: Bool {
        UserDefaults.standard.object(forKey: collectsAtMuseumsKey) as? Bool ?? true
    }

    /// The gesture steps (Step closer, See its true size, Zoom in) are still to show: set by signing
    /// up on this iPhone, cleared once they're done or skipped.
    static let gestureStepsPendingKey = "gestureStepsPending"

    /// The location step ("Collect what you see in person") has been shown on this iPhone.
    static let locationStepShownKey = "locationStepShown"

    /// Take a Photo to Identify: Identify opens the camera with a shutter and identifies the photo
    /// taken, instead of identifying the camera's frames until one is recognized. A work collected
    /// this way keeps the photo, stacked over the museum's image on the work's page. Takes effect at
    /// once, for the next Identify and every page; on by default (`takesPhotoDefault`).
    static let takesPhotoKey = "takesPhotoToIdentify"
    static let takesPhotoDefault = true

    static var takesPhoto: Bool {
        // `bool(forKey:)` also reads a launch argument's "YES"/"NO", as `@AppStorage` does.
        UserDefaults.standard.object(forKey: takesPhotoKey) == nil
            ? takesPhotoDefault : UserDefaults.standard.bool(forKey: takesPhotoKey)
    }

    /// Developer setting: the timings of each step of identifying, over Identify. Off by default.
    static let showsTimingsKey = "showsTimings"

    static var opensCameraAutomatically: Bool {
        UserDefaults.standard.bool(forKey: opensCameraAutomaticallyKey)
    }
}
