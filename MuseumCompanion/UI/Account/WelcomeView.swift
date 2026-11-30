import SwiftUI

/// What the app opens on until you have an account: make one, or sign in. Supabase keeps the email
/// and password; everyone else sees only your username and your museum.
struct WelcomeView: View {
    let account: Account

    private enum Route: Hashable {
        case signUp
        case signIn
        case resetPassword(email: String)
    }

    @State private var path: [Route] = []

    var body: some View {
        NavigationStack(path: $path) {
            VStack(spacing: 0) {
                Spacer(minLength: 24)
                WelcomeScene()
                    .padding(.horizontal, -24)
                VStack(alignment: .leading, spacing: 8) {
                    Text("Artroom")
                        .font(.wallTitle)
                    Text("Curate a room of the art you love, and visit everyone else's.")
                        .font(.wallText)
                        .foregroundStyle(.graphite)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 32)
                Spacer(minLength: 24)
                VStack(spacing: 6) {
                    NavigationLink("Create Account", value: Route.signUp)
                        .buttonStyle(.inkFill)
                    NavigationLink("Sign In", value: Route.signIn)
                        .buttonStyle(.inkText)
                        .frame(maxWidth: .infinity, minHeight: 48)
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 16)
            .roomWall(.galleryWhite)
            .navigationDestination(for: Route.self) { route in
                switch route {
                case .signUp:
                    SignUpView(account: account)
                case .signIn:
                    SignInView(account: account) { email in path.append(.resetPassword(email: email)) }
                case .resetPassword(let email):
                    ResetPasswordView(account: account, email: email)
                }
            }
        }
    }
}

/// The icon, walked into: its painting on the wall, the visitor on the floor before it.
private struct WelcomeScene: View {
    var body: some View {
        GeometryReader { proxy in
            let width = proxy.size.width
            ZStack(alignment: .top) {
                // The floor, as in the icon.
                VStack(spacing: 0) {
                    Spacer()
                    Rectangle().fill(.floorLine).frame(height: 2)
                    Rectangle().fill(.floor)
                        .overlay {
                            Rectangle().fill(.floorDeep)
                                .mask(LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom))
                        }
                        .frame(height: 96)
                }
                IconPainting()
                    .frame(width: 168, height: 208)
                    .position(x: width / 2 - 18, y: 100)
                VisitorShape()
                    .fill(.figure)
                    .frame(width: 66, height: 168)
                    .position(x: width / 2 + 82, y: 230)
            }
        }
        .frame(height: 330)
        .accessibilityHidden(true)
    }
}

/// The icon's painting: red and orange bands, glowing at the edges, with the only shadow on the wall.
private struct IconPainting: View {
    var body: some View {
        let edge = Color.hex(0xB32B1E)
        LinearGradient(stops: [
            .init(color: edge, location: 0), .init(color: edge, location: 0.05),
            .init(color: .hex(0xF6A348), location: 0.11), .init(color: .hex(0xF6A348), location: 0.49),
            .init(color: .hex(0x7E1C16), location: 0.56), .init(color: .hex(0x7E1C16), location: 0.65),
            .init(color: .hex(0xDE3B26), location: 0.72), .init(color: .hex(0xDE3B26), location: 0.92),
            .init(color: edge, location: 0.97), .init(color: edge, location: 1),
        ], startPoint: .top, endPoint: .bottom)
        .overlay(Rectangle().strokeBorder(edge.opacity(0.6), lineWidth: 6).blur(radius: 5))
        .clipped()
        .modifier(ArtShadow())
    }
}

private struct ArtShadow: ViewModifier {
    @Environment(\.galleryPalette) private var palette

    func body(content: Content) -> some View {
        content.shadow(color: palette.artShadow, radius: 8, x: 5, y: 8)
    }
}

// MARK: - Sign up

private struct SignUpView: View {
    let account: Account

    @State private var username = ""
    @State private var email = ""
    @State private var password = ""
    @State private var availability: Availability = .unknown
    @State private var isWorking = false
    @State private var failure: String?
    /// The project confirms emails: the code's on its way to this address.
    @State private var codeEmail: String?
    @State private var code = ""
    @FocusState private var focus: Field?

    private enum Field { case username, email, password, code }

    private enum Availability: Equatable {
        case unknown, checking, available, taken
        case failed(String)
    }

    private var usernameProblem: String? {
        username.isEmpty ? nil : Account.usernameProblem(username)
    }

    private var canSubmit: Bool {
        guard Account.usernameProblem(username) == nil, availability != .taken, !isWorking else { return false }
        #if DEBUG
        // A fake sign-up needs only a username.
        if GalleryDebug.fakesSignUp { return true }
        #endif
        return SignInFields.isEmail(email) && password.count >= SignInFields.minimumPasswordLength
    }

    var body: some View {
        Form {
            if let codeEmail {
                confirmation(codeEmail)
            } else {
                fields
            }
        }
        .galleryForm()
        .navigationTitle(codeEmail == nil ? "Create Account" : "Check Your Email")
        .navigationBarTitleDisplayMode(.inline)
        .disabled(isWorking)
        .onAppear { focus = .username }
        .task(id: username) { await checkUsername() }
    }

    @ViewBuilder
    private var fields: some View {
        Section {
            HStack(spacing: 2) {
                Text("@").foregroundStyle(.secondary)
                TextField("username", text: $username)
                    .textContentType(.username)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .focused($focus, equals: .username)
                    .submitLabel(.next)
                    .onSubmit { focus = .email }
                    .onChange(of: username) { _, name in
                        // Usernames are lowercase, with no spaces.
                        let cleaned = name.lowercased().filter { !$0.isWhitespace && $0 != "@" }
                        if cleaned != name { username = cleaned }
                    }
            }
        } header: {
            Text("Username").eyebrow()
        } footer: {
            usernameStatus
        }
        .listRowBackground(Color.clear)

        Section {
            TextField("Email", text: $email)
                .textContentType(.emailAddress)
                .keyboardType(.emailAddress)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .focused($focus, equals: .email)
                .submitLabel(.next)
                .onSubmit { focus = .password }
            SecureField("Password", text: $password)
                .textContentType(.newPassword)
                .focused($focus, equals: .password)
                .submitLabel(.go)
                .onSubmit { if canSubmit { Task { await signUp() } } }
        } footer: {
            Text("At least \(SignInFields.minimumPasswordLength) characters. Your email stays private.")
        }
        .listRowBackground(Color.clear)

        Section {
            SubmitButton(title: "Create Account", isWorking: isWorking) { Task { await signUp() } }
                .disabled(!canSubmit)
        } footer: {
            if let failure { Text(failure).foregroundStyle(.ink) }
        }
        .listRowBackground(Color.clear)
    }

    @ViewBuilder
    private var usernameStatus: some View {
        if let usernameProblem {
            Text(usernameProblem)
        } else {
            switch availability {
            case .unknown:
                Text("Letters, numbers and underscores. It can't be changed.")
            case .checking:
                Text("Checking…")
            case .available:
                Label("@\(username) is available", systemImage: "checkmark.circle.fill")
                    .foregroundStyle(.green)
            case .taken:
                Label("@\(username) is taken", systemImage: "xmark.circle.fill")
                    .foregroundStyle(.ink)
            case .failed(let message):
                Text(message)
            }
        }
    }

    @ViewBuilder
    private func confirmation(_ address: String) -> some View {
        Section {
            TextField("Code", text: $code)
                .textContentType(.oneTimeCode)
                .keyboardType(.numberPad)
                .focused($focus, equals: .code)
        } footer: {
            Text("Enter the code sent to \(address) to finish making your account.")
        }
        .listRowBackground(Color.clear)
        Section {
            SubmitButton(title: "Continue", isWorking: isWorking) {
                Task { await confirm(address) }
            }
            .disabled(code.count < 6 || isWorking)
        } footer: {
            if let failure { Text(failure).foregroundStyle(.ink) }
        }
        .listRowBackground(Color.clear)
    }

    private func checkUsername() async {
        guard Account.usernameProblem(username) == nil else {
            availability = .unknown
            return
        }
        availability = .checking
        // Wait for typing to settle.
        try? await Task.sleep(for: .milliseconds(400))
        guard !Task.isCancelled else { return }
        do {
            let isAvailable = try await account.isUsernameAvailable(username)
            guard !Task.isCancelled else { return }
            availability = isAvailable ? .available : .taken
        } catch {
            guard !Task.isCancelled else { return }
            availability = .failed(Account.message(for: error))
        }
    }

    private func signUp() async {
        isWorking = true
        failure = nil
        defer { isWorking = false }
        do {
            var address = email.trimmingCharacters(in: .whitespaces)
            #if DEBUG
            if GalleryDebug.fakesSignUp, address.isEmpty { address = "you@example.com" }
            #endif
            switch try await account.signUp(username: username, email: address, password: password) {
            case .signedIn:
                break // Welcome goes away.
            case .needsCode:
                codeEmail = address
                focus = .code
            }
        } catch {
            failure = Account.message(for: error)
        }
    }

    private func confirm(_ address: String) async {
        isWorking = true
        failure = nil
        defer { isWorking = false }
        do {
            try await account.confirmSignUp(email: address, code: code.trimmingCharacters(in: .whitespaces))
        } catch {
            failure = Account.message(for: error)
        }
    }
}

// MARK: - Sign in

private struct SignInView: View {
    let account: Account
    let onForgotPassword: (_ email: String) -> Void

    @State private var email = ""
    @State private var password = ""
    @State private var isWorking = false
    @State private var failure: String?
    @FocusState private var focus: Field?

    private enum Field { case email, password }

    private var canSubmit: Bool {
        SignInFields.isEmail(email) && !password.isEmpty && !isWorking
    }

    var body: some View {
        Form {
            Section {
                TextField("Email", text: $email)
                    .textContentType(.username)
                    .keyboardType(.emailAddress)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .focused($focus, equals: .email)
                    .submitLabel(.next)
                    .onSubmit { focus = .password }
                SecureField("Password", text: $password)
                    .textContentType(.password)
                    .focused($focus, equals: .password)
                    .submitLabel(.go)
                    .onSubmit { if canSubmit { Task { await signIn() } } }
            }
            .listRowBackground(Color.clear)
            Section {
                SubmitButton(title: "Sign In", isWorking: isWorking) { Task { await signIn() } }
                    .disabled(!canSubmit)
            } footer: {
                if let failure { Text(failure).foregroundStyle(.ink) }
            }
            .listRowBackground(Color.clear)
            Section {
                Button("Forgot Password?") {
                    onForgotPassword(email.trimmingCharacters(in: .whitespaces))
                }
            }
            .listRowBackground(Color.clear)
        }
        .galleryForm()
        .navigationTitle("Sign In")
        .navigationBarTitleDisplayMode(.inline)
        .disabled(isWorking)
        .onAppear { focus = .email }
    }

    private func signIn() async {
        isWorking = true
        failure = nil
        defer { isWorking = false }
        do {
            try await account.signIn(email: email.trimmingCharacters(in: .whitespaces), password: password)
        } catch {
            failure = Account.message(for: error)
        }
    }
}

// MARK: - Reset password

/// Emails a code, then sets a new password with it (and signs in).
private struct ResetPasswordView: View {
    let account: Account

    @State private var email: String
    @State private var codeSent = false
    @State private var code = ""
    @State private var newPassword = ""
    @State private var isWorking = false
    @State private var failure: String?

    init(account: Account, email: String) {
        self.account = account
        _email = State(initialValue: email)
    }

    var body: some View {
        Form {
            Section {
                TextField("Email", text: $email)
                    .textContentType(.username)
                    .keyboardType(.emailAddress)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .disabled(codeSent)
            } footer: {
                if !codeSent {
                    Text("We'll email you a code to set a new password with.")
                }
            }
            .listRowBackground(Color.clear)
            if codeSent {
                Section {
                    TextField("Code", text: $code)
                        .textContentType(.oneTimeCode)
                        .keyboardType(.numberPad)
                    SecureField("New Password", text: $newPassword)
                        .textContentType(.newPassword)
                } footer: {
                    Text("Enter the code sent to \(email) and a new password of at least \(SignInFields.minimumPasswordLength) characters.")
                }
                .listRowBackground(Color.clear)
                Section {
                    SubmitButton(title: "Set Password", isWorking: isWorking) { Task { await reset() } }
                        .disabled(code.count < 6 || newPassword.count < SignInFields.minimumPasswordLength || isWorking)
                } footer: {
                    if let failure { Text(failure).foregroundStyle(.ink) }
                }
                .listRowBackground(Color.clear)
            } else {
                Section {
                    SubmitButton(title: "Send Code", isWorking: isWorking) { Task { await sendCode() } }
                        .disabled(!SignInFields.isEmail(email) || isWorking)
                } footer: {
                    if let failure { Text(failure).foregroundStyle(.ink) }
                }
                .listRowBackground(Color.clear)
            }
        }
        .galleryForm()
        .navigationTitle("Reset Password")
        .navigationBarTitleDisplayMode(.inline)
        .onDisappear {
            // Backed out after the code was used but before the password was set.
            Task { await account.cancelPasswordReset() }
        }
    }

    private func sendCode() async {
        isWorking = true
        failure = nil
        defer { isWorking = false }
        do {
            email = email.trimmingCharacters(in: .whitespaces)
            try await account.sendPasswordReset(to: email)
            codeSent = true
        } catch {
            failure = Account.message(for: error)
        }
    }

    private func reset() async {
        isWorking = true
        failure = nil
        defer { isWorking = false }
        do {
            try await account.resetPassword(email: email, code: code.trimmingCharacters(in: .whitespaces),
                                            newPassword: newPassword)
        } catch {
            failure = Account.message(for: error)
        }
    }
}

// MARK: - Shared pieces

private enum SignInFields {
    static let minimumPasswordLength = 8

    /// Roughly an email address: something@something.something. The server has the final word.
    static func isEmail(_ text: String) -> Bool {
        text.trimmingCharacters(in: .whitespaces).wholeMatch(of: /[^@\s]+@[^@\s]+\.[^@\s]+/) != nil
    }
}

/// A form's main button, with a spinner while it works.
private struct SubmitButton: View {
    let title: LocalizedStringKey
    let isWorking: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 10) {
                Text(title)
                if isWorking {
                    GallerySpinner(size: 16, color: GalleryColor(token: .wall))
                }
            }
        }
        .buttonStyle(.inkFill)
        .listRowInsets(EdgeInsets(top: 8, leading: 20, bottom: 8, trailing: 20))
    }
}
