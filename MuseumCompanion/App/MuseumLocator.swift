import CoreLocation
import Observation

/// Where the visitor is, read only while they identify, to collect a work identified at the museum
/// where it hangs (docs/design/prototypes/BRIEF.md, "Collect vs. like"). Asks for While Using App
/// with Precise on, never Always: approximate location can't tell the museum from the street.
@MainActor @Observable
final class MuseumLocator: NSObject, CLLocationManagerDelegate {
    enum Access: Equatable {
        /// iOS hasn't asked on this iPhone yet.
        case notAsked
        case denied
        /// Allowed, with Precise Location off.
        case approximate
        case precise
    }

    private(set) var access: Access

    @ObservationIgnored private let manager = CLLocationManager()
    @ObservationIgnored private var latest: CLLocation?
    @ObservationIgnored private var isReading = false
    @ObservationIgnored private var readingWaiters: [CheckedContinuation<Void, Never>] = []
    @ObservationIgnored private var accessWaiters: [CheckedContinuation<Void, Never>] = []

    override init() {
        access = Self.access(of: manager)
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
    }

    /// Shows iOS's location alert, if it hasn't been shown on this iPhone, and waits for the answer.
    func requestAccess() async {
        guard access == .notAsked else { return }
        await withCheckedContinuation { continuation in
            accessWaiters.append(continuation)
            manager.requestWhenInUseAuthorization()
        }
    }

    /// Starts reading the location for an identification (when the camera opens, or a photo is chosen).
    func startReading() {
        guard access == .precise || access == .approximate else { return }
        latest = nil
        isReading = true
        manager.startUpdatingLocation()
    }

    func stopReading() {
        isReading = false
        manager.stopUpdatingLocation()
        resumeReadingWaiters()
    }

    /// The location read since `startReading()`, waiting up to `timeout` for one.
    func reading(timeout: Duration) async -> CLLocation? {
        if let latest { return latest }
        guard isReading else { return nil }
        let wait = Task { @MainActor [weak self] in
            try? await Task.sleep(for: timeout)
            self?.resumeReadingWaiters()
        }
        await withCheckedContinuation { readingWaiters.append($0) }
        wait.cancel()
        return latest
    }

    private func resumeReadingWaiters() {
        let waiters = readingWaiters
        readingWaiters = []
        waiters.forEach { $0.resume() }
    }

    // MARK: CLLocationManagerDelegate (delivered on the main thread, where the manager was made)

    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        let status = manager.authorizationStatus, accuracy = manager.accuracyAuthorization
        MainActor.assumeIsolated {
            access = Self.access(status: status, accuracy: accuracy)
            guard access != .notAsked else { return }
            let waiters = accessWaiters
            accessWaiters = []
            waiters.forEach { $0.resume() }
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        MainActor.assumeIsolated {
            guard isReading, let location = locations.last, location.horizontalAccuracy >= 0 else { return }
            // Keep the most accurate reading: the first is often a rough one.
            if latest.map({ location.horizontalAccuracy <= $0.horizontalAccuracy }) ?? true {
                latest = location
            }
            if location.horizontalAccuracy <= 65 { resumeReadingWaiters() }
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: any Error) {
        MainActor.assumeIsolated { resumeReadingWaiters() }
    }

    private static func access(of manager: CLLocationManager) -> Access {
        access(status: manager.authorizationStatus, accuracy: manager.accuracyAuthorization)
    }

    private nonisolated static func access(status: CLAuthorizationStatus, accuracy: CLAccuracyAuthorization) -> Access {
        switch status {
        case .notDetermined: .notAsked
        case .authorizedWhenInUse, .authorizedAlways: accuracy == .fullAccuracy ? .precise : .approximate
        default: .denied
        }
    }
}

/// Whether an identification collects the work, and if not, what the label says about it.
enum CollectResult: Equatable, Sendable {
    /// At the museum where it hangs, with the camera: the red dot.
    case collected
    /// "Not collected: you weren't at the Van Gogh Museum. It's in your Visits."
    case away(museum: String)
    /// At the museum, but from a photo, which could have been taken anywhere.
    case fromPhoto
    /// "Turn on Precise Location to collect works here.": approximate location can't tell the
    /// museum from the street outside.
    case needsPrecise
    /// Collecting is off, or there's no location or no museum position: the label says nothing.
    case unknown

    /// How close counts as being at the museum: 150 m from its position, plus the reading's own
    /// margin (up to 100 m), so a fuzzy reading indoors still counts.
    static let reach: CLLocationDistance = 150
    static let maximumMargin: CLLocationDistance = 100

    /// Testing collecting outside a museum: being at either of these counts as being at every
    /// work's museum, with the same reach and the same photo and Precise rules. Remove before
    /// shipping to everyone.
    static let universalMuseums: [CLLocationCoordinate2D] = [
        CLLocationCoordinate2D(latitude: 40.7146874, longitude: -73.9608181), // 265 Bedford Ave, Brooklyn 11211
        CLLocationCoordinate2D(latitude: 40.7368093, longitude: -73.9882698), // 215 Park Ave S, New York 10003
    ]

    static func check(location: CLLocation?, access: MuseumLocator.Access, isOn: Bool,
                      museum: CLLocationCoordinate2D?, museumName: String, fromPhoto: Bool) -> CollectResult {
        guard isOn, access == .precise || access == .approximate, let location else { return .unknown }
        // The nearest of the work's museum and the universal ones.
        let places = (museum.map { [$0] } ?? []) + universalMuseums
        let distance = places
            .map { location.distance(from: CLLocation(latitude: $0.latitude, longitude: $0.longitude)) }
            .min() ?? .infinity
        // Away from a work whose museum has no position: the label says nothing, as before.
        let away: CollectResult = museum == nil ? .unknown : .away(museum: museumName)
        if access == .approximate {
            return distance <= max(location.horizontalAccuracy, 1_000) ? .needsPrecise : away
        }
        guard distance <= reach + min(max(location.horizontalAccuracy, 0), maximumMargin) else { return away }
        return fromPhoto ? .fromPhoto : .collected
    }

    /// "the Rijksmuseum"; a name with its own article ("The Broad") keeps it.
    static func withArticle(_ name: String) -> String {
        name.lowercased().hasPrefix("the ") ? name : "the \(name)"
    }

    /// The graphite line under the label, and whether it ends with a Settings button.
    var labelLine: (text: String, opensSettings: Bool)? {
        switch self {
        case .collected, .unknown: nil
        case .away(let museum): ("Not collected: you weren't at \(Self.withArticle(museum)). It's in your Visits.", false)
        case .fromPhoto: ("Not collected from a photo. It's in your Visits.", false)
        case .needsPrecise: ("Turn on Precise Location to collect works here.", true)
        }
    }
}
