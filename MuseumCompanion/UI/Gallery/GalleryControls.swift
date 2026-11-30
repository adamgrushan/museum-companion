import SwiftUI

// Buttons, headings and the confirmation sheet (BRIEF.md, "Chrome"): actions are plain ink text;
// at most one solid ink button on a screen, for its main action. No brand color, no red buttons.

/// A plain ink text button: "Like", "Add a note", "Try Again", "Follow".
struct InkTextButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.textButton)
            .foregroundStyle(.ink)
            .opacity(configuration.isPressed ? 0.45 : isEnabled ? 1 : 0.35)
            // A finger-sized target without changing the layout around it.
            .padding(.vertical, 10)
            .contentShape(Rectangle())
            .padding(.vertical, -10)
    }
}

/// The one solid ink button on a screen ("Create Account"): full width, the wall's color on ink.
struct InkFillButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.inkButton)
            .foregroundStyle(.wall)
            .frame(maxWidth: .infinity, minHeight: 52)
            .background(Capsule().fill(.ink))
            .contentShape(Capsule())
            .opacity(configuration.isPressed ? 0.7 : isEnabled ? 1 : 0.35)
    }
}

extension ButtonStyle where Self == InkTextButtonStyle {
    static var inkText: InkTextButtonStyle { InkTextButtonStyle() }
}

extension ButtonStyle where Self == InkFillButtonStyle {
    static var inkFill: InkFillButtonStyle { InkFillButtonStyle() }
}

/// The kit's switch: an ink track with a knob the wall's color when on, a hairline track with a
/// white knob when off. iOS's own switch keeps a white knob, which disappears on After Hours' light ink.
struct GallerySwitchStyle: ToggleStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 12) {
            configuration.label
            Spacer(minLength: 0)
            Capsule()
                .fill(configuration.isOn ? AnyShapeStyle(.ink) : AnyShapeStyle(.hairline))
                .frame(width: 51, height: 31)
                .overlay(alignment: configuration.isOn ? .trailing : .leading) {
                    Circle()
                        .fill(configuration.isOn ? AnyShapeStyle(.wall) : AnyShapeStyle(.white))
                        .shadow(color: .black.opacity(0.2), radius: 2, y: 2)
                        .frame(width: 27, height: 27)
                        .padding(2)
                }
                .opacity(isEnabled ? 1 : 0.4)
                .animation(.snappy(duration: 0.2), value: configuration.isOn)
        }
        .contentShape(Rectangle())
        .onTapGesture { configuration.isOn.toggle() }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isToggle)
        .accessibilityValue(configuration.isOn ? "On" : "Off")
        .accessibilityAction { configuration.isOn.toggle() }
    }
}

extension ToggleStyle where Self == GallerySwitchStyle {
    static var gallery: GallerySwitchStyle { GallerySwitchStyle() }
}

extension View {
    /// A form on the wall (Settings, the account screens): no grey boxes, just hairlines between
    /// rows, eyebrow headings and ink switches. Give each section `.listRowBackground(Color.clear)`.
    func galleryForm() -> some View {
        self
            .toggleStyle(.gallery)
            .roomWall(.galleryWhite)
    }
}

/// A section of a room: "TOP 5", with an action across from it ("View at scale", "Edit").
/// Leave 32 pt of wall above it; no line under it.
struct SectionHeading<Trailing: View>: View {
    let title: String
    @ViewBuilder var trailing: () -> Trailing

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(title).eyebrow()
            Spacer(minLength: 0)
            trailing()
                .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
                .buttonStyle(.inkText)
        }
    }
}

extension SectionHeading where Trailing == EmptyView {
    init(_ title: String) {
        self.init(title: title) { EmptyView() }
    }
}

/// A tab's name with its controls across from it, for the navigation bar's `.largeTitle` toolbar
/// item. With `.toolbarTitleDisplayMode(.inlineLarge)` the bar puts it in its top row, just under
/// the status bar, not in a large-title row below an empty one; it scrolls away with the page.
/// Activity, Search and My Artroom all use it, so their titles sit in the same place, at the same size.
struct WallTitleRow<Title: View, Trailing: View>: View {
    /// The name, or a view built on it (Activity's menu).
    @ViewBuilder var title: () -> Title
    @ViewBuilder var trailing: () -> Trailing

    var body: some View {
        WallTitleLayout {
            title()
            HStack(spacing: 0) { trailing() }
        }
    }
}

extension WallTitleRow where Title == WallTitle {
    init(title: String, @ViewBuilder trailing: @escaping () -> Trailing) {
        self.init(title: { WallTitle(title) }, trailing: trailing)
    }
}

/// A tab's name in `WallTitleRow`: 34-point Newsreader, in ink, on one line.
struct WallTitle: View {
    let text: String

    init(_ text: String) {
        self.text = text
    }

    var body: some View {
        Text(text)
            .font(.wallTitle)
            .foregroundStyle(.ink)
            .lineLimit(1)
            .accessibilityAddTraits(.isHeader)
    }
}

/// The title where the bar draws its own large title, and the controls at the trailing edge,
/// centered on it. The row is only as tall as the title, so controls taller than it (My Artroom's
/// glass capsule) don't move the title or what's below it.
private struct WallTitleLayout: Layout {
    /// The space between the status bar and the title.
    private let top: CGFloat = 19
    private let spacing: CGFloat = 16

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let title = subviews[0].sizeThatFits(.unspecified)
        let controls = subviews[1].sizeThatFits(.unspecified)
        return CGSize(width: proposal.width ?? title.width + spacing + controls.width, height: top + title.height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let controls = subviews[1].sizeThatFits(.unspecified)
        let titleWidth = max(0, bounds.width - spacing - controls.width)
        let titleHeight = subviews[0].sizeThatFits(.unspecified).height
        let middle = bounds.minY + top + titleHeight / 2
        subviews[0].place(at: CGPoint(x: bounds.minX, y: middle), anchor: .leading,
                          proposal: ProposedViewSize(width: titleWidth, height: titleHeight))
        subviews[1].place(at: CGPoint(x: bounds.maxX, y: middle), anchor: .trailing,
                          proposal: ProposedViewSize(controls))
    }
}

/// "View at scale" across from a section heading: the icon and the words.
struct ViewAtScaleButton: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                ScaleIcon()
                    .frame(width: 18, height: 18)
                    .alignmentGuide(.firstTextBaseline) { $0[.bottom] - 3 }
                Text("View at scale")
            }
        }
    }
}

/// "Proportions  Scale" (docs/design/prototypes, group 2): the quiet two-word switch across from a
/// title, for a screen's works at true proportions or at true scale beside the visitor. The one
/// that's on is ink, underlined; the other graphite.
struct ScaleSwitch: View {
    @Binding var isScale: Bool

    var body: some View {
        HStack(spacing: 18) {
            option("Proportions", isOn: !isScale) { isScale = false }
            option("Scale", isOn: isScale) { isScale = true }
        }
        .fixedSize()
    }

    private func option(_ title: String, isOn: Bool, choose: @escaping () -> Void) -> some View {
        Button {
            withAnimation(.easeInOut(duration: 0.25)) { choose() }
        } label: {
            Text(title)
                .font(.newsreader(15, weight: isOn ? .medium : .regular, relativeTo: .subheadline))
                .foregroundStyle(isOn ? GalleryColor.ink : GalleryColor.graphite)
                .padding(.bottom, 5)
                .overlay(alignment: .bottom) {
                    if isOn { Rectangle().fill(.ink).frame(height: 1.5) }
                }
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(isOn ? .isSelected : [])
    }
}

/// The View at scale icon from the kit: a painting beside a small standing figure, on a floor line.
struct ScaleIcon: View {
    var body: some View {
        Canvas { context, size in
            let unit = min(size.width, size.height) / 24
            context.translateBy(x: (size.width - 24 * unit) / 2, y: (size.height - 24 * unit) / 2)
            context.scaleBy(x: unit, y: unit)
            var path = Path(CGRect(x: 3.5, y: 4, width: 11, height: 12))
            path.addEllipse(in: CGRect(x: 18.5 - 1.6, y: 9 - 1.6, width: 3.2, height: 3.2))
            path.move(to: CGPoint(x: 18.5, y: 11)); path.addLine(to: CGPoint(x: 18.5, y: 16))
            path.move(to: CGPoint(x: 17, y: 20)); path.addLine(to: CGPoint(x: 17, y: 16))
            path.addLine(to: CGPoint(x: 20, y: 16)); path.addLine(to: CGPoint(x: 20, y: 20))
            path.move(to: CGPoint(x: 3, y: 20)); path.addLine(to: CGPoint(x: 21, y: 20))
            context.stroke(path, with: .style(.ink), style: StrokeStyle(lineWidth: 1.6, lineCap: .round, lineJoin: .round))
        }
        .accessibilityHidden(true)
    }
}

/// Artroom's own confirmation sheet, for actions that can't be taken back (Sign Out, Delete
/// Account): Newsreader on the wall, the action as the solid ink button and "Cancel" under it.
/// Never red. iOS's own alerts stay for its permission prompts.
struct ConfirmSheet: View {
    let title: String
    let message: String
    let actionTitle: String
    let action: () -> Void
    let cancel: () -> Void

    @State private var height: CGFloat = 300

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.newsreader(22, weight: .medium, relativeTo: .title2))
                .foregroundStyle(.ink)
            Text(message)
                .font(.newsreader(16, relativeTo: .callout))
                .foregroundStyle(.graphite)
                .fixedSize(horizontal: false, vertical: true)
            VStack(spacing: 4) {
                Button(actionTitle, action: action)
                    .buttonStyle(.inkFill)
                Button("Cancel", action: cancel)
                    .buttonStyle(.inkText)
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
            .padding(.top, 16)
        }
        .padding(.horizontal, 24)
        .padding(.top, 28)
        .padding(.bottom, 12)
        .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
        .presentationDetents([.height(height)])
        .presentationBackground(.wall)
        .presentationDragIndicator(.hidden)
    }
}

extension View {
    /// Asks before an action that can't be taken back, on Artroom's own sheet (`ConfirmSheet`).
    func confirmSheet(isPresented: Binding<Bool>, title: String, message: String, actionTitle: String,
                      action: @escaping () -> Void) -> some View {
        sheet(isPresented: isPresented) {
            ConfirmSheet(title: title, message: message, actionTitle: actionTitle, action: {
                isPresented.wrappedValue = false
                action()
            }, cancel: {
                isPresented.wrappedValue = false
            })
        }
    }
}
