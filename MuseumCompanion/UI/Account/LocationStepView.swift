import SwiftUI

/// Asks to share the location, to collect works: right after "How collecting works" when signing
/// up (and once at sign-in, on an iPhone where iOS hasn't asked). Allow Location shows iOS's alert;
/// Not Now moves on with Collect at Museums off. Identify never asks on a screen of its own.
struct LocationStepView: View {
    let locator: MuseumLocator
    let onDone: () -> Void

    @State private var isAsking = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Share your location")
                .font(.wallTitle)
                .padding(.top, 56)
            Text("Artroom needs it to collect the works you identify at a museum.")
                .font(.wallText)
                .padding(.top, 14)
            Text("It checks your location only when you identify.")
                .font(.newsreader(15, relativeTo: .subheadline))
                .foregroundStyle(.graphite)
                .padding(.top, 12)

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
}
