# Gallery redesign: handoff

Build the app to match the screen prototypes. Work on a branch, `gallery-redesign`. `main` and the tag `pre-gallery-redesign` are the app before the redesign.

## Sources
- [Artroom Screen Prototypes](https://claude.ai/artifact/UJpG4E1dCpG3eBcYh6XHHf): every screen, light and dark. The same page is in the repo as `docs/design/prototypes/screens.html`, built from `parts/` by `build.py`.
- `docs/design/prototypes/BRIEF.md`: the rules. Later "Decisions" sections override earlier ones.
- [Gallery language, draft 2](https://claude.ai/artifact/G88E49WrNzJigScEMMeeFd): the design language and why. In the repo as `docs/design/gallery-language-v2.html`.
- `docs/design/prototypes/SCREENS.md`: today's screens and where they live in the code.

## Order
1. **Foundation:** colors (wall, ink, graphite, red dot; light and After Hours), Newsreader, and the shared pieces: tombstone, red dot, star, wall colors, the View at scale screen.
2. **Screens:** Identify, artwork page, My Artroom, Search, Activity, Settings, onboarding. Once step 1 is done these are independent and can be built in parallel.
3. **New features**, each on its own:
   - Collecting: location at sign-up, museum coordinates, the 150 m check, the Collect at Museums setting.
   - View at scale: needs each work's size in the museum downloads, which they don't have today.
   - Collects in Activity (Supabase).
   - Wall colors, Play Narration Automatically, the onboarding gesture steps.

## Step 1: what's built
Everything is in `MuseumCompanion/UI/Gallery/`. To see it all, launch a debug build with `-GalleryKit YES` (add `-GalleryKitTab 0…3` to pick a tab).
- **Colors:** `.foregroundStyle(.ink)`, `.background(.wall)`, `.graphite`, `.hairline`, `.floor`, `.figure`, `.redDot`. They follow the device and the room's wall. `.roomWall(.salonRed)` hangs a screen in a room; `.wallBackground()` paints the wall behind lists and bars.
- **Type:** `.wallTitle`, `.workTitle`, `.wallText`, `.galleryBody` (the app's default), `.galleryHeadline`, `.labelTitle`, `.labelArtist`, `.detail`, `.textButton`; `.eyebrow()` for section headings; `.newsreader(size, weight:, italic:)` for anything else.
- **Pieces:**
  - Labels: `Tombstone` (full and short), `TombstoneLine`, `CollectedLine`. `TombstoneLabel` reads today's free-text `creatorInfo` and `details`.
  - Marks: `RedDot`, `InkStar`, `LikedMark`, `LikeButton`.
  - Art and the visitor: `HungWork` (true proportions, shadow, fades up as it loads), `VisitorShape`, `VisitorAvatar`, `EmptyWall`.
  - States: `EmptyRoom`, `LoadingMessage`, `ErrorMessage`, `GallerySpinner`, `ProgressRing`.
  - Controls: `.buttonStyle(.inkText)`, `.buttonStyle(.inkFill)`, `.toggleStyle(.gallery)`, `SectionHeading`, `ViewAtScaleButton`, `.confirmSheet(…)`.
- **Not yet:** the View at scale screen moved to step 3, with the work sizes it needs. `TombstoneLabel` already reads sizes from `details` where packs have them.
- **App-wide:** the app follows the device (light by day), its tint is ink and its default font is Newsreader. Identify stays dark until it's rebuilt. Existing `.font(.headline)`-style calls stay SF until each screen is rebuilt.

## Open
- How Top 5 View at scale shows there are more works to the right.
- ~~Whether iOS 26 keeps Newsreader in the glass tab bar.~~ It does, set through `UITabBarAppearance` (`UITabBarItem`'s own text attributes are ignored).
- SwiftUI ignores the AccentColor asset on iOS 27, so the app sets `.tint(.galleryInk)` on its root.
