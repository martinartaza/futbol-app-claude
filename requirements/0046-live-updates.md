---
id: "0046"
title: Live updates
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-21
approved: 2026-12-21
done: 2026-12-22
depends_on: ["0044", "0045"]
epic: E08
tag: v0.8.4
---

# 0046 - Live updates

## Goal

With the app open, a person sees at once that someone invited them, accepted them or
cancelled an invitation: Solicitudes, the bell's count and Contactos update by
themselves, without reopening the screen or pulling to refresh. The same mechanism
serves every later feature that needs live updates (ADR 0006 section 7).

## Scope

**In scope**

- GraphQL subscription `myUpdates` over WebSocket (`graphql-transport-ws`) on the
  backend's `/graphql`, carrying `LiveSignal { topic, id }`; the first topic is
  `CONTACTS`.
- The `LiveChannel` port with its PostgreSQL `LISTEN/NOTIFY` adapter and its fake, and
  the live-updates consumer in the worker.
- Recipients declared per event type in the owning module; here, every `network`
  contact event.
- Authentication: access token from the mobile apps, single-use connection ticket for
  the web; the socket closes when its permission expires or its session ends.
- One row per open connection, the limit of 2 per user (the newest closes the oldest),
  new connections per IP per minute, ping every 30 seconds.
- The hourly peak of connections and of distinct users, kept with no expiry.
- The backoffice section **Live**: users and connections now, and its settings.
- Web: one socket per browser shared by its tabs; on a `CONTACTS` signal the bell's
  count and the open network screen read again.
- Android and iOS (mobile phase): the socket in the foreground only; on a `CONTACTS`
  signal the sync runs and the screens show the new local data.

**Out of scope**

- The number on the app icon, push and the inbox (E10): with the app closed nothing
  changes until it opens.
- Charts, history screens and alerts on connections (E18).
- Signals for a changed name, alias or photo of a contact: they arrive with the next
  sync or reading, as today.
- New app screens: the existing Notificaciones, Solicitudes, Contactos, Bloqueados and
  Persona read again; the offline banner stays as it is.

## Behaviour

### From a change to the open screen

```mermaid
sequenceDiagram
    actor A as Ana
    participant API as Backend
    participant W as Worker
    participant L as LiveChannel
    participant B as Bruno's app
    A->>API: inviteContact(Bruno)
    API->>API: contact row and outbox event, one transaction
    W->>W: network recipients of contact_invited, Ana and Bruno
    W->>L: CONTACTS to Ana, CONTACTS to Bruno
    L->>API: every API process
    API->>B: myUpdates CONTACTS
    B->>API: receivedRequestsCount, or the sync on mobile
    B->>B: bell shows 1
```

### The subscription

- `myUpdates` takes no arguments and needs a signed-in connection; it yields
  `LiveSignal { topic: LiveTopic!, id: ID }`. `LiveTopic` has one value, `CONTACTS`;
  for it `id` is always null.
- A signal never carries data: the client reads again what it shows (thin clients,
  ADR 0006 section 7).
- The subscription document is a trusted document of each client build (ADR 0016
  section 2): only its hash travels in the `subscribe` message, refused with
  `UNKNOWN_OPERATION` like any other operation when the setting is on.

### Who receives a signal

Each module declares, next to its event types, the recipients and topic of the live
signal of each event; the consumer only reads those declarations. The rule every
declaration follows: **a user receives a signal only when something they can read
changed**, and the acting user always receives it (their other devices).

For `network`, the recipients are the actor plus each side of the row whose **viewer
state** (`NetworkService.viewer_state`, 0044) is different before and after the
change. The contact events carry the row's state before and after (status, requested
by, blocked by) as new payload fields, so the declaration needs no database read. What
it gives:

| Event | Actor receives | The other side receives |
|---|---|---|
| `contact_invited` | yes | yes (Recibida) |
| `contact_accepted` (crossed invitation included) | yes | yes (Contacto) |
| `contact_declined` | yes | **no**: the sender still sees Enviada |
| `contact_removed`, reason `cancelled` | yes | yes (Recibida disappears) |
| `contact_removed`, reason `removed` | yes | yes (the contact disappears, silently) |
| `contact_removed`, reason `unblocked` | yes | only if what they saw changed (an Enviada that disappears) |
| `contact_removed`, reason `account_deleted` | no one (deleted) | yes |
| `contact_blocked` | yes | only if what they saw changed: a contact or a received invitation disappears; an Enviada that stays Enviada sends nothing |
| `contact_unblocked` | yes | as `contact_removed`, reason `unblocked` |

A delivery that is repeated sends the signal again; a repeated signal only makes the
client read again; the consumer is idempotent through the processed events every
consumer already records (`event_processed`, ADR 0006 section 4).

### Authentication

- **Mobile**: `connection_init` carries `{ "accessToken": "<token>" }`. An invalid or
  expired token is refused with close code `4401`.
- **Web**: the browser calls the Next.js route `POST /api/live-ticket`; the route, with
  the session cookie, calls the backend mutation `issueLiveTicket` and answers
  `{ ticket, url }`, `url` being the backend's WebSocket address from the web's
  environment. The browser opens the socket straight to the backend and sends
  `{ "ticket": "<ticket>" }` in `connection_init`. The ticket is random, stored as its
  SHA-256, valid for `live.ticket_seconds` (30) and used once; an unknown, used or
  expired ticket is refused with `4401`. A ticket connection whose `Origin` is not in
  `WEB_ORIGINS` is refused with `4403`.
- **Lifetime**: a token connection closes with `4401` when its access token expires; a
  ticket connection when the session's access would have expired (the same 15
  minutes). The client then renews (mobile: refresh; web: a new ticket, which renews
  the cookie through the existing renewal) and reconnects.
- **Session end**: signing out, revoking a session in Mis sesiones, a deactivated or
  deleted account publish `accounts.session_ended` (`session_id`, `reason`); the
  live-updates consumer asks every API process, through `LiveChannel`, to close that
  session's connections with `4401`.

### Connections

- Every open connection is a row of `live_connections` (its process, user, session,
  opened and last seen). Each API process refreshes `seen_at` of its rows every 30
  seconds; rows not seen for 90 seconds are deleted by a worker job and never counted.
- **Limit**: when a user opens a connection and already has `live.connections_per_user`
  (2) or more, the oldest ones are closed with close code `4409` ("replaced") through
  `LiveChannel`, so the new one never waits for a dead socket to time out. A client
  closed with `4409` does not reconnect by itself.
- **Per IP**: new connections per client address over `live.connections_per_ip_minute`
  (30) in a minute are refused with `4429` (counted in `rate_limit_counters`, address as
  in 0045).
- **Ping**: the server pings every 30 seconds; a connection with no pong in 30 more
  seconds is closed.
- **Peaks**: a worker job every minute counts the connections and distinct users seen
  and keeps, per hour, the highest of each in `live_connection_peaks`; rows are never
  deleted.

### Web

- One socket per browser: the tab that holds the Web Lock `live` opens it and posts
  every signal on the `BroadcastChannel` `live`; the other tabs listen. When that tab
  closes, another one takes the lock and connects. Every tab stays usable.
- On `CONTACTS` every tab refetches `receivedRequestsCount` and the network queries it
  has on screen (Solicitudes tabs, Contactos, Bloqueados, Persona).
- On every connection and reconnection the tabs refetch the same, so a signal lost while
  disconnected loses nothing.
- A network screen opened later (Solicitudes, Contactos, Bloqueados, Persona) shows what
  the tab has at once and reads again on opening (stale-while-revalidate), so a signal
  that arrived while it was closed is never lost.
- Reconnection: exponential backoff with full jitter, from 1 second up to 60 seconds;
  reset after a connection that lasted a minute. Only while the browser is online.
- Signed out: no socket. A `4409` (replaced) leaves the tab without live updates until
  it is reloaded or gets the focus again.

### Android and iOS (mobile phase)

- The socket opens when the app comes to the foreground with a session and closes when
  it goes to the background or signs out.
- On `CONTACTS` the sync engine runs the contacts and users types (ADR 0014); the
  screens already read the local database, so Solicitudes, the bell's count, Contactos,
  Bloqueados and Persona change by themselves.
- On every connection and reconnection the sync runs.
- Reconnection as the web; with no connection it waits for the connection monitor.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Live (backoffice) | `OverviewScreen` and `FormScreen` per tab | Ajustes: `Guardar`; Ahora: none | Tabs: Ahora, Ajustes | Ahora read only; Ajustes explicit | Loading, error, no permission, field errors (Ajustes) | None |

- **Ahora**: two figures, **Usuarios conectados** and **Conexiones abiertas**, with
  "Actualizado hace {seconds} s"; read again every 30 seconds while the tab is visible.
  Zero shows "0", never an empty state. A line of help: "El historial por hora se guarda
  para el monitoreo."
- **Ajustes**: **Conexiones por usuario**, **Conexiones nuevas por IP (por minuto)**,
  **Vigencia del ticket web (segundos)**; whole numbers from 1. Saving confirms with the
  existing toast and writes the history of settings.
- The tab lives in the URL (`?tab=ajustes`), as the other sections. Permission
  `SETTINGS`.
- The apps gain no screens and no state; the screenshot tests of the screens that change
  by themselves stay as they are.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `live_tickets` | `id` | uuid | primary key |
| | `token_hash` | text | SHA-256 of the ticket, unique |
| | `session_id` | uuid | references `sessions` |
| | `expires_at` | timestamptz | |
| | `used_at` | timestamptz | null until redeemed |
| `live_connections` | `id` | uuid | primary key; `UNLOGGED` |
| | `process_id` | text | the API process holding it |
| | `user_id` | uuid | |
| | `session_id` | uuid | |
| | `opened_at` | timestamptz | |
| | `seen_at` | timestamptz | refreshed every 30 seconds |
| `live_connection_peaks` | `hour` | timestamptz | primary key, start of the hour (UTC) |
| | `connections` | integer | highest in the hour |
| | `users` | integer | highest distinct users in the hour |

Indexes: `live_connections (user_id, opened_at)`, `live_connections (session_id)`,
`live_tickets (expires_at)`. Used and expired tickets are deleted by the worker after a
day.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| WebSocket | `/graphql`, subprotocol `graphql-transport-ws` | `accessToken` or `ticket` in `connection_init` | `subscribe` with the persisted hash of `myUpdates` | `next` messages with `LiveSignal`; close codes `4401`, `4403`, `4409`, `4429` |
| GraphQL subscription | `myUpdates` | user | | `LiveSignal { topic: LiveTopic!, id: ID }` |
| GraphQL mutation | `issueLiveTicket` | user (session) | | `LiveTicket { ticket: String!, expiresAt: DateTime! }` |
| POST | web `/api/live-ticket` | session cookie | | `{ ticket, url }` or `401` |
| admin | `liveNow` | operator with `SETTINGS` | | `{ users, connections, at }` |
| admin | `liveSettings`, `saveLiveSettings` | operator with `SETTINGS` | the three settings | the saved settings or field errors |

## Where the rule lives

- The live package `app/live/`: the `LiveChannel` port, its PostgreSQL adapter and fake,
  the WebSocket authentication and connection registry, the subscription `myUpdates`,
  the live-updates consumer, the jobs (stale connections, peaks, old tickets), and the
  declaration type `LiveRecipients(event_type, topic, recipients)`. It knows no module.
- Recipients of the contact events: `app/modules/network/live.py`, one declaration per
  event type, using `NetworkService.viewer_state` on the before and after states carried
  by the event; registered in `app/consumers.py` with the other consumers.
- Tickets: `AccountsService.issue_live_ticket(session)` and
  `AccountsService.redeem_live_ticket(ticket)` (sessions belong to `accounts`), called
  only by `issueLiveTicket` and the WebSocket authentication.
- Session end: `accounts` publishes `accounts.session_ended` from the one place each
  session ends in `AccountsService`; the live-updates consumer closes the connections.

## Configuration

- `.env` of the backend: `IMAGES_UPLOAD_ORIGINS` is renamed `WEB_ORIGINS` (the origins
  where the web runs, comma-separated: `https://` plus `WEB_HOST`), read by the image
  uploads (CORS) and by the ticket connections; `.env.example` and the local `.env`
  renamed, with the same value. Staging's `.env` already holds both names (added
  2026-12-21, expand and contract, ADR 0015); `IMAGES_UPLOAD_ORIGINS` is removed from
  it after 0046 is deployed.
- `.env` of the web and Vercel: nothing new; the WebSocket URL comes from the existing
  `BACKEND_URL` (`https://` becomes `wss://`).
- Settings in `app_config`, edited in Live › Ajustes:

| Setting | Default |
|---|---|
| `live.connections_per_user` | 2 |
| `live.connections_per_ip_minute` | 30 |
| `live.ticket_seconds` | 30 |

## Acceptance criteria

Web phase (backend, web, backoffice):

- [x] AC-1: a signed-in connection subscribed to `myUpdates` receives `CONTACTS` when
  another user invites its user, and the inviter's other connection receives it too.
- [x] AC-2: on `contact_accepted`, both sides receive `CONTACTS`.
- [x] AC-3: on `contact_declined`, the decliner receives `CONTACTS` and the sender does
  not.
- [x] AC-4: on a cancelled invitation and on a removed contact, both sides receive
  `CONTACTS`.
- [x] AC-5: blocking a user who only had a pending invitation to the blocker sends
  nothing to the blocked user; blocking a contact sends `CONTACTS` to both.
- [x] AC-6: a signal reaches a connection held by another API process (through
  `LiveChannel`); the PostgreSQL adapter and the fake pass the same contract tests.
- [x] AC-7: the live-updates consumer given the same event twice records it once; a
  failing delivery retries and does not block the next events.
- [x] AC-8: a connection with no `connection_init`, an invalid or expired access token,
  or an unknown, used or expired ticket is closed with `4401`; a ticket is redeemed only
  once.
- [x] AC-9: a ticket connection from an `Origin` outside `WEB_ORIGINS` is closed with
  `4403`.
- [x] AC-10: a connection closes with `4401` when its access expires, and at once when
  its session is signed out or revoked.
- [x] AC-11: a user's third connection closes the oldest with `4409`; the setting
  changes the number.
- [x] AC-12: new connections from one address over the per-minute setting are closed
  with `4429`.
- [x] AC-13: `subscribe` with a text outside the trusted documents is refused with
  `UNKNOWN_OPERATION` when the setting is on.
- [x] AC-14: connections not seen for 90 seconds are not counted; the hourly peak keeps
  the highest connections and users of the hour.
- [x] AC-15: `liveNow` answers the users and connections open now; Live › Ahora shows
  them; Live › Ajustes saves the three settings with their history, and refuses values
  under 1.
- [x] AC-16: on the web, with two browsers, Ana invites Bruno and Bruno's bell shows 1
  without reloading; Bruno accepts and Ana's Contactos shows Bruno without reloading.
  When Bruno opens Solicitudes after the signal, the new invitation is listed.
- [x] AC-17: on the web, two tabs of the same browser hold one connection, and both
  update on a signal; closing the tab that holds it moves it to the other.
- [x] AC-18: on the web, after the connection drops and returns, the bell shows the
  invitation sent meanwhile.
- [x] AC-19: the backoffice Live section in white and dark (screenshot tests).

Mobile phase (Android and iOS):

- [x] AC-20: with the app in the foreground, a `CONTACTS` signal runs the contacts sync
  and the bell's count changes without user action.
- [x] AC-21: the socket closes in the background and opens again in the foreground,
  running the sync on opening.
- [x] AC-22: a `4401` close renews the session and reconnects; a `4409` does not
  reconnect until the app returns to the foreground.

## Open questions

None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend
- [x] Migration generated with autogenerate and applied
- [x] Web
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web (reconnection after the network drops is
  left to try on staging: in local the browser and the backend share the machine)

Mobile phase:

- [x] Android
- [x] iOS
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

Web phase (task `0046-live-updates-web`).

- **Backend**: package `app/live/` (schemas, `LiveChannel` port and its PostgreSQL
  `LISTEN/NOTIFY` adapter, `LiveHub` per API process, models, repository, consumer,
  jobs, `myUpdates` subscription, admin `liveNow`); the socket at `/graphql` is served
  by `app/api/live_router.py` (`graphql-transport-ws` by hand, so credentials, limits
  and close codes are decided in one place), and Strawberry's own WebSocket handler is
  off. Contact events carry `actor_id` and what each side sees `before` and `after`
  (`NetworkService.views`); `app/modules/network/live.py` declares the recipients.
  `SessionsService` issues and redeems the tickets and publishes
  `accounts.session_ended`; a daily job deletes tickets expired over a day ago.
- **Migration**: `live updates` (tables `live_tickets`, `live_connections` UNLOGGED,
  `live_connection_peaks`), autogenerated.
- **Web**: route `api/live-ticket`, `core/live` (`LiveConnection`, `LiveUpdates`,
  `useLiveSignal`), the bell, the lists and Persona listen to `CONTACTS`, the shell
  mounts `LiveUpdates`; the lists (`use-people.ts`) and Persona read with
  `cache-and-network`, so a screen opened after a signal is not left with the tab's
  older copy (found in the web test); backoffice section Live (`backoffice/live/`,
  route `(shell)/live`).
- **Deviations agreed or found**:
  - the consumer's idempotency uses the existing `event_processed` table, with no
    table of its own;
  - the ticket methods live on `SessionsService`, beside the sessions they open;
  - a ticket connection comes from the web's server, so it skips the client version
    gate; a token connection passes the same gate as HTTP;
  - the browser's socket URL is `BACKEND_URL` with `wss`;
  - the browser computes the hash of `MyUpdates` with Web Crypto, the way the manifest
    is generated, so the manifest is not sent to the browser;
  - `LiveSettingsForm` follows the pattern of `ApiLimitsForm` and
    `ContactsNetworkForm`; one shared numbers form for the three is left for the E08
    closing review.


Mobile phase (task `0046-live-updates-mobile`).

- **Android**: operation `graphql/core/live/Live.graphql`; `core/live/` with
  `LiveSignals` (`LiveEvent`, `LiveEnd`), `LiveConnection` (OkHttp WebSocket),
  `LiveTriggers` and `LiveModule` (Hilt); `MainApplication.startLive()`;
  `RequestsViewModel` asks the bell's count again on `CONTACTS` and on every opening.
- **iOS**: operation `Core/Operations/Live.graphql` (generated `MyUpdatesSubscription`);
  `Core/Live/` with `LiveSignals`, `LiveSocket` (`URLSessionWebSocketTask` adapter),
  `LiveConnection` and `LiveTriggers`; wired in `MainApp` (`updateLive()` on scene,
  session and connection changes) and `MainApp+Factories.swift` (the live triggers and
  the sign-in factory, moved out to keep `MainApp.swift` under the file length);
  `RequestsViewModel.listen()` while the bell is shown.
- **Deviations agreed**: the bell's count comes from the backend on both apps
  (requirement 0044), so a signal also asks it again besides running the sync;
  `LiveConnection`'s Android constructor keeps its eight dependencies with
  `@Suppress("LongParameterList")`; four approved tests were corrected with the
  developer's permission (Android `runCurrent()` for `backgroundScope`, iOS the
  `GraphQLSchema` namespace, a count check and the fake socket's reading).
