---
id: E06
title: Accounts, social login and profile
status: done
version: v0.6
origin: Bootstrap session, 2026-11-03
adrs: ["0002", "0005", "0009", "0014"]
requirements: ["0038", "0039", "0040", "0041"]
depends_on: [E01, E02, E03, E04, E05]
---

# E06 - Accounts, social login and profile

## What is wanted

Sign in with a social account, see one's own profile with the data the provider
returns (name and photo), and edit it. The app keeps the session and shows the profile
without signal. The profile screen is the one the radar epic (E09) extends with the
self-rating and age.

## Why

Everything else in the product belongs to a user; the previous version broke on its
login, so this one is built first and right.

## What is already decided

- Providers, sessions, linking and the development login: ADR 0005. The enabled
  providers and their credentials (secrets encrypted) are configured from the
  backoffice (E02, Google and GitHub first).
- Every screen in both themes of E03.
- One user, many identities: ADR 0002 section 1 and ADR 0005 section 2.
- Name and photo come from the provider at first sign-in. The user edits the name and
  changes the photo, chosen from the gallery or taken with the camera, with a circular
  crop before the upload.
- Sessions per device; sign out. Android and iOS open on the sign-in screen when there
  is no session, and straight into the app when there is one (auth gate).
- Account deletion (required by the stores) deactivates the account at once: nobody
  sees it, and signing in again within the grace period reactivates it. After the grace
  period the worker anonymises it (ADR 0002 section 11). The grace period is a
  backoffice setting in `app_config`, 30 days by default.
- Offline reads (ADR 0014): the profile is the first data synced into the local
  database of Android and iOS; without signal it is shown and cannot be edited. This
  epic builds the local database, the sync engine and the offline state; the web is
  always online.
- Photos follow ADR 0009: the provider's picture is copied into storage at sign-up,
  uploads go through a signed URL, clients show variants by size. User photos never
  appear in the backoffice image library, which holds the images of the themes (E03).
- **Testers**: a user can be marked tester in the backoffice; seasonal themes (E03)
  and languages (E04) go to testers first, then to everyone. Moved here from E03,
  where there were no users yet.
- Delivered on Android, iOS (Simulator, without Sign in with Apple until the paid
  account) and web.

## Tickets

1. `v0.6.1`, 0038: social sign-in, sessions, auth gate and the backoffice Usuarios section.
2. `v0.6.2`, 0039: local database, profile sync and the provider's photo.
3. `v0.6.3`, 0040: the rest of the profile in one ticket: edit the name, change the photo
   (gallery or camera, circular crop, signed upload), account deletion with its grace
   period and reactivation, the user's sessions per device ("Mis sesiones"), and
   testers marked in the backoffice who get seasonal themes and languages first, the
   generic photo and the centred avatar, and the regressions already known for the close.
4. `v0.6.4`, 0041: closing ticket (skill `close-epic`): the full suite of every project and the
   architecture review.

## Open questions

- None left; the requirements are written from what is decided above.

## Impact on the architecture

Module `accounts` (users, identities, sessions, the `IdentityProvider` port and its
adapters, deactivation and anonymisation); module `images` (ADR 0009); the first synced
type with its `sync_xid` and sync query (ADR 0014); the local database and sync engine
of Android and iOS; the profile and sign-in screens in the three clients.
