import SwiftUI

/// The page for an identified artwork (the shared `ArtworkPage`): the work, its label, Like and
/// the note, then the narration (a narration written live appears as it's written), the visitor's
/// follow-up questions and their answers. Play and Identify float above the tab bar. Shown until the
/// visitor taps Identify to scan the next one.
struct ArtworkDetailView: View {
    let artwork: Artwork
    /// The downloaded museums: where the label finds the museum's city.
    let catalog: ArtworkCatalog
    /// The photo the work was identified from. Shown by Identify's sign, not on the page.
    let capturedPhoto: UIImage?
    let narrationText: String
    let isSpeaking: Bool
    let chat: FollowUpChat
    /// Where Like saves the artwork.
    let myMuseum: MyMuseum
    /// Where the visitor's note on the artwork is kept.
    let history: IdentificationHistory
    /// Show the question bar: the narration has been written and a model can answer.
    let canAsk: Bool
    let onAsk: (String) -> Void
    let onReplay: () -> Void
    let onStop: () -> Void
    let onIdentify: () -> Void
    /// Whether this identification collected the work, and if not, the line saying why.
    var collectResult: CollectResult?

    @Environment(\.openURL) private var openURL

    var body: some View {
        ScrollViewReader { scroller in
            ScrollView {
                ArtworkPage(work: .artwork(artwork), viewer: ArtworkImageSource(artwork),
                            label: TombstoneLabel(artwork, city: catalog.city(ofMuseum: artwork.museumID)),
                            collectedOn: collectResult == .collected ? history.collectedDate(for: artwork.id) ?? .now : nil,
                            likeItem: SavedArtwork(artwork), myMuseum: myMuseum, notes: history,
                            labelLine: labelLine) {
                    narration
                } footer: {
                    conversation
                }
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
                    .padding(.bottom, 12)
            }
        }
        .roomWall(.galleryWhite)
    }

    private static let askBarID = "ask-bar"

    /// Why this identification wasn't collected, under the label: not for a work already in your
    /// Collection from an earlier visit (its label says when it was collected).
    private var labelLine: LabelLine? {
        guard let line = collectResult?.labelLine, history.collectedDate(for: artwork.id) == nil else { return nil }
        let settings: (() -> Void)? = line.opensSettings ? { openSettings() } : nil
        return LabelLine(text: line.text, settings: settings)
    }

    private func openSettings() {
        if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) }
    }

    /// The narration: whole when it was written ahead of time, else what's been written so far.
    @ViewBuilder private var narration: some View {
        if artwork.hasStoredNarration, let stored = artwork.narration {
            WallText(text: stored.trimmingCharacters(in: .whitespacesAndNewlines), title: artwork.title)
        } else if narrationText.isEmpty {
            Text("Researching this work…")
                .font(.wallText)
                .foregroundStyle(.graphite)
        } else {
            WallText(text: narrationText, title: artwork.title)
                .animation(.default, value: narrationText)
        }
    }

    /// Questions and answers (they belong to this work, so they hang with its text), the line to
    /// ask on, and the museum's page.
    private var conversation: some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(chat.turns) { turn in
                ChatTurnView(turn: turn)
                    .id(turn.id)
                    .padding(.top, 34)
            }
            if canAsk {
                FollowUpBar(isAnswering: chat.isAnswering, onSend: onAsk)
                    .id(Self.askBarID)
                    .transition(.opacity)
                    .padding(.top, 30)
            }
            if let url = artwork.url {
                MuseumWebsiteLink(museum: artwork.museumName, url: url)
                    .padding(.top, 26)
            }
        }
    }

    /// Play (Stop while it's reading aloud, Play again after) and Identify, on glass.
    private var buttons: some View {
        HStack(spacing: 10) {
            Button {
                isSpeaking ? onStop() : onReplay()
            } label: {
                Label(isSpeaking ? "Stop" : "Play again", systemImage: isSpeaking ? "stop.fill" : "play.fill")
                    .frame(maxWidth: .infinity, minHeight: 40)
            }
            .frame(width: 150)
            Button(action: onIdentify) {
                Label("Identify", systemImage: "viewfinder")
                    .frame(maxWidth: .infinity, minHeight: 40)
            }
        }
        .font(.newsreader(16, weight: .medium, relativeTo: .callout))
        .foregroundStyle(.ink)
        .buttonStyle(.glass)
        .buttonBorderShape(.capsule)
    }
}
