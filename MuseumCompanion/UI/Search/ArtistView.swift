import SwiftUI

/// An artist's profile, like My Museum's: their portrait, a short bio from Wikipedia, their five
/// most popular works in the cloud and the five they made most recently.
struct ArtistView: View {
    let artistID: String
    /// From the list it was opened from: the name and portrait while the rest loads.
    let preview: CloudArtistSummary?
    let search: CloudSearch

    @State private var artist: CloudArtist?
    @State private var failure: String?

    var body: some View {
        ScrollView {
            VStack(spacing: 28) {
                header
                if let artist {
                    if let bio = artist.bio, !bio.isEmpty {
                        bioSection(bio, url: artist.bioURL)
                    }
                    if !artist.popular.isEmpty {
                        WorksRow(title: "Most Popular", works: artist.popular, showsYear: false)
                    }
                    if !artist.recent.isEmpty {
                        WorksRow(title: "Recent Works", works: artist.recent, showsYear: true)
                    }
                    if let credit = artist.portraitCredit {
                        portraitCredit(credit, page: artist.portraitPage)
                    }
                } else if let failure {
                    VStack(spacing: 8) {
                        Label(failure, systemImage: "wifi.exclamationmark")
                            .foregroundStyle(.secondary)
                        Button("Try Again") { Task { await load() } }
                    }
                } else {
                    ProgressView()
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .navigationTitle(name ?? "")
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
    }

    private var name: String? { artist?.name ?? preview?.name }

    private var header: some View {
        VStack(spacing: 10) {
            ArtistPortrait(url: artist?.portraitURL ?? preview?.portraitURL, name: name ?? "", size: 112)
            VStack(spacing: 4) {
                Text(name ?? " ")
                    .font(.title2.weight(.bold))
                    .multilineTextAlignment(.center)
                let lifespan = artist?.summary.lifespan ?? preview?.lifespan
                let workCount = artist?.workCount ?? preview?.workCount
                let facts = [lifespan, workCount.map { $0 == 1 ? "1 work" : "\($0.formatted()) works" }].compactMap { $0 }
                if !facts.isEmpty {
                    Text(facts.joined(separator: " · "))
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
            }
        }
        .frame(maxWidth: .infinity)
    }

    private func bioSection(_ bio: String, url: URL?) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(bio)
                .font(.body)
                .lineSpacing(3)
                .frame(maxWidth: .infinity, alignment: .leading)
            // Wikipedia's text is CC BY-SA: say where it's from, with a link.
            if let url {
                Link(destination: url) {
                    Label("From Wikipedia", systemImage: "arrow.up.right.square")
                        .font(.footnote)
                }
            } else {
                Text("From Wikipedia").font(.footnote).foregroundStyle(.secondary)
            }
        }
    }

    private func portraitCredit(_ credit: String, page: URL?) -> some View {
        Group {
            if let page {
                Link(destination: page) { Text(credit) }
            } else {
                Text(credit)
            }
        }
        .font(.caption2)
        .foregroundStyle(.secondary)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func load() async {
        failure = nil
        do {
            artist = try await search.artist(id: artistID)
        } catch {
            guard (error as? URLError)?.code != .cancelled, !(error is CancellationError) else { return }
            failure = CloudSearch.message(for: error)
        }
    }
}

/// A heading and a row of up to five works, each opening its page.
private struct WorksRow: View {
    let title: LocalizedStringKey
    let works: [CloudArtworkSummary]
    /// Under each work, the year it was made.
    let showsYear: Bool

    private let count = 5

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ProfileSectionHeader(title: title) { EmptyView() }
            HStack(alignment: .top, spacing: 8) {
                ForEach(works.prefix(count)) { work in
                    NavigationLink(value: SearchRoute.artwork(work)) {
                        VStack(spacing: 4) {
                            CloudArtworkTile(artwork: work)
                            if showsYear, let year = work.year {
                                Text(String(year))
                                    .font(.caption2.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                        }
                    }
                    .buttonStyle(.plain)
                    .frame(maxWidth: .infinity)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(work.byline.map { "\(work.title), \($0)" } ?? work.title)
                    .accessibilityAddTraits(.isLink)
                }
                // Keep the tiles a fifth of the width when there are fewer than five.
                ForEach(works.count..<max(works.count, count), id: \.self) { _ in
                    Color.clear.frame(maxWidth: .infinity)
                }
            }
        }
    }
}
