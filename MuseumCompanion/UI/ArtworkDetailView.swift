import SwiftUI

/// Full-screen page for a recognized artwork: the image, what it is, and the narration text
/// (a narration written live appears as it's written), then the visitor's follow-up questions
/// and their answers. Shown until the visitor taps Identify to scan the next one.
struct ArtworkDetailView: View {
    let artwork: Artwork
    /// Not needed by the page any more (an artwork carries its own image and texts); part of the
    /// initializer ContentView calls.
    let catalog: ArtworkCatalog
    let capturedPhoto: UIImage?
    let narrationText: String
    let isSpeaking: Bool
    let chat: FollowUpChat
    /// Show the question bar: the narration has been written and a model can answer.
    let canAsk: Bool
    let onAsk: (String) -> Void
    let onReplay: () -> Void
    let onStop: () -> Void
    let onIdentify: () -> Void

    var body: some View {
        ScrollViewReader { scroller in
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    artworkImage

                    VStack(alignment: .leading, spacing: 6) {
                        Text(artwork.title)
                            .font(.title.weight(.bold))
                        if let creator = artwork.creatorInfo {
                            Text(creator).font(.headline).foregroundStyle(.secondary)
                        }
                        Text([artwork.details, artwork.museumName].compactMap { $0 }.joined(separator: " · "))
                            .font(.subheadline).foregroundStyle(.secondary)
                    }

                    Text(bodyText)
                        .font(.body)
                        .lineSpacing(3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .animation(.default, value: bodyText)

                    // The conversation belongs to this artwork, so it lives with its text,
                    // not with the navigation buttons.
                    ForEach(chat.turns) { turn in
                        ChatTurnView(turn: turn).id(turn.id)
                    }
                    if canAsk {
                        FollowUpBar(isAnswering: chat.isAnswering, onSend: onAsk)
                            .id(Self.askBarID)
                            .transition(.opacity)
                    }

                    if let url = artwork.url {
                        Link(destination: url) {
                            Label("View on the \(artwork.museumName) website", systemImage: "arrow.up.right.square")
                                .font(.footnote)
                        }
                    }
                }
                .padding(.horizontal, 20)
                .padding(.bottom, 24)
                .animation(.snappy, value: canAsk)
            }
            .scrollDismissesKeyboard(.interactively)
            .onChange(of: chat.turns) { _, _ in
                // Keep the latest answer and the question bar under it in view.
                withAnimation { scroller.scrollTo(Self.askBarID, anchor: .bottom) }
            }
            .safeAreaInset(edge: .bottom) {
                buttons
                    .padding(.horizontal, 20)
                    .padding(.vertical, 12)
                    .background(.bar)
            }
        }
    }

    private static let askBarID = "ask-bar"

    private var buttons: some View {
        HStack(spacing: 12) {
            Button(isSpeaking ? "Stop" : "Play again", systemImage: isSpeaking ? "stop.fill" : "play.fill") {
                isSpeaking ? onStop() : onReplay()
            }
            .buttonStyle(.bordered)
            .controlSize(.large)
            Button(action: onIdentify) {
                Label("Identify", systemImage: "viewfinder")
                    .font(.headline)
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
        }
    }

    /// A narration written ahead of time is shown whole; one written live shows what's been
    /// said so far.
    private var bodyText: String {
        if artwork.hasStoredNarration, let narration = artwork.narration {
            return narration.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        return narrationText.isEmpty ? "Researching this work…" : narrationText
    }

    /// The collection image, with the frame the camera captured as a small inset.
    private var artworkImage: some View {
        ZStack(alignment: .bottomLeading) {
            ArtworkImageView(artwork: artwork)
                .frame(maxWidth: .infinity)
                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))

            if let capturedPhoto {
                Image(uiImage: capturedPhoto)
                    .resizable().scaledToFill()
                    .frame(width: 72, height: 72)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(.white.opacity(0.8), lineWidth: 2))
                    .padding(10)
                    .accessibilityLabel("Your view")
            }
        }
        .padding(.top, 8)
    }
}
