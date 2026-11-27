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
- **Checking screens without an account:** debug builds launched with `-GallerySkipSignIn YES` show the tabs while signed out. `-GalleryScreen identify-result` (or `saved`, `search`) opens one screen with sample data.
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

## Step 2: progress
- **Artwork page:** done. `ArtworkPage` (`UI/ArtworkPage.swift`) is shared by Identify's result, the saved page and Search's page. The viewer opens on the wall color; the note editor and follow-up questions are on the wall. Search's page shows your visit and note when you've seen the work. Not yet: the artist and museum links on Identify's result (it has no navigation stack).
- **Identify:** done. The wall with the camera off: a small-caps sign (Ready, Preparing the Rijksmuseum · 64%, Point at a work, Identified with your photo), faint aim corners, one line on what Identify covers, the ink Identify button. First run is the empty room. The timing overlay is a developer setting in Settings (Show Timings), off by default. Not checked: scanning over a live camera (the simulator has none).
- **Rooms:** done. My Artroom and other people's Artrooms share `UI/Room/RoomViews.swift`: the header, Top 5 hung in one line at true proportions on a wall you scroll sideways (outlines with nails for empty slots; Edit shows Replace and Remove; long-press does too), Collection (its empty line until collecting arrives in step 3), Liked on a center line with "All 12 liked works", and the Visits row. The Liked page hangs pairs on center lines with short labels. Visits (formerly History) has no Clear, as decided. The Top 5 picker lists Liked, Visits and All works with true-proportion thumbnails. Not yet (step 3): View at scale buttons, the Wall Color row and sheet, red dots.
- **Search and Activity:** done. Browse rows are short walls of works at true proportions with italic titles; results put Artworks first, in rows of three on center lines, then Artists, Museums and People as plain rows (People first for a query starting with @). The artist page has a 176 pt portrait on the left, the name as the wall title and the bio as wall text. Activity's title opens Following and Find People; the feed is one sentence per entry ("@maya liked *The Milkmaid* ★") with the works hung small under it, by day. Following's Unfollow is ink. Not checked: the Activity feed with real likes (needs a signed-in account that follows people). Not yet (step 3): Proportions / Scale, collects in Activity, the artist page's hang by year.
- **Way in and back of house:** done. Welcome walks into the icon (its painting on the wall, the visitor on the floor) with Create Account as the ink button and Sign In as text. The account forms, Settings and Downloaded Museums sit on the wall with `galleryForm()`: hairlines, eyebrow headings, ink switches, ink error lines, the ink submit button. Sign Out, Delete Account and Remove a museum ask on Artroom's own sheet. Museum rows show their status in ink ("Ready for your visit", Update and Try Again as text buttons). The museum page has the name as the wall title and its facts as detail lines. Not yet: the museum's highlights wall (needs a source for each museum's best-known works), Collect at Museums and Play Narration Automatically (step 3).
- **Found while testing:** opening a museum from Settings › Downloaded Museums does nothing (SwiftUI: "A navigationDestination for MuseumListRoute was declared earlier on the stack"). The same push exists in the old app, so it's likely not from the redesign. Opening museums from Search works.
- **Data note for View at scale:** some packs have sizes off by ten (the Orangerie's *Water Lilies* read 2000 × 12750 cm; they're 200 × 1275).

## Step 3: progress
- **Collecting:** built. Location is read only while identifying (`App/MuseumLocator.swift`): within 150 m of the museum's position (plus the reading's margin, up to 100 m), the camera collects the work ("Collected today" and the red dot). Away, the label says "Not collected: you weren't at the …. It's in your Visits."; with Precise off near a museum, "Turn on Precise Location to collect works here." and Settings. Photos never collect ("Not collected from a photo. It's in your Visits." at the museum). The location step follows sign-up, and shows once at sign-in on an iPhone where iOS hasn't asked. Settings has Collect at Museums. Collection hangs salon style in both rooms, with "All N works"; Visits groups by place and day; the Top 5 picker has Collection, Liked and Everything else in Visits.
  - **Needs running:** `supabase/updates/2026-11-26-collection.sql` adds the profile's `collection` column. Until it runs, the app keeps working; other people just don't see your Collection.
  - **Not checked:** the camera at a real museum, the Precise-off line and the "Turn on Location" sheet (the simulator gives precise location), and the Collection reaching another account (needs the SQL and two accounts). Debug builds take `-GalleryPhotoCollects YES` to let a photo stand in for the camera.
- **Collects in Activity:** built. The feed shows likes and collects together, by day: "@jonas collected *The Night Watch* at the Rijksmuseum" with the red dot, several collects at one museum on one day in one sentence, the mark right after the last word. It reads a new function, `friend_activity_with_collects`; `friend_activity` stays unchanged for older apps, which would otherwise show collects as likes.
  - **Needs running:** `supabase/updates/2026-11-26-activity-collects.sql`. Until it runs, Activity shows likes only, as before.
  - **Not checked:** the real feed (needs the SQL and two accounts, one following the other). Debug builds show a sample with `-GalleryScreen activity`.
- **View at scale, part 1:** built (`UI/Scale/`). Press and hold a work on any artwork page: a ring fills under the finger, then the work settles from its place to its true size beside the 170 cm visitor, with its full label on the floor; Close plays it back. Top 5, Collection and Liked have View at scale across from their headings (yours and other people's) and at the top right of the full pages: a wall you swipe sideways that snaps to each work, the visitor walking to the gap beside it, behind the art, the label changing to match. One scale per view; pinch to zoom in around your fingers, drag to look around, double-tap to go back (a wall of works holds still while zoomed in). Sizes come from the museum's download, from what was saved with the work (saved works now keep their size), or from Search's details; works without one stay off the wall, and long-press does nothing on their pages. Sizes over 20 m are read as millimeters (a stopgap). Debug: `-GalleryScreen scale`.
  - **Not checked:** dark mode, a wall of several real Top 5 works, and other people's walls.
  - **Next:** part 2 (Proportions / Scale on Search, artist pages and Activity) needs sizes in Search's index.
- **View at scale, part 3 (wrong and missing sizes):** built, without rebuilding any download. The app reads `v1/sizes.json` beside the museum list (`Museums/SizeCorrections.swift`, kept on the iPhone, refreshed when its ETag changes) and uses its size over the one in a work's text, on labels and in View at scale. `tools/sizes/` builds it:
  - `fetch_wikidata_sizes.py`: every work's height and width from Wikidata with its unit (the old Wikidata downloads read every amount as cm, so mm, m and inches came out wrong).
  - `source_fixes_group1.py`, `source_fixes_group2.py`: fixes from each museum's own cached data, where a source script read units or order wrong. The scripts themselves are fixed too (`smb`, `smak`, `louvre`, `nsu`, `vam`, `lombardia`, `wikidata`), so rebuilt downloads come out right.
  - `fetch_inventory_sizes.py`: Wikidata sizes found by inventory number, for works without a size or a Wikidata ID.
  - `build_corrections.py` writes only sizes that differ from what the app shows. Wikidata replaces a museum's own size only for downloads built from Wikidata, never shrinks a work below 10 cm (some museums' Wikidata entries are in mm that are really cm), and skips impossible values.
  - The app's reader also got better (`TombstoneLabel.readDetails`, mirrored in `build_corrections.read_size`): a unit written once ("24,5 x 50,0 cm"), labels between numbers ("h 150 cm x b 114 cm", "hauteur … largeur …", "H33×φ39.5cm"), "1'150 cm", and the metric size after inches ("22 1/2 x 15 3/4 in. (57.2 x 40 cm)"). The saved corrections load before the museums' labels are built.
  - **First build (2026-11-26):** 7,262 corrections, 0.35 MB: 3,670 Wikidata unit fixes, 2,939 fixes from museums' own data, 541 sizes by inventory number, 112 by Wikidata ID. Still 35% of the 413,000 works have no size the app can read: 85,000 give none at all, and 36,500 give numbers without a unit (mostly Japanese museums, where it's likely cm).
  - **Left as they are:** about 430 works over 8 m, nearly all genuine (history paintings, scrolls, installations; the photo of a scroll shows only a section). Small paintings in The Phillips Collection and the Art Gallery of South Australia whose Wikidata sizes are wrong.
  - **To publish:** `python3 tools/sizes/build_corrections.py`, then `tools/packs/publish_r2.py` uploads `v1/sizes.json` with the museum list.

## Open
- How Top 5 View at scale shows there are more works to the right.
- ~~Whether iOS 26 keeps Newsreader in the glass tab bar.~~ It does, set through `UITabBarAppearance` (`UITabBarItem`'s own text attributes are ignored).
- After the AccentColor asset changed to ink (with a dark variant), SwiftUI kept drawing system blue in testing while UIKit read the new color. The app sets `.tint(.galleryInk)` on its root, so it doesn't depend on the asset.
