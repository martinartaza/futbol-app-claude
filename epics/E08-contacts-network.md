---
id: E08
title: Contacts network
status: done
version: v0.8
origin: Previous app (network tab), bootstrap session 2026-11-03; defined with the developer 2026-12-14
adrs: ["0002", "0003", "0006", "0014", "0016"]
requirements: ["0044", "0045", "0046", "0047", "0048", "0049"]
depends_on: [E07]
---

# E08 - Contacts network

## What is wanted

Invite another user to one's network; the other accepts or declines; contacts can be
listed and blocked. Invitations can also go out as a link shared on other networks.
An invitation reaches the other person at once on the open app, over WebSocket. The app suggests people one may know, ranked by
how close they are.

> "En esta épica tiene que estar websocket y la invitación a formar parte de la red de
> contactos es el uso real."

## Why

- Rating a player requires being their contact (E09), and groups are formed from people
  one knows.
- In the previous app the network was not broken but cumbersome: invitations did not
  arrive by themselves and their state was kept in sync by hand. Here the invitation is
  the first real use of live updates (ADR 0006), built through one case end to end.
  System notifications (push, inbox, icon badge) come in E10.

## What is already decided

### Contacts

- Contacts are symmetric: one row per pair (`user_low_id < user_high_id`) with status,
  `requested_by_id` and the history of every change (ADR 0002 sections 3, 5 and 6).
- The relation holds only what belongs to the pair: status, who invited, who blocked,
  its origin (alias, link and, from later epics, a context such as a group) and its
  history. It carries no type: a role in a group, a pitch or a tournament lives in that
  context's own members table (ADR 0002 section 3). What two users share is read by a
  query across contexts, never stored on the contact.
- The state lives only in the database, in one state machine inside the `network`
  service: `pending`, `active`, `declined`, `removed`, `blocked`. Any other transition
  is refused by the service and by database constraints.
- Crossed invitations: when A invites B while B's invitation to A is pending, the second
  invitation accepts the first.
- Blocking is one-sided: the row keeps `blocked_by_id`. The blocked user cannot invite
  again and does not find or get suggested the blocker, and sees what a declined
  invitation shows. Only the blocker unblocks.
- `network` answers the permission questions ("are A and B contacts?", "did A block
  B?") for every other module (ADR 0002 section 8); the radar (E09) and groups (E11) ask
  them, never read the table.
- Every change is an outbox event (`network.contact_invited`, `network.contact_accepted`,
  `network.contact_declined`, `network.contact_removed`, `network.contact_blocked`, `network.contact_unblocked`).

### Alias

- Each user has a unique `@alias`, like Instagram's: `a-z`, `0-9`, `.` and `_`, 3 to 30
  characters, case-insensitive (a unique index on its lower-case form), reserved words
  refused. One is suggested from the user's name and can be changed in Perfil.
- Finding someone is by search as you type over the alias and the name, from two
  characters (requirement 0044).
- A changed alias is held for its previous owner for a period (14 days, setting): nobody
  else can take it, the previous owner can take it back, and looking it up answers as
  if it did not exist. Changes are limited (2 per 14 days, setting), so held aliases
  cannot be hoarded. Reserved words are a setting. Prior art: username quarantine
  (Instagram, Twitter/X).
- Contacts reference the user's id, never the alias: a change reaches every contact's
  list through the sync, and a person's address in the apps uses the id.

### Invite links

- One personal link per user, `https://<web host>/i/<token>`, shared again and again:
  it expires (7 days, setting), **Restablecer enlace** revokes it and makes a new one,
  and at most 20 people join through one link a day (setting). The token is signed
  (HMAC), so the database holds no token. Joining by link needs no acceptance from the
  inviter, who consented when sharing it: the invited person taps "Sumarme" on the
  invitation screen and both are contacts at once; opening the page alone never joins.
- On Android with the app installed the link opens the app (App Links). Otherwise the
  web opens: it shows who invites, the person signs in there and joins, then is offered
  the app, where the contact already is; on a phone the page also offers "Abrir en la
  app" through the app's scheme, which is how iOS reaches the app (Universal Links wait
  for the Apple Developer Program membership, `docs/production-readiness.md`). Nothing
  depends on remembering the invitation across an install.

### Live updates (ADR 0006)

- Built in this epic, with the contact invitation as their first use: GraphQL
  subscriptions over WebSocket (`graphql-transport-ws`) through the `LiveChannel` port
  (PostgreSQL `LISTEN/NOTIFY`), fed by a live-updates consumer of the outbox.
- The socket only signals that something changed; the client reads the state again
  (the mobile apps through their sync, ADR 0014). The contacts table is the source of
  truth of Solicitudes.
- With the app open, a received invitation appears at once in Solicitudes with a
  counter; with the app closed it shows the next time the app opens (system
  notifications arrive in E10).
- One subscription `myUpdates` per client carrying `LiveSignal { topic, id }`; this
  epic adds the topic `CONTACTS`. Each event type declares its recipients in its own
  module: a user receives a signal only when something they can read changed, so a
  declined invitation or a block sends nothing to the other person (ADR 0006 section 7).
- The web gets a single-use connection ticket through its Next.js server and shares one
  socket among its tabs; the mobile apps send the access token and keep the socket only
  in the foreground; the socket closes when its permission expires.
- At most 2 connections per user, the newest closing the oldest; the backoffice section
  "Live" shows the users connected now, and the hourly peaks are kept for E18.

### Suggestions ("people you may know")

- A suggestion signals table in `network`, filled by event consumers: each row says
  that one user may know another, of which kind, and when. Each later epic adds its own
  source without touching the table or the screen.

| Weight order | Signal | Event | Epic |
|---|---|---|---|
| 1 | Played together (same group or match) | `group.member_joined`, `match.played` | E11, E12 |
| 2 | Contacts in common | `contact.accepted` | E08 |
| 3 | Same tournament | `tournament.member_joined` | E16 |
| 4 | Same pitch | pitch events | E16 |

- The score is a weighted sum of the signals, with weights far apart (for example 100,
  10, 3 and 1) and a minimum score; weights and minimum are settings in the backoffice
  (ADR 0007). Each signal keeps its date, so older signals can weigh less later.
- At most 5 visible at once and 15 new per day, both settings. The day's batch is
  stored, so the list is stable during the day and the daily cap can be counted.
- Accepting sends the invitation. Dismissing hides the person for 60 days (setting);
  afterwards they may come back if their score still reaches the minimum; after 3
  dismissals (setting) they are never suggested again, though still found by search.
  An ignored suggestion rotates out after the same period.
- Always left out: contacts, pending invitations, blocked users either way, dismissed
  users inside their period, and users who switched off "Aparecer en sugerencias".
- Each suggestion shows the full data: photo, name, alias and every reason ("contacto
  de Juan y Pedro", "juega en Fútbol de los martes"). The option "Aparecer en
  sugerencias" in Perfil is on by default, and its text says that contacts see whom one
  knows.
- This epic builds the whole structure with one source: contacts in common.

### Other

- API protection (ADR 0016): bounded query shape (depth, cost, page size, aliases,
  introspection off), trusted documents in the three clients and general rate limits
  per account and per IP, in ticket 2 (the cost limit from the E01 review, 0007 F-14).
  The business quotas of this epic (invitations per day, alias lookups per hour, alias
  changes) belong to ticket 1, in the `network` and `accounts` services.
- Requests (Solicitudes) live as Instagram's follow requests: a row "Solicitudes" at
  the top of the Notificaciones screen (the bell, with the pending count), leading to
  received (accept, decline) and sent (cancel) requests; the inbox below it arrives in
  E10. Later invitations (groups, matches, tournaments) join the same row.
- A declined invitation is never told to its sender, who keeps seeing it as sent; the
  sender may cancel it and invite that person again only after a period (21 days,
  setting). A blocked user sees the same. Removing a contact is silent and allows a new
  invitation at once. Prior art: LinkedIn's invitation withdrawal period.
- The person screen (`DetailScreen`, reached by id) is where E09 adds the radar and
  voting.
- Contacts are synced to the phones (ADR 0014), blocked ones included so they can be
  hidden offline; suggestions are read online.
- Prior art: People You May Know (Facebook, LinkedIn); triadic closure (Granovetter;
  Easley and Kleinberg, *Networks, Crowds, and Markets*, chapter 3); weighted ranking
  (Facebook EdgeRank); a read model fed by events (CQRS, Greg Young, Martin Fowler);
  fixed window quota (rate limiting); finite state machine for an entity's lifecycle
  (Fowler, *Patterns of Enterprise Application Architecture*); PRECIS
  UsernameCaseMapped (RFC 8265); Android App Links and Apple Universal Links;
  *walking skeleton* or *tracer bullet* (Cockburn; Hunt and Thomas, *The Pragmatic
  Programmer*).

## Tickets

1. Contacts: alias (hold period, change limit, reserved words), state machine, crossed
   invitations, blocking, origin, history, events, permission questions, business
   quotas, the Contactos screen, Solicitudes under Notificaciones, the person screen,
   sync to the phones, and the backoffice section.
2. API protection (ADR 0016): depth, cost, page size and alias limits, introspection off
   outside local, trusted documents in the three clients with their registration, and
   the general rate limits per account and per IP.
3. Live updates: GraphQL subscriptions over WebSocket and `LiveChannel`; Solicitudes and
   its counter update by themselves in the three apps.
4. Invite links: tokens, App Links and Universal Links, the web page that accepts after
   sign-in.
5. Suggestions: the signals table, contacts in common as the source, weights, daily
   batch, dismissals with their period, filters, "Aparecer en sugerencias", and their
   settings in the backoffice.
6. Closing ticket (skill `close-epic`): the full suite of every project and the
   architecture review.

## Open questions

- To be settled in each ticket's requirement (screens, texts, backoffice sections).

## Impact on the architecture

Module `network` (contacts, invite links, suggestions); ADR 0016 (query limits,
trusted documents, rate limits and quotas in `app/core/quotas.py`); the alias on the user (module
`accounts`); the worker's live-updates consumer; the `LiveChannel` port and its
adapter; the WebSocket endpoint; Android App Links and iOS Universal Links files served by the web.
