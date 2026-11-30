import Foundation
import Observation
import Supabase

/// The person using the app. Supabase Auth holds their email and password; this app keeps only
/// the session (in the Keychain, by the Supabase SDK) and their username. Everyone has an
/// account: the app opens on Welcome until they sign up or sign in.
@MainActor @Observable
final class Account {
    struct User: Equatable, Sendable {
        let id: UUID
        let email: String?
        /// Chosen at sign-up; can't be changed.
        let username: String

        /// The ID as Postgres prints it (lowercase): the user's folder in the photos bucket.
        var folder: String { id.uuidString.lowercased() }
    }

    enum State: Equatable {
        /// Reading the saved session at launch (a moment, with no network needed).
        case restoring
        case signedOut
        case signedIn(User)
    }

    enum SignUpResult {
        case signedIn
        /// The project confirms emails: the person types the code that was emailed to them
        /// (`confirmSignUp`).
        case needsCode
    }

    private(set) var state: State = .restoring
    let client: SupabaseClient
    #if DEBUG
    /// `-GalleryFakeSignUp`: a code was "confirmed", so the app goes on as if signed up (RootView).
    private(set) var hasFakeSignedUp = false
    #endif

    var user: User? {
        if case .signedIn(let user) = state { user } else { nil }
    }

    /// Someone signed in, or out: called with who's signed in now.
    @ObservationIgnored var onUserChanged: ((User?) -> Void)?
    @ObservationIgnored private var listener: Task<Void, Never>?
    /// While a password reset signs in and then sets the new password, the sign-in waits here,
    /// so Welcome stays up to show whether setting it worked.
    @ObservationIgnored private var isResettingPassword = false
    @ObservationIgnored private var heldSession: Session??
    /// The email whose reset code has been used, while its new password hasn't been set.
    @ObservationIgnored private var verifiedRecoveryEmail: String?

    init(client: SupabaseClient = SupabaseConfig.makeClient()) {
        self.client = client
    }

    /// Follows the session from now on: the saved one at launch, then every sign-in, refresh
    /// and sign-out.
    func start() {
        guard listener == nil else { return }
        guard SupabaseConfig.isConfigured else {
            state = .signedOut
            return
        }
        listener = Task { [weak self, client] in
            for await (event, session) in client.auth.authStateChanges {
                guard let self else { return }
                switch event {
                case .initialSession, .signedIn, .tokenRefreshed, .userUpdated:
                    await self.apply(session)
                case .signedOut:
                    await self.apply(nil)
                default:
                    break
                }
            }
        }
    }

    private func apply(_ session: Session?) async {
        if isResettingPassword {
            heldSession = .some(session)
            return
        }
        guard let session else {
            set(.signedOut)
            return
        }
        let user = session.user
        var username = user.userMetadata["username"]?.stringValue
        if username == nil {
            // Accounts are made with a username, so this is a fallback.
            username = try? await profileUsername(user.id)
        }
        set(.signedIn(User(id: user.id, email: user.email, username: username ?? "")))
    }

    private func set(_ state: State) {
        guard self.state != state else { return }
        let previous = user
        self.state = state
        if user?.id != previous?.id {
            onUserChanged?(user)
        }
    }

    private func profileUsername(_ id: UUID) async throws -> String {
        struct Row: Decodable { let username: String }
        let row: Row = try await client.from("profiles").select("username").eq("id", value: id).single().execute().value
        return row.username
    }

    // MARK: Signing up and in

    /// Makes an account. The database makes its profile with this username (supabase/schema.sql),
    /// so a taken username fails the sign-up.
    func signUp(username: String, email: String, password: String) async throws -> SignUpResult {
        #if DEBUG
        if GalleryDebug.fakesSignUp {
            try await Task.sleep(for: .milliseconds(600))
            return .needsCode
        }
        #endif
        try Self.requireConfigured()
        let response = try await client.auth.signUp(email: email, password: password,
                                                     data: ["username": .string(username)])
        // A new account: "How collecting works" before the location step, and the gesture steps
        // after it, show once (RootView).
        UserDefaults.standard.set(true, forKey: AppSettings.collectingStepPendingKey)
        UserDefaults.standard.set(true, forKey: AppSettings.gestureStepsPendingKey)
        switch response {
        case .session: return .signedIn
        case .user: return .needsCode
        }
    }

    /// The code from the confirmation email, when the project confirms emails.
    func confirmSignUp(email: String, code: String) async throws {
        #if DEBUG
        if GalleryDebug.fakesSignUp {
            try await Task.sleep(for: .milliseconds(600))
            UserDefaults.standard.set(true, forKey: AppSettings.collectingStepPendingKey)
            UserDefaults.standard.set(true, forKey: AppSettings.gestureStepsPendingKey)
            UserDefaults.standard.set(false, forKey: AppSettings.locationStepShownKey)
            hasFakeSignedUp = true
            return
        }
        #endif
        _ = try await client.auth.verifyOTP(email: email, token: code, type: .signup)
    }

    func signIn(email: String, password: String) async throws {
        try Self.requireConfigured()
        _ = try await client.auth.signIn(email: email, password: password)
    }

    /// Emails a code to set a new password with (`resetPassword`).
    func sendPasswordReset(to email: String) async throws {
        try Self.requireConfigured()
        try await client.auth.resetPasswordForEmail(email)
    }

    /// Signs in with the emailed code and sets the new password. If setting it fails, calling
    /// again doesn't need the code again (it only works once); `cancelPasswordReset` gives up.
    func resetPassword(email: String, code: String, newPassword: String) async throws {
        isResettingPassword = true
        if verifiedRecoveryEmail != email {
            do {
                _ = try await client.auth.verifyOTP(email: email, token: code, type: .recovery)
            } catch {
                finishPasswordReset()
                throw error
            }
            verifiedRecoveryEmail = email
        }
        do {
            _ = try await client.auth.update(user: UserAttributes(password: newPassword))
        } catch let error as AuthError where error.errorCode == .samePassword {
            // It's already that password: nothing to change.
        }
        finishPasswordReset()
    }

    /// Leaves a password reset that didn't finish: signs out of the session its code started.
    func cancelPasswordReset() async {
        guard isResettingPassword else { return }
        let wasVerified = verifiedRecoveryEmail != nil
        heldSession = nil
        finishPasswordReset()
        if wasVerified { await signOut() }
    }

    private func finishPasswordReset() {
        isResettingPassword = false
        verifiedRecoveryEmail = nil
        if let held = heldSession {
            heldSession = nil
            Task { await apply(held) }
        }
    }

    /// Signs out on this iPhone only.
    func signOut() async {
        try? await client.auth.signOut(scope: .local)
        set(.signedOut)
    }

    /// Deletes the account and everything stored with it: the profile photo first (the
    /// database can't remove files), then the account, whose profile goes with it.
    func deleteAccount() async throws {
        guard let user else { return }
        let photos = client.storage.from(Self.photoBucket)
        let files = try await photos.list(path: user.folder)
        let paths = files.map { "\(user.folder)/\($0.name)" }
        if !paths.isEmpty {
            _ = try await photos.remove(paths: paths)
        }
        try await client.rpc("delete_account").execute()
        try? await client.auth.signOut(scope: .local)
        set(.signedOut)
    }

    // MARK: Usernames

    /// Why a username can't be used as typed, or nil if it can (whether it's taken is
    /// `isUsernameAvailable`). Usernames are lowercase; the sign-up form lowercases as you type.
    static func usernameProblem(_ name: String) -> String? {
        if name.count < 3 { return "At least 3 characters." }
        if name.count > 20 { return "At most 20 characters." }
        if name.wholeMatch(of: /[a-z0-9_]+/) == nil { return "Only letters, numbers and underscores." }
        return nil
    }

    func isUsernameAvailable(_ name: String) async throws -> Bool {
        #if DEBUG
        if GalleryDebug.fakesSignUp {
            try await Task.sleep(for: .milliseconds(300))
            return true
        }
        #endif
        try Self.requireConfigured()
        return try await client.rpc("username_available", params: ["name": name]).execute().value
    }

    // MARK: Messages

    /// What to tell the person when signing up or in fails.
    static func message(for error: any Error) -> String {
        if let error = error as? AuthError {
            switch error.errorCode {
            case .invalidCredentials:
                return "That email and password don't match an account."
            case .emailExists, .userAlreadyExists:
                return "There's already an account with that email. Sign in instead."
            case .otpExpired:
                return "That code is wrong or has expired. Ask for a new one."
            case .overEmailSendRateLimit:
                return "Too many emails have been sent. Try again in a few minutes."
            case .samePassword:
                return "Choose a password you haven't used before."
            default:
                // The profile couldn't be made: almost always a username taken a moment ago.
                if error.message.localizedCaseInsensitiveContains("database error saving new user") {
                    return "That username was just taken. Choose another."
                }
                return error.message
            }
        }
        if error is URLError {
            return "Couldn't reach the server. Check your connection and try again."
        }
        if let error = error as? NotConfigured {
            return error.localizedDescription
        }
        return error.localizedDescription
    }

    struct NotConfigured: LocalizedError {
        var errorDescription: String? {
            "Accounts aren't set up in this build yet (SupabaseConfig.swift)."
        }
    }

    private static func requireConfigured() throws {
        guard SupabaseConfig.isConfigured else { throw NotConfigured() }
    }

    // MARK: Profile photos

    static let photoBucket = "avatars"

    /// A profile photo's address, from its path in the photos bucket.
    func photoURL(_ path: String?) -> URL? {
        guard let path else { return nil }
        return try? client.storage.from(Self.photoBucket).getPublicURL(path: path)
    }
}
