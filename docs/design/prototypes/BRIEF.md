# Artroom screen prototypes: brief for each prototyping agent

You are redesigning a share of Artroom's current iOS screens as **HTML mockups**, using the gallery design language in draft 2 (`docs/design/gallery-language-v2.html`; the rules below are the distilled version, read the draft too if you want the reasoning). Four agents work at once, each on its own group of screens. The results are assembled into one page.

## Hard rules

- **Mockups only.** Never edit anything under `MuseumCompanion/`, and don't edit the kit (`kit/`) or other agents' parts. You may read the Swift code to see what a screen contains today.
- **Your output is one file:** `docs/design/prototypes/parts/g<N>-<slug>.html` (your group number and slug are in your task). It holds exactly one `<section class="group" id="g<N>">`. Copy the structure of `kit/example-part.html`.
- **Scoped CSS only.** If you need styles the kit doesn't have, put a `<style>` inside your section and start every selector with `#g<N>`. Use the kit's tokens (`var(--wall)`, `var(--ink)`, `var(--graphite)`, `var(--hairline)`, `var(--floor)`, `var(--reddot)`, `var(--glass)`, …) for every color, so After hours (dark) works. The only literal colors allowed are artwork palettes.
- **No images, no external URLs, no JavaScript.** Artworks are color fields (`.cf` + a palette class), never reproductions. SVG icons come from `kit/defs.svg.html` (`<svg class="ic"><use href="#i-search"/></svg>`); draw any extra icon inline as simple SVG with `stroke="currentColor"`.
- **IDs must be unique across the whole page:** prefix any `id` you create (e.g., clipPaths) with `g<N>-`.
- **Check your own work visually.** Run `python3 docs/design/prototypes/build.py --only g<N> --shot`, then Read `docs/design/prototypes/out/g<N>-light.png` and `out/g<N>-dark.png`. Fix overflow, clipped text, overlapping chrome and unreadable contrast. Two or three rounds is plenty. Don't use the in-app browser pane (other agents share it).

## The phone

Each screen is a `<figure class="frame">` with a `.phone` (390 × 844, iPhone with Dynamic Island) and a `.frame-cap` caption. Inside the phone: `.island`, `.sb` (status bar), `.view` (content area under the status bar), optional `.navbar`, `.tabbar` (on screens inside the tab hierarchy; mark the right tab `.is-active`), `.home` (home indicator). Content must fit in the phone: design the first screenful, as a user would see it on opening. If something important is below the fold, either show it in a second frame scrolled down (caption it "scrolled") or let it be cut off naturally at the bottom edge.

Caption format (keep it short):
- `.name`: the screen's name.
- `.today`: "Today: …" one line on what the current screen is/does.
- a `<p>`: "Gallery version: …" one or two sentences on what changed.
- `.uses`: "BUILT FROM · …" the language pieces used (tombstone, center line, true proportions, red dot, star, wall color, wall text, visitor, view at scale, lights up, step closer).

## The language, distilled (draft 2 decisions)

**Idea.** The app is a gallery; every screen is a room; the user is the visitor (the silhouette in the icon). The interface is the building: walls, floor, light, labels, signs. The art is the only thing with color.

**Color.** Wall `--wall` (white #F7F7F4 by day, charcoal #303137 "After hours"). Text is ink. Secondary text graphite. No brand color: buttons, links, icons are ink. **The red dot is the only accent.** Never pull colors from art into the UI. Light never tints the art.

**Type.** Newsreader for everything Artroom draws (`var(--ui)`, `var(--voice)`). SF (`var(--sys)`) only where iOS draws its own chrome: status bar, keyboard, system alerts/menus. Tab bar labels are Newsreader, 11 pt (decided 2026-11-26; the kit's `.tab` does it). Two weights only: 400 and 500, never bold. **Titles of artworks are always italic.** Scale: wall title 34 (`.wall-title` / `.large-title`), work title 28 italic (`.work-title`), wall text 19 (`.wall-text`), body 17, tombstone title 17 italic, tombstone artist 15 medium, details 13 graphite (`.detail`), room marker 12 caps tracked (`.eyebrow`). Tabular figures for numbers.

**The tombstone** (`.tomb`) is the core component, every artwork label is one, in this order: artist (15, medium) / nationality, life dates / *Title*, date / medium, size (height × width, cm) / museum, city · object number / for collected works: "Collected 22 November 2026" + red dot. Short form (`.tomb.short`): artist + *Title*, date. Line form (`.tline`): *Title* + artist, year. Left-aligned, below the work, lined up with its left edge, 16 pt beneath it. No boxes, cards, badges or pills around labels.

**Collect vs. like.**
- **Collected = red dot** (`.dot`). A work is collected only when you **identify it while you're at the museum where it hangs** (location within ~150 m). It's not a button. A collected tombstone gets the line "Collected <date>" + red dot. "Recent Additions to Artroom" becomes **Collection**.
- Identifying anywhere else (e.g. a photo at home) gives the tombstone and narration but **no red dot**; the work just appears in your history (**Visits**, formerly History) without a dot.
- **Liked = ink highlight star** (`#star-on` filled when liked, `#star-off` outline as the button). The word stays "Like"/"Liked". **No hearts anywhere, no red hearts.** A work can be both (both marks on its tombstone).
- **Activity** shows likes *and* collects: "@maya liked *The Milkmaid*", "@maya collected *The Milkmaid* at the Rijksmuseum" (with red dot). Show the day, never the time.

**Space.** Never crop art: every work at its true proportions (set `aspect-ratio: <width> / <height>` from the real cm). Rows of art hang on a **center line** (`.hang`, items vertically centered; `.show-line` draws the dashed line, use it only to annotate, sparingly). 24 pt side margins (`.pad`), at least 32 pt of wall around a featured work. Space and size make hierarchy, not boxes; a hairline only where two different kinds of thing meet. Major screens open with **wall text**: a title then a line of context ("34 works collected since March"). Top 5 hangs as **one line** on a center line ("No. 1" to "No. 5"). Larger sets use a **salon hang** (dense, mixed sizes, uncropped).

**Light and motion.** Only artworks cast shadows (soft, down-right; the `.cf` default). UI is flat. After hours: optional faint warm glow on the wall around a featured work, never over it. Images "light up" (fade from wall color) instead of shimmer placeholders. **Step closer** = tap the artwork on its artwork page; it zooms into the full-screen viewer, whose backdrop is the **wall color** (not black).

**The visitor.** The silhouette (`<svg viewBox="-72 0 144 366"><use href="#visitor" class="visitor" x="-72" width="144" height="366"/></svg>`; the `<use>` needs those x/width/height or only the right half draws) appears at most once per screen, never animated, as a sign: empty rooms (visitor before an empty wall with a nail and a dashed outline), default profile picture (head and shoulders in a circle on `--floor`), **View at scale** (works at real relative size next to a 170 cm visitor; needs a floor, `.floor`).

**Wall colors.** People pick the wall color of their own Artroom; everyone who visits sees it. Classes for the phone: `.rw-white`, `.rw-plaster`, `.rw-after`, `.rw-red` (Salon Red), `.rw-green` (Cabinet Green), `.rw-prussian`. Everything else in the app stays white/charcoal.

**Words.** Tabs stay exactly: **Identify, Activity, Search, My Artroom** (Liquid Glass tab bar, `.tabbar`). Identify stays the verb. History → **Visits**. Recent Additions → **Collection**. Downloaded museums read **"Ready for your visit"**. Top 5 stays. Follow is a plain text button, not a filled pill. A gallery word replaces a plain one only if a first-time visitor understands it; never show jargon like "tombstone" or "provenance".

**Chrome.** iOS 26: Liquid Glass tab bar (floating capsule) and glass circle toolbar buttons (`.glassbtn`). No glass inside content. Primary actions: plain ink text buttons (`.btn-text`); at most one `.btn-ink` per screen for the main action (e.g., Create Account).

**Not allowed:** gold frames, wood, velvet, marble, rounded cards with shadows around items, square thumbnails, colored backgrounds pulled from art, a brand color, hearts, bold type, the visitor as a mascot.

## Shared patterns (four agents, one app: follow these exactly)

Several patterns appear in more than one group. Build them the same way so the page reads as one app.

**Artwork page** (g1 Identify result, g2 Search's artwork page, g3 saved artwork page):
1. Navbar: glass back button on the left when the page is pushed; glass buttons on the right only if needed (share, more). No title in the navbar.
2. The work, hung: it fills the text column (24 px each side, 342 px wide, the same width as the description below), true proportions, its shadow. Tapping it steps closer (say so once in the caption). (Decided 2026-11-26; it was centered with 32 px+ of wall.)
3. 16 px below: the full tombstone, its left edge lined up with the work's left edge (a narrow portrait work indents the label; that's correct). Collected works add the line "Collected <date>" + red dot.
4. 20 px below the tombstone, left edge lined up with the tombstone's: an action line of plain ink text buttons. `☆ Like` (`#star-off`) / `★ Liked` (`#star-on`), plus "Add a note" (`#i-note`) where notes exist. No hearts.
5. Then wall text (`.wall-text`, 19 px) with 24 px side margins: narration or the museum's description.
6. Variant-specific parts follow below (chat, visit time, links).

**Museum row** (g2 search results, g4 Downloaded Museums): name (17, medium) over "City, Country" (13, graphite); rows separated by hairlines. Trailing status, ink: available → "412 MB" + `#i-download`; downloading → `.pring` with "37%"; installing → "Installing…" in graphite + `.spinner`; installed → `#i-check` + "Ready for your visit" (13, graphite); update → text button "Update"; failed → text button "Try Again", with the failure message as a third graphite line.

**Person row:** 40 px avatar + "@username" (17) and an optional graphite second line. Avatars: `.avatar.a1`–`.a5` stand in for photos (no real photos); people without a photo get the visitor's head and shoulders on `--floor`:
`<svg class="avatar" width="40" height="40" viewBox="0 0 80 80"><use href="#visitor" class="visitor" x=".7" y="16" width="78.6" height="200"/></svg>`. Follow is a plain text button: "Follow" / "Following".

**Artist portraits:** no real photos; use `.initials` (e.g. "VG") on `--floor`, round.

**Section headings:** `.eyebrow`, with 32 px of space above. No divider lines under headings.

**Empty state:** the visitor in front of an empty wall (dashed outline where a work will hang, a nail above it), then one ink line (17, medium) and one graphite line, then at most one text button. SVG to copy:
```html
<svg viewBox="0 0 300 250" width="260" aria-hidden="true">
  <rect y="196" width="300" height="54" style="fill:var(--floor)"/>
  <rect y="195" width="300" height="2" style="fill:var(--floor-line)"/>
  <rect x="88" y="38" width="96" height="118" fill="none" style="stroke:var(--graphite)" stroke-dasharray="4 5" stroke-width="1.2"/>
  <circle cx="136" cy="30" r="2.6" style="fill:var(--graphite)"/>
  <use href="#visitor" class="visitor" x="170.4" y="98" width="51.1" height="130"/>
</svg>
```
(Always put `var()` colors in `style=""`, not in SVG `fill=""`/`stroke=""` attributes.)

**Loading:** `.spinner` + one graphite line ("Loading art…"). Images not loaded yet: their true-proportion space in a faint `--floor` (no shimmer); they fade up when they arrive.

**Error:** one ink line saying what went wrong, one graphite line saying what to do, then a "Try Again" text button.

**System UI** (iOS draws it, in SF on glass): `.alert` and `.menu` from the kit, over a `.scrim`. `.switch` for toggles. Don't draw keyboards.

**Screen openings:** tab roots use `.large-title` ("Activity", "Search", "My Artroom") followed by a line of wall-text context where it helps. Pushed pages use the navbar.

## Decisions after the first review (2026-11-26): these override anything above

- **Location is asked during sign-up**, as its own step after the email code ("Collect what you see in person", Allow Location / Not Now, then the iOS alert). Identify never asks with its own screen.
- **Location or Precise Location off:** a recognized label at a museum gets one quiet graphite line under the tombstone, "Turn on Precise Location to collect works here." (or "Turn on Location to collect works here."), with a "Settings" text button. Identify and narration work as usual, no dot.
- **Identify on the result page stays a glass button** (quiet), as prototyped.
- **View at scale: pinch to zoom.** The wall opens fitted to the largest work, at true relative scale; small works stay truly small. Pinch in to see them; the visitor scales along. Never a minimum size, never a per-wall scale.
- **Top 5 is a wall you scroll sideways**, all five in one line at a readable size with true proportions; No. 1 and the start of No. 2 show first. No "larger No. 1" layout. This applies to everyone's Artroom, not only yours.
- **Clearing Visits keeps the Collection** (red dots stay). Clearing asks first, on Artroom's own confirm sheet: "Clear your Visits?" / "This removes every work from your Visits. Works in your Collection keep their red dots." / ink "Clear Visits" / "Cancel".
- **A room's wall color covers the whole room:** My Artroom, Collection, Liked and the Top 5 picker, for you and for visitors. Everything else stays white/charcoal.
- **Gallery White follows the device:** white by day, charcoal (After Hours) in dark mode. Choosing After Hours keeps a room dark all day. Colored walls are the same in both modes.
- **No system alerts for destructive actions.** Delete Account, Sign Out and Clear Visits use Artroom's own `.confirm` sheet (Newsreader, solid ink action button, "Cancel" text button, no red). iOS permission alerts (location) stay system alerts.
- **Artwork page order:** work, tombstone, action line, then **your visit line and your note**, then the narration/wall text. Your record sits with the label.
- **Swipe to Unfollow is ink**, not iOS red.
- **Museum pages hang the museum's highlights** (its best-known works, true proportions, center line) before and after download.
- **Words:** dialogs say "Visits", never "history".
- Not adding: a "Send a New Code" button; labels under the salon hang in Collection (tap a work for its label).

## Decisions after the second review (2026-11-26): these override anything above

- **Sign In shows the location step once** when iOS hasn't asked on that iPhone yet (same screen as the sign-up step).
- **No line on labels when Location is off.** Instead, Settings has a toggle, **"Collect at Museums"** (Identify section, replacing the Location row). It is on when Location (While Using, Precise) is allowed. Turning it on when iOS hasn't asked shows the iOS alert; when Location was denied, it opens Artroom's own `.confirm` sheet: "Turn on Location" / "Collecting needs your location, with Precise Location on. Turn it on in Settings." / ink "Open Settings" / "Cancel". "Not Now" at sign-up leaves it off. The Precise Location line on labels stays as decided before.
- **Artwork pages** (Identify result, artwork page from Search, saved artwork page) have two options at the top right, grouped in one `.glassgroup`: **View** (`#i-fullscreen`, the full-screen viewer, the same as tapping the art) and **View at scale** (`#i-scale`). Other buttons on that bar (e.g. Identify a photo) stay as they are.
- **View at scale from an artwork page shows only that one work** beside the 170 cm visitor, fitted to whichever is taller; pinch to zoom.
- **View at scale in an Artroom** (yours and other people's): every section heading (Top 5, Collection, Liked) has "View at scale" across from it, using `.sechead` (`#i-scale` + "View at scale" as a text button). It opens that section's works side by side at true scale on one long wall you scroll sideways and pinch to zoom.
- **The visitor walks along that wall as you scroll**, and never stands between you and the art: it stops only in the gaps between works, and the art is always drawn on top of it.
- **Clearing Visits keeps your notes** as well as your Collection.
- `#i-pinch` is a magnifier with a plus (zoom in); the diagonal arrows are `#i-fullscreen`.

## Decisions after the third review (2026-11-26): these override anything above

**Precise Location off:** turning on "Collect at Museums" shows Artroom's "Turn on Location" sheet with Open Settings (not iOS's one-time Precise prompt).

**View at scale on full pages:** the full Collection and Liked pages (pushed from "All 34 works" / "All 12 liked works") have View at scale at the top right (`.glassbtn` with `#i-scale`).

**No Clear Visits.** The feature is gone from the redesign: no Clear button in Visits, no confirmation sheet, no mention in captions.

**View at scale explains itself.** No sentences explaining the view ("Your Top 5 at their true sizes, beside you at 170 cm. Swipe to walk along the wall.", "Beside a visitor 170 cm tall", "Drawn to scale. The visitor is 170 cm tall."). Keep: a Done/Close button, the section name as the screen's title where there is one (e.g. "Top 5"), each work's short label (title only, no size: the scale shows it; a single work's full tombstone keeps its size).

**Words: each settled word means one thing.** Use these exactly, in app text and in captions:
- **Collection** means only a person's collected works (red dot). Never a museum's holdings, a download or a set of works: "Preparing collection" becomes "Preparing the Rijksmuseum"; "a collection of works" becomes "the works Sam collected". When it names the section, capitalize it.
- **Collect / collected** only for the red dot: identified at the museum where the work hangs.
- **Identify / identified** is the action. Don't use "recognize", "recognized" or "recognition" in app text: the result sign reads "Identified"; "The camera recognizes artworks at these museums, offline." becomes something like "Identify works at these museums, even offline."; "Recognition and narration then work without a connection" becomes "Identify and narration then work offline."
- **Visits** is the list of works you've identified. Never "history".
- **Like / Liked** with the star. Never "favorite", "likes" as a noun for the section ("Top 5, Collection and Liked", not "collection and likes"), never hearts.
- **Top 5**, **Artroom / My Artroom**, **wall color** (lowercase in sentences; "Wall Color" as the sheet title) and the wall names **Gallery White, Plaster, After Hours, Salon Red, Cabinet Green, Prussian**.
- **Museum** is what you download. Its states: Download, Installing…, Update, Ready for your visit.
- **View** opens the full-screen viewer; **View at scale** opens the scale view.
- **Work(s)** in sentences, not "artwork(s)" or "art piece". Keep "Artworks" only as the Search section label.
- Exception: "Today:" lines describe the current app and keep its real words (History, Favorites, Recent Additions).

**Writing: short and plain** (the user's business-writing rules). Apply to every piece of app text (titles, wall text, footnotes, empty states, errors, sheets, hints) and every caption ("Today:", "Gallery version:", group intros):
- Short sentences, simple words, get to the point. Cut every word that doesn't change the meaning.
- No fluff adjectives or adverbs, no marketing or hype, no clichés.
- Natural tone; starting a sentence with "And" or "But" is fine.
- Captions: "Today:" one short sentence; "Gallery version:" two to four short sentences on what's different and why. Drop explanations a reader can see in the phone.
- App text: say it in as few words as a first-time visitor needs. Footnotes one line where possible.
- Leave sample narration, museum descriptions and artist bios alone (they're content, not UI copy), except vocabulary fixes.

## Decisions after the fourth review (2026-11-26): these override anything above

- **Artwork pages have no View / View at scale buttons.** Tap the work to step closer (full-screen viewer). Long-press it for View at scale: a ring fills under the finger, the label, narration and controls fade, the work settles to its true size and the visitor steps in beside it; Close reverses it. The full tombstone stays: it moves with the work to the floor under the visitor (View at scale from an artwork page always shows the full label there; a wall of several works, like Top 5 at real size, shows the full label of the work in the middle of the screen and changes it as you scroll). (g1 has a looping demo frame.)
- **Onboarding teaches the gestures**, in three steps after the location step: "Step closer" (tap), "See its true size" (press and hold) and "Zoom in" (pinch), each with *The Milkmaid* to try and a small looping demo. Shown once, after sign-up; Start on the last step opens Identify.
- **Play Narration Automatically is off by default.** The narration's text always shows; Play reads it aloud.
- **Tab bar labels are Newsreader, 11 pt.**
- **Activity's Scale opens the View at scale screen** (the same one as Top 5, Collection and Liked), one work per stop, newest first: swipe right to go back in time. On the floor, the full label, and under it the activity note ("@jonas collected *The Night Watch* at the Rijksmuseum" + red dot or star, and the day); the floor sits higher to fit both. Both change with the scroll. One scale for the whole feed. The Activity title, the switch and the tab bar stay, as on Search's scale view; Proportions returns to the feed (no Close).
- **No pinch hint on any screen.** Onboarding's "Zoom in" step teaches pinch to zoom, so View at scale screens show no "Pinch to zoom" line; floors sit lower so the label ends just above the home bar.
- **Top 5, Collection and Liked share one View at scale screen** (in your Artroom and anyone else's, and from the full Collection and Liked pages): the single-work View at scale layout (Close, the visitor, the full label on the floor) on a wall you swipe sideways that snaps to each work, with the label following the current work. Only the set of works differs.
- **One scale per View at scale**, set so the largest thing fits on screen beside the visitor: a small work is fitted to the visitor, a large one (The Night Watch) to the work. A wall of several works (Top 5, Search, Activity) uses one scale for all of them, fitted to its widest work beside the visitor, so the visitor stays the same size as you scroll. Never a different scale per work.
- **Proportions / Scale** (the quiet two-word switch) sits across from the "Search" title on every Search screen (browse and results; the title stays while searching). Activity has it across from the "Activity" title too. Artist pages have it on a "Works" section heading after the bio, across from it. The portrait is a 176 pt circle, left-aligned like every profile photo in the app. It applies to the whole screen.
- **Following lives in a menu under the Activity title.** "Activity" gets a small graphite chevron; tapping it opens an iOS menu with Following and Find People. No Following button in the top bar.
- **Artwork pages:** the work fills the text column (24 px each side).
- **One artwork page, one spacing** (Identify, Search, saved): work 16 below the top bar; label 16 below the work; actions 20 below, 26 apart, icons 20 pt, star 17 × 16; visit line 22 below; note 16 below; description or narration 24 below. Artist and museum in the label are links with no underline (`.tlink`). Only these may differ: narration vs the museum's description, the Play / Identify bar, and the top bar (sign vs back button).

## Content to use

Real artworks (use these facts exactly; don't invent object numbers). Palette class in brackets.

| Artist | Work | Date | Size (h × w cm) | Museum · object no. |
|---|---|---|---|---|
| Johannes Vermeer, Dutch, 1632–1675 | *The Milkmaid* [f-milk] | c. 1660 | 45.5 × 41 | Rijksmuseum · SK-A-2344 |
| Johannes Vermeer | *The Little Street* [f-street] | c. 1658 | 54.3 × 44 | Rijksmuseum · SK-A-2860 |
| Johannes Vermeer | *Woman Reading a Letter* [f-letter] | c. 1663 | 46.5 × 39 | Rijksmuseum · SK-C-251 |
| Rembrandt van Rijn, Dutch, 1606–1669 | *The Night Watch* [f-night] | 1642 | 379.5 × 453.5 | Rijksmuseum · SK-C-5 |
| Rembrandt van Rijn | *The Jewish Bride* [f-bride] | c. 1665–69 | 121.5 × 166.5 | Rijksmuseum · SK-C-216 |
| Jan Asselijn, Dutch, c. 1610–1652 | *The Threatened Swan* [f-swan] | c. 1650 | 144 × 171 | Rijksmuseum · SK-A-4 |
| Vincent van Gogh, Dutch, 1853–1890 | *Self-Portrait* [f-vgself] | 1887 | 42 × 34 | Rijksmuseum · SK-A-3262 |
| Vincent van Gogh | *Sunflowers* [f-sun] | 1889 | 95 × 73 | Van Gogh Museum |
| Vincent van Gogh | *The Bedroom* [f-bed] | 1888 | 72.4 × 91.3 | Van Gogh Museum |
| Vincent van Gogh | *Almond Blossom* [f-almond] | 1890 | 73.3 × 92.4 | Van Gogh Museum |
| Vincent van Gogh | *The Potato Eaters* [f-potato] | 1885 | 82 × 114 | Van Gogh Museum |
| Vincent van Gogh | *Self-Portrait as a Painter* [f-self] | 1887–88 | 65.1 × 50 | Van Gogh Museum |
| Vincent van Gogh | *Wheatfield with Crows* [f-wheat] | 1890 | 50.5 × 103 | Van Gogh Museum |
| Vincent van Gogh | *The Yellow House* [f-house] | 1888 | 72 × 91.5 | Van Gogh Museum |

Use "Oil on canvas" for all of them. Museums: **Rijksmuseum**, Amsterdam (764 paintings on display); **Van Gogh Museum**, Amsterdam. Other numbers (download sizes, counts, dates) are illustrative; keep them plausible. People are fictional: @maya, @jonas, @priya, @theo, @lena. The signed-in user in mockups is **Sam Rivera (@samr)**. Dates: around November 2026.

Narration sample you can reuse: "Vermeer gives a kitchen maid pouring milk the stillness of a saint. Up close, the crust of the bread is a scatter of small bright dots, his way of painting light on a rough surface."

## Your report

When you're done, reply with: the file you wrote, the frames in it (one line each), anything from your screen list you left out and why, and any open design questions you hit. Keep it short.
