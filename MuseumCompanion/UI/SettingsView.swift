import SwiftUI

/// Settings, opened from the gear on the My Artroom tab.
struct SettingsView: View {
    let model: AppModel

    @AppStorage(AppSettings.opensCameraAutomaticallyKey) private var opensCameraAutomatically = false
    @AppStorage(AppSettings.takesPhotoKey) private var takesPhoto = AppSettings.takesPhotoDefault
    @AppStorage(AppSettings.playsNarrationAutomaticallyKey) private var playsNarrationAutomatically = false
    @AppStorage(AppSettings.showsTimingsKey) private var showsTimings = false
    @AppStorage(AppSettings.collectsAtMuseumsKey) private var collectsAtMuseums = true
    @State private var asksToTurnOnLocation = false
    @Environment(\.openURL) private var openURL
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
                    Toggle("Take a Photo to Identify", isOn: $takesPhoto)
                } footer: {
                    footnote("Identify opens the camera with a shutter. Works you collect keep your photo, on top of the museum's image: swipe to switch.")
                }
                .listRowBackground(Color.clear)
                Section {
                    Toggle("Play Narration Automatically", isOn: $playsNarrationAutomatically)
                } footer: {
                    footnote("Reads the narration aloud as soon as a work is identified.")
                }
                .listRowBackground(Color.clear)
                Section {
                    Toggle("Collect at Museums", isOn: collecting)
                } footer: {
                    Text("Identify a work where it hangs to collect it.\u{2009}\(Text(Image(systemName: "circle.fill")).font(.system(size: 7)).foregroundStyle(.redDot)) Location is checked only when you identify.")
                        .font(.detail)
                        .foregroundStyle(.graphite)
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
            .confirmSheet(isPresented: $asksToTurnOnLocation, title: "Turn on Location",
                          message: "Collecting needs your location, with Precise Location on. Turn it on in Settings.",
                          actionTitle: "Open Settings") {
                if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) }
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

    /// On while Location is allowed with Precise on. Turning it on asks iOS when it hasn't asked;
    /// when Location was denied, or Precise is off, Artroom's own sheet points to Settings.
    private var collecting: Binding<Bool> {
        Binding {
            collectsAtMuseums && model.locator.access == .precise
        } set: { isOn in
            collectsAtMuseums = isOn
            guard isOn else { return }
            switch model.locator.access {
            case .notAsked: Task { await model.locator.requestAccess() }
            case .denied, .approximate: asksToTurnOnLocation = true
            case .precise: break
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
