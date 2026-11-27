import CoreText
import SwiftUI
import UIKit

// Newsreader for everything Artroom draws (BRIEF.md, "Type"); SF only where iOS draws its own chrome
// (status bar, keyboard, alerts and menus). Two weights, 400 and 500, never bold. Titles of works are
// always italic. The fonts are variable, so each size gets the matching optical size by itself.

/// The bundled Newsreader fonts (SIL Open Font License, `Resources/Fonts/Newsreader-OFL.txt`).
enum Newsreader {
    static let family = "Newsreader"

    /// Registers the fonts with this process, once. Call before anything draws text.
    static func register() {
        _ = registered
    }

    private static let registered: Void = {
        for name in ["Newsreader-Variable", "Newsreader-Italic-Variable"] {
            guard let url = Bundle.main.url(forResource: name, withExtension: "ttf")
                    ?? Bundle.main.url(forResource: name, withExtension: "ttf", subdirectory: "Fonts") else {
                assertionFailure("\(name).ttf is missing from the app bundle")
                continue
            }
            CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
        }
    }()

    /// Newsreader for UIKit, scaled with Dynamic Type like `textStyle` when one is given.
    static func uiFont(size: CGFloat, weight: UIFont.Weight = .regular, italic: Bool = false,
                       relativeTo textStyle: UIFont.TextStyle? = nil) -> UIFont {
        register()
        var descriptor = UIFontDescriptor(fontAttributes: [
            .family: family,
            .traits: [UIFontDescriptor.TraitKey.weight: weight],
        ])
        if italic, let italicDescriptor = descriptor.withSymbolicTraits(.traitItalic) {
            descriptor = italicDescriptor
        }
        let font = UIFont(descriptor: descriptor, size: size)
        guard let textStyle else { return font }
        return UIFontMetrics(forTextStyle: textStyle).scaledFont(for: font)
    }
}

extension Font {
    /// Newsreader at `size` points, scaling with Dynamic Type like `textStyle`.
    static func newsreader(_ size: CGFloat, weight: Font.Weight = .regular, italic: Bool = false,
                           relativeTo textStyle: Font.TextStyle = .body) -> Font {
        var font = Font.custom(Newsreader.family, size: size, relativeTo: textStyle)
        if weight != .regular { font = font.weight(weight) }
        if italic { font = font.italic() }
        return font
    }

    // The type scale (BRIEF.md and prototypes/kit/shared.css).

    /// A room's name at the top of a tab: "My Artroom", "Search". 34, medium.
    static let wallTitle = newsreader(34, weight: .medium, relativeTo: .largeTitle)
    /// A work's title where it's the subject of the screen. 28, italic.
    static let workTitle = newsreader(28, italic: true, relativeTo: .title)
    /// Wall text: a room's line of context, narration, a museum's description. 19.
    static let wallText = newsreader(19, relativeTo: .body)
    /// Everything else that's read: rows, fields, sheets. 17. The app's default font.
    static let galleryBody = newsreader(17, relativeTo: .body)
    /// A row's name: a museum, a person, a setting. 17, medium.
    static let galleryHeadline = newsreader(17, weight: .medium, relativeTo: .headline)
    /// The title line of a label: "*The Milkmaid*, c. 1660". 17 (italicize the title itself).
    static let labelTitle = newsreader(17, relativeTo: .body)
    /// The artist on a label. 15, medium.
    static let labelArtist = newsreader(15, weight: .medium, relativeTo: .subheadline)
    /// Details: dates, medium and size, museum, footnotes. 13, tabular figures; draw in graphite.
    static let detail = newsreader(13, relativeTo: .footnote).monospacedDigit()
    /// A section heading ("TOP 5"): 12, medium; use `.eyebrow()` for the caps and tracking.
    static let eyebrow = newsreader(12, weight: .medium, relativeTo: .caption)
    /// Plain ink text buttons: "Like", "Add a note", "Try Again". 16, medium.
    static let textButton = newsreader(16, weight: .medium, relativeTo: .callout)
    /// The one solid ink button on a screen. 17, medium.
    static let inkButton = newsreader(17, weight: .medium, relativeTo: .body)
}

extension View {
    /// A section heading ("TOP 5", "COLLECTION"): 12 pt medium caps, tracked, graphite.
    func eyebrow() -> some View {
        font(.eyebrow)
            .tracking(1.1)
            .textCase(.uppercase)
            .foregroundStyle(.graphite)
            .accessibilityAddTraits(.isHeader)
    }
}

/// Newsreader for the parts of the chrome that UIKit draws from Artroom's own words: navigation
/// titles, bar button titles, the search field and the tab bar's labels.
@MainActor
enum GalleryAppearance {
    static func apply() {
        Newsreader.register()

        let navigationBar = UINavigationBar.appearance()
        navigationBar.largeTitleTextAttributes = [
            .font: Newsreader.uiFont(size: 34, weight: .medium, relativeTo: .largeTitle),
            .foregroundColor: UIColor.galleryInk,
        ]
        navigationBar.titleTextAttributes = [
            .font: Newsreader.uiFont(size: 17, weight: .medium, relativeTo: .headline),
            .foregroundColor: UIColor.galleryInk,
        ]

        let barButtonFont = Newsreader.uiFont(size: 17, weight: .medium, relativeTo: .body)
        for state: UIControl.State in [.normal, .highlighted, .disabled, .focused] {
            UIBarButtonItem.appearance().setTitleTextAttributes([.font: barButtonFont], for: state)
        }

        UISearchTextField.appearance().font = Newsreader.uiFont(size: 17, relativeTo: .body)

        // Tab labels: Newsreader 11 pt, a point larger than SF's 10 (decided 2026-11-26). The glass
        // tab bar ignores UITabBarItem's own text attributes; it reads them from its appearance.
        let tabFont = Newsreader.uiFont(size: 11, weight: .medium)
        let tabBar = UITabBarAppearance()
        for layout in [tabBar.stackedLayoutAppearance, tabBar.inlineLayoutAppearance, tabBar.compactInlineLayoutAppearance] {
            layout.normal.titleTextAttributes[.font] = tabFont
            layout.selected.titleTextAttributes[.font] = tabFont
            // Ink resolved against the bar itself, which a dark room's wall sets dark; SwiftUI's
            // own tint is resolved once, for the device.
            layout.selected.titleTextAttributes[.foregroundColor] = UIColor.galleryInk
            layout.selected.iconColor = .galleryInk
        }
        UITabBar.appearance().standardAppearance = tabBar
        UITabBar.appearance().scrollEdgeAppearance = tabBar
    }
}
