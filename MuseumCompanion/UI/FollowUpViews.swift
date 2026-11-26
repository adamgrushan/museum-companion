import SwiftUI

/// Asking about the work: a line on the wall to type on, with the send button at its end.
struct FollowUpBar: View {
    let isAnswering: Bool
    let onSend: (String) -> Void

    @State private var text = ""
    @FocusState private var isFocused: Bool

    private var question: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var canSend: Bool { !question.isEmpty && !isAnswering }

    var body: some View {
        HStack(spacing: 12) {
            TextField("Ask about this work", text: $text)
                .font(.galleryBody)
                .foregroundStyle(.ink)
                .focused($isFocused)
                .submitLabel(.send)
                .onSubmit(send)
            Button(action: send) {
                Group {
                    if isAnswering {
                        GallerySpinner(size: 16)
                    } else {
                        Image(systemName: "arrow.up")
                            .font(.system(size: 15, weight: .medium))
                    }
                }
                .frame(width: 32, height: 32)
                .foregroundStyle(canSend ? AnyShapeStyle(.ink) : AnyShapeStyle(.graphite))
                .overlay(Circle().strokeBorder(.hairline, lineWidth: 1.2))
                .contentShape(Circle())
            }
            .buttonStyle(.plain)
            .disabled(!canSend)
            .accessibilityLabel("Ask")
        }
        .padding(.top, 6)
        .padding(.bottom, 9)
        .overlay(alignment: .bottom) { Rectangle().fill(.hairline).frame(height: 1) }
    }

    private func send() {
        guard canSend else { return }
        onSend(question)
        text = ""
        isFocused = false
    }
}

/// A question the visitor asked, as an italic line, and the answer as more wall text.
struct ChatTurnView: View {
    let turn: ChatTurn

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(turn.question)
                .font(.newsreader(17, italic: true, relativeTo: .body))
                .foregroundStyle(.graphite)
                .frame(maxWidth: .infinity, alignment: .leading)
            if turn.answer.isEmpty {
                Text("Thinking…")
                    .font(.wallText)
                    .foregroundStyle(.graphite)
            } else {
                WallText(text: turn.answer)
            }
        }
    }
}
