import Foundation
import FoundationModels

/// Writes the spoken narration for an artwork from gathered source material.
///
/// This is the swappable "synthesize" step: Apple's on-device Foundation Model is the first
/// implementation; another model (on device or in the cloud) only needs to implement this.
protocol NarrationWriter: Sendable {
    /// Shown in the debug overlay.
    var name: String { get }
    /// Whether the writer can run on this device right now.
    var isAvailable: Bool { get }
    /// Load the model ahead of time so the first narration doesn't pay for it.
    func prewarm() async
    /// The narration as it's generated: each element is newly generated text.
    func write(about artwork: Artwork, from sources: [InfoSource]) -> AsyncThrowingStream<String, Error>
}

/// Apple's on-device language model (Foundation Models framework, Apple Intelligence).
///
/// With `planFirst`, two steps in one session: it plans the story (one big idea, the facts that
/// carry it, what to look at, how to end), then writes the narration from that plan.
actor FoundationModelsWriter: NarrationWriter {
    nonisolated let name: String
    nonisolated let planFirst: Bool
    /// Most characters of source material in the prompt. The on-device model's context is 8,192
    /// tokens (about 3.7 characters each), shared with the instructions, the plan and the narration;
    /// and the time to the first sentence grows with the prompt.
    nonisolated let maxSourceCharacters: Int

    /// The latest plan, for the debug overlay and the research probe.
    private(set) var lastPlan: String?
    /// A session with the model already loaded, kept ready for the next narration.
    private var readySession: LanguageModelSession?
    /// Which of `openings` the next narration uses.
    private var nextOpening = 0

    init(planFirst: Bool = true, maxSourceCharacters: Int = 10_000) {
        self.planFirst = planFirst
        self.maxSourceCharacters = maxSourceCharacters
        self.name = planFirst ? "Apple Foundation Models (plan, then write)" : "Apple Foundation Models"
    }

    nonisolated var isAvailable: Bool {
        Self.model.availability == .available
    }

    /// Based on the BC Museums Association's "The Art of Writing for Exhibitions" (Tilden's
    /// interpretive principles: reveal, provoke, find the story, share your passion, be brief).
    static let instructions = """
        You write the commentary for a museum audio guide. A visitor is standing in front of one \
        artwork with headphones on, and has just heard its title, artist and date. Your job is to \
        find the story in this artwork and tell it well, the way a gifted guide would.

        Find the story:
        - Choose one big idea: the single most surprising, human or revealing thing the sources \
        actually say about this work, not your own interpretation. Build everything around it, \
        and leave out facts that don't serve it.
        - Reveal, don't describe. The visitor can already see the picture. Tell them what they \
        can't see: who these people were, why it was made, what was happening at the time, what \
        changed, went wrong or was discovered later.
        - Use the artwork as a doorway to a larger story about people, a place or a moment in history.
        - Focus their eyes. When a source mentions a detail in the picture that matters to the \
        story, tell them where to look.
        - Leave them thinking. End on a statement that lands the big idea or makes them look again.

        Tell it well:
        - Speak warmly, like a knowledgeable friend standing beside the visitor. Share your \
        enthusiasm through what you choose to tell, not through praise.
        - Open with a strong first sentence that pulls them in. Never open with the title, the \
        artist's name, the date, "This painting", "Imagine" or by telling them where they are standing.
        - Use plain words a twelve-year-old would follow. Mix short sentences with longer ones.
        - Understate. No hype and no superlatives such as masterpiece, stunning, iconic or \
        "one of the most famous". Let the facts carry the wonder.
        - Ask a question only if a visitor would genuinely wonder it, and never end on one. Use \
        humour only if the material is funny, and lightly.
        - Be brief. Every sentence must earn its place; never pad.

        Stay true:
        - Use only facts stated in the sources. Never invent names, dates, numbers, places, \
        motives, feelings or details of the picture.
        - Some sources are about the artist's life in general or about other works. Only say \
        something is about this artwork if a source clearly says so.
        - If the sources disagree or are unsure, say so or leave it out.
        - Leave out measurements, materials, inventory numbers, literature and where the work \
        hangs now.

        Format: plain spoken English with no Dutch words; no headings, lists, markdown or \
        parentheses. Write years as digits, like 1642.
        """

    static func planRequest(opening: String) -> String {
        """


        Before writing, plan the story. Reply with exactly these five lines:
        Big idea: the one big idea, as the sources state it
        Opening: a first sentence that pulls the listener in. \(opening); if the sources don't \
        support that, start straight in on the most surprising fact. Don't begin with "Imagine", \
        "Picture" or "You".
        Story: the facts that carry it, in the order to reveal them
        Look for: a detail in the picture that a source mentions, or "none"
        Ending: the closing thought, as a statement, not a question
        """
    }

    /// Ways to open, taken in turn so consecutive stops on a tour never begin the same way: left
    /// to itself the model opens nearly every narration with "Imagine…".
    static let openings = [
        "Start with a plain statement of the most surprising fact in the sources",
        "Start with a person: someone shown in the work, who commissioned it or who made it",
        "Start with a moment in time: a year or an event the sources tie to this work",
        "Start by pointing the visitor to one detail in the picture that a source mentions",
        "Start with what happened to the work after it was made",
    ]


    /// The sources are supplied text being retold, which is what the permissive guardrails are
    /// for: the default ones refuse museum texts about executions, battles or even children.
    static let model = SystemLanguageModel(guardrails: .permissiveContentTransformations)

    static func newSession() -> LanguageModelSession {
        LanguageModelSession(model: model, instructions: instructions)
    }

    func prewarm() async {
        guard isAvailable, readySession == nil else { return }
        let session = Self.newSession()
        session.prewarm()
        readySession = session
    }

    nonisolated func write(about artwork: Artwork, from sources: [InfoSource]) -> AsyncThrowingStream<String, Error> {
        let fitted = Self.fitted(sources, to: maxSourceCharacters)
        let material = Self.material(for: artwork, sources: fitted)
        let length = Self.sentenceTarget(for: fitted)
        return AsyncThrowingStream { continuation in
            let task = Task { await self.generate(material: material, length: length, into: continuation) }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    private func generate(material: String, length: String, into continuation: AsyncThrowingStream<String, Error>.Continuation) async {
        let session = readySession ?? Self.newSession()
        readySession = nil // each narration gets a fresh conversation
        lastPlan = nil
        let opening = Self.openings[nextOpening % Self.openings.count]
        nextOpening += 1
        do {
            let prompt: String
            if planFirst {
                lastPlan = try await session.respond(to: material + Self.planRequest(opening: opening),
                                                     options: GenerationOptions(temperature: 0.3, maximumResponseTokens: 300)).content
                prompt = "Now write the narration from your plan, in \(length) sentences, in your own words. Start with your opening and finish with your ending."
            } else {
                prompt = material + "\n\nWrite the narration in \(length) sentences."
            }
            var sent = ""
            let stream = session.streamResponse(to: prompt, options: GenerationOptions(temperature: 0.5, maximumResponseTokens: 450))
            for try await snapshot in stream {
                let text = snapshot.content
                guard text.count > sent.count, text.hasPrefix(sent) else { continue }
                continuation.yield(String(text.dropFirst(sent.count)))
                sent = text
            }
            continuation.finish()
        } catch {
            continuation.finish(throwing: error)
        }
        await prewarm()
    }

    /// The artwork and its sources, most trustworthy and most specific first.
    static func material(for artwork: Artwork, sources: [InfoSource]) -> String {
        var text = "Artwork: \(artwork.title)\n"
        if let creator = artwork.creatorInfo { text += "Artist and date: \(Storyteller.speakable(creator))\n" }
        text += "\nSources:\n"
        for source in sources {
            text += "\n### \(source.name)\n\(source.text)\n"
        }
        return text
    }

    /// Keeps the sources within the character budget, giving it out in source order (the
    /// museum's texts first, the artist's article last) and trimming at sentence boundaries.
    static func fitted(_ sources: [InfoSource], to budget: Int) -> [InfoSource] {
        var remaining = budget
        var kept: [InfoSource] = []
        for source in sources {
            guard remaining >= 300 else { break }
            let text = ArtworkInfoGatherer.trimmed(source.text, to: remaining)
            kept.append(InfoSource(name: source.name, text: text, kind: source.kind))
            remaining -= text.count
        }
        return kept
    }

    /// Asking for a fixed length makes the model pad thin sources with invented detail, so the
    /// length follows how much there is to say about *this work* (the artist's life doesn't count).
    static func sentenceTarget(for sources: [InfoSource]) -> String {
        let aboutTheWork = sources
            .filter { $0.kind == .work || $0.kind == .subject }
            .reduce(0) { $0 + $1.text.count }
        switch aboutTheWork {
        case ..<400: return "3 to 4"
        case ..<1500: return "4 to 6"
        default: return "6 to 8"
        }
    }
}
