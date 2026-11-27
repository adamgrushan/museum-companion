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
    /// Proportions / Scale, on the Works heading: the rows at one true scale, the visitor in the first.
    @State private var isScale = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                header
                    .padding(.horizontal, 24)
                if let artist {
                    if let bio = artist.bio, !bio.isEmpty {
                        bioSection(bio, url: artist.bioURL, credit: artist.portraitCredit, page: artist.portraitPage)
                            .padding(.horizontal, 24)
                            .padding(.top, 20)
                    }
                    if !artist.popular.isEmpty || !artist.recent.isEmpty {
                        HStack(alignment: .firstTextBaseline) {
                            Text("Works").eyebrow()
                            Spacer(minLength: 16)
                            ScaleSwitch(isScale: $isScale)
                        }
                        .padding(.horizontal, 24)
                        .padding(.top, 32)
                    }
                    if isScale {
                        scaleRows(artist)
                    } else {
                        if !artist.popular.isEmpty {
                            Text("Most Popular").eyebrow()
                                .padding(.horizontal, 24)
                                .padding(.top, 24)
                            WorkStrip(works: artist.popular, caption: { $0.museumName })
                                .padding(.top, 16)
                        }
                        if !artist.recent.isEmpty {
                            Text("Recent Works").eyebrow()
                                .padding(.horizontal, 24)
                                .padding(.top, 32)
                            WorkStrip(works: artist.recent, caption: { $0.year.map(String.init) })
                                .padding(.top, 16)
                        }
                    }
                } else if let failure {
                    ErrorMessage(title: "Couldn't load the artist", message: failure) { Task { await load() } }
                        .padding(.top, 40)
                } else {
                    LoadingMessage(text: "Loading…")
                        .padding(.top, 40)
                }
            }
            .padding(.bottom, 32)
        }
        .navigationBarTitleDisplayMode(.inline)
        .roomWall(.galleryWhite)
        .task { await load() }
    }

    private var name: String? { artist?.name ?? preview?.name }

    /// The portrait (a 176 pt circle, on the left like every profile photo), the name as the wall
    /// title, and their life dates and works.
    /// Most Popular and Recent Works at one true scale for the page, the visitor in the first;
    /// works whose size isn't known stay off.
    @ViewBuilder
    private func scaleRows(_ artist: CloudArtist) -> some View {
        let rows = [("Most Popular", artist.popular), ("Recent Works", artist.recent)].map { title, works in
            (title, works.compactMap { work in work.size.map { ScaleRow.Item(work: work, size: $0) } })
        }.filter { !$0.1.isEmpty }
        let scale = Hanging.scale(for: rows.flatMap { $0.1.map(\.size) })
        if rows.isEmpty {
            Text("None of these works has a known size.")
                .font(.newsreader(15, relativeTo: .subheadline))
                .foregroundStyle(.graphite)
                .padding(.horizontal, 24)
                .padding(.top, 16)
        }
        ForEach(Array(rows.enumerated()), id: \.offset) { index, row in
            Text(row.0).eyebrow()
                .padding(.horizontal, 24)
                .padding(.top, index == 0 ? 24 : 32)
            ScaleRow(items: row.1, scale: scale, visitorAtStart: index == 0)
                .padding(.top, 16)
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 0) {
            ArtistPortrait(url: artist?.portraitURL ?? preview?.portraitURL, name: name ?? "", size: 176)
                .padding(.top, 8)
            Text(name ?? " ")
                .font(.wallTitle)
                .padding(.top, 20)
            let lifespan = artist?.summary.lifespan ?? preview?.lifespan
            let workCount = artist?.workCount ?? preview?.workCount
            let facts = [lifespan, workCount.map { $0 == 1 ? "1 work" : "\($0.formatted()) works" }].compactMap { $0 }
            if !facts.isEmpty {
                Text(facts.joined(separator: " · "))
                    .font(.newsreader(15, relativeTo: .subheadline))
                    .foregroundStyle(.graphite)
                    .padding(.top, 4)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// The bio as wall text, where it's from (Wikipedia's text is CC BY-SA), and the portrait's credit.
    private func bioSection(_ bio: String, url: URL?, credit: String?, page: URL?) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            WallText(text: bio)
            if let url {
                Link(destination: url) {
                    HStack(spacing: 6) {
                        Text("From Wikipedia")
                        Image(systemName: "arrow.up.right").font(.system(size: 12, weight: .medium))
                    }
                }
                .buttonStyle(.inkText)
                .font(.newsreader(15, weight: .medium, relativeTo: .subheadline))
            } else {
                Text("From Wikipedia").font(.detail).foregroundStyle(.graphite)
            }
            if let credit {
                Group {
                    if let page { Link(destination: page) { Text(credit) } } else { Text(credit) }
                }
                .font(.detail)
                .foregroundStyle(.graphite)
                .tint(GalleryColor(token: .graphite))
            }
        }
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

