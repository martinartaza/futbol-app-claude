---
id: "0014"
title: "Offline reads in the mobile apps: a local database synced from the backend, writes online only"
status: accepted
date: 2026-12-11
supersedes: null
superseded_by: null
---

# 0014. Offline reads in the mobile apps: a local database synced from the backend, writes online only

## Context

- Football is played at pitches where mobile signal is often weak or missing. The user
  wants the app to behave like WhatsApp: it opens without signing in again, and without
  signal it shows everything already received (profile, contacts network, feed,
  matches, radar).
- Without signal the user cannot change anything: editing, inviting or signing up for a
  match need the server, which owns every business rule (ADR 0001, 0004 section 4).
  Many of those rules are contested by several users at once (the last place of a
  match), so the server decides at the moment of the write.
- A user with history (contacts, votes, matches: hundreds of rows) installs the app on
  a new phone and signs in; the app must download what belongs to that user, once.
  That traffic is rare.
- Sessions already survive restarts: the refresh token lasts 90 days and slides (ADR
  0005), stored in the Android Keystore and the iOS Keychain (ADR 0004).
- The backend never deletes relations: they change status (ADR 0002 section 5).
- Live updates already reach open apps through GraphQL subscriptions (ADR 0006
  section 7).
- The web client is used on computers, almost always online, and a browser may be
  shared.
- Android targets `minSdk` 26; iOS targets iOS 17.

## Decision

```mermaid
flowchart LR
    S[Screen] -->|reads, observes| DB[(Local database)]
    S -->|write action, online only| R[Repository]
    R -->|GraphQL mutation| API[Backend]
    API -->|updated object| R
    R -->|upsert| DB
    SY[Sync engine] -->|changes since cursor, paged| API
    SY -->|upsert, new cursor| DB
    SUB[Subscription or app start or back online] --> SY
```

### 1. Android and iOS read from a local database

Each mobile app keeps the user's data in a local database: **Room** on Android,
**SwiftData** on iOS. Screens observe the local database (Kotlin `Flow`, SwiftData
queries), never the network. The local database is a copy of the server's data, not a
second source of rules: it stores what the backend returns, nothing computed. *Why*: a
screen that reads from one local source works the same with and without signal, and
the server stays the one owner of every rule.

### 2. Writes are online only

Every action that changes data (edit, invite, sign up, vote) is a GraphQL mutation sent
at once. Without connection the action is disabled and the screen shows the offline
state ("Sin conexión", a text key of `texts/`). There is no queue of pending writes.
The mutation returns the changed objects and the repository upserts them into the local
database. A write rejected by the server (the match is full) shows the server's reason
on the spot. *Why*: the server decides contested writes at the moment they happen, so
the user never sees a change that is undone later.

### 3. Sync: initial download, then changes since a cursor

- **What is synced**: only the data in the user's scope (their profile, their
  relations and what those relations show). Each epic states which types it syncs and
  what its scope is.
- **Cursor**: every synced table has a `sync_xid` column (`xid8`) set to
  `pg_current_xact_id()` on every insert and update. A sync query returns the rows with
  `sync_xid >= cursor` in pages (cursor connections), and the new cursor is
  `pg_snapshot_xmin(pg_current_snapshot())`: the oldest transaction still running.
  *Why*: a plain sequence or timestamp skips a row whose transaction commits after a
  later one was read; the snapshot's xmin never skips, and the small overlap is harmless
  because upserts are idempotent.
- **Initial sync**: after sign-in, the app asks with an empty cursor and downloads every
  page; the screens show their loading state until the first sync completes.
- **Delta sync**: on app start, on return to the foreground, when the connection comes
  back and when a subscription says something changed, the app asks for changes since
  its cursor.
- **Leaving the scope**: rows are never deleted on the server; a relation that ends
  arrives with its new status (`left`, `blocked`), and the app removes from the local
  database what only that relation showed.

### 4. The local database is disposable

- Sign-out and account deactivation wipe the local database and its cursor.
- A change of the local schema rebuilds the database empty and runs an initial sync
  (Room destructive migration; a new SwiftData store). *Why*: the server holds every
  row, so migrating a copy costs more than downloading it again.
- Pictures are not stored in the database: it keeps the image keys and variants (ADR
  0009), and each client's image cache keeps the files already seen.

### 5. The web is always online

The web client keeps no local database and persists no business data in the browser.
Apollo Client's in-memory cache lives only while the page is open; the session stays in
`HttpOnly` cookies (ADR 0005). Without connection a page shows its offline state.
*Why*: computers are almost always online and a browser may be shared, so an offline
copy would cost work and add risk for little use.

### 6. How it is enforced

- Skill `app-architecture`: on Android and iOS a screen reads only from a repository
  that observes the local database; Apollo is called only by repositories and the sync
  engine.
- Tests per client: the sync engine against a fake API (initial sync, delta, leaving
  the scope, wipe on sign-out); in the backend, the sync queries with concurrent
  transactions.
- `architecture-reviewer` checklist: screens importing Apollo; writes queued or applied
  locally before the server answers; synced tables without `sync_xid`; business data
  persisted by the web.

## Consequences

Good:

- The apps open and show the user's data without signal and without signing in again.
- Screens are fast: they draw from the device, and the network only refreshes it.
- No pending writes means no conflicts to resolve on the device: the server decides.

Bad:

- Each synced type is written twice more: a Room entity and a SwiftData model, with
  their mapping from the GraphQL types.
- The backend adds a `sync_xid` column, a sync query and a scope rule per synced type.
- Without signal the user can look but not act, even for small edits.
- The local copy can be stale while offline; screens show when it was last updated.

## Alternatives considered

- **A queue of pending writes sent when the signal returns**: allows acting offline,
  but every queued write may be rejected later, which needs conflict handling and undo
  on the device for rules the server owns.
- **The GraphQL client's persisted normalised cache as the offline store**: no extra
  models, but it stores query results rather than the user's data, cannot answer a
  screen whose query was never run, and has no full or delta sync.
- **Timestamp or sequence cursors**: simpler columns, but they can skip rows committed
  out of order.
- **An offline copy in the browser too**: the same behaviour on every client, at the
  cost of a third local model and of personal data left in shared browsers.

## References

- Android Developers, "Build an offline-first app" (developer.android.com, data layer
  guide): the local database as single source of truth, and its write strategies, of
  which this ADR takes "online-only writes".
- Martin Kleppmann, *Designing Data-Intensive Applications* (2017), chapter 11: change
  data capture and consuming a log from an offset.
- Google Calendar API, incremental synchronization with `syncToken`, and Microsoft Graph
  delta queries: initial full download, then changes since a token.
- PostgreSQL documentation, "Transaction ID and Snapshot Information Functions"
  (`pg_current_xact_id`, `pg_current_snapshot`, `pg_snapshot_xmin`).
- Relay, GraphQL Cursor Connections Specification: paged sync queries.
