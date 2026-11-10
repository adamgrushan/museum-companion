import SwiftUI

/// The pill-shaped text field for typing a follow-up question about the artwork.
struct FollowUpBar: View {
    let isAnswering: Bool
    let onSend: (String) -> Void

    @State private var text = ""
    @FocusState private var isFocused: Bool

    private var question: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var canSend: Bool { !question.isEmpty && !isAnswering }

    var body: some View {
        HStack(spacing: 6) {
            TextField("Ask about this artwork", text: $text)
                .focused($isFocused)
                .submitLabel(.send)
                .onSubmit(send)
                .padding(.leading, 18)
                .padding(.vertical, 12)
            Button(action: send) {
                Group {
                    if isAnswering {
                        ProgressView().controlSize(.small)
                    } else {
                        Image(systemName: "arrow.up.circle.fill")
                            .font(.title)
                            .symbolRenderingMode(.hierarchical)
                    }
                }
                .frame(width: 36, height: 36)
            }
            .disabled(!canSend)
            .padding(.trailing, 6)
            .accessibilityLabel("Ask")
        }
        .background(Color(white: 0.16), in: Capsule())
        .overlay(Capsule().strokeBorder(.white.opacity(0.08)))
    }

    private func send() {
        guard canSend else { return }
        onSend(question)
        text = ""
        isFocused = false
    }
}

/// A question the visitor asked, and the answer as it arrives.
struct ChatTurnView: View {
    let turn: ChatTurn

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(turn.question)
                .font(.callout.weight(.medium))
                .padding(.horizontal, 14)
                .padding(.vertical, 9)
                .background(Color.accentColor.opacity(0.28), in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                .frame(maxWidth: .infinity, alignment: .trailing)
                .padding(.leading, 48)
            if turn.answer.isEmpty {
                Text("Thinking…")
                    .font(.body)
                    .foregroundStyle(.secondary)
            } else {
                Text(turn.answer)
                    .font(.body)
                    .lineSpacing(3)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }
}
