import Foundation
import Observation

/// The visitor's typed follow-up questions about the artwork on screen, and the answers.
/// Starts over for every new artwork.
@MainActor @Observable
final class FollowUpChat {
    let answerer: any QuestionAnswerer
    private let storyteller: Storyteller

    private(set) var artwork: Artwork?
    private(set) var turns: [ChatTurn] = []
    private(set) var isAnswering = false

    @ObservationIgnored private var task: Task<Void, Never>?

    init(answerer: any QuestionAnswerer, storyteller: Storyteller) {
        self.answerer = answerer
        self.storyteller = storyteller
    }

    var isAvailable: Bool { answerer.isAvailable }

    /// Forget the conversation; questions are now about `artwork` (nil while scanning).
    func reset(for artwork: Artwork?) {
        task?.cancel()
        task = nil
        self.artwork = artwork
        turns = []
        isAnswering = false
    }

    /// Ask about the current artwork. `narration` is what the visitor heard.
    func ask(_ question: String, narration: String) {
        let question = question.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !question.isEmpty, !isAnswering, let artwork else { return }
        let history = turns
        let turn = ChatTurn(question: question)
        turns.append(turn)
        isAnswering = true

        task = Task { [weak self, storyteller, answerer] in
            // The narration's sources when they're for this artwork; otherwise gathered now.
            let sources = await storyteller.sources(for: artwork)
            do {
                for try await text in answerer.answer(question, about: artwork, sources: sources,
                                                      narration: narration, history: history) {
                    guard let self, !Task.isCancelled else { return }
                    self.update(turn.id) { $0.answer += text }
                }
            } catch {
                guard !Task.isCancelled else { return }
                self?.update(turn.id) { $0.answer = "Sorry, I couldn't answer that just now." }
            }
            guard let self, !Task.isCancelled else { return }
            self.update(turn.id) { turn in
                turn.answer = turn.answer.trimmingCharacters(in: .whitespacesAndNewlines)
                if turn.answer.isEmpty { turn.answer = "Sorry, I don't have an answer for that." }
            }
            self.isAnswering = false
        }
    }

    private func update(_ id: ChatTurn.ID, _ change: (inout ChatTurn) -> Void) {
        guard let index = turns.firstIndex(where: { $0.id == id }) else { return }
        change(&turns[index])
    }
}
