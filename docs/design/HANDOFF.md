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

## Open
- How Top 5 View at scale shows there are more works to the right.
- Whether iOS 26 keeps Newsreader in the glass tab bar.
