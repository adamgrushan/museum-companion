import SwiftUI
import UIKit

// The gallery's colors (docs/design/prototypes/BRIEF.md, "Color"): the interface is the building,
// so it's white walls and ink, and the art is the only thing with color. Views use the tokens as
// shape styles, `.foregroundStyle(.ink)`, `.background(.wall)`, and they follow both the device's
// appearance (white by day, charcoal "After Hours" in dark mode) and the wall color of the room
// they're in (`.roomWall(_:)`).

/// One room's colors.
struct GalleryPalette: Equatable, Sendable {
    /// The wall: every screen's background.
    var wall: Color
    /// Text, icons and buttons. There's no brand color: actions are ink too.
    var ink: Color
    /// Secondary text: details, footnotes, the second line of a row.
    var graphite: Color
    /// A line, only where two different kinds of thing meet.
    var hairline: Color
    /// The floor under the visitor, and the faint space an image takes before it loads.
    var floor: Color
    var floorDeep: Color
    /// The line where the wall meets the floor.
    var floorLine: Color
    /// The visitor's silhouette.
    var figure: Color
    /// The only accent: a work collected in person, at the museum where it hangs.
    var redDot: Color
    /// Only artworks cast shadows (soft, down and to the right).
    var artShadow: Color
    /// Behind a sheet.
    var scrim: Color

    /// Gallery White by day.
    static let openHours = GalleryPalette(
        wall: .hex(0xF7F7F4), ink: .hex(0x151515), graphite: .hex(0x6B6A65), hairline: .hex(0xDEDDD8),
        floor: .hex(0xD4D3CE), floorDeep: .hex(0xC5C4BF), floorLine: .hex(0xBEBDB8), figure: .hex(0x151515),
        redDot: .hex(0xD0342C), artShadow: .hex(0x151515, opacity: 0.20), scrim: .hex(0x151515, opacity: 0.28))

    /// Gallery White in dark mode, and the After Hours wall all day.
    static let afterHours = GalleryPalette(
        wall: .hex(0x303137), ink: .hex(0xEDECE8), graphite: .hex(0xA3A29C), hairline: .hex(0x45464D),
        floor: .hex(0x2A2B30), floorDeep: .hex(0x222327), floorLine: .hex(0x0D0D0F), figure: .hex(0x111215),
        redDot: .hex(0xE5483A), artShadow: .black.opacity(0.45), scrim: .black.opacity(0.45))

    /// A light wall: ink text and the day's floor.
    static func lightWall(_ wall: UInt32, graphite: UInt32, hairline: UInt32) -> GalleryPalette {
        var palette = openHours
        palette.wall = .hex(wall)
        palette.graphite = .hex(graphite)
        palette.hairline = .hex(hairline)
        palette.artShadow = .hex(0x151515, opacity: 0.22)
        return palette
    }

    /// A dark, colored wall: light ink, and a floor that's the wall in shadow.
    static func darkWall(_ wall: UInt32, graphite: UInt32, hairline: UInt32, redDot: UInt32) -> GalleryPalette {
        var palette = afterHours
        palette.wall = .hex(wall)
        palette.graphite = .hex(graphite)
        palette.hairline = .hex(hairline)
        palette.redDot = .hex(redDot)
        palette.floor = .hex(wall, darkenedBy: 0.18)
        palette.floorDeep = .hex(wall, darkenedBy: 0.30)
        palette.floorLine = .black.opacity(0.5)
        return palette
    }
}

/// The wall color someone picks for their own Artroom; everyone who visits it sees it. It covers
/// the whole room (My Artroom, Collection, Liked, the Top 5 picker); every other screen is Gallery White.
enum RoomWall: String, CaseIterable, Codable, Identifiable, Sendable {
    case galleryWhite
    case plaster
    case afterHours
    case salonRed
    case cabinetGreen
    case prussian

    var id: Self { self }

    /// The name people see in the Wall Color sheet.
    var name: String {
        switch self {
        case .galleryWhite: "Gallery White"
        case .plaster: "Plaster"
        case .afterHours: "After Hours"
        case .salonRed: "Salon Red"
        case .cabinetGreen: "Cabinet Green"
        case .prussian: "Prussian"
        }
    }

    /// Gallery White follows the device; every other wall looks the same day and night, so the
    /// system's own controls on it (glass buttons, switches, the keyboard) take its light or dark.
    var fixedColorScheme: ColorScheme? {
        switch self {
        case .galleryWhite: nil
        case .plaster: .light
        case .afterHours, .salonRed, .cabinetGreen, .prussian: .dark
        }
    }

    func palette(for colorScheme: ColorScheme) -> GalleryPalette {
        switch self {
        case .galleryWhite: colorScheme == .dark ? .afterHours : .openHours
        case .plaster: .lightWall(0xE6E1D8, graphite: 0x5E5D58, hairline: 0xD2CCC1)
        case .afterHours: .afterHours
        case .salonRed: .darkWall(0x5C1F1D, graphite: 0xCDB8B4, hairline: 0x74302D, redDot: 0xF0675A)
        case .cabinetGreen: .darkWall(0x2D4535, graphite: 0xB9C2B8, hairline: 0x3D5846, redDot: 0xE5483A)
        case .prussian: .darkWall(0x22324A, graphite: 0xAEB8C6, hairline: 0x33465F, redDot: 0xE5483A)
        }
    }
}

extension EnvironmentValues {
    /// The wall color of the room this view hangs in. Gallery White unless a room sets one.
    @Entry var roomWall: RoomWall = .galleryWhite

    /// The colors here: the room's wall, in the light or dark it's seen in.
    var galleryPalette: GalleryPalette { roomWall.palette(for: colorScheme) }

    /// The device's own light or dark, kept from the app's root (`keepsSystemColorScheme()`), so a
    /// Gallery White page follows the device even when it's pushed from a room that fixes its own.
    @Entry var systemColorScheme: ColorScheme?
}

/// A gallery color, resolved where it's drawn: from the room's wall and the light or dark there.
struct GalleryColor: ShapeStyle {
    enum Token: Sendable {
        case wall, ink, graphite, hairline, floor, floorDeep, floorLine, figure, redDot, artShadow, scrim
    }

    let token: Token

    func resolve(in environment: EnvironmentValues) -> Color {
        let palette = environment.galleryPalette
        return switch token {
        case .wall: palette.wall
        case .ink: palette.ink
        case .graphite: palette.graphite
        case .hairline: palette.hairline
        case .floor: palette.floor
        case .floorDeep: palette.floorDeep
        case .floorLine: palette.floorLine
        case .figure: palette.figure
        case .redDot: palette.redDot
        case .artShadow: palette.artShadow
        case .scrim: palette.scrim
        }
    }
}

extension ShapeStyle where Self == GalleryColor {
    static var wall: GalleryColor { GalleryColor(token: .wall) }
    static var ink: GalleryColor { GalleryColor(token: .ink) }
    static var graphite: GalleryColor { GalleryColor(token: .graphite) }
    static var hairline: GalleryColor { GalleryColor(token: .hairline) }
    static var floor: GalleryColor { GalleryColor(token: .floor) }
    static var floorDeep: GalleryColor { GalleryColor(token: .floorDeep) }
    static var floorLine: GalleryColor { GalleryColor(token: .floorLine) }
    static var figure: GalleryColor { GalleryColor(token: .figure) }
    static var redDot: GalleryColor { GalleryColor(token: .redDot) }
    static var artShadow: GalleryColor { GalleryColor(token: .artShadow) }
    static var scrim: GalleryColor { GalleryColor(token: .scrim) }
}

extension View {
    /// Hangs this screen in a room with the given wall color: the wall behind it, ink on it, and the
    /// wall's own light or dark for the system controls on it.
    func roomWall(_ wall: RoomWall) -> some View {
        modifier(RoomWallModifier(wall: wall))
    }

    /// Paints the wall behind a screen, under the bars and behind lists and forms too.
    func wallBackground() -> some View {
        self
            .scrollContentBackground(.hidden)
            .background { Rectangle().fill(.wall).ignoresSafeArea() }
            .containerBackground(.wall, for: .navigation)
    }
}

extension View {
    /// At the app's root: remembers the device's light or dark for Gallery White (`roomWall(_:)`).
    func keepsSystemColorScheme() -> some View {
        modifier(SystemColorSchemeKeeper())
    }
}

private struct RoomWallModifier: ViewModifier {
    let wall: RoomWall
    @Environment(\.systemColorScheme) private var systemColorScheme
    @Environment(\.colorScheme) private var colorScheme

    func body(content: Content) -> some View {
        // The environment goes on last, so the wall painted behind the content takes it too.
        content
            .foregroundStyle(.ink)
            .wallBackground()
            .environment(\.roomWall, wall)
            .environment(\.colorScheme, wall.fixedColorScheme ?? systemColorScheme ?? colorScheme)
    }
}

private struct SystemColorSchemeKeeper: ViewModifier {
    @Environment(\.colorScheme) private var colorScheme

    func body(content: Content) -> some View {
        content.environment(\.systemColorScheme, colorScheme)
    }
}

extension Color {
    /// An sRGB color from a hex value such as 0xF7F7F4.
    static func hex(_ rgb: UInt32, opacity: Double = 1) -> Color {
        hex(rgb, darkenedBy: 0, opacity: opacity)
    }

    /// The color mixed with `amount` of black (CSS `color-mix(in srgb, color, #000 amount)`).
    static func hex(_ rgb: UInt32, darkenedBy amount: Double, opacity: Double = 1) -> Color {
        let keep = 1 - amount
        return Color(.sRGB,
                     red: Double((rgb >> 16) & 0xFF) / 255 * keep,
                     green: Double((rgb >> 8) & 0xFF) / 255 * keep,
                     blue: Double(rgb & 0xFF) / 255 * keep,
                     opacity: opacity)
    }
}

extension UIColor {
    /// Ink for UIKit (navigation titles): Gallery White's ink by day, After Hours' in dark mode.
    static let galleryInk = UIColor { traits in
        UIColor(traits.userInterfaceStyle == .dark ? GalleryPalette.afterHours.ink : GalleryPalette.openHours.ink)
    }
}

extension Color {
    /// Ink as a plain color, light or dark with the device (or a room's fixed wall), for the app's
    /// tint: buttons, links, switches, the selected tab. Set on the app's root: SwiftUI doesn't
    /// take the AccentColor asset as its accent on iOS 27 (UIKit does).
    static let galleryInk = Color(uiColor: .galleryInk)
}
