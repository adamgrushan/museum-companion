import SwiftUI

/// Writing a note on an artwork, onto the wall, in the wall-text voice, under the work's italic
/// title. Save keeps it (graphite until something changes); Cancel, or swiping down with nothing
/// changed, leaves it. Saving it empty, or Delete Note, removes it. One note per artwork, shown on
/// every visit to it (`ArtworkPage`).
struct NoteEditor: View {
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
                VStack(alignment: .leading, spacing: 20) {
                    TextField("What did you notice?", text: $text, axis: .vertical)
                        .font(.wallText)
                        .foregroundStyle(.ink)
                        .lineLimit(6...)
                        .focused($isFocused)
                    if !original.isEmpty {
                        Button("Delete Note") { confirmsDelete = true }
                            .buttonStyle(.inkText)
                    }
                }
                .padding(.horizontal, 24)
                .padding(.top, 22)
            }
            .scrollDismissesKeyboard(.interactively)
            .toolbar {
                ToolbarItem(placement: .principal) {
                    Text(artworkTitle)
                        .font(.newsreader(17, italic: true, relativeTo: .headline))
                        .lineLimit(1)
                }
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        onSave(text)
                        dismiss()
                    }
                    .tint(hasChanges ? .galleryInk : Color(uiColor: .secondaryLabel))
                    .disabled(!hasChanges)
                }
            }
            .navigationBarTitleDisplayMode(.inline)
            .roomWall(.galleryWhite)
            .confirmSheet(isPresented: $confirmsDelete, title: "Delete this note?",
                          message: "It's removed from every visit to this work.", actionTitle: "Delete Note") {
                onSave("")
                dismiss()
            }
        }
        // Don't lose a half-written note to a stray swipe.
        .interactiveDismissDisabled(hasChanges)
        .onAppear { isFocused = true }
    }
}
