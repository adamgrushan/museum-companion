import SwiftUI

/// The visitor's own note on an artwork: the note, tapped to edit, or a button to add one. One
/// note per artwork, shown on every visit to it, and read from the history each time, so an edit
/// shows at once wherever the artwork is on screen.
struct ArtworkNoteSection: View {
    let history: IdentificationHistory
    let artworkID: String
    let artworkTitle: String

    @State private var isEditing = false

    var body: some View {
        let note = history.note(for: artworkID)
        Group {
            if let note {
                Button { isEditing = true } label: {
                    VStack(alignment: .leading, spacing: 6) {
                        Label("Your Note", systemImage: "note.text")
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(.secondary)
                        Text(note)
                            .font(.body)
                            .foregroundStyle(.primary)
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .padding(14)
                    .background(Color(uiColor: .secondarySystemBackground),
                                in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
                .buttonStyle(.plain)
                .accessibilityElement(children: .combine)
                .accessibilityHint("Edit your note")
            } else {
                Button { isEditing = true } label: {
                    Label("Add a Note", systemImage: "square.and.pencil")
                }
                .buttonStyle(.bordered)
            }
        }
        .sheet(isPresented: $isEditing) {
            NoteEditor(original: note ?? "", artworkTitle: artworkTitle) { text in
                history.setNote(text, forArtwork: artworkID)
            }
            .onAppear { history.noteEditorOpened() }
            .onDisappear { history.noteEditorClosed() }
        }
    }
}

/// Writing a note: Save keeps it, Cancel (or swiping down with nothing changed) leaves it.
/// Saving it empty, or Delete Note, removes it.
private struct NoteEditor: View {
    let original: String
    let artworkTitle: String
    let onSave: (String) -> Void

    @State private var text: String
    @State private var confirmsDelete = false
    @FocusState private var isFocused: Bool
    @Environment(\.dismiss) private var dismiss

    init(original: String, artworkTitle: String, onSave: @escaping (String) -> Void) {
        self.original = original
        self.artworkTitle = artworkTitle
        self.onSave = onSave
        _text = State(initialValue: original)
    }

    private var hasChanges: Bool { text != original }

    var body: some View {
        NavigationStack {
            ScrollView {
                TextField("What did you notice? How did it make you feel?", text: $text, axis: .vertical)
                    .font(.body)
                    .lineLimit(6...)
                    .focused($isFocused)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 12)
                if !original.isEmpty {
                    Button("Delete Note", role: .destructive) { confirmsDelete = true }
                        .padding(.top, 8)
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(artworkTitle)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        onSave(text)
                        dismiss()
                    }
                    .disabled(!hasChanges)
                }
            }
            .confirmationDialog("Delete this note?", isPresented: $confirmsDelete, titleVisibility: .visible) {
                Button("Delete Note", role: .destructive) {
                    onSave("")
                    dismiss()
                }
            }
        }
        // Don't lose a half-written note to a stray swipe.
        .interactiveDismissDisabled(hasChanges)
        .onAppear { isFocused = true }
    }
}
