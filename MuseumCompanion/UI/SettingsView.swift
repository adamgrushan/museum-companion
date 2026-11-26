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
                } header: {
                    heading("Identify")
                } footer: {
                    footnote("Opens to the camera, except while narration plays.")
                }
                .listRowBackground(Color.clear)
                Section {
                    NavigationLink {
                        DownloadedMuseumsView(library: library)
                    } label: {
                        LabeledContent("Downloaded Museums", value: library.installed.count.formatted())
                    }
                } header: {
                    heading("Museums")
                } footer: {
                    footnote("Identify works at downloaded museums, even offline. Find more in Search.")
                }
                .listRowBackground(Color.clear)
                if account.user != nil {
                    deleteSection
                }
                Section {
                    Toggle("Show Timing Overlay", isOn: $showsTimings)
                } header: {
                    heading("Developer")
                }
                .listRowBackground(Color.clear)
            }
            .galleryForm()
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            // Artroom's own sheet, not a system alert, for what can't be taken back.
            .confirmSheet(isPresented: $confirmsSignOut, title: "Sign out?",
                          message: "Your Artroom stays on your account. Your Visits stay on this iPhone for when you sign back in.",
                          actionTitle: "Sign Out") {
                Task { await account.signOut() }
            }
            .confirmSheet(isPresented: $confirmsDeletion, title: "Delete your account?",
                          message: "This deletes your account, username, profile photo, Artroom and the people you follow, and your Visits on this iPhone. It can't be undone.",
                          actionTitle: "Delete Account") {
                Task { await deleteAccount() }
            }
        }
    }

    private func heading(_ title: String) -> some View {
        Text(title).eyebrow()
    }

    private func footnote(_ text: String) -> some View {
        Text(text)
            .font(.detail)
            .foregroundStyle(.graphite)
    }

    private func accountSection(_ user: Account.User) -> some View {
        Section {
            LabeledContent("Username") { Text(verbatim: "@\(user.username)") }
            if let email = user.email {
                LabeledContent("Email", value: email)
            }
            Button("Sign Out") { confirmsSignOut = true }
                .foregroundStyle(.ink)
        } header: {
            heading("Account")
        }
        .listRowBackground(Color.clear)
    }

    private var deleteSection: some View {
        Section {
            Button {
                confirmsDeletion = true
            } label: {
                HStack {
                    Text("Delete Account")
                    if isDeleting {
                        Spacer()
                        GallerySpinner()
                    }
                }
            }
            .foregroundStyle(.ink)
            .disabled(isDeleting)
        } footer: {
            if let deletionFailure {
                Text(deletionFailure).font(.detail).foregroundStyle(.ink)
            }
        }
        .listRowBackground(Color.clear)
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
