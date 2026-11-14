import SwiftUI

/// Live timings and the identifier's top guesses: the numbers that matter for the 1–2 s goal.
struct DebugOverlay: View {
    let pipeline: RecognitionPipeline
    let narrator: Narrator
    let storyteller: Storyteller
    let cameraStartTime: Duration?

    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(pipeline.identifier.name).fontWeight(.semibold)
            if let detail = pipeline.lastResult?.detail {
                Text(detail).foregroundStyle(.white.opacity(0.7))
            }
            if let indexed = pipeline.indexedCount {
                let total = pipeline.catalog.artworks.count
                row("recognizable", "\(indexed) of \(total) artworks")
                    .foregroundStyle(indexed < total ? .orange : .white)
            }
            row("voice", narrator.voiceLabel)
            row("camera start", cameraStartTime.map(ms))
            row("frames analysed", pipeline.framesAnalyzed > 0 ? "\(pipeline.framesAnalyzed)" : nil)
            row("inference", pipeline.lastResult.map { ms($0.inferenceTime) })
            row("in view → lock", pipeline.timeToLock.map(ms))
            row("lock → audio", narrator.timeToFirstAudio.map(ms))
            let report = storyteller.report
            if report.gatherTime != nil || !report.outcome.isEmpty {
                row(report.sourcesFromPack ? "pack info" : "web info", report.gatherTime.map { "\(report.webSources.count) sources · \(ms($0))" + (report.timedOut.isEmpty ? "" : " · timed out: \(report.timedOut.joined(separator: ", "))") })
                row("written 1st sentence", report.firstWrittenSentence.map(ms))
                if !report.outcome.isEmpty {
                    Text("narration: \(report.outcome)").lineLimit(2).foregroundStyle(.white.opacity(0.7))
                }
            }

            if let result = pipeline.lastResult {
                Divider().overlay(.white.opacity(0.3))
                ForEach(Array(result.candidates.prefix(3).enumerated()), id: \.offset) { index, candidate in
                    let title = pipeline.catalog.artwork(withID: candidate.artworkID)?.title ?? candidate.artworkID
                    Text("\(index + 1). \(title)  \(candidate.score, format: .number.precision(.fractionLength(3)))")
                        .lineLimit(1)
                        .foregroundStyle(index == 0 && result.isConfident ? .green : .white)
                }
            }
        }
        .font(.caption.monospaced())
        .foregroundStyle(.white)
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.black.opacity(0.55), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
    }

    private func row(_ label: String, _ value: String?) -> some View {
        HStack {
            Text(label)
            Spacer()
            Text(value ?? "–")
        }
    }

    private func ms(_ duration: Duration) -> String {
        let millis = Double(duration.components.seconds) * 1000 + Double(duration.components.attoseconds) / 1e15
        return "\(Int(millis.rounded())) ms"
    }
}
