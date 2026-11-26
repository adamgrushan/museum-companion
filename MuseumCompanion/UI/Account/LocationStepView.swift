import SwiftUI

/// The last step of signing up (and of signing in, once, on an iPhone where iOS hasn't asked):
/// what the red dot means, before iOS asks for the location (docs/design/prototypes, group 4,
/// "Create Account · location"). Allow Location shows iOS's alert; Not Now moves on with Collect at
/// Museums off. Identify never asks on a screen of its own.
struct LocationStepView: View {
    let locator: MuseumLocator
    let onDone: () -> Void

    @State private var isAsking = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Collect what you see in person")
                .font(.wallTitle)
                .padding(.top, 56)
            Text("Identify a work at the museum where it hangs, and it joins your Collection with a red dot.")
                .font(.wallText)
                .padding(.top, 14)
            Text("Artroom checks your location only when you identify. Without it, works are identified but not collected.")
                .font(.newsreader(15, relativeTo: .subheadline))
                .foregroundStyle(.graphite)
                .padding(.top, 12)

            Spacer(minLength: 24)
            example
            Spacer(minLength: 24)

            VStack(spacing: 4) {
                Button("Allow Location") {
                    isAsking = true
                    Task {
                        await locator.requestAccess()
                        onDone()
                    }
                }
                .buttonStyle(.inkFill)
                .disabled(isAsking)
                Button("Not Now", action: onDone)
                    .buttonStyle(.inkText)
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
        }
        .padding(.horizontal, 24)
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .roomWall(.galleryWhite)
    }

    /// *The Milkmaid*, collected: what a work looks like once it's in your Collection.
    private var example: some View {
        VStack(alignment: .leading, spacing: 16) {
            ColorField(colors: [0x6B6450, 0xD8C27E, 0x36507A, 0x8E8068])
                .frame(width: 104, height: 104 * 45.5 / 41)
            VStack(alignment: .leading, spacing: 6) {
                Tombstone(label: TombstoneLabel(artist: "Johannes Vermeer", title: "The Milkmaid", date: "c. 1660"),
                          form: .short)
                HStack(spacing: 7) {
                    Text("Collected 22 November 2026")
                        .font(.detail)
                        .foregroundStyle(.graphite)
                    RedDot()
                }
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("The Milkmaid by Johannes Vermeer, collected, with a red dot")
    }
}
