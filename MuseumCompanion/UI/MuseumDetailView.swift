import SwiftUI

/// A museum's page: where it is, what its download holds, and the thing to do with it now
/// (download, cancel, update, retry or remove).
///
/// It looks the museum up by ID on every redraw, so it follows the download and catalog
/// refreshes. It also works for an installed museum the catalog doesn't list (offline, or
/// dropped from it): that page shows what's installed, and the museum can only be removed.
struct MuseumDetailView: View {
    let library: MuseumLibrary
    let museumID: String

    @State private var confirmsRemove = false
    @State private var isRemoving = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Group {
            if let museum {
                page(museum)
            } else {
                ContentUnavailableView("Museum not found", systemImage: "building.columns",
                                       description: Text("It's no longer in the museum list or on this iPhone."))
            }
        }
        .navigationBarTitleDisplayMode(.inline)
    }

    /// The catalog's entry when it lists the museum, otherwise the installed copy.
    private var museum: MuseumDetailSummary? {
        let installed = library.installed[museumID]
        if let listed = library.cloudMuseum(withID: museumID) {
            return MuseumDetailSummary(listed: listed, installed: installed, status: library.status(of: listed))
        }
        if let installed {
            let website = library.packs.first { $0.manifest.museum.id == museumID }?.manifest.museum.website
            return MuseumDetailSummary(installed: installed, website: website)
        }
        return nil
    }

    private func page(_ museum: MuseumDetailSummary) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                header(museum)
                actions(museum)
                facts(museum)
                Text("Download museums before your visit. Recognition and narration then work without a connection.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 24)
        }
    }

    private func header(_ museum: MuseumDetailSummary) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(museum.name)
                .font(.largeTitle.weight(.bold))
                .accessibilityAddTraits(.isHeader)
            if let location = museum.location {
                Text(location)
                    .font(.title3)
                    .foregroundStyle(.secondary)
            }
            if let website = museum.website {
                Link(destination: website) {
                    Label(Self.displayName(of: website), systemImage: "arrow.up.right.square")
                        .font(.subheadline)
                }
                .padding(.top, 2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 8)
    }

    // MARK: Actions

    /// One action matching the status, plus Remove whenever the museum is installed and not
    /// mid-download (so it's also there next to Update or Try Again).
    private func actions(_ museum: MuseumDetailSummary) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            switch museum.status {
            case .available(let size):
                primaryButton("Download (\(MuseumDownloadFormat.size(size)))") { download(museum) }
            case .downloading(let fraction):
                progress(fraction)
                secondaryButton("Cancel Download") { library.cancelDownload(of: museumID) }
            case .installing:
                Button {} label: {
                    HStack(spacing: 8) {
                        ProgressView()
                        Text("Installing…")
                    }
                    .font(.headline)
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .disabled(true)
            case .installed:
                // The library says "installed" when the catalog's newer pack needs a newer app.
                if museum.updateNeedsNewerApp {
                    note("Update Museum Companion to get this museum's latest version.")
                }
            case .updateAvailable(_, let size):
                primaryButton("Update (\(MuseumDownloadFormat.size(size)))") { download(museum) }
            case .failed(let message):
                Label(message, systemImage: "exclamationmark.triangle")
                    .font(.callout)
                    .foregroundStyle(.secondary)
                primaryButton("Try Again") { download(museum) }
            case .comingSoon:
                if !museum.isInstalled {
                    note("This museum isn't available to download yet.")
                }
            case .needsAppUpdate:
                note("Update Museum Companion to download this museum.")
            }
            if museum.canRemove {
                removeButton(museum)
            }
        }
    }

    /// The download's progress bar, with the percentage (or that it's starting) underneath.
    private func progress(_ fraction: Double?) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            ProgressView(value: min(max(fraction ?? 0, 0), 1))
            Text(fraction.map { "Downloading… \(MuseumDownloadFormat.percent($0))%" } ?? "Starting download…")
                .font(.footnote.monospacedDigit())
                .foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Downloading")
        .accessibilityValue(fraction.map { "\(MuseumDownloadFormat.percent($0)) percent" } ?? "Starting")
    }

    private func primaryButton(_ title: LocalizedStringKey, action: @escaping @MainActor () -> Void) -> some View {
        Button(action: action) {
            Text(title)
                .font(.headline)
                .frame(maxWidth: .infinity)
        }
        .buttonStyle(.borderedProminent)
        .controlSize(.large)
    }

    private func secondaryButton(_ title: LocalizedStringKey, action: @escaping @MainActor () -> Void) -> some View {
        Button(action: action) {
            Text(title)
                .font(.headline)
                .frame(maxWidth: .infinity)
        }
        .buttonStyle(.bordered)
        .controlSize(.large)
    }

    private func removeButton(_ museum: MuseumDetailSummary) -> some View {
        Button(role: .destructive) {
            confirmsRemove = true
        } label: {
            Text("Remove from This iPhone")
                .font(.headline)
                .frame(maxWidth: .infinity)
        }
        .buttonStyle(.bordered)
        .controlSize(.large)
        .disabled(isRemoving)
        .confirmationDialog("Remove \(museum.name)?", isPresented: $confirmsRemove, titleVisibility: .visible) {
            Button("Remove", role: .destructive, action: remove)
        } message: {
            Text("You can download it again at any time.")
        }
    }

    private func note(_ text: LocalizedStringKey) -> some View {
        Text(text)
            .font(.callout)
            .foregroundStyle(.secondary)
    }

    private func download(_ museum: MuseumDetailSummary) {
        guard let listed = museum.listed else { return }
        library.download(listed)
    }

    private func remove() {
        isRemoving = true
        // A museum the catalog doesn't list has nothing left to show once removed: leave its
        // page now rather than flash "not found". The removal carries on without this view.
        if library.cloudMuseum(withID: museumID) == nil {
            dismiss()
        }
        Task {
            await library.remove(museumID)
            isRemoving = false
        }
    }

    // MARK: Facts

    @ViewBuilder
    private func facts(_ museum: MuseumDetailSummary) -> some View {
        let facts = museum.facts
        if !facts.isEmpty {
            VStack(spacing: 0) {
                ForEach(facts.indices, id: \.self) { index in
                    if index > 0 {
                        Divider()
                    }
                    MuseumFactRow(label: facts[index].label, value: facts[index].value)
                }
            }
            .padding(.horizontal, 16)
            .background(.fill.tertiary, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
    }

    /// "rijksmuseum.nl" for https://www.rijksmuseum.nl/en.
    private static func displayName(of url: URL) -> String {
        guard var host = url.host() else { return url.absoluteString }
        if host.hasPrefix("www.") {
            host.removeFirst(4)
        }
        return host
    }
}

/// What a museum's page shows, from its catalog entry or, for an installed museum the catalog
/// doesn't list, from what's installed.
private struct MuseumDetailSummary {
    let name: String
    let location: String?
    let website: URL?
    let artworkCount: Int?
    /// Only for a pack this app can use.
    let downloadSize: Int64?
    let lastUpdated: Date?
    let sizeOnDisk: Int64?
    let status: MuseumLibrary.Status
    /// The catalog's entry, which downloading needs.
    let listed: CloudMuseum?
    let isInstalled: Bool
    /// Installed, and the catalog has another version that only a newer app can use.
    let updateNeedsNewerApp: Bool

    init(listed: CloudMuseum, installed: InstalledMuseum?, status: MuseumLibrary.Status) {
        name = listed.name
        location = listed.location
        website = Self.webURL(listed.website)
        artworkCount = listed.pack?.artworkCount ?? installed?.artworkCount
        downloadSize = listed.packIsCompatible ? listed.pack?.size : nil
        lastUpdated = listed.pack?.builtAt ?? installed?.builtAt
        sizeOnDisk = installed?.sizeOnDisk
        self.status = status
        self.listed = listed
        isInstalled = installed != nil
        if let installed, let pack = listed.pack {
            updateNeedsNewerApp = !listed.packIsCompatible && pack.version != installed.version
        } else {
            updateNeedsNewerApp = false
        }
    }

    init(installed: InstalledMuseum, website: String?) {
        name = installed.name
        location = installed.location
        self.website = Self.webURL(website)
        artworkCount = installed.artworkCount
        downloadSize = nil
        lastUpdated = installed.builtAt
        sizeOnDisk = installed.sizeOnDisk
        status = .installed(installed)
        listed = nil
        isInstalled = true
        updateNeedsNewerApp = false
    }

    /// Installed and not being downloaded or installed again.
    var canRemove: Bool {
        guard isInstalled else { return false }
        switch status {
        case .downloading, .installing: return false
        default: return true
        }
    }

    /// Artworks, download size, last updated and size on this iPhone: whichever are known.
    var facts: [(label: LocalizedStringKey, value: String)] {
        var facts: [(label: LocalizedStringKey, value: String)] = []
        if let artworkCount {
            facts.append(("Artworks", artworkCount.formatted()))
        }
        if let downloadSize {
            facts.append(("Download size", MuseumDownloadFormat.size(downloadSize)))
        }
        if let lastUpdated {
            facts.append(("Last updated", lastUpdated.formatted(date: .abbreviated, time: .omitted)))
        }
        if let sizeOnDisk {
            facts.append(("Size on this iPhone", MuseumDownloadFormat.size(sizeOnDisk)))
        }
        return facts
    }

    /// The museum's website, if it's a web address: catalog data comes from outside the app, and
    /// the link shouldn't open anything else.
    private static func webURL(_ string: String?) -> URL? {
        guard let string, let url = URL(string: string), let scheme = url.scheme?.lowercased(),
              scheme == "https" || scheme == "http", url.host() != nil else { return nil }
        return url
    }
}

/// "Artworks    764", stacked at the largest text sizes.
private struct MuseumFactRow: View {
    let label: LocalizedStringKey
    let value: String

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        Group {
            if dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 2) {
                    Text(label)
                    Text(value)
                        .foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text(label)
                    Spacer(minLength: 0)
                    Text(value)
                        .foregroundStyle(.secondary)
                }
            }
        }
        .padding(.vertical, 11)
        .accessibilityElement(children: .combine)
    }
}
