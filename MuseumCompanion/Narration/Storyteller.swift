import Foundation
import NaturalLanguage
import Observation

/// Decides what is said about an artwork and produces it as a stream of sentences, so the
/// narrator can start speaking the first one while the rest is still being written.
///
/// - A narration written ahead of time (it came with the museum's pack): the title and artist,
///   then that narration. Nothing is researched or written on the phone.
/// - Otherwise: the title and artist straight away (covering the research and writing time),
///   then a narration written live by the `NarrationWriter` from the museum's texts plus the
///   sources that came with the pack, or without those, the open web. If the writer isn't
///   available or fails, the museum's English text, or failing that the start of the best
///   source, is read instead.
@MainActor @Observable
final class Storyteller {
    /// What happened during the latest narration, for the debug overlay.
    struct Report: Equatable {
        /// The sources beyond the museum's own texts: from the web, or from the pack (`sourcesFromPack`).
        var webSources: [String] = []
        /// The sources came with the museum's pack, so nothing was looked up on the web.
        var sourcesFromPack = false
        var timedOut: [String] = []
        var gatherTime: Duration?
        /// From the artwork being recognized to the writer's first complete sentence.
        var firstWrittenSentence: Duration?
        var outcome: String = ""
    }

    let writer: any NarrationWriter
    let gatherer: ArtworkInfoGatherer
    private(set) var report = Report()
    /// Whether the current narration is still being researched or written.
    private(set) var isWriting = false
    /// The current narration as written (the voice may still be catching up), for follow-up questions.
    private(set) var writtenNarration = ""

    /// The latest gathered material, reused for follow-up questions about the same artwork.
    @ObservationIgnored private var gathered: (artworkID: String, info: GatheredInfo)?
    /// Bumped per narration so a cancelled one can't clear `isWriting` for the next.
    @ObservationIgnored private var narrationID = 0
    /// Called with the full text once a narration has been written to the end (not when cancelled).
    @ObservationIgnored var onNarrationWritten: ((Artwork, String) -> Void)?

    init(writer: any NarrationWriter = FoundationModelsWriter(), gatherer: ArtworkInfoGatherer = ArtworkInfoGatherer()) {
        self.writer = writer
        self.gatherer = gatherer
    }

    func prewarm() async {
        await writer.prewarm()
    }

    /// The material about `artwork`: what the narration was written from if it's the same
    /// artwork, otherwise gathered now (a narration written ahead of time gathers nothing).
    func sources(for artwork: Artwork) async -> [InfoSource] {
        if let gathered, gathered.artworkID == artwork.id { return gathered.info.sources }
        let info = await gatherer.gather(for: artwork)
        gathered = (artwork.id, info)
        return info.sources
    }

    func sentences(for artwork: Artwork) -> AsyncStream<String> {
        report = Report()
        narrationID += 1
        let id = narrationID
        isWriting = true
        writtenNarration = ""
        let start = ContinuousClock.now
        return AsyncStream { continuation in
            let task = Task { @MainActor in
                // Every sentence is passed through `forSpeech` so the voice reads years naturally.
                let (spoken, finish) = AsyncStream.makeStream(of: String.self)
                let relay = Task {
                    for await sentence in spoken {
                        if id == self.narrationID { self.writtenNarration += (self.writtenNarration.isEmpty ? "" : " ") + sentence }
                        continuation.yield(Self.forSpeech(sentence))
                    }
                }
                if artwork.hasStoredNarration {
                    finish.yield(Self.storedIntro(for: artwork))
                    for sentence in Self.sentences(in: artwork.narration ?? "") {
                        finish.yield(sentence)
                    }
                    report.outcome = "stored narration"
                } else {
                    finish.yield(Self.intro(for: artwork))
                    await self.generatedNarration(for: artwork, start: start, into: finish)
                }
                finish.finish()
                await relay.value
                if id == self.narrationID {
                    self.isWriting = false
                    if !Task.isCancelled { self.onNarrationWritten?(artwork, self.writtenNarration) }
                }
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    private func generatedNarration(for artwork: Artwork, start: ContinuousClock.Instant,
                                    into continuation: AsyncStream<String>.Continuation) async {
        let info = await gatherer.gather(for: artwork)
        gathered = (artwork.id, info)
        report.gatherTime = info.elapsed
        report.webSources = info.sources.map(\.name).filter { !$0.hasPrefix(artwork.museumName) }
        report.sourcesFromPack = !artwork.sources.isEmpty
        report.timedOut = info.timedOut
        guard !Task.isCancelled else { return }

        guard writer.isAvailable else {
            report.outcome = "writer unavailable: reading sources"
            Self.fallback(for: artwork, info: info).forEach { continuation.yield($0) }
            return
        }

        var splitter = SentenceSplitter()
        var spoken: Set<String> = []
        var spokeAnything = false
        func speak(_ sentence: String) {
            guard let sentence = Self.cleaned(sentence), spoken.insert(sentence).inserted else { return }
            if report.firstWrittenSentence == nil { report.firstWrittenSentence = .now - start }
            continuation.yield(sentence)
            spokeAnything = true
        }
        do {
            for try await text in writer.write(about: artwork, from: info.sources) {
                splitter.append(text).forEach(speak)
            }
            splitter.flush().map(speak)
            report.outcome = writer.name
        } catch {
            report.outcome = "writer failed (\(error.localizedDescription)): reading sources"
            if !spokeAnything {
                Self.fallback(for: artwork, info: info).forEach { continuation.yield($0) }
            }
        }
    }

    /// Title, artist and date: said immediately, and long enough to cover most of the research
    /// and writing time.
    static func intro(for artwork: Artwork) -> String {
        let title = spokenTitle(for: artwork)
        guard let creator = artwork.creatorInfo ?? artwork.artist, !creator.isEmpty else { return title + "." }
        return "\(title), by \(speakable(creator))."
    }

    /// Title and artist before a narration written ahead of time, which tells the dates itself
    /// when they matter: "The Night Watch, by Rembrandt van Rijn."
    static func storedIntro(for artwork: Artwork) -> String {
        let title = spokenTitle(for: artwork)
        guard let artist = artwork.artist?.trimmingCharacters(in: .whitespacesAndNewlines), !artist.isEmpty else {
            return title + "."
        }
        return "\(title), by \(artist)."
    }

    /// Catalogue date shorthand read the way a person would say it: "c. 1690 - c. 1720" → "circa 1690 to circa 1720".
    nonisolated static func speakable(_ text: String) -> String {
        text.replacingOccurrences(of: #"\bc\.\s*"#, with: "circa ", options: .regularExpression)
            .replacingOccurrences(of: #"\s+-\s+"#, with: " to ", options: .regularExpression)
    }

    /// Museum titles can be long ("The Night Watch Militia Company of District II under the Command
    /// of Captain Frans Banninck Cocq"); a work's Wikipedia article title is its common name.
    static func spokenTitle(for artwork: Artwork) -> String {
        guard let article = artwork.wikipediaTitle else { return artwork.title }
        let common = article.replacingOccurrences(of: #"\s*\([^)]*\)$"#, with: "", options: .regularExpression)
        return common.count < artwork.title.count ? common : artwork.title
    }

    /// Without a writer: the museum's wall text or English description, or the first few
    /// sentences of the best Wikipedia article (from the pack or the web).
    static func fallback(for artwork: Artwork, info: GatheredInfo) -> [String] {
        if let gallery = artwork.galleryText, !gallery.isEmpty {
            return sentences(in: gallery)
        }
        if let english = artwork.writeup, !english.isEmpty {
            return sentences(in: english)
        }
        if let web = info.sources.first(where: { $0.name.contains("Wikipedia") && $0.kind == .work })
            ?? info.sources.first(where: { $0.name.contains("Wikipedia") }) {
            return Array(sentences(in: web.text).prefix(4))
        }
        return artwork.details.map { [$0 + "."] } ?? []
    }

    /// A written sentence as it should be spoken, or nil to skip it. The small model sometimes
    /// starts lowercase, copies a label or phrase from its plan ("Look for: …", "The surprising
    /// fact is that…"), talks about its sources ("None of the sources say…"), and leans on
    /// rhetorical "What if…?" lines and "Imagine…" openings however it's instructed.
    static func cleaned(_ sentence: String) -> String? {
        let text = sentence.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: #"^(Big idea|Opening|Story|Look for|Ending):\s*"#, with: "", options: [.regularExpression, .caseInsensitive])
            .replacingOccurrences(of: #"^The (most )?surprising (fact|thing|truth) (here )?is( that)?,?\s*"#, with: "", options: [.regularExpression, .caseInsensitive])
            // "Imagine a winter so cold…" → "A winter so cold…": the model's favourite opening.
            .replacingOccurrences(of: #"^Imagine (?=(a|an|the|this|that|two|three|hundreds)\b)"#, with: "", options: .regularExpression)
        guard let first = text.first,
              !(text.hasPrefix("What if") && text.hasSuffix("?")),
              text.range(of: #"\bsources?\b"#, options: [.regularExpression, .caseInsensitive]) == nil else { return nil }
        return first.uppercased() + text.dropFirst()
    }

    /// Years read the way people say them ("1642" → "sixteen forty-two", "1660s" → "sixteen
    /// sixties"). The writer copies digits from its sources more reliably than it spells them.
    nonisolated static func forSpeech(_ text: String) -> String {
        guard let pattern = try? NSRegularExpression(pattern: #"\b(1[0-9])([0-9]{2})(s?)\b"#) else { return text }
        var result = text
        // Replace from the end so earlier ranges stay valid.
        for match in pattern.matches(in: text, range: NSRange(text.startIndex..., in: text)).reversed() {
            let string = text as NSString
            guard let century = Int(string.substring(with: match.range(at: 1))),
                  let rest = Int(string.substring(with: match.range(at: 2))),
                  let range = Range(match.range, in: result) else { continue }
            let plural = match.range(at: 3).length > 0
            var words: String
            switch rest {
            case 0: words = numberWords(century) + (plural ? " hundreds" : " hundred")
            case 1..<10: words = numberWords(century) + " oh " + numberWords(rest)
            default:
                words = numberWords(century) + " " + numberWords(rest)
                if plural { words = words.hasSuffix("y") ? String(words.dropLast()) + "ies" : words + "s" }
            }
            result.replaceSubrange(range, with: words)
        }
        return result
    }

    private nonisolated static func numberWords(_ n: Int) -> String {
        let ones = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
        let tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
        if n < 20 { return ones[n] }
        return tens[n / 10] + (n % 10 == 0 ? "" : "-" + ones[n % 10])
    }

    static func sentences(in text: String) -> [String] {
        let tokenizer = NLTokenizer(unit: .sentence)
        tokenizer.string = text
        return tokenizer.tokens(for: text.startIndex..<text.endIndex)
            .map { text[$0].trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    }
}

/// Cuts streaming text into sentences as soon as each one is complete.
struct SentenceSplitter {
    private var buffer = ""
    /// Very short pieces (often from abbreviations like "St.") wait to join the next sentence.
    private let minimumLength = 24

    mutating func append(_ text: String) -> [String] {
        buffer += text
        var sentences: [String] = []
        var searchStart = buffer.startIndex
        while let end = buffer.range(of: #"[.!?]["'”’)\]]?\s+"#, options: .regularExpression, range: searchStart..<buffer.endIndex) {
            let candidate = buffer[..<end.upperBound].trimmingCharacters(in: .whitespacesAndNewlines)
            if candidate.count < minimumLength {
                searchStart = end.upperBound
                continue
            }
            sentences.append(candidate)
            buffer = String(buffer[end.upperBound...])
            searchStart = buffer.startIndex
        }
        return sentences
    }

    mutating func flush() -> String? {
        let rest = buffer.trimmingCharacters(in: .whitespacesAndNewlines)
        buffer = ""
        return rest.isEmpty ? nil : rest
    }
}
