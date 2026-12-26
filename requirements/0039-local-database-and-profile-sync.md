---
id: "0039"
title: Local database, profile sync and the provider's photo
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-11
approved: 2026-12-11
done: 2026-12-12
depends_on: ["0038"]
epic: E06
tag: v0.6.2
---

# 0039 - Local database, profile sync and the provider's photo

## Goal

A player signs in once and, from then on, opens the app at a pitch without signal and
still sees their profile: name, photo and chosen language. The photo is the one of the
social account, copied at sign-up, so the profile looks like theirs from the first
minute.

## Scope

**In scope**

- Backend: `users.sync_xid` and the sync query `syncUsers` (ADR 0014 section 3); the
  scope of synced users is the signed-in user only.
- Backend: the provider's picture copied into storage as an image (ADR 0009 section
  7) by the worker, after `accounts.user_created` and, for a user without a photo,
  after `accounts.identity_linked`; `users.photo_image_id`.
- Backend: `User.photoUrl(size)` on the client schema, for `me` and `syncUsers`.
- Backend: the backoffice image library lists only images uploaded from the
  backoffice; user images never appear in it.
- Android (Room) and iOS (SwiftData): the local database with the `User` entity, a
  sync engine where each synced type registers its query, mapping and cursor, the
  initial sync after sign-in and the delta sync on app start, return to the
  foreground and return of the connection.
- Android and iOS: a connection monitor (`ConnectivityManager`, `NWPathMonitor`) and
  the offline banner "Sin conexión · Actualizado {time}" on the screens that read the
  local database.
- Android and iOS: Perfil reads the user from the local database through a
  repository; Apollo is called only by repositories and the sync engine.
- Android and iOS: sign-out wipes the local database and the cursors at once, also
  without connection; the server is told when there is connection, with no retry.
- Android and iOS: a change of the local schema rebuilds the database empty and runs
  an initial sync (ADR 0014 section 4).
- Android and iOS: an image cache on disk, so a photo already seen is shown without
  connection (Coil's disk cache on Android; a disk-backed cache on iOS).
- The `Avatar` component in the three clients: the photo in a circle, or the
  initials of the name when there is no ready photo; with its catalogue entry.
- Perfil in the three clients shows the avatar above the name.
- The chosen language keeps working without connection (it is already stored on the
  device, requirement 0026); it is part of the manual check.

**Out of scope**

- Editing the name and changing the photo (gallery, camera, circular crop, signed
  upload): ticket 3 of E06.
- Account deletion and the list of one's sessions, and the wipe on deactivation:
  ticket 4 of E06.
- Testers and the photo in the backoffice user detail: ticket 5 of E06.
- The "something changed" signal through GraphQL subscriptions (ADR 0014 section 3):
  when the subscription infrastructure of ADR 0006 section 7 is built.
- Synced types other than the user: each later epic adds its own.
- The web keeps no local data (ADR 0014 section 5).

## Behaviour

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

- The copy runs in one job: download, store, process; the user's `photo_image_id` is
  set only when the image is `ready`. A failed download or a rejected file leaves the
  user without a photo and logs a warning; the event is not retried.
- After `accounts.identity_linked`, the copy runs only when the user has no photo.
- A user whose identities have no `picture_url` keeps no photo; clients show the
  initials.
- The image is uploaded by the user (`ActorKind.USER`, the user's id), so it belongs
  to that user and stays out of the backoffice library.

### Sync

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

- **Cursor**: opaque to the clients. Inside a download it points to the last
  `(sync_xid, id)` read, because the rows of one transaction share their xid; on the
  last page it is `pg_snapshot_xmin(pg_current_snapshot())` taken at the start of the
  download. A row is returned when its `sync_xid` is at or after the cursor's xid (and
  after the `(sync_xid, id)` pair inside a download), so the overlap is harmless:
  upserts are idempotent.
- **`sync_xid`**: set to `pg_current_xact_id()` on insert by default and on every
  update by a database trigger, created in the migration.
- **Initial sync**: after sign-in, with no cursor; Perfil shows its loading state until
  the first download completes. Without connection, or on error, it shows the
  connection error with **Reintentar**.
- **Delta sync**: on app start, on return to the foreground and when the connection
  comes back, one at a time (a request while one runs is dropped).
- **Last sync time**: stored with the cursor after a download completes; the banner
  shows it.
- **Offline**: when the monitor says there is no connection, the screens that read the
  local database show the banner; their write actions are disabled. Perfil has no
  write action in this ticket except **Cerrar sesión**, which stays enabled.
- **Sign-out**: wipes the local database, the cursors and the last sync time, removes
  the tokens and shows the sign-in screen at once; then, with connection, calls
  `signOut` and ignores its answer.
- **Schema change**: Room destructive migration and a new SwiftData store; the cursor
  is wiped with them, so the next start runs an initial sync.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Perfil (section) | the existing section | None | The avatar, the user's name, the language picker and **Cerrar sesión** | Immediate | Loading, error, offline | None |

- **Perfil**
  - Loading (initial sync not finished): a progress indicator in place of the avatar
    and the name.
  - Error (initial sync failed): the existing connection error with **Reintentar**.
  - Data: the `Avatar` (photo or initials), the name, the language picker and
    **Cerrar sesión**.
  - Offline (Android and iOS): the banner "Sin conexión · Actualizado {time}" at the
    top of the content, with the data below it; the time is the local time of the
    last completed sync (today: only the hour; other days: day and hour).
  - The web shows the same Perfil with the avatar, online only, from `me`.
- **Avatar**: a circle; the photo variant for the size and density shown; while the
  photo loads, or without a ready photo, the initials (first letter of the first two
  words of the name) on the avatar token colours. Sizes are tokens.

New text keys in `texts/base.json` (ADR 0011), `es-AR` and `en`: the offline banner
with its `time` variable, and the avatar's accessible label ("Foto de {name}").

Every state in white and dark with screenshot tests (ADR 0008 section 7); the banner
and the avatar have catalogue entries.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `users` | `photo_image_id` | uuid, nullable | FK to `images`; set when the copied picture is `ready` |
| `users` | `sync_xid` | `xid8` | `pg_current_xact_id()` on insert, updated by trigger; indexed with `id` |

Local databases (Android Room, iOS SwiftData), wiped on sign-out:

| Entity | Field | Notes |
|---|---|---|
| `User` | `id` | primary key |
| | `name` | |
| | `isMe` | from `User.isMe` |
| | `photoUrlSmall`, `photoUrlMedium` | variant URLs as the backend returned them, nullable |
| `SyncState` | `type`, `cursor`, `lastSyncedAt` | one row per synced type |

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL query | `syncUsers` | user | `after: String`, `first: Int` (default 100, at most 500) | connection of `User`: `edges { node }`, `pageInfo { endCursor, hasNextPage }` |
| GraphQL field | `User.photoUrl` | user | `size: ImageSize!` | `String`, null without a ready photo |
| GraphQL field | `User.isMe` | user | | `Boolean!`, true for the signed-in user; the local databases find the user's own row by it |

`me` keeps its shape and gains `photoUrl`. A malformed `after` answers the error
`INVALID_CURSOR`; the client then wipes its cursor and runs an initial sync.

## Where the rule lives

- Copying the provider's picture: `ProviderPhotosService.copy_provider_photo(user_id)`,
  called only by the `accounts` worker consumer of `accounts.user_created` and
  `accounts.identity_linked`.
- Downloading and storing a remote picture: `ImagesService.import_remote(url, actor)`
  in `images`, the only code that fetches it and calls `ObjectStorage`; it applies the
  same checks and variants as `process`.
- The scope of synced users: `AccountsService.sync_users(viewer, after, first)`, the
  only place that decides which users a viewer receives.

## Configuration

None new. The copy uses the existing images settings (`IMAGES_BASE_URL`, storage).

## Acceptance criteria

- [x] AC-1: After `accounts.user_created`, the worker copies the identity's
  `picture_url` into a `ready` image uploaded by that user and sets
  `users.photo_image_id`; the provider URL never reaches a client.
- [x] AC-2: After `accounts.identity_linked`, the picture is copied only when the user
  has no photo.
- [x] AC-3: A failed download, a file over 10 MB, a timeout or a rejected file leaves
  the user without a photo and logs a warning; an identity without `picture_url`
  copies nothing.
- [x] AC-4: The backoffice `images` query lists only images uploaded from the
  backoffice; the copied user photo is not in it.
- [x] AC-5: `User.photoUrl(size)` returns the variant URL of a ready photo and null
  otherwise, in `me` and `syncUsers`.
- [x] AC-6: `syncUsers` without `after` returns the signed-in user and an `endCursor`;
  with that cursor and no change it returns no rows; after a change of the user's name
  or photo it returns the user again; it never returns another user; the row has
  `isMe` true.
- [x] AC-7: A row written by a transaction that commits after a later one was already
  synced is returned by the next `syncUsers` (concurrent transactions test).
- [x] AC-8: `syncUsers` pages by `first` and `after` without skipping or repeating rows
  of one transaction; `first` above 500 is limited to 500; a malformed `after` answers
  `INVALID_CURSOR`.
- [x] AC-9: Android and iOS: the sync engine against a fake API runs the initial sync
  over several pages, stores the cursor and last sync time, and the next delta sends
  the stored cursor.
- [x] AC-10: Android and iOS: the delta sync runs on app start, on return to the
  foreground and when the connection returns, never two at once; `INVALID_CURSOR`
  wipes the cursor and runs an initial sync.
- [x] AC-11: Android and iOS: Perfil reads the user from the local database and shows
  the loading state until the initial sync completes, and the connection error with
  **Reintentar** when it fails.
- [x] AC-12: Android and iOS: without connection, an app with a synced user opens
  straight into the shell and Perfil shows the name, the avatar and the banner with the
  last sync time; with connection again the banner goes away and a delta sync runs.
- [x] AC-13: Android and iOS: sign-out wipes the local database, the cursors and the
  last sync time, with or without connection, and calls `signOut` only with
  connection.
- [x] AC-14: Android and iOS: a change of the local schema version starts with an
  empty database and runs an initial sync.
- [x] AC-15: Android and iOS: no screen or view model imports Apollo; only
  repositories and the sync engine do.
- [x] AC-16: The `Avatar` shows the photo when there is a URL and the initials
  otherwise, with its accessible label, on the three clients, and has a catalogue
  entry.
- [x] AC-17: Perfil shows the avatar above the name on the three clients; the web
  takes it from `me`.
- [x] AC-18: Perfil (loading, error, data with photo, data with initials, offline) and
  the banner have screenshot tests in white and dark on Android and iOS, and the web
  Perfil with the avatar in white and dark.

Manual check (with GitHub, local and staging): sign in, see name and photo, choose a
language, turn on airplane mode, close the app completely, open it: it enters straight
in with name, photo, language and the banner; turn the connection back on: the banner
goes away.

## Open questions

- None.

## Implementation checklist

- [x] Backend: `sync_xid` and trigger, `photo_image_id`, `ImagesService.import_remote`,
  `ProviderPhotosService.copy_provider_photo` and its consumer, `sync_users`, `syncUsers`,
  `User.photoUrl`, library filter
- [x] Migration generated with autogenerate (function and trigger declared with `alembic_utils`) and
  applied
- [x] Android: Room database, `User` and `SyncState`, sync engine, connection monitor,
  user repository, Perfil from the database, banner, `Avatar`, wipe on sign-out, Coil
  disk cache
- [x] iOS: SwiftData store, `User` and `SyncState`, sync engine, `NWPathMonitor`, user
  repository, Perfil from the store, banner, `Avatar`, wipe on sign-out, disk image
  cache
- [x] Web: `Avatar`, Perfil with the photo from `me`
- [x] Text keys in `texts/base.json`, avatar tokens in `design-tokens/`,
  `sync_contracts.py`
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- **Files**: 16 backend, 25 android, 20 ios, 6 web and 7 tests (generated files apart:
  the GraphQL schema, the token and text contracts, the Apollo operations, the migration
  and the screenshots).
- **Migration**: `20261212_0036_307efb6530f2_users_photo_and_sync_xid`, generated with
  `alembic revision --autogenerate` and not edited. The `set_sync_xid()` function and
  the `users_sync_xid` trigger are `alembic_utils` entities (`app/db/sync.py`,
  `DATABASE_ENTITIES` in `app/models/__init__.py`, registered in `alembic/env.py`);
  `env.py` renders the `Xid8` type with its import. New dependency: `alembic-utils`.
- **Deviations agreed with the user**:
  - `User.isMe` in the API and the local tables, so the clients find their own row
    without reading the access token.
  - Android Room entities and DAOs live in `core/database` (Room needs every entity in
    one `@Database`); iOS keeps its `@Model` in the feature.
  - The photo copy lives in `ProviderPhotosService.copy_provider_photo` (accounts),
    called by the `accounts.provider_photo` consumer.
  - Approved tests corrected with the user's permission: the Android state delegate
    (missing imports), the wipe test on Android and iOS (it checks the whole cursor
    sequence), the component lists of the web and iOS catalogue tests (new entries),
    and the iOS `ProfileAccount` snapshots re-recorded with the avatar.
  - Without connection, the Android and iOS shell opens its sections instead of the
    connection error, and checks the backend again when the connection returns.
- **Token**: `avatar.diameter`, because the Tailwind generator turns every `*size` token
  into a text size.
- **Regression from 0038, fixed here**: the web catalogue entry of `SignInScreen` gets an
  Apollo client that answers Google and GitHub from its cache; the 0015 test that
  expected the old "Próximamente" placeholder was replaced, with the user's permission,
  by one that checks the title and a button per provider.
