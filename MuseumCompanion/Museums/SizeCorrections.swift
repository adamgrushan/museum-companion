import Foundation
import Synchronization

/// Corrected sizes for works whose museum download has a wrong one (a unit read wrong) or none,
/// from `v1/sizes.json` beside the museum list (tools/sizes/build_corrections.py). Labels and View
/// at scale use them over the size in a download's text. Kept on this iPhone between launches and
/// refreshed only when the file has changed.
enum SizeCorrections {
    private static let sizes = Mutex<[String: TombstoneLabel.Size]>([:])

    /// The corrected size of a work, by artwork ID ("rijksmuseum/SK-C-5"), if it has one.
    static func size(for artworkID: String) -> TombstoneLabel.Size? {
        sizes.withLock { $0[artworkID] }
    }

    private struct Document: Decodable {
        let formatVersion: Int
        let sizes: [String: [Double]]
    }

    private static var cacheURL: URL {
        URL.cachesDirectory.appending(path: "sizes.json")
    }

    private static var remoteURL: URL {
        CloudConfig.catalogURL.deletingLastPathComponent().appending(path: "sizes.json")
    }

    private static let etagKey = "sizeCorrectionsETag"

    /// Reads the copy kept on this iPhone: quick, and done before the museums' labels are built.
    static func loadSaved() {
        if let data = try? Data(contentsOf: cacheURL) { adopt(data) }
    }

    /// Fetches a newer copy, if there is one, and keeps it for next time.
    static func refresh() async {
        var request = URLRequest(url: remoteURL)
        if FileManager.default.fileExists(atPath: cacheURL.path(percentEncoded: false)),
           let etag = UserDefaults.standard.string(forKey: etagKey) {
            request.setValue(etag, forHTTPHeaderField: "If-None-Match")
        }
        guard let (data, response) = try? await URLSession.shared.data(for: request),
              let http = response as? HTTPURLResponse, http.statusCode == 200, adopt(data) else { return }
        try? data.write(to: cacheURL, options: .atomic)
        UserDefaults.standard.set(http.value(forHTTPHeaderField: "ETag"), forKey: etagKey)
    }

    @discardableResult
    private static func adopt(_ data: Data) -> Bool {
        guard let document = try? JSONDecoder().decode(Document.self, from: data), document.formatVersion == 1 else {
            return false
        }
        var decoded: [String: TombstoneLabel.Size] = [:]
        decoded.reserveCapacity(document.sizes.count)
        for (id, size) in document.sizes where size.count == 2 && size[0] > 0 && size[1] > 0 {
            decoded[id] = TombstoneLabel.Size(heightCM: size[0], widthCM: size[1])
        }
        sizes.withLock { $0 = decoded }
        return true
    }
}
