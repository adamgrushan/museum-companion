import Foundation
import FoundationModels

/// One follow-up question the visitor typed about the artwork, and the answer.
struct ChatTurn: Identifiable, Sendable, Equatable {
    let id = UUID()
    let question: String
    var answer: String = ""
}

/// Answers the visitor's follow-up questions about the artwork in front of them, from the same
/// material the narration was written from.
///
/// Swappable like `NarrationWriter`: `AppModel` picks the implementation. Every call carries all
/// it needs (the artwork, its sources, the narration the visitor heard, the conversation so far),
/// so a stateless cloud model fits as well as Apple's on-device one. A Claude implementation
/// (e.g. model `claude-opus-5-5` over the Messages API; Swift has no official SDK, so plain
/// HTTPS) would send `FollowUpPrompt.instructions` + `FollowUpPrompt.material(…)` as the system
/// prompt, `history` as alternating user/assistant messages, the question as the last user
/// message, stream the response and yield its text deltas.
protocol QuestionAnswerer: Sendable {
    /// Shown in the debug overlay.
    var name: String { get }
    /// Whether it can answer on this device right now.
    var isAvailable: Bool { get }
    /// The answer as it's generated: each element is newly generated text.
    func answer(_ question: String, about artwork: Artwork, sources: [InfoSource],
                narration: String, history: [ChatTurn]) -> AsyncThrowingStream<String, Error>
}

/// The prompt pieces any `QuestionAnswerer` can use.
enum FollowUpPrompt {
    static let instructions = """
        You are a museum audio guide answering a visitor's follow-up question about the artwork \
        in front of them. They have already heard your narration about it.

        - Answer the question they asked, directly, in one to four sentences. Lead with the answer.
        - Use only facts in the sources and the narration. If they don't answer the question, \
        say plainly that you don't know, and add the closest thing they do say if it helps.
        - Never invent names, dates, numbers, places, motives or details of the picture.
        - Talk warmly and plainly, like a knowledgeable friend. Understate; no superlatives.
        - If the question isn't about this artwork, its artist, its subject or its time, say \
        you can only help with the art in front of them.
        - Plain English with no Dutch words; no headings, lists or markdown. Write years as digits.
        """

    /// The artwork, its sources and the narration, for the start of a conversation.
    static func material(for artwork: Artwork, sources: [InfoSource], narration: String, maxSourceCharacters: Int) -> String {
        var text = FoundationModelsWriter.material(for: artwork, sources: FoundationModelsWriter.fitted(sources, to: maxSourceCharacters))
        if !narration.isEmpty {
            text += "\n### The narration the visitor heard\n\(narration)\n"
        }
        return text
    }
}

/// Apple's on-device language model (Foundation Models framework, Apple Intelligence).
///
/// Keeps one session per artwork, so follow-ups don't make the model read the sources again;
/// it starts a fresh one when the artwork or the conversation doesn't match, or the context
/// (8,192 tokens) fills up.
actor FoundationModelsAnswerer: QuestionAnswerer {
    nonisolated let name = "Apple Foundation Models"
    /// Less than the narration writer gets, to leave room in the context for the conversation.
    nonisolated let maxSourceCharacters: Int

    private var session: LanguageModelSession?
    private var sessionArtworkID: String?
    /// How many completed turns the session has seen.
    private var sessionTurns = 0

    init(maxSourceCharacters: Int = 8000) {
        self.maxSourceCharacters = maxSourceCharacters
    }

    nonisolated var isAvailable: Bool {
        FoundationModelsWriter.model.availability == .available
    }

    nonisolated func answer(_ question: String, about artwork: Artwork, sources: [InfoSource],
                            narration: String, history: [ChatTurn]) -> AsyncThrowingStream<String, Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                await self.generate(question, artwork: artwork, sources: sources, narration: narration,
                                    history: history, into: continuation)
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    private func generate(_ question: String, artwork: Artwork, sources: [InfoSource], narration: String,
                          history: [ChatTurn], into continuation: AsyncThrowingStream<String, Error>.Continuation) async {
        do {
            try await stream(question, artwork: artwork, sources: sources, narration: narration, history: history, into: continuation)
        } catch LanguageModelSession.GenerationError.exceededContextWindowSize {
            // A long conversation: start over with the sources and only the last two turns.
            session = nil
            do {
                try await stream(question, artwork: artwork, sources: sources, narration: narration,
                                 history: Array(history.suffix(2)), into: continuation)
            } catch {
                session = nil
                continuation.finish(throwing: error)
                return
            }
        } catch {
            session = nil
            continuation.finish(throwing: error)
            return
        }
        continuation.finish()
    }

    private func stream(_ question: String, artwork: Artwork, sources: [InfoSource], narration: String,
                        history: [ChatTurn], into continuation: AsyncThrowingStream<String, Error>.Continuation) async throws {
        var prompt = ""
        // Continuing the same conversation: the sources and earlier turns are already in the
        // session's transcript, so only the new question is sent.
        let continuing = session != nil && sessionArtworkID == artwork.id && sessionTurns == history.count
        if !continuing {
            session = LanguageModelSession(model: FoundationModelsWriter.model, instructions: FollowUpPrompt.instructions)
            sessionArtworkID = artwork.id
            sessionTurns = 0
            prompt = FollowUpPrompt.material(for: artwork, sources: sources, narration: narration,
                                             maxSourceCharacters: maxSourceCharacters) + "\n"
            if !history.isEmpty {
                prompt += "### The conversation so far\n"
                for turn in history { prompt += "Visitor: \(turn.question)\nYou: \(turn.answer)\n" }
                prompt += "\n"
            }
        }
        prompt += "The visitor asks: \(question)"

        guard let session else { return }
        var sent = ""
        for try await snapshot in session.streamResponse(to: prompt, options: GenerationOptions(temperature: 0.3, maximumResponseTokens: 300)) {
            let text = snapshot.content
            guard text.count > sent.count, text.hasPrefix(sent) else { continue }
            continuation.yield(String(text.dropFirst(sent.count)))
            sent = text
        }
        sessionTurns = history.count + 1
    }
}
