# Accounts and people

Everyone has an account: the app opens on Welcome until you sign up (username, email, password)
or sign in. Your My Museum is saved to your account, and anyone signed in can find you by
username on the Search tab and open your museum.

Tapping **Follow** on someone's museum adds them to your Activity tab, which shows the artworks
the people you follow have favorited, newest first. Following needs no approval, and whom you
follow is private: nobody else can see it, and museums show no follower counts. Activity → the
Following button lists everyone you follow (swipe to unfollow).

## What's kept where

| What | Where | Who sees it |
|---|---|---|
| Email and password | Supabase Auth (the password is hashed by Supabase; the app never stores it) | Nobody in the app. It shows in the Supabase dashboard's user list. |
| Session | The iPhone's Keychain (the Supabase SDK) | — |
| Username | `profiles.username` | Everyone signed in |
| Profile photo | `avatars/<user id>/<random>.jpg`, a public bucket | Anyone with the link; the app shows it to everyone signed in |
| Top 5, favorites, last 5 artworks identified | `profiles.top_five`, `favorites`, `recent` (JSON) | Everyone signed in |
| Whom you follow | `follows` (follower, followee) | Only you |
| History, narrations, notes | Only on the iPhone: Application Support/accounts/`<user id>`/ | Only you |

Data saved on an iPhone before accounts (history, notes, My Museum, photo) goes to the first
account that signs in on it. Signing out keeps each account's data on the iPhone for when it
signs back in. Deleting the account (Settings → Delete Account) removes the photo, the account
and its profile, and the account's data on the iPhone.

## Code

- `MuseumCompanion/Account/Account.swift`: sign up, sign in, password reset, sign out, delete.
- `MuseumCompanion/Account/MuseumSync.swift`: keeps My Museum and the profile the same. The
  account's copy is fetched at sign-in and whenever the app comes back; changes go up a second
  after they're made. Changes made offline wait on the iPhone (`MyMuseum.needsUpload`) and win at
  the next fetch. A museum that has never been synced (made before accounts) is merged with the
  account's copy instead: every favorite from both, and the account's Top 5 unless it's empty.
- `MuseumCompanion/Account/Profiles.swift`: people search and other people's museums.
- `MuseumCompanion/Account/Following.swift`: follow, unfollow, and the Activity feed
  (`friend_activity`, 60 likes a page).
- `MuseumCompanion/UI/People/`: someone's museum and its Follow button, the Following list, and
  the Activity tab (`ActivityView`).
- `MuseumCompanion/Account/SupabaseConfig.swift`: the project URL and publishable key.
- `supabase/schema.sql`: tables, row-level security, functions and the photo bucket.

## Setting up the Supabase project

1. Create a project at supabase.com (the free plan is fine to start).
2. SQL Editor → paste `supabase/schema.sql` → Run. A project set up from an earlier
   `schema.sql` instead runs each file in `supabase/updates/` it hasn't had yet, oldest first.
3. Authentication → Sign In / Providers → Email: turn off **Confirm email**. Supabase's built-in
   mailer sends only to your own team's addresses, a few an hour, so new people couldn't finish
   signing up. (If you turn it back on with your own mailer, the app asks for the emailed code:
   the "Confirm signup" template must include `{{ .Token }}`.)
4. Project Settings → API Keys: put the Project URL and the publishable key in
   `SupabaseConfig.swift`. The publishable key is meant to ship in apps; the database's row-level
   security decides what it can do.

### Before real users

- **Email.** "Forgot Password?" emails a code, so it needs a custom SMTP sender (Authentication →
  Emails → SMTP Settings; e.g. Resend or Postmark), and the "Reset Password" template must show
  `{{ .Token }}` (the app asks for the code; it doesn't open links).
- **Email confirmation.** With it off, anyone can sign up with an address they don't own. Turn it
  on once there's a custom sender (step 3 above).
- **Pausing.** Free projects pause after a week without requests; a paused project fails every
  sign-in and people search until it's restored in the dashboard. The Pro plan doesn't pause.
- **Scale.** The Activity feed reads every favorite of everyone you follow on each load. That's
  fine for hundreds of people; past that, move favorites into a table of their own.
- **Passwords.** The app asks for at least 8 characters; set the same minimum (or stronger rules)
  under Authentication → Sign In / Providers → Email so other clients can't go lower.

## Why Supabase

AltStore re-signs the app with each person's free Apple ID, which can't grant the entitlements
Sign in with Apple and CloudKit need, so accounts come from a hosted service. Supabase was picked
over Firebase and Clerk + Cloudflare on 2026-11-25: auth, database and photo storage in one
project with an official Swift package.
