---
id: "0038"
title: Accounts, social sign-in and profile
status: pending
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-12-19
approved:
done:
depends_on: ["0037"]
epic: E06
tag: v0.6.1
---

# 0038 - Accounts, social sign-in and profile

> Written in the origin workspace from `docs/handoff/E06-to-base.md` and requirements
> 0038 to 0041 there. It is the base's whole accounts epic in one requirement: the final
> design, not the history. The base session copies it to `requirements/0038-...`, adapts
> numbers if its sequence moved, and decides whether to split it into one ticket per
> project (as E05 did). Nothing here names the origin product: hosts, ids and names are
> the base's example values.

## Goal

A person opens the app, signs in once with a social account and stays signed in on that
device while they keep using it; sees their profile (name and photo from the provider)
also without signal; edits the name and the photo; sees and closes their sessions; and
can delete the account as the stores require, with a grace period to change their mind.
The team marks some users as testers, who get new seasonal themes and languages first.

## Scope

**In scope**

- Backend module `accounts`: users, identities, sign-in attempts, sessions, refresh
  tokens, change history; the `IdentityProvider` port with Google and GitHub adapters,
  a fake and contract tests (ADR 0005 section 1).
- Sign-in through the system browser for every client and provider, brokered by the
  backend; backend tokens; one session per device; the development login in `local`.
- The auth gate in the three clients.
- The local database and sync engine of Android (Room) and iOS (SwiftData) with the
  user as first synced type, the connection monitor and the offline banner (new ADR
  0014, carried with this requirement).
- The provider's photo copied into storage at sign-up (ADR 0009 section 7).
- Perfil: centred avatar with a camera button, name edited in place, Mis sesiones,
  language, Cerrar sesión, Eliminar cuenta.
- The user's photo in the navigation in place of the Perfil label.
- Photo change from gallery or camera with a circular crop and the signed upload;
  remove photo; the generic silhouette when there is none.
- Account deletion with a grace period, reactivation on sign-in, daily anonymisation.
- Testers: themes and languages with a testers stage.
- Backoffice section **Usuarios** (list and detail), the Tester switch, the grace days
  setting, the theme audience and the language status `testers`.
- The floorplan components `DetailScreen` (Android, iOS), `ListScreen` and `FormScreen`
  in the three clients (ADR 0012).
- CI of the four repositories green with the new tests (see "CI").

**Out of scope**

- Sign in with Apple: when the paid Apple account exists.
- Loading the deletion URL in the store data-safety forms: by hand.
- Other users' profiles: later epics.
- The "something changed" signal by subscription (ADR 0014 section 3): when the live
  updates of ADR 0006 section 7 are built.
- The cache of theme and languages by audience on the web: a row of
  `docs/production-readiness.md`.

## Decisions, each with its reason and prior art

| Nº | Decision | Reason | Prior art |
|---|---|---|---|
| 1 | The client opens the system browser on the backend; the backend talks to the provider and returns a one-time code the client exchanges with its PKCE verifier | One flow for every client and provider; no provider secret in the apps | RFC 8252 (OAuth for Native Apps), RFC 7636 (PKCE) |
| 2 | 15-minute access token, rotating refresh token, 90 days sliding, reuse revokes the session | Short damage window, long comfortable session | OAuth 2.0 Security Best Current Practice, refresh token rotation |
| 3 | A new identity with a verified email equal to a user's email is linked to that user | One person, one user, many providers | ADR 0005 section 3 |
| 4 | Web tokens in `HttpOnly` cookies held by the Next.js server | Page scripts never read them | Backend for Frontend (BFF) pattern |
| 5 | Mobile apps read from a local database, writes online only | Usable at a pitch without signal, no conflict resolution | Offline-first; ADR 0014 |
| 6 | Sync by a `sync_xid` cursor taken from the snapshot's xmin | No row of a slow transaction is skipped | Cursor-based incremental sync (Google Calendar sync tokens); PostgreSQL `pg_snapshot_xmin` |
| 7 | Single-use values (one-time code, refresh token) read `FOR UPDATE` | Two parallel requests must not both pass the "not used" check | Pessimistic offline lock (Fowler, PoEAA) |
| 8 | Deletion deactivates at once, sign-in within the grace period reactivates, the worker anonymises after it | Store rule, and a way back for a mistake | App Store Review Guideline 5.1.1(v), Google Play account deletion policy; soft delete |
| 9 | Testers get themes and languages first | Try a release on real users before everyone | Ring deployment, canary release |
| 10 | The name rule lives only in the backend; clients send what was typed and show the code | Thin clients (ADR 0004) | No formal name |
| 11 | Generic silhouette when there is no photo | A neutral look instead of initials | No formal name (as WhatsApp) |
| 12 | The user's photo in the navigation in place of Perfil | Recognisable at a glance | Google's "account particle disc" |
| 13 | Every status or tester change writes a history row with its `Actor` | Who changed what (ADR 0002 sections 6, 12; ADR 0007 section 4) | Audit log |

## Behaviour

### Sign-in

```mermaid
sequenceDiagram
    actor U as Person
    participant C as Client
    participant BR as System browser
    participant B as Backend accounts
    participant P as Provider
    U->>C: Continuar con Google
    C->>C: code verifier and state
    C->>BR: open /accounts/oauth/google/start with redirect, challenge, state
    BR->>B: start
    B->>B: store the sign-in attempt
    B-->>BR: redirect to the provider
    BR->>P: consent
    P-->>BR: redirect to /accounts/oauth/google/callback
    BR->>B: callback with the provider code
    B->>P: exchange and verify
    B->>B: find, link, reactivate or create the user, one-time code
    B-->>BR: redirect to the client with code and state
    BR-->>C: code and state
    C->>B: completeSignIn(code, codeVerifier, device)
    B-->>C: access token, refresh token, reactivated
```

- **Redirect targets**: Android `<APP_ID>:/oauth`, iOS `<APP_BUNDLE_ID>:/oauth` (from
  each `.env`), web `https://<WEB_HOST>/api/auth/callback`. The backend accepts only the
  exact targets in `SIGN_IN_REDIRECT_URIS`.
- **Browser**: Android Custom Tabs, iOS `ASWebAuthenticationSession`, both as a sheet.
  The web opens a popup (about 500 by 600) on `/api/auth/start/{provider}`; after the
  callback sets the cookies the popup tells the opener with `postMessage` (same origin
  only) and closes. A blocked popup falls back to the same tab.
- **Lifetimes**: the attempt expires after 10 minutes; the one-time code after 1 minute,
  once, with its verifier.
- **Finding the user**: the identity `(provider, subject)`; else a user with the
  provider's verified email (the identity is linked); else a new user with the
  provider's name and email and `DEFAULT_LANGUAGE`.
- **Deactivated user**: within the grace days the sign-in reactivates it
  (`reactivated: true`, the app shows "Tu cuenta se reactivó." once); past them the
  sign-in answers `CODE_INVALID` and nothing is reactivated, even before the daily job
  ran.
- **Refresh**: when the access token is about to expire or a request answers
  `UNAUTHENTICATED`, one refresh at a time; a rejected refresh ends the session on the
  device and shows the sign-in screen.
- **Web renewal**: a server render cannot write cookies, so the proxy sends a page
  `GET` with the refresh cookie and no access cookie to `/api/auth/renew`, which renews,
  sets the cookies and returns to the page. The proxy's redirect is absolute (built from
  `request.nextUrl`); the route handler's `Location` is relative (behind the proxy its
  `request.url` names `localhost`). An ended session goes to sign-in; an unreachable
  backend leaves `app_refresh_wait` for 30 seconds.
- **Public operations**: `health`, `activeTheme`, `texts`, `languages`,
  `signInProviders`, `accountDeletionGraceDays`; everything else needs a session of an
  `active` user (`require_viewer` loads the status once per request).
- **Development login** (`local` only): **Entrar como usuario de prueba** lists the
  seeded test users; `python -m app.modules.accounts.seed_test_users` creates ten and
  refuses to run outside `local`. `DEVELOPMENT_LOGIN` is set in
  `backend/compose.override.yml`, never in `.env` (host tests that build staging
  settings read `.env`); startup refuses it outside `local`.
- After sign-in and after sign-out the three clients fetch the theme and the languages
  again (the audience changed).

### Provider photo at sign-up

```mermaid
sequenceDiagram
    participant B as Backend accounts
    participant O as Outbox
    participant W as Worker
    participant I as images service
    participant P as Provider picture host
    B->>O: accounts.user_created in the sign-in transaction
    O->>W: event
    W->>B: copy_provider_photo(user_id)
    B->>I: import_remote(picture_url, actor user)
    I->>P: GET picture, 10 s timeout, at most 10 MB
    I->>I: same checks and variants as an upload, status ready
    I-->>B: image id, or none when it fails
    B->>B: users.photo_image_id set, sync_xid moves
```

- After `accounts.identity_linked` the copy runs only when the user has no photo and did
  not remove it (`photo_removed`).
- A failure leaves the user without a photo and logs a warning; no retry.
- The image is uploaded by the user (`ActorKind.USER`), so it stays out of the
  backoffice image library, which lists only images uploaded from the backoffice.

### Sync (Android and iOS)

```mermaid
sequenceDiagram
    participant S as Screen
    participant DB as Local database
    participant E as Sync engine
    participant API as Backend
    S->>DB: observe the user
    E->>API: syncUsers(after: stored cursor, first: 100)
    API-->>E: page of users, endCursor, hasNextPage
    E->>DB: upsert, store cursor and last sync time
    E->>API: next page while hasNextPage
    DB-->>S: new values
```

- `sync_xid` is `pg_current_xact_id()` on insert and on every update (a trigger declared
  with `alembic_utils`, so autogenerate creates it). Inside a download the cursor is the
  last `(sync_xid, id)`; on the last page it is the snapshot's xmin taken at the start.
  Upserts are idempotent, so the overlap is harmless.
- The scope is the signed-in user only; each row carries `isMe`.
- Initial sync after sign-in (Perfil shows loading; error with **Reintentar**); delta
  sync on start, return to the foreground and return of the connection, one at a time.
  `INVALID_CURSOR` wipes the cursor and runs an initial sync.
- Offline: the screens that read the local database show "Sin conexión · Actualizado
  {time}" (today: hour; other days: day and hour) and disable their writes; Cerrar
  sesión stays enabled. Without connection a signed-in app opens straight into the
  shell.
- Sign-out wipes the database, cursors and last sync time at once, then calls `signOut`
  only with connection and ignores the answer. A local schema change rebuilds the
  database empty.
- Only repositories and the sync engine import Apollo; screens and view models never.
- Images seen once are shown offline (Coil disk cache; a disk-backed cache on iOS).

### Perfil

- Avatar and name centred. The avatar shows the photo or a generic silhouette (bundled
  vector drawn with the avatar tokens).
- A **camera button on the lower right corner of the avatar** (**Cambiar foto**) opens
  a menu: **Elegir de la galería**, **Sacar foto** (only where a camera exists; on the
  web only on touch devices, `pointer: coarse`, through an input with `capture`),
  **Quitar foto** (only with a photo), **Cancelar**.
- The **name is edited in place**: a pencil on its right (**Editar perfil**) turns it
  into a field and the pencil into a check (**Guardar**); Escape (web) cancels. The
  backend trims and accepts 1 to 50 characters (`NAME_REQUIRED`, `NAME_TOO_LONG`, shown
  under the field). Android and iOS write the returned user into the local database.
- Offline (Android, iOS): no pencil, photo menu and Eliminar cuenta disabled.
- Then **Mis sesiones**, the language picker, **Cerrar sesión** (confirmed: "¿Cerrar
  sesión en este dispositivo?") and **Eliminar cuenta** last.

### Photo change

```mermaid
sequenceDiagram
    actor U as Person
    participant A as App
    participant C as Crop library
    participant API as Backend
    participant S as Storage
    participant W as Worker
    U->>A: camera button, gallery or camera
    A->>C: the picked image
    C-->>A: square crop under a circular mask
    A->>API: requestProfilePhotoUpload(contentType, byteSize)
    API-->>A: image id, signed URL and headers
    A->>S: PUT the cropped JPEG
    A->>API: setProfilePhoto(imageId)
    API->>W: image.uploaded
    W->>W: EXIF stripped, variants
    W->>API: pending photo becomes users.photo_image_id when ready
```

- Crop: Android CanHub Android-Image-Cropper (`com.vanniktech:android-image-cropper`,
  its own gallery and camera sources, `cropShape = OVAL`, 1:1); iOS TOCropViewController
  (SPM, exact version, `croppingStyle = .circular`) wrapped in SwiftUI, pickers
  `PhotosPicker` and `UIImagePickerController`; web react-easy-crop (`cropShape="round"`,
  `aspect = 1`) over `<input type="file" accept="image/*">`. The result is a square JPEG
  of at most 1024 px; the circle is only a mask.
- `setProfilePhoto` accepts only an image uploaded by the same user; it is stored as
  `pending_photo_image_id` and becomes the photo when the worker marks it `ready`
  (`sync_xid` moves); a rejected image keeps the previous photo.
- While processed, the app shows the local crop with a progress indicator and asks again
  (`me` on web, the sync on Android and iOS) every 2 seconds for up to a minute.
- Android decodes and compresses the crop in `ProfileViewModel.changePhoto(uri)`
  (through a `CroppedPhotoReader`), never in a composable; the signed `PUT` goes through
  the `core` network client (`SignedUploader`).
- **Quitar foto** clears the photo and sets `photo_removed`; setting a photo clears it.
- Errors: "No pudimos subir la foto." with **Reintentar**; a failed Quitar foto shows its
  own message.

### Photo in the navigation

- Web: last item, on the right of the bell, a link named Perfil. Android: above the
  Perfil tab's label. iOS: in place of the tab's symbol (VoiceOver reads Perfil). The
  silhouette without a photo. `Avatar` has a small size (token `avatar.small.diameter`,
  24 px). iOS shares Perfil's view model, so a crop just uploaded shows there too.

### Account deletion

```mermaid
stateDiagram-v2
    [*] --> active
    active --> deactivated: deleteMyAccount
    deactivated --> active: sign-in within the grace period
    deactivated --> deleted: worker, grace period over
    deleted --> [*]
```

- Dialog: "Tu cuenta se desactiva ahora y nadie la ve. Si volvés a entrar en los
  próximos {days} días, se reactiva. Después se borran tus datos." with **Eliminar
  cuenta** (destructive) and **Cancelar**. Grace days unreachable: the connection error
  with **Reintentar**; a failed deletion keeps the dialog with its error.
- `deleteMyAccount`: `status = deactivated`, `deactivated_at`, every session revoked
  (`account_deleted`), event `accounts.user_deactivated`, history row. The client wipes
  its tokens (and the local database) and shows sign-in. Earlier access tokens stop
  working at once.
- Daily job `accounts.anonymise_deleted`: users deactivated longer than the grace days
  get name "Cuenta eliminada", email cleared, default language, no photo,
  `status = deleted`, `deleted_at`; identities keep their row with a random
  `provider_subject` and no email or picture (the same social account signs up as new);
  their uploaded images are erased from storage; event `accounts.user_deleted`; history
  row.
- Grace days: `account_deletion_grace_days` in `app_config`, 30 by default, 1 to 365,
  edited in the backoffice settings.

### Mis sesiones

- Open sessions (not revoked, not expired), the current one first ("Este dispositivo"),
  then by last use: device, platform, "Último uso {time}" (Android: ICU
  `RelativeDateTimeFormatter` with the app's locale, not the system's).
- **Cerrar sesión** per row except the current one, confirmed; **Cerrar las demás
  sesiones** when there are others (`revoked_by_user`). Read online; offline state with
  **Reintentar**; never empty.

### Testers

- Backoffice user detail: **Tester** switch (`USERS`), saved at once, history row.
- Seasonal themes gain the audience **Solo testers** / **Todos**; `activeTheme` returns
  the themes for everyone plus, for a tester, those for testers (latest start wins).
- Languages gain the status `testers` between `draft` and `active`; `languages` offers
  them only to testers. Anonymous requests see only what is for everyone.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Sign-in | `DetailScreen`, no back | None: one button per enabled provider, same weight | The app's name and the provider buttons | None | Loading, empty, error, offline | None |
| Test users (local) | `ListScreen` | None: a row signs in | One list | None | Loading, error | None |
| Perfil (section) | the existing section | None | Centred avatar with camera button, name with pencil, Mis sesiones, language, Cerrar sesión, Eliminar cuenta | Immediate | Loading, error, offline | None |
| Name in Perfil | in place | check (Guardar) | One field | Explicit | Saving, field error, error, offline (no pencil) | None |
| Photo menu | platform action sheet or menu | None | Gallery, camera, remove, cancel | Immediate | Offline (disabled) | None |
| Crop | the library's screen | the library's confirm | One image | Explicit | Uploading, error | The library's own layout |
| Eliminar cuenta | confirmation dialog | Eliminar cuenta (destructive) | Text with the grace days | Explicit | Deleting, error | None |
| Mis sesiones | `ListScreen` | None | One list | Immediate, per row, confirmed | Loading, error, offline | None |
| Usuarios (backoffice) | `ListScreen` (`DataList`) | None | One list: Nombre, Email, Proveedores, Alta; search by name or email, newest first | None | Loading, empty, error, no permission | None |
| Usuario (backoffice) | `DetailScreen` | None | Tabs Datos (photo, data, status, Tester switch) and Sesiones (one list) | Immediate | Loading, error, no permission | None |
| Tema (backoffice) | existing `FormScreen` | Guardar | Gains the audience | Explicit | existing | None |
| Idioma (backoffice) | existing | existing | Status gains Testers | existing | existing | None |

- Sign-in: progress while `signInProviders` answers; "Continuar con Google", "Continuar
  con GitHub", only the enabled ones; buttons disabled while the browser is open;
  error "No pudimos iniciar sesión. Probá de nuevo."; empty "Todavía no hay formas de
  entrar configuradas."
- Usuario (backoffice): sessions with state activa, cerrada, reutilizada, vencida; a
  deactivated user shows "Desactivada · se elimina el {date}"; a deleted one "Eliminada"
  and no switch.

Every text is a key of `texts/base.json` in `es-AR` and `en` (ADR 0011). Every screen
and state in white and dark with screenshot tests (ADR 0008 section 7); `Avatar` (both
sizes, photo and silhouette), the offline banner, the sessions row, the photo menu and
the dialogs have catalogue entries. Own tokens: `avatar.diameter`,
`avatar.small.diameter`, `offline-banner.*`, `profile-name.title.*`, `dialog.title.*`
(never another component's tokens).

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `users` | `id` | uuid | |
| | `name` | string | provider's name at first sign-in |
| | `email` | string, nullable | unique when present |
| | `language` | string | `DEFAULT_LANGUAGE` at first sign-in |
| | `is_test_user` | boolean | seeded test users only |
| | `is_tester` | boolean, default false | |
| | `status` | string, default `active` | `active`, `deactivated`, `deleted` |
| | `deactivated_at`, `deleted_at` | timestamptz, nullable | |
| | `photo_image_id` | uuid, nullable | FK `images` |
| | `pending_photo_image_id` | uuid, nullable | FK `images`, waiting for `ready` |
| | `photo_removed` | boolean, default false | |
| | `sync_xid` | `xid8` | trigger, indexed with `id` |
| | `created_at` | timestamptz | |
| `user_identities` | `id`, `user_id`, `provider`, `provider_subject` (unique with provider), `email`, `email_verified`, `picture_url` (never sent to clients), `created_at`, `last_sign_in_at` | | |
| `sign_in_attempts` | `id` (the provider `state`), `provider`, `redirect_uri`, `client_state`, `code_challenge` (S256), `provider_verifier`, `user_id`, `code_hash`, `expires_at`, `code_expires_at`, `used_at` | | |
| `sessions` | `id`, `user_id`, `device_name`, `platform`, `created_at`, `last_used_at`, `revoked_at`, `revoke_reason` | | reasons `signed_out`, `reused`, `expired`, `account_deleted`, `revoked_by_user` |
| `session_refresh_tokens` | `token_hash` (PK), `session_id`, `created_at`, `used_at` | | a second use revokes the session |
| `user_changes` | `id`, `user_id`, `field`, `old_value`, `new_value`, `actor_kind`, `changed_by_id`, `changed_by_operator`, `created_at` | | written in the same transaction as the change |
| `seasonal_themes` | `testers_only` | boolean, default false | |
| `images` | `uploaded_by_id` | | gains FK to `users` and an index |

`app_config`: `account_deletion_grace_days`; the language status gains `testers`.
Events through the outbox: `accounts.user_created`, `accounts.identity_linked`,
`accounts.user_deactivated`, `accounts.user_reactivated`, `accounts.user_deleted`.

Local databases (Room, SwiftData): `User` (`id`, `name`, `isMe`, `photoUrlSmall`,
`photoUrlMedium`) and `SyncState` (`type`, `cursor`, `lastSyncedAt`). Android keeps every
entity and DAO in `core/database` (one `@Database`); iOS keeps its `@Model` in the
feature.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/accounts/oauth/{provider}/start` | none | `redirect_uri`, `code_challenge`, `state` | redirect to the provider |
| GET | `/accounts/oauth/{provider}/callback` | none | `code`, `state` | redirect with `code` and `state`, or `error` |
| query | `signInProviders` | none | | `[SignInProvider]`, `development` in `local` |
| mutation | `completeSignIn` | none | `code`, `codeVerifier`, `deviceName`, `language` | `SignInSuccess { accessToken, refreshToken, expiresIn, reactivated }` or `SignInFailed { reason }` |
| mutation | `refreshSession` | none | `refreshToken` | `SignInSuccess` or `SessionEnded` |
| mutation | `signOut` | user | | `SignedOut` |
| query, mutation | `testUsers`, `signInAsTestUser` | none, `local` only | | in the exported schema, served only with `DEVELOPMENT_LOGIN` |
| query | `me` | user | | `User { id, name, isMe, photoUrl(size) }` |
| query | `syncUsers` | user | `after`, `first` (100, at most 500) | connection of `User`; `INVALID_CURSOR` |
| mutation | `updateMyProfile` | user | `name` | `User` or `NAME_REQUIRED`, `NAME_TOO_LONG` |
| mutation | `requestProfilePhotoUpload` | user | `contentType`, `byteSize` | image id, URL, headers, expiry |
| mutation | `setProfilePhoto` | user | `imageId` | `User` or `IMAGE_NOT_FOUND` |
| mutation | `removeProfilePhoto` | user | | `User` |
| mutation | `deleteMyAccount` | user | | `AccountDeleted { graceDays }` |
| query | `accountDeletionGraceDays` | none | | `Int!` |
| query | `mySessions` | user | | `[Session { id, deviceName, platform, createdAt, lastUsedAt, isCurrent }]` |
| mutation | `revokeSession` | user | `id` | `Session \| SessionNotFound` (also for the current one or another user's), a typed result |
| mutation | `revokeOtherSessions` | user | | `count` |
| admin query | `users(query: ListQuery)`, `user(id)` | operator, `USERS` (both roles) | | `AdminUser` with `status`, `deactivatedAt`, `anonymiseOn`, `isTester`, `photoUrl(size)`, identities, sessions |
| admin mutation | `setUserTester` | `USERS` | `userId`, `isTester` | `AdminUser` |
| web routes | `/api/auth/start/{provider}`, `/api/auth/callback`, `/api/auth/renew`, `/api/auth/sign-out`, `/api/auth/test-user` (local) | Next.js server | | set or clear the cookies |

`activeTheme` and `languages` read the viewer when there is one. The admin theme input
gains `testersOnly`, the language status `TESTERS`, the settings
`accountDeletionGraceDays`. `AdminUser.photoUrl` resolves through a DataLoader on
`AdminContext` (one query per request).

## Where the rule lives

- Find, link, reactivate or create the user: `AccountsService.resolve_identity`, only
  from the callback.
- Provider credentials: `AppConfigService.login_credentials(provider)`, only from the
  adapters' factory.
- Tokens: `SessionsService`, from the mutations and the GraphQL context.
- Provider photo: `ProviderPhotosService.copy_provider_photo`, only from the
  `accounts.provider_photo` consumer; remote download only in
  `ImagesService.import_remote`.
- Pending photo to photo: `AccountsService.photo_ready`, only from the consumer of
  `images.image_ready`.
- Synced users: `AccountsService.sync_users(viewer, after, first)`.
- Deactivation, reactivation, anonymisation: `AccountsService.deactivate`,
  `reactivate` (inside the sign-in), `anonymise_expired` (only the daily job); image
  erasure `ImagesService.erase_uploaded_by`, only from `anonymise_expired`.
- Audience: `AppConfigService.active_theme(now, is_tester)` and `languages(is_tester)`;
  the flag from `AccountsService.is_tester` through `dependencies`.

## Configuration

| Variable | Project | Default | Notes |
|---|---|---|---|
| `ACCESS_TOKEN_SIGNING_KEY` | backend | required | at least 32 characters outside `local`, or startup fails |
| `IMAGES_SIGNING_KEY` | backend | exists | the same 32-character rule |
| `SIGN_IN_REDIRECT_URIS` | backend | required | comma-separated, exact match |
| `DEVELOPMENT_LOGIN` | backend | `false` | set only in `compose.override.yml`, `local` only |
| `IMAGES_UPLOAD_ORIGINS` | backend | exists | origins without a trailing slash |
| `BACKEND_HOST`, `WEB_HOST` | web | exist | bare hosts |

Providers (enabled, client id, encrypted secret) are the existing backoffice login
settings; Google and GitHub are marked implemented. `account_deletion_grace_days` in
`app_config`.

## Known traps (read before building)

| Symptom | Cause | What to do |
|---|---|---|
| Web cannot upload photos; backend log shows `OPTIONS` 204 and no `PUT` | `IMAGES_UPLOAD_ORIGINS` with a trailing slash | Origins without trailing slash |
| GitHub sign-in fails with 403 on `/user/emails` | GitHub App lacks the account permission | "Email addresses: Read-only" |
| A provider does not appear | Saved but not switched on | "Habilitado" in the backoffice |
| A server `.env` change has no effect | `restart` does not reload it | `docker compose up -d backend worker` |
| A signing key leaked in a log | The server `.env` was printed filtered | Never print it; list only variable names |
| The previous photo keeps showing | The worker processes asynchronously | Local crop at once and ask again every 2 s up to a minute |
| Two parallel requests use one code | No row lock | `with_for_update()` with `populate_existing` |
| The FK migration on `images.uploaded_by_id` fails | Orphan images | Before deploying: `SELECT id FROM images WHERE uploaded_by_id NOT IN (SELECT id FROM users)` |
| Android closes on gallery or camera | CanHub's `CropImageActivity` needs AppCompat | `Theme.App.Crop` (parent `Theme.AppCompat.DayNight.DarkActionBar`, `tools:node="merge"`); found with `adb shell am start` and `FATAL EXCEPTION` |
| Android pencil does not respond | Compose gives no touches outside the parent | A symmetric spacer on the left instead of overflowing |
| Android has no icons | No icon library | Vector drawables (`ic_camera`, `ic_pencil`, `ic_check`) |
| detekt `LongMethod` | Big composables, big view model | Extract early (`AvatarWithCamera`, `DeleteAccountViewModel`) |
| iOS button label ignores `tint` | The theme's text style wins | Set the label colour (`actionColor`) |
| iOS cannot reach the local backend | Simulator lacks the mkcert CA | `xcrun simctl keychain <udid> add-root-cert` |
| iOS Keychain fails in tests | Package tests need a host | Run them inside the app as a hosted test bundle (`project.yml`) |
| Web menu does not open in tests | Base UI trigger opens on `mousedown` | Open the `DropdownMenu` from a plain button and anchor it |
| jsdom crashes on `matchMedia` | It does not exist there | Guard with `?.` and `?? false` |
| Playwright white renders dark | The e2e reach the local backend's seasonal theme | Unreachable `BACKEND_URL` for the e2e server |
| Every app e2e lands on sign-in | The auth gate | `app_refresh` cookie on the context and answer `me` |
| The catalogue check asks for an entry of a logic component | Naming | Stateful components with no look end in `Destination`, `Gate` or `Layer` |
| A modal hides the catalogue | Its portal draws on `body` | Draw inside an `OverlayFrame` through the portal's `container` |
| Testers lose their theme after 15 minutes on web | Server render cannot refresh the access cookie | The `/api/auth/renew` round trip |
| A re-recorded screenshot looks old | Cached file read | Check the test result or another file before concluding |

## CI

- Android and iOS CI have no `.env`: `tests.yml` copies `.env.example` first.
- Backend CI sets `ACCESS_TOKEN_SIGNING_KEY` and `IMAGES_SIGNING_KEY` (32+ characters,
  CI only).
- iOS UI tests run with `-testLanguage es -testRegion AR`.
- Web `*-linux.png` references recorded in `mcr.microsoft.com/playwright`; on an arm64
  Mac keep the CI captures that differ.
- Android catalogue: one parameterized test per preview with the Compose clock frozen
  (`manualAdvance`); comparison with `ThresholdValidator(0.001f)`.

## Acceptance criteria

Sign-in and sessions

- [ ] AC-1: A first sign-in creates one user and one identity with the provider's name
  and email and `DEFAULT_LANGUAGE`, and publishes `accounts.user_created`; a later
  sign-in returns the same user.
- [ ] AC-2: A new identity with a verified email equal to a user's email is linked and
  publishes `accounts.identity_linked`; with an unverified email it creates a new user.
- [ ] AC-3: `start` rejects a `redirect_uri` outside the list and a disabled provider;
  the callback rejects an unknown or expired `state` and redirects with `error` when the
  provider fails.
- [ ] AC-4: `completeSignIn` works once per code, only with its verifier, within 1
  minute, also under two parallel requests.
- [ ] AC-5: The access token lasts 15 minutes; a protected operation without it, with an
  expired one or for a user who is not `active` answers `UNAUTHENTICATED`; public
  operations work without it.
- [ ] AC-6: `refreshSession` rotates; reusing an old refresh token revokes the session
  (`reused`), also under two parallel requests; 90 days unused cannot be refreshed, use
  moves the 90 days.
- [ ] AC-7: A second device keeps the first working; `signOut` revokes only the current
  device.
- [ ] AC-8: The development login exists only in `local`; startup fails with it
  elsewhere and with a signing key under 32 characters outside `local`.
- [ ] AC-9: `signInProviders` lists only enabled providers with a secret; the adapters
  read the backoffice settings and pass the `IdentityProvider` contract tests like the
  fake.
- [ ] AC-10: Android and iOS open on sign-in without a session and on the shell with
  one; tokens only in the Keystore and the Keychain; one refresh and retry on expiry; a
  rejected refresh shows sign-in.
- [ ] AC-11: The web redirects the app's routes to `/sign-in` without a session; tokens
  only in `HttpOnly` cookies; the popup closes itself and ignores other origins; a
  blocked popup completes in the same tab; a page after 15 minutes renews through
  `/api/auth/renew`; the backoffice routes are not affected.

Sync and photo

- [ ] AC-12: After `accounts.user_created` the worker copies the provider's picture into
  a `ready` image uploaded by the user; after `identity_linked` only without a photo and
  without `photo_removed`; failures leave no photo and log a warning; the image is not
  in the backoffice library.
- [ ] AC-13: `syncUsers` returns only the viewer with `isMe`, an `endCursor`, nothing
  new with no change, the user again after a change; a late-committing transaction is
  returned next time; paging skips and repeats nothing; `first` capped at 500; malformed
  `after` answers `INVALID_CURSOR`.
- [ ] AC-14: Android and iOS: initial sync over pages, delta on start, foreground and
  reconnection, never two at once; `INVALID_CURSOR` restarts; schema change starts
  empty; sign-out wipes with or without connection; no screen or view model imports
  Apollo.
- [ ] AC-15: Android and iOS offline: the app opens into the shell, Perfil shows name,
  photo and the banner with the last sync time, writes disabled; reconnection removes
  the banner and syncs.
- [ ] AC-16: `Avatar` shows the photo or the silhouette, with its label, in two sizes,
  on the three clients; the photo replaces Perfil in the navigation of each client.

Profile

- [ ] AC-17: `updateMyProfile` trims and saves 1 to 50 characters, moves `sync_xid`,
  and answers `NAME_REQUIRED` or `NAME_TOO_LONG`; the clients send the name as typed and
  show the code; the in-place edit saves on the three clients.
- [ ] AC-18: The photo menu offers gallery, camera where available and remove with a
  photo; the crop uploads a square JPEG of at most 1024 px; the new photo replaces the
  old one when `ready` (twice in a row too); an image of another user answers
  `IMAGE_NOT_FOUND`; a rejected one keeps the previous photo; `removeProfilePhoto` sets
  `photo_removed`.
- [ ] AC-19: `deleteMyAccount` deactivates, revokes every session, emits the event and
  writes history; the client wipes and shows sign-in; a sign-in within the grace days
  reactivates once with its notice; past them it answers `CODE_INVALID`.
- [ ] AC-20: The daily job anonymises only users past the grace days: data cleared,
  identities detached, images erased, `deleted`, event and history; the same social
  account then signs up as a new user.
- [ ] AC-21: Mis sesiones lists the open sessions with the current first, closes one
  with confirmation and the others; `revokeSession` returns `SessionNotFound` for the
  current one and another user's.
- [ ] AC-22: The deletion dialog shows the grace days; its error states and the photo
  error states show with **Reintentar**.

Backoffice and testers

- [ ] AC-23: `users` and `user` need `USERS`; the list searches by name or email, newest
  first; the detail shows photo, status with anonymisation date, identities, sessions
  and the Tester switch, which writes history with the `Actor`; the grace days are
  edited with 1 to 365.
- [ ] AC-24: A testers-only theme and a `testers` language reach only testers, never an
  anonymous request; the clients fetch theme and languages again after sign-in and
  sign-out.

Quality

- [ ] AC-25: Every screen and state of the sheet has screenshot tests in white and dark
  on the three clients, and every new public component a catalogue entry.
- [ ] AC-26: `scripts/check_identity.py` and the architecture rules of each client pass
  (no feature internal imported by `MainActivity`; `okhttp3` only in `core`).
- [ ] AC-27: CI is green in the four repositories.

Manual check, on each platform, local and staging: sign in with each provider; change
the photo from gallery and camera twice in a row; remove it; edit the name; open Perfil
without connection and with the app closed first; Mis sesiones with two devices; sign
out and in; delete and reactivate the account; mark a tester and see a testers-only
theme; upload a photo from the web on staging.

## How to carry it from the origin workspace

- Documents: epic E06, ADR 0014 (new here), the prior-art entries of ADR 0014 and of
  the table above, and the E06 ticket notes (`explications/tickets/E06-T1` to `T4`).
- Code: in each code repository, `git diff v0.5.5..v0.6.7` of the origin repository
  (E06 plus the CI fixes v0.6.5 to v0.6.7); then `check_identity.py` and a review by
  hand of documents, example values, provider settings, hosts and screenshot data.
- Generated files are generated again in the base (migrations with autogenerate,
  `schema.graphql`, `uv.lock`, contracts with `sync_contracts.py`), never copied.

## Deployment checklist (staging)

1. Server `.env`: access token key, `SIGN_IN_REDIRECT_URIS`, `IMAGES_*` (origins
   without trailing slash), `COMPOSE_PROJECT_NAME`.
2. Web hosting: `WEB_HOST`, `BACKEND_HOST` (bare hosts).
3. Providers: GitHub App callback and email permission; Google; switched on in the
   backoffice.
4. Look for orphan images before the migration.
5. Deploy (`tools/deploy.sh <ref>`, never `git pull` on the server); check the Alembic
   head; upload a photo from the web.

## Open questions

- Whether the general traps (`.env`, CORS origins, never printing the server `.env`)
  also become permanent rules of the base's `CLAUDE.md` or skills.

## Implementation checklist

- [ ] Backend: module `accounts` (skill `new-module`), port, adapters, fake, contract
  tests, services, sync, photo copy, deletion job, history, admin API
- [ ] Migrations generated with autogenerate (`alembic_utils` for the `sync_xid`
  trigger) and applied
- [ ] Android: floorplans, sign-in, Keystore, Room and sync engine, Perfil, CanHub,
  Mis sesiones, deletion, navigation photo
- [ ] iOS: floorplans, sign-in, Keychain, SwiftData and sync engine, Perfil,
  TOCropViewController, Mis sesiones, deletion, navigation photo
- [ ] Web: auth routes and renewal, Perfil, react-easy-crop, Mis sesiones, deletion,
  navigation photo; backoffice Usuarios, Tester, theme audience, language status, grace
  setting
- [ ] Text keys, tokens and catalogue entries, `sync_contracts.py`
- [ ] Tests for every acceptance criterion (one new test file per project)
- [ ] Lint, types, the requirement's tests and CI green
