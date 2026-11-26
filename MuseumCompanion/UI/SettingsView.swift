import SwiftUI

/// Settings, opened from the gear on the My Artroom tab.
struct SettingsView: View {
    let model: AppModel

    @AppStorage(AppSettings.opensCameraAutomaticallyKey) private var opensCameraAutomatically = false
    @AppStorage(AppSettings.showsTimingsKey) private var showsTimings = false
    @Environment(\.dismiss) private var dismiss
    @State private var confirmsSignOut = false
    @State private var confirmsDeletion = false
    @State private var isDeleting = false
    @State private var deletionFailure: String?

    private var library: MuseumLibrary { model.library }
    private var account: Account { model.account }

    var body: some View {
        NavigationStack {
            Form {
                if let user = account.user {
                    accountSection(user)
                }
                Section {
                    Toggle("Open Camera Automatically", isOn: $opensCameraAutomatically)
                } footer: {
                    Text("Every time you open the app, the camera starts on Identify, so you can point it at an artwork without tapping Identify. If an artwork is still being narrated, the app stays on it until the narration ends.")
                }
                Section {
                    NavigationLink {
                        DownloadedMuseumsView(library: library)
                    } label: {
                        LabeledContent("Downloaded Museums", value: library.installed.count.formatted())
                    }
                } footer: {
                    Text("The camera recognizes artworks at the museums downloaded to this iPhone. Find more on the Search tab.")
                }
                if account.user != nil {
                    deleteSection
                }
                Section("Developer") {
                    Toggle("Show Timings", isOn: $showsTimings)
                }
            }
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .confirmationDialog("Sign out?", isPresented: $confirmsSignOut, titleVisibility: .visible) {
                Button("Sign Out", role: .destructive) {
                    Task { await account.signOut() }
                }
            } message: {
                Text("Your Artroom stays on your account, and your history stays on this iPhone for when you sign back in.")
            }
            .confirmationDialog("Delete your account?", isPresented: $confirmsDeletion, titleVisibility: .visible) {
                Button("Delete Account", role: .destructive) {
                    Task { await deleteAccount() }
                }
            } message: {
                Text("This permanently deletes your account, username, profile photo, Artroom and the list of people you follow, and your history on this iPhone. It can't be undone.")
            }
        }
    }

    private func accountSection(_ user: Account.User) -> some View {
        Section("Account") {
            LabeledContent("Username") { Text(verbatim: "@\(user.username)") }
            if let email = user.email {
                LabeledContent("Email", value: email)
            }
            Button("Sign Out") { confirmsSignOut = true }
        }
    }

    private var deleteSection: some View {
        Section {
            Button(role: .destructive) {
                confirmsDeletion = true
            } label: {
                HStack {
                    Text("Delete Account")
                    if isDeleting {
                        Spacer()
                        ProgressView()
                    }
                }
            }
            .disabled(isDeleting)
        } footer: {
            if let deletionFailure {
                Text(deletionFailure).foregroundStyle(.red)
            }
        }
    }

    private func deleteAccount() async {
        isDeleting = true
        deletionFailure = nil
        defer { isDeleting = false }
        do {
            try await model.deleteAccount()
        } catch {
            deletionFailure = "Couldn't delete your account. \(Account.message(for: error))"
        }
    }
}
