import SwiftUI

/// Something the collecting walkthrough (`CollectingStepView`) can put in its spotlight. Views mark
/// themselves with `walkthroughSpot(_:)`, which only reports where they are; nothing else reads it.
enum WalkthroughSpot: Hashable {
    /// "Collected today" and the red dot under a label (`CollectedLine`).
    case collectedLine
    case searchTab
    case identifyTab
    case myArtroomTab
    /// The Rijksmuseum's row in the walkthrough's Search, with its download.
    case museumRow
    case topFive
    case collection
    case liked
}

/// Where each marked view is, for the walkthrough to resolve in its own coordinates.
struct WalkthroughSpotsKey: PreferenceKey {
    static var defaultValue: [WalkthroughSpot: Anchor<CGRect>] { [:] }

    static func reduce(value: inout [WalkthroughSpot: Anchor<CGRect>], nextValue: () -> [WalkthroughSpot: Anchor<CGRect>]) {
        value.merge(nextValue()) { _, new in new }
    }
}

extension View {
    /// Marks this view as `spot` for the walkthrough's spotlight (nil marks nothing).
    func walkthroughSpot(_ spot: WalkthroughSpot?) -> some View {
        anchorPreference(key: WalkthroughSpotsKey.self, value: .bounds) { anchor in
            spot.map { [$0: anchor] } ?? [:]
        }
    }
}
