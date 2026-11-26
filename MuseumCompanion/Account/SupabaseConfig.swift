import Foundation
import Supabase

/// The Supabase project that holds accounts and profiles (supabase/schema.sql, docs/accounts.md).
/// The publishable key is meant to ship in the app: what it can do is limited by the database's
/// row-level security, not by keeping it secret.
enum SupabaseConfig {
    static let url = URL(string: "https://rstkhiyxrgbmtzhzxfzb.supabase.co")!
    static let publishableKey = "sb_publishable_G-QyOVpCjjlvAxMR1IOv_Q_8kovkfB3"

    /// False until the project's URL and key are filled in above.
    static var isConfigured: Bool {
        !publishableKey.isEmpty && url.host()?.hasPrefix("YOUR-") == false
    }

    static func makeClient() -> SupabaseClient {
        SupabaseClient(
            supabaseURL: url,
            // A placeholder keeps the client constructible before the project is set up.
            supabaseKey: isConfigured ? publishableKey : "unconfigured",
            options: SupabaseClientOptions(
                // Show the saved session at once, even offline or expired; it refreshes in the background.
                auth: .init(emitLocalSessionAsInitialSession: true)
            )
        )
    }
}
