# Handoff: E06 (accounts and profile) to the base project

Status: ready. Written 2026-12-13. The unified requirement for the base, written from
this document on 2026-12-19, is [`E06-base-requirement.md`](E06-base-requirement.md).

The base project (`~/trabajo/base-framework`, created from `v0.5.5`) is never edited
from this workspace. A session opened in the base turns this document into its own
requirement for the accounts epic. The goal: the base gets the final design at once,
with every lesson learned here, so the same mistakes are not made again.

## Decisions agreed with the user

1. **When**: after E06 closes here (`v0.6.4`, full suite and architecture review), so
   the regressions found at the close are folded in too.
2. **Where**: this document first; the base session writes the requirement from it.
3. **Form**: one requirement for the base's accounts epic that unifies 0038, 0039 and
   0040 (tickets per project if needed, as in E05). It describes the final design, not
   the history; every decision with its reason and its prior art in one line.
4. **Open**: whether the general traps (the `.env` and CORS ones) also become permanent
   rules in the base's `CLAUDE.md` or skills. Ask the user.

## How to carry the code

The base has its own fresh history, so no merge: in each of its four code repositories
apply `git diff v0.5.5..v0.6.4` of the same repository here, plus the documents
(requirements 0038 to 0040, ADR 0014, epic E06, ticket notes). Then check nothing of
this product leaked: `scripts/check_identity.py` for code; documents, example values,
provider configuration (GitHub App, Google), staging URLs and screenshot data by hand.

## Final design (build this, not the intermediate steps)

- Social sign-in, sessions and the auth gate (0038); local database and profile sync,
  offline reads (0039, ADR 0014).
- Perfil: centred avatar; a **camera button on the lower right corner of the avatar**
  opens the menu (gallery, camera, remove photo); the **name is edited in place**: a
  pencil on its right turns it into a field and the pencil into a save button (check);
  no separate "Editar perfil" screen. Offline (Android, iOS) the pencil is not shown.
- **Generic silhouette** instead of initials when there is no photo.
- **The user's photo in the navigation** in place of Perfil ("account disc"): web,
  on the right of the bell; Android, above the Perfil tab's name; iOS, in place of the
  tab's symbol (VoiceOver reads Perfil). Token `avatar.small.diameter` (24 px); `Avatar`
  has a small size.
- Photo crop: CanHub (Android), TOCropViewController (iOS), react-easy-crop (web); a
  square JPEG of at most 1024 px, the circle is only a mask.
- Mis sesiones; account deletion with a grace period and reactivation on sign-in;
  testers for themes and languages; the theme and languages asked with the session.

## Known traps

Each: symptom, cause, what to do.

### Configuration and environment

- **Web cannot upload photos** ("No se pudo subir la foto"); the backend log shows an
  `OPTIONS /images/upload/...` answered 204 and no `PUT`. Cause: `IMAGES_UPLOAD_ORIGINS`
  had a trailing slash; the browser's `Origin` has none. Write origins without a trailing
  slash (a possible requirement: the backend normalises it).
- **GitHub sign-in fails with 403** on `/user/emails`. The GitHub App needs the account
  permission "Email addresses: Read-only".
- **A provider does not appear**: providers must be switched on ("Habilitado") in the
  backoffice, not only saved.
- `SIGN_IN_REDIRECT_URIS` must match exactly: the app scheme and the Vercel callback.
- **Never print the server's `.env`**, not even filtered: a bad filter leaked a signing
  key once (it was rotated). To inspect it, list only the variable names.
- After changing `.env` on the server, recreate the services (`docker compose up -d
  backend worker`), a restart does not reload it.

### Backend

- **The previous photo keeps showing** after a change, and the next change shows the
  one before. Cause: the worker processes the photo asynchronously; clients asked for
  the user once, right after the upload. Clients show the local crop at once and ask
  again (`me` on web, the sync on Android and iOS) every 2 seconds for up to a minute.
- **Single-use values need a row lock** (found at the E06 close): the one-time sign-in
  code and the refresh token are read `with_for_update()` with `populate_existing`, or
  two parallel requests both pass the "not used" check.
- Signing keys (`ACCESS_TOKEN_SIGNING_KEY`, `IMAGES_SIGNING_KEY`) of at least 32
  characters outside `local`; the settings refuse to start otherwise.
- Reactivate a deleted account only inside the grace days; afterwards the sign-in is
  refused even before the daily anonymisation job runs.
- Every `status` or `is_tester` change writes a `user_changes` row with the `Actor`.
- `images.uploaded_by_id` has a foreign key to `users`: **before deploying, look for
  orphan rows** (`SELECT id FROM images WHERE uploaded_by_id NOT IN (SELECT id FROM
  users)`); the local database had one.
- `revokeSession` returns `Session | SessionNotFound`, a typed result, never an error.
- Admin fields that resolve images per row go through a DataLoader on `AdminContext`.

### Android

- **The app closes when choosing gallery or camera.** CanHub's `CropImageActivity`
  needs an AppCompat theme; give it its own in the manifest (`Theme.App.Crop`, parent
  `Theme.AppCompat.DayNight.DarkActionBar`, `tools:node="merge"`). Found by starting
  the activity alone with `adb shell am start` and reading `FATAL EXCEPTION`.
- Compose delivers no touches outside the parent's bounds: to centre the name with the
  pencil, put a symmetric spacer on the left instead of overflowing the pencil.
- "Hace 5 minutos" must use the app's language: ICU `RelativeDateTimeFormatter` with
  the app locale.
- There is no icon library: icons are vector drawables (`ic_camera`, `ic_pencil`,
  `ic_check`, like `ic_bell`).
- Recording the whole catalogue with Roborazzi takes very long when a preview has an
  infinite animation (`TestUsersScreen`); record only the ticket's previews.
- detekt `LongMethod` (60 lines): extract composables early (`AvatarWithCamera`).

### iOS

- The theme's text style wins over a button's `tint`: set the label colour explicitly
  (`actionColor`).
- Testing against the local backend needs the mkcert CA in the simulator
  (`xcrun simctl keychain <udid> add-root-cert`).
- `Simulator.app` may be missing from Xcode on this machine: install and launch with
  `xcrun simctl` and open the simulator from Xcode.

### Web

- Base UI's menu trigger opens on `mousedown`: control the `DropdownMenu` from a plain
  button and anchor it, so it works in tests too.
- jsdom has no `window.matchMedia`: guard it (`?.`, `?? false`).
- Playwright: give the web server an unreachable `BACKEND_URL`, or the e2e pick up the
  local backend's seasonal theme and white renders dark.
- The camera option (`capture`) only on touch devices (`pointer: coarse`).
- **The e2e of the app's sections need a session** since the auth gate: set the
  `app_refresh` cookie on the context and answer `me` (the Perfil item of the
  navigation asks it; a missing `me` breaks the whole page).
- A stateful component with no look of its own is named `*Destination`, `*Gate` or
  `*Layer`, so the catalogue does not ask for an entry (`ProfileDiscDestination`,
  `SignInDoneDestination`); every other public component needs one, shadcn primitives
  included.
- Modal dialogs and menus in the catalogue: draw them inside an `OverlayFrame` through
  the `container` of their portal, or the modal hides the catalogue's regions.
- **The access cookie expires every 15 minutes** and a server render cannot write
  cookies: the proxy sends a page with the refresh cookie and no access cookie to
  `/api/auth/renew`, which renews and returns. The proxy's redirect must be absolute
  (`request.nextUrl`); the route handler's `Location` is relative, since behind the
  proxy its `request.url` names `localhost` and the cookies would be lost.
- The name rule lives only in the backend: clients send the name as typed and show the
  returned code.

### Workflow

- Edit source with Write/Edit, never with shell scripts, so the hooks format and lint.
- Run only the ticket's tests; the full suite runs at the epic's close.
- Image files read again after being re-recorded may show an older copy: check another
  re-recorded file, or the test result, before concluding.

## Deployment checklist (staging)

1. Server `.env`: access token key, `SIGN_IN_REDIRECT_URIS`, `IMAGES_*` (origins
   without trailing slash), `COMPOSE_PROJECT_NAME`.
2. Vercel: `WEB_HOST`, `BACKEND_HOST` (bare hosts).
3. Providers: GitHub App callback and email permission; Google; switched on in the
   backoffice.
4. Deploy with `tools/deploy.sh <ref>` (never `git pull` on the server); check the
   Alembic head.
5. Upload a photo from the web on staging before calling it done.

## Manual tests that found the bugs

On each platform: change the photo from the gallery and from the camera, twice in a
row (both must show the new one); edit the name; open Perfil without connection; sign
out and in; Mis sesiones; delete and reactivate the account.

## CI (found running every suite after the close, v0.6.5 to v0.6.7)

- Android and iOS CI have no `.env`: `tests.yml` copies `.env.example` to `.env` first.
- Backend CI sets `ACCESS_TOKEN_SIGNING_KEY` and `IMAGES_SIGNING_KEY` (32 characters or
  more, CI only): many tests build `app_env="staging"` settings, which locally read the
  keys from `.env`.
- iOS UI tests run with `-testLanguage es -testRegion AR`: the CI simulator is English.
- Web `*-linux.png` references are recorded in `mcr.microsoft.com/playwright` (pnpm
  installed inside); on an arm64 Mac a few captures differ from CI, keep those from CI.
- Android catalogue screenshots: one parameterized test per preview with the Compose
  clock frozen (`manualAdvance` and Roborazzi's own activity, so captures keep the
  component's size). Without it each endless loading indicator costs about 3 minutes
  and recording the catalogue takes over an hour; with it, 30 seconds.
- Android screenshot comparison accepts a thousandth of the pixels changed
  (`ThresholdValidator(0.001f)`): JVM anti-aliasing differs between macOS and Linux.
