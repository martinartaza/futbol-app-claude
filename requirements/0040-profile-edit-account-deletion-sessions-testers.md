---
id: "0040"
title: Profile edit, photo, account deletion, my sessions and testers
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-12
approved: 2026-12-12
done: 2026-12-13
depends_on: ["0038", "0039"]
epic: E06
tag: v0.6.3
---

# 0040 - Profile edit, photo, account deletion, my sessions and testers

## Goal

A player makes the profile theirs: fixes the name, puts the photo they want (or the
generic one), sees the devices where the account is open and closes the ones they do
not recognise, and can delete the account as the stores require, with a grace period
to change their mind. The team marks some users as testers, who see new seasonal
themes and languages before everyone else.

## Scope

**In scope**

- Edit the name (Android, iOS, web).
- Change the photo: from the gallery or the camera, a circular crop, the signed upload
  of ADR 0009; remove the photo.
- The generic photo: a user without a photo (none at the provider, or removed) shows a
  generic silhouette, as WhatsApp does, in place of the initials of 0039.
- The avatar centred in Perfil on the three clients (today it is aligned to the left).
- Account deletion: immediate deactivation, reactivation by signing in within the grace
  period, anonymisation by the worker after it; the grace period as a backoffice
  setting.
- Mis sesiones: the user's sessions per device, closing one or all the others.
- Testers: marked in the backoffice user detail; seasonal themes and languages get a
  testers stage before everyone.
- The backoffice user detail shows the photo, the status and, for a deactivated user,
  the date the account will be anonymised.
- The known regressions listed for the close of E06 (epic file, ticket 4): backend
  tests of E02 that predate the `USERS` permission, the client `signIn` field and the
  redirect URIs of 0038; the web e2e trusting the local mkcert CA; the iOS UI tests
  runner. Fixed with the smallest fix, with the user's permission for each approved
  test changed.

**Out of scope**

- The architecture review and the full suite: the closing ticket of E06.
- Loading the deletion URL in the Play Console data safety form: the user, by hand.
- Sign in with Apple: when the paid Apple account exists (epic E06, decided).
- Showing other users' profiles: later epics (contacts, radar).

## Behaviour

### Edit the name

- The name is edited in place in Perfil: a pencil on the right of the name (labelled
  **Editar perfil**) turns it into a field and the pencil into a save button
  (**Guardar**); Escape (web) leaves it unchanged.
- The name is trimmed; 1 to 50 characters. Errors: `NAME_REQUIRED`, `NAME_TOO_LONG`,
  shown under the field.
- The mutation returns the user; Android and iOS write it into the local database at
  once (its `sync_xid` moves, so other devices receive it on their next delta sync).
- Without connection (Android, iOS) the pencil is not shown (ADR 0014).

### Change the photo

```mermaid
sequenceDiagram
    actor P as Player
    participant A as App
    participant C as Crop library
    participant API as Backend
    participant S as Storage
    participant W as Worker
    P->>A: tap the avatar, choose gallery or camera
    A->>C: the picked image
    C-->>A: square crop under a circular mask
    A->>API: requestProfilePhotoUpload(contentType, byteSize)
    API-->>A: image id, signed URL and headers
    A->>S: PUT the cropped JPEG
    A->>API: setProfilePhoto(imageId)
    API->>W: image.uploaded
    W->>W: EXIF stripped, variants
    W->>API: users.photo_image_id set when ready
```

- A camera button on the lower right corner of the avatar (labelled **Cambiar foto**)
  opens a menu: **Elegir de la
  galería**, **Sacar foto**, **Quitar foto** (only when there is a photo), and
  **Cancelar**.
- Pickers: Android the gallery and camera sources of CanHub Android-Image-Cropper
  (`CropImageOptions.imageSourceIncludeGallery` and `imageSourceIncludeCamera`, one
  source per menu entry); iOS
  `PhotosPicker` and `UIImagePickerController` with the camera (the Simulator has no
  camera: the camera option is hidden when it is not available); web
  `<input type="file" accept="image/*">`.
- Crop libraries: Android **CanHub Android-Image-Cropper** (`cropShape = OVAL`, fixed
  1:1 ratio); iOS **TOCropViewController** (`croppingStyle = .circular`) wrapped in
  SwiftUI; web **react-easy-crop** (`cropShape="round"`, `aspect = 1`). The result is
  a square JPEG of at most 1024 px per side; the circle is a mask when shown.
- `setProfilePhoto(imageId)` only accepts an image uploaded by the same user and
  confirmed; it confirms the upload and records it as the user's pending photo. When the
  worker marks it `ready`, `users.photo_image_id` changes to it (and `sync_xid` moves);
  a rejected image leaves the previous photo.
- While the new photo is processed the app shows the cropped image locally; Perfil
  shows the new variant after the next sync (Android, iOS) or the next `me` (web).
- **Quitar foto** sets `photo_image_id` to null and records that the user removed it,
  so linking a new identity later does not copy the provider's picture again.
- Without connection (Android, iOS) the photo menu is disabled.

### Generic photo and centred avatar

- `Avatar` without a ready photo shows a generic silhouette (a bundled vector, drawn
  with the avatar tokens), in white and dark; the initials are no longer shown.
- In Perfil the avatar and the name are centred horizontally on the three clients.

### Account deletion

```mermaid
stateDiagram-v2
    [*] --> active
    active --> deactivated: deleteMyAccount
    deactivated --> active: sign-in within the grace period
    deactivated --> deleted: worker, grace period over
    deleted --> [*]
```

- Perfil → **Eliminar cuenta** (destructive, at the end of Perfil) opens a confirmation
  dialog: "Tu cuenta se desactiva ahora y nadie la ve. Si volvés a entrar en los
  próximos {days} días, se reactiva. Después se borran tus datos." with **Eliminar
  cuenta** (destructive) and **Cancelar**.
- `deleteMyAccount`: `users.status` = `deactivated`, `deactivated_at` = now, every
  session of the user revoked (reason `account_deleted`), event
  `accounts.user_deactivated`. The client wipes its tokens (and the local database on
  Android and iOS) and shows the sign-in screen.
- Every authenticated request of a user who is not `active` answers `UNAUTHENTICATED`
  (an access token issued before the deactivation stops working at once).
- **Reactivation**: signing in with an identity of a `deactivated` user within the grace
  period sets `status` = `active`, clears `deactivated_at`, emits
  `accounts.user_reactivated`, and `completeSignIn` returns `reactivated: true`; the
  app shows "Tu cuenta se reactivó." once.
- **Anonymisation**: a worker job, once a day, takes the users `deactivated` longer
  than the grace period and anonymises each (ADR 0002 section 11): name "Cuenta
  eliminada", email cleared, language set to the default, photo cleared,
  `status` = `deleted`, `deleted_at` = now; its identities keep the row with
  `provider_subject` replaced by a random value and `email` and `picture_url` cleared,
  so the same social account signs up as a new user; the images it uploaded are erased
  from storage; event `accounts.user_deleted`.
- The grace period is `account_deletion_grace_days` in `app_config` (30 by default,
  1 to 365), edited in the backoffice settings section.
- Without connection (Android, iOS) **Eliminar cuenta** is disabled.

### Mis sesiones

- Perfil → **Mis sesiones** opens the list of the user's open sessions (not revoked,
  not expired), the current one first, then by last use: device name, platform icon
  and name, "Último uso {time}", and "Este dispositivo" on the current one.
- Each row except the current one has **Cerrar sesión** (with confirmation); the screen
  has **Cerrar las demás sesiones** when there are others. Closing revokes those
  sessions (reason `revoked_by_user`); that device is signed out on its next refresh.
- The list is read from the backend (not a synced type); without connection it shows
  the offline state with **Reintentar**.

### Testers

- Backoffice Usuarios → user detail: a **Tester** switch (permission `USERS`), saved at
  once, recorded in the user's history.
- Seasonal themes: the theme editor gains the audience **Solo testers** / **Todos** for
  an active theme. `activeTheme` returns, among themes in force, those for everyone and,
  when the viewer is a tester, those for testers too (the latest start wins, as today).
- Languages: the status gains `testers` between `draft` and `active` (ADR 0011);
  `languages` offers `testers` languages only to testers.
- Anonymous requests (sign-in screen) see only what is for everyone. Android, iOS and
  web fetch the theme and the languages again after sign-in and after sign-out.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Perfil (section) | the existing section | None | Centred avatar with its camera button and the name with its pencil, **Mis sesiones**, language, **Cerrar sesión**, **Eliminar cuenta** | Immediate | Loading, error, offline | None |
| Name in Perfil | in place | save button | One field: name | Explicit | Saving, field error, error, offline (no pencil) | None |
| Photo menu | Platform action sheet / menu | None | Gallery, camera, remove, cancel | Immediate | Offline (disabled) | None |
| Crop | The library's screen | `Listo` (library's confirm) | One image | Explicit | Uploading, error | The library's own layout |
| Eliminar cuenta | Confirmation dialog | `Eliminar cuenta` (destructive) | Text with the grace days | Explicit | Deleting, error | None |
| Mis sesiones | `ListScreen` | None | One list | Immediate (per row, confirmed) | Loading, error, offline | None |
| Usuario (backoffice) | `DetailScreen` | None | Photo, data, status, **Tester** switch | Immediate | Loading, error, no permission | None |
| Tema (backoffice) | existing `FormScreen` | `Guardar` | Gains the audience field | Explicit | existing | None |
| Idioma (backoffice) | existing | existing | The status gains Testers | existing | existing | None |

- **Perfil**: the uploading state of a new photo shows the local image with a progress
  indicator over the avatar; an upload error shows "No pudimos subir la foto." with
  **Reintentar**.
- **Mis sesiones**: loading (progress), error with **Reintentar**, offline state, data;
  never empty (the current session is always there).
- **Usuario** (backoffice): a deactivated user shows "Desactivada · se elimina el
  {date}"; a deleted user shows "Eliminada" and no switch.

New text keys in `texts/base.json` (ADR 0011), `es-AR` and `en`, for every label,
message and error above. Every new state in white and dark with screenshot tests (ADR
0008 section 7); the generic `Avatar` and the sessions row have catalogue entries.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `users` | `status` | string, not null, default `active` | `active`, `deactivated`, `deleted` |
| `users` | `deactivated_at` | timestamptz, nullable | set on deletion, cleared on reactivation |
| `users` | `deleted_at` | timestamptz, nullable | set by the anonymisation |
| `users` | `is_tester` | boolean, not null, default false | |
| `users` | `photo_removed` | boolean, not null, default false | the user removed the photo; set false when a photo is set |
| `users` | `pending_photo_image_id` | uuid, nullable | FK to `images`; the uploaded photo waiting for `ready` |
| `seasonal_themes` | `testers_only` | boolean, not null, default false | an active theme for testers only |

`app_config`: `account_deletion_grace_days` (integer); the language status gains
`testers` (stored in the existing values, no column).

## API

Client schema:

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL mutation | `updateMyProfile` | user | `name: String!` | `User` or error `NAME_REQUIRED`, `NAME_TOO_LONG` |
| GraphQL mutation | `requestProfilePhotoUpload` | user | `contentType: String!`, `byteSize: Int!` | image id, URL, headers, expiry (as the admin `requestImageUpload`) |
| GraphQL mutation | `setProfilePhoto` | user | `imageId: ID!` | `User` or error `IMAGE_NOT_FOUND` |
| GraphQL mutation | `removeProfilePhoto` | user | | `User` |
| GraphQL mutation | `deleteMyAccount` | user | | `AccountDeleted { graceDays }` |
| GraphQL query | `mySessions` | user | | `[Session]`: `id`, `deviceName`, `platform`, `createdAt`, `lastUsedAt`, `isCurrent` |
| GraphQL mutation | `revokeSession` | user | `id: ID!` | `Session` or `NOT_FOUND` (also for the current one or another user's) |
| GraphQL mutation | `revokeOtherSessions` | user | | `count: Int!` |
| GraphQL field | `SignInSuccess.reactivated` | | | `Boolean!` |
| GraphQL field | `accountDeletionGraceDays` | public | | `Int!`, for the dialog |

`activeTheme` and `languages` read the viewer when there is one.

Admin schema: `setUserTester(userId, isTester)` (`USERS`); `AdminUser` gains `status`,
`deactivatedAt`, `anonymiseOn`, `isTester`, `photoUrl(size)`; the theme input gains
`testersOnly`; the language status enum gains `TESTERS`; the settings gain
`accountDeletionGraceDays`.

## Where the rule lives

- Deactivation, reactivation and anonymisation: `AccountsService.deactivate(user,
  actor)`, called by `deleteMyAccount`; `AccountsService.reactivate` inside the
  sign-in of `AccountsService`; `AccountsService.anonymise_expired(now)`, called only by
  the daily worker job `accounts.anonymise_deleted`.
- Erasing a user's images: `ImagesService.erase_uploaded_by(user_id)`, called only by
  `anonymise_expired`.
- The pending photo becomes the photo: `AccountsService.photo_ready(image_id)`, called
  only by the `accounts` consumer of `images.image_ready`.
- Active user check: `require_viewer` loads the user's status once per request.
- Audience of themes and languages: `AppConfigService.active_theme(now, is_tester)` and
  `AppConfigService.languages(is_tester)`; the tester flag comes from
  `AccountsService.is_tester(user_id)` through `dependencies`.

## Configuration

None in `.env`. `account_deletion_grace_days` in `app_config`, 30 by default, edited in
the backoffice.

## Acceptance criteria

- [x] AC-1: `updateMyProfile` trims the name, saves 1 to 50 characters, moves
  `sync_xid`, and answers `NAME_REQUIRED` or `NAME_TOO_LONG` otherwise.
- [x] AC-2: The name edited in place saves on the three clients; Android and iOS show it
  from the local database right away; without connection there is no pencil.
- [x] AC-3: `requestProfilePhotoUpload` and `setProfilePhoto` take a photo through the
  signed upload; when the worker makes it `ready`, `photo_image_id` changes and
  `sync_xid` moves; an image of another user answers `IMAGE_NOT_FOUND`; a rejected
  image keeps the previous photo.
- [x] AC-4: `removeProfilePhoto` clears the photo and sets `photo_removed`; a later
  `accounts.identity_linked` copies no provider picture; setting a photo clears
  `photo_removed`.
- [x] AC-5: The photo menu offers gallery, camera (when available) and remove (when
  there is a photo), opens the crop with a circular mask and uploads a square JPEG of at
  most 1024 px, on the three clients; disabled without connection.
- [x] AC-6: `Avatar` without a photo shows the generic silhouette on the three clients,
  in white and dark, with its catalogue entry; Perfil centres the avatar and the name.
- [x] AC-7: `deleteMyAccount` deactivates the user, revokes every session, emits
  `accounts.user_deactivated`; any request with an earlier access token answers
  `UNAUTHENTICATED`; the refresh token no longer works.
- [x] AC-8: Signing in within the grace period reactivates the user and returns
  `reactivated: true`; the clients show "Tu cuenta se reactivó." once.
- [x] AC-9: The daily job anonymises the users deactivated longer than
  `account_deletion_grace_days` and only those: personal data cleared, `status`
  `deleted`, identities detached, uploaded images erased from storage, event emitted;
  signing in again with the same social account creates a new user.
- [x] AC-10: The deletion dialog shows the grace days; after confirming, the client
  wipes its tokens (and the local database on Android and iOS) and shows the sign-in
  screen.
- [x] AC-11: `mySessions` returns only the viewer's open sessions with `isCurrent`;
  `revokeSession` closes another session of the viewer and answers `NOT_FOUND` for the
  current one and for another user's; `revokeOtherSessions` closes all but the current
  one.
- [x] AC-12: Mis sesiones on the three clients lists the sessions, closes one with
  confirmation and closes the others; its loading, error and offline states.
- [x] AC-13: The backoffice user detail shows the photo, the status with the
  anonymisation date, and the Tester switch, which saves and records history; the grace
  days are edited in the settings with 1 to 365.
- [x] AC-14: A theme for testers only is returned by `activeTheme` to a tester and not
  to another user nor to an anonymous request; the theme editor saves the audience.
- [x] AC-15: A language in `testers` is offered by `languages` only to testers; the
  backoffice moves a language `draft` → `testers` → `active`.
- [x] AC-16: Android, iOS and web fetch the theme and the languages again after sign-in
  and after sign-out.
- [x] AC-17: The known regressions of the E06 close (backend E02 tests, web e2e with the
  mkcert CA, iOS UI tests runner) pass.
- [x] AC-18: Every new screen and state has screenshot tests in white and dark on
  Android and iOS, and the web screens in white and dark.

Manual check (local and staging): edit the name; change the photo from the gallery
(and the camera on a real device), crop it, see it in Perfil; remove it and see the
generic photo; open Mis sesiones with the emulator and the web signed in, close the
other one; delete the account, sign in again and see the reactivation; mark a user
tester and see a theme for testers only.

## Open questions

- None.

## Implementation checklist

- [x] Backend: `users` status, tester and photo columns, `seasonal_themes.testers_only`,
  profile, photo, deletion and session mutations, `require_viewer` status check,
  anonymisation job, `erase_uploaded_by`, `photo_ready` consumer, audience in
  `activeTheme` and `languages`, admin fields and `setUserTester`, grace setting
- [x] Migration generated with autogenerate and applied
- [x] Android: Editar perfil, photo menu, CanHub cropper, upload, generic avatar,
  centred Perfil, deletion dialog, Mis sesiones, refetch of theme and languages
- [x] iOS: the same with TOCropViewController
- [x] Web: the same with react-easy-crop; backoffice user detail, theme audience,
  language status, grace setting
- [x] Text keys in `texts/base.json`, tokens if needed, `sync_contracts.py`
- [x] Regressions of the close fixed
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- **Files**: 26 of backend, 29 of android, 51 of ios (Apollo generated files
  included), 45 of web and 16 of tests, plus the screenshots.
- **Migration**: one, generated with autogenerate (`users` status, tester and photo
  columns, `seasonal_themes.testers_only`).
- **Crop libraries**: CanHub `com.vanniktech:android-image-cropper` 4.7.0,
  TOCropViewController 2.7.4 (SPM, exact), react-easy-crop 6.2.5. A square JPEG is
  stored; the circle is only a mask when shown.
- **`FormScreen`** added to the three clients (ADR 0012 floorplan); after the user's
  review the name moved to an in-place edit in Perfil (`ProfileName` in the three
  clients) and the camera button moved onto the avatar, so `FormScreen` waits for its
  first form.
- **Web photo menu**: the `DropdownMenu` (shadcn on Base UI `Menu`) is opened by the
  camera button and anchored to it, because the Base UI trigger opens on
  `mousedown`.
- **iOS action colours**: `actionColor` in `FeaturesAccounts` sets the label colour
  explicitly, because the theme's text style wins over a button's `tint`.
- **Android relative time**: "Último uso" uses ICU `RelativeDateTimeFormatter` in the
  app's language (`appLocale()`), not the system's.
- **iOS `MainApp.swift`**: the fixed backend doubles moved to `App/FixedBackend.swift`,
  and the profile view model is built by `MainApp.profile(...)` (swiftlint file and
  body length).
- **Regressions of the close**: the web e2e server gets an unreachable `BACKEND_URL`,
  so its screenshots no longer depend on the local backend (its certificate or its
  active seasonal theme); the iOS UI tests pass.
- **Approved tests changed with the user's permission**: the 0039 initials tests in
  the three clients (now the generic silhouette), the backend `client` fixture of this
  ticket (depends on `sessionmaker`, so the database is emptied), the private test
  doubles of `ProfileAccountTest.kt` renamed (`AccountMemoryTokens`,
  `AccountSessionApi`), the iOS `ComponentCatalogueTests` scope lists, and the
  re-recorded Perfil screenshots of 0038 and 0039 in the three clients.
- **For the architecture review**: `accounts/jobs.py` imports `ObjectStorage` and the
  anonymisation consumer wiring from `events`.
- **Photo while processed**: the three clients show the uploaded crop from the device
  and ask again (`me` on web, the sync on Android and iOS) every 2 seconds for up to a
  minute until the new photo arrives; before, Perfil showed the previous photo until
  another refresh.
- **Web camera**: **Sacar foto** shows on touch devices (`pointer: coarse`) through a
  file input with `capture`.
- **Perfil in the navigation is the user's photo** (user's request after testing): web
  draws it last, on the right of the bell, in place of the word Perfil (link named
  Perfil); Android draws it above the Perfil tab's name; iOS draws it in place of the
  tab's symbol (VoiceOver reads Perfil). The silhouette without a photo. One new token,
  `avatar.small.diameter` (24 px), and `Avatar` gains a small size. Android and web
  read the stored user (`ProfileDisc`); iOS shares Perfil's view model, so the crop
  just uploaded shows there too.
- **Android crop crash**: CanHub's `CropImageActivity` needs an AppCompat theme; the
  manifest gives it `Theme.App.Crop` (`Theme.AppCompat.DayNight.DarkActionBar`).
