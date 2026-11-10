// Translates the Rijksmuseum's Dutch descriptions to English once, ahead of time, with Apple's
// on-device Translation framework. The narration writer (a small on-device language model) leaves
// Dutch words in its output when it has to translate while writing; this way it only sees English.
//
// Usage: swiftc -parse-as-library -O tools/translate_descriptions.swift -o /tmp/translate_descriptions
//        /tmp/translate_descriptions data/rijks/collection.json data/rijks/translations.json
import Foundation
import Translation

@main
struct TranslateDescriptions {
    static func main() async throws {
        let input = URL(fileURLWithPath: CommandLine.arguments[1])
        let output = URL(fileURLWithPath: CommandLine.arguments[2])
        let objects = try JSONSerialization.jsonObject(with: Data(contentsOf: input)) as! [[String: Any]]
        var translations = (try? JSONSerialization.jsonObject(with: Data(contentsOf: output))) as? [String: String] ?? [:]

        let dutch = Locale.Language(identifier: "nl"), english = Locale.Language(identifier: "en")
        guard await LanguageAvailability().status(from: dutch, to: english) == .installed else {
            print("Dutch → English isn't installed: add it in System Settings › General › Language & Region › Translation Languages.")
            exit(1)
        }
        let session = TranslationSession(installedSource: dutch, target: english)

        let pending = objects.compactMap { object -> TranslationSession.Request? in
            guard let id = object["objectNumber"] as? String, translations[id] == nil,
                  let text = object["descriptionNL"] as? String, !text.isEmpty else { return nil }
            return TranslationSession.Request(sourceText: text, clientIdentifier: id)
        }
        print("\(pending.count) descriptions to translate (\(translations.count) already done)")
        let start = ContinuousClock.now
        for batch in stride(from: 0, to: pending.count, by: 50).map({ Array(pending[$0..<min($0 + 50, pending.count)]) }) {
            for response in try await session.translations(from: batch) {
                if let id = response.clientIdentifier { translations[id] = response.targetText }
            }
            try JSONSerialization.data(withJSONObject: translations, options: [.prettyPrinted, .sortedKeys]).write(to: output)
            print("  \(translations.count) translated")
        }
        print("done in \(start.duration(to: .now))")
    }
}
