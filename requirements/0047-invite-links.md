---
id: "0047"
title: Invite links
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-22
approved: 2026-12-22
done: 2026-12-24
depends_on: ["0044", "0045", "0046"]
epic: E08
tag: v0.8.5
---

# 0047 - Invite links

## Goal

A player shares one link in a WhatsApp group and everyone who opens it joins their
network with one tap, with or without the app and with or without an account. The
inviter consented by sharing it, so the people who join become contacts at once,
without a request to accept.

## Scope

**In scope**

- Backend: one personal invite link per user (signed token, expiry, reset, revocation),
  the joins of a day capped per link, joining by link in the contacts state machine
  (origin `link`), the public reading of a link for its page, events, and the admin
  list of links with revocation.
- Web: the public page `/i/<token>` (server-rendered with an Open Graph preview), sign-in
  from it and the return to it, the join, the offer of the app and the "Abrir en la app"
  button; the file `/.well-known/assetlinks.json`; the share buttons (WhatsApp, Instagram,
  Copiar enlace) and "Restablecer enlace" in Invitar.
- Android: App Links for `https://<web host>/i/<token>` (verified) and the app's scheme;
  the invitation screen; Compartir and Restablecer in Invitar.
- iOS: the app's scheme `<bundle id>:/i/<token>`, opened from the web page's "Abrir en la
  app"; the invitation screen; Compartir and Restablecer in Invitar.
- Backoffice: the section **Enlaces de invitación** (list, filter, revoke) and two
  settings in Red de contactos.

**Out of scope**

- iOS Universal Links (Associated Domains needs a paid Apple Developer Program
  membership), the Smart App Banner and the App Store badge: listed in
  `docs/production-readiness.md`. On iOS a shared link opens the web, which does the
  whole flow and offers "Abrir en la app".
- Links to groups, matches or tournaments (E11 onwards reuse this mechanism).
- Suggestions (ticket 5).
- System notifications of a new contact (E10); the inviter sees it through the live
  signal `CONTACTS` (0046) and the sync.

## Behaviour

### The link

- Each user has at most **one active link**: not revoked and not expired. "Compartir
  enlace" returns the active one, or creates one when there is none, so the same link is
  shared again and again.
- It expires `link_expiry_days` (7) after it was created; a changed setting applies to
  links created afterwards.
- **Restablecer enlace** revokes the active link and creates a new one; the old one stops
  working at once.
- The URL is `<web origin>/i/<token>`, the web origin being the first of `WEB_ORIGINS`
  and `/i/` a fixed route of the code. The token is
  `<link id>.<signature>`, with the signature an HMAC-SHA256 of the link id under
  `INVITE_LINK_SIGNING_KEY`, in base64url. The database stores the link row only, never
  the token: a copy of the database cannot make a link, and the owner gets the same URL
  every time because the server signs it again. A changed key invalidates every link.
  Prior art: signed tokens (HMAC, RFC 2104), as the signed image uploads of ADR 0009.
- At most `link_joins_per_day` (20) people join through one link in a day (quota
  `network.link_join`, key by link, `app/core/quotas.py`, ADR 0016 section 4).

### Opening a link

```mermaid
flowchart TD
    A["A shares the link in the WhatsApp group"] --> B["B taps the link"]
    B --> C{"Android with the app installed?"}
    C -- "Yes" --> D["The app opens"]
    C -- "No, or iOS, or a computer" --> E["The web opens"]
    E --> X{"Mobile browser and the app installed?"}
    X -- "B taps Abrir en la app" --> D
    X -- "B stays on the web" --> G{"Signed in?"}
    D --> F{"Signed in?"}
    F -- "No" --> H["Sign-in in the app"]
    G -- "No" --> I["A's card and Ingresá para sumarte"]
    I --> J["Social sign-in on the web, or a new account"]
    J --> K["Back on the link's page"]
    F -- "Yes" --> L["Invitation screen"]
    H --> L
    G -- "Yes" --> L
    K --> L
```

The app keeps the opened link only in memory while the person signs in; nothing
depends on remembering it across an install (epic E08).

### The invitation screen

```mermaid
flowchart TD
    V["Invitation screen"] --> T{"Is the link valid?"}
    T -- "Expired, revoked, unknown or today's cap reached" --> X["Este enlace ya no es válido"]
    T -- "Valid" --> P{"Who is B for A?"}
    P -- "B is A" --> Y["Este es tu enlace de invitación"]
    P -- "A blocked B" --> X
    P -- "B blocked A" --> Z["A's person screen, blocked state, with Desbloquear"]
    P -- "Already contacts" --> W["A's person screen"]
    P -- "No row, pending either way, declined or removed" --> Q["Sumarme a su red"]
    Q --> R["B taps Sumarme"]
    R --> S["Contacts at once, origin link"]
    S --> U["A gets the live signal and sees B in Contactos"]
    S --> O{"On the web?"}
    O -- "Yes" --> AP["Ya son contactos, plus the offer of the app"]
    O -- "No" --> W
```

- Opening the link (a `GET`) never joins; only B's tap does (a mutation). Link previews
  of WhatsApp or Slack and browser prefetch read the page without effect. Prior art:
  safe methods of HTTP (RFC 9110 section 9.2.1).
- A deactivated inviter (deletion grace, 0040) or a deleted one makes the link invalid.
- B leaving without tapping changes nothing.
- The blocked case shows the same as an invalid link, so B does not learn about the
  block (epic E08).

### Joining in the state machine

`NetworkService.join_by_link` adds these transitions to the state machine of 0044,
always to `active` with `origin = link` and `invite_link_id` set:

| Row before | After | Note |
|---|---|---|
| none | `active` | new row, `requested_by_id` = the link's owner |
| `pending` (either direction) | `active` | |
| `declined` | `active` | B's tap is their consent |
| `removed` | `active` | `reinvite_after` is cleared: the inviter shared the link |

`blocked` (either way) and `active` never join. Each join writes one `contact_changes`
row and publishes `network.contact_accepted` with `origin: link` in its payload, in the
same transaction; its live recipients (0046, `modules/network/live.py`) are both
users, so A's Contactos and B's update by themselves.

### Sharing

- Invitar (sheet on the phones, dialog on the web) gains, above the search, **Compartir
  enlace** and **Restablecer enlace**.
- The share text is "Sumate a mi red en {appName}: {url}".
- On the web, Invitar shows three share buttons, each with its icon, then Restablecer:
  - **WhatsApp** (the primary action, WhatsApp logo) opens
    `https://wa.me/?text=<share text>` in a new tab (WhatsApp Click to Chat);
  - **Instagram** (Instagram logo) copies the link, says "Copiamos el enlace, pegalo en
    Instagram." and opens `https://www.instagram.com/direct/inbox/` in a new tab, since
    Instagram takes no shared text from the web;
  - **Copiar enlace** (copy icon) copies the link and says "Copiamos el enlace.".
  - The logos are drawn in the button's text colour (single-colour brand marks), so they
    follow the theme.
- On the phones Compartir opens the platform's share sheet with the share text: Android
  Sharesheet (`Intent.ACTION_SEND`), iOS `ShareLink`.
- Restablecer asks first: "¿Restablecer tu enlace? El enlace anterior deja de funcionar."
- Offline both are disabled with the offline reason (ADR 0014: writes are online only).

### Web page `/i/<token>`

- Public, outside the auth gate of the shell, server-rendered. Its Open Graph tags give
  the title "{name} te invita a su red en {appName}", the description "@{alias}" and the
  generated preview image; an invalid link gives a generic title and no personal data (ADR
  0004 section 3).
- The preview image, `/i/<token>/image`, is a 1200 x 630 PNG generated on the server
  (`next/og`) with the shared preview card, drawn in white with the `share-preview` tokens
  and the bundled font: the app's hexagon and name, "Unite a mi red", and the inviter's
  photo (or the generic silhouette), name and `@alias`. For a link that cannot be read it
  shows only the app and "Unite a mi red". It is cached for five minutes.
- Sharing is built for reuse, since later features (matches, pitches) share links too:
  the share buttons take the link and its message, and the preview card and image take
  a call line, a name, a subtitle and a picture; each feature only reads its data and
  writes its texts.
- Without a session it shows the inviter's card (photo, name, `@alias`) and the sign-in
  buttons of the providers, as the sign-in screen. The sign-in popup returns to this page,
  which reloads with the session. When the popup is blocked and the tab itself goes,
  `/sign-in/done` returns to the path kept from `?next=`, accepted only when it is a path
  of the web itself (starts with one `/`, not `//` nor a scheme), as the renewal route
  does. Prior art: open redirect prevention (OWASP Unvalidated Redirects and Forwards
  Cheat Sheet).
- On an Android or iOS browser the page shows **Abrir en la app**, a link to
  `<app id>:/i/<token>`; when the app is not installed nothing opens and the page stays.
  Prior art: custom URL scheme (Apple, "Defining a custom URL scheme for your app";
  Android intent filters).
- After joining: "Ahora @{alias} es tu contacto.", **Abrir en la app**, and on Android
  the Google Play badge (`https://play.google.com/store/apps/details?id=<app id>`); on a
  computer, the link to Contactos.
- `/.well-known/assetlinks.json` lists the Android package (`APP_ID`) and every
  signing certificate fingerprint (`ANDROID_CERT_SHA256`: upload key, Play App Signing
  key, and the debug key in local and staging), with the relation
  `delegate_permission/common.handle_all_urls`.

### Android

- An intent filter with `android:autoVerify="true"` for `https://<web host>/i/` (host from
  `android/.env`, ADR 0013: `WEB_HOST` in the debug build, `WEB_HOST_RELEASE` in the release
  build, as the two backend URLs), plus the existing filter of the app's scheme with the path
  `/i/`. Both lead to the invitation screen.
- Prior art: Android App Links (Digital Asset Links).

### iOS

- The URL type of the app's scheme (`APP_BUNDLE_ID`, through `Local.xcconfig`, ADR 0013);
  `onOpenURL` with the path `/i/` leads to the invitation screen.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Invitación (web page `/i/<token>`, app screen) | `DetailScreen` | `Sumarme a su red` | One part: the inviter's card and the outcome line | Immediate | Loading, invalid, own link, signed out (web: sign-in buttons), joining, joined (web), error, offline (apps) | None |
| Invitar (existing) | Dialog (web), sheet (phones) | None | Gains the share buttons (web: WhatsApp, Instagram, Copiar enlace; phones: Compartir enlace) and Restablecer enlace above the search | Immediate (Restablecer confirmed) | existing, plus creating the link, offline (both disabled) | None |
| Enlaces de invitación (backoffice) | `ListScreen` (`DataList`) | None | One list: links | Immediate (Revocar confirmed) | Loading, empty, error, no permission | None |
| Red de contactos (backoffice settings, existing) | `FormScreen` | `Guardar` | Gains two settings | Explicit | existing | None |

- **Invitación**: avatar, name, `@alias` of the inviter and "Te invita a sumarte a su
  red."; primary **Sumarme a su red** (a short fixed label, ADR 0012 R-ACTION-5: the inviter shows in the card above). Invalid: "Este enlace ya no es
  válido." with **Ir al inicio**. Own link: "Este es tu enlace de invitación." with
  the share buttons (on the web WhatsApp, Instagram, Copiar enlace; Compartir enlace on
  the phones). Already contacts or B blocked A: the person screen of 0044
  (`/people/{id}` on the web) with its states. Signed out on the web: the card,
  "Ingresá para sumarte." and the providers' buttons. Joining: the button shows progress
  and is disabled. Joined on the web: as in Behaviour. Error: "No pudimos sumarte. Probá
  de nuevo." with **Reintentar**. Offline (apps): the offline banner and the primary
  disabled.
- **Enlaces de invitación** (backoffice, permission `USERS`): owner (name, alias),
  created, expires, joins (people who joined through it), state (`Activo`, `Vencido`,
  `Revocado`); filter by state, search by owner; **Revocar** on an active link, confirmed:
  "¿Revocar el enlace de @{alias}? Deja de funcionar ahora."; recorded with the operator
  as `Actor`.
- **Red de contactos**: gains `link_expiry_days` and `link_joins_per_day` with their help
  texts.

New text keys in `texts/base.json` (ADR 0011), `es-AR` and `en`, gender-neutral, for
every label, message and error above. Every new state in white and dark with screenshot
tests (ADR 0008 section 7); the invitation card has a catalogue entry.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `invite_links` | `id` | uuid, primary key | signed into the token |
| `invite_links` | `owner_id` | uuid, FK `users`, not null | |
| `invite_links` | `created_at` | timestamptz, not null | |
| `invite_links` | `expires_at` | timestamptz, not null | `created_at + link_expiry_days` |
| `invite_links` | `revoked_at` | timestamptz, nullable | set by Restablecer or by an operator |
| `invite_links` | `revoked_by_operator` | string, nullable | the operator who revoked, as `contact_changes.changed_by_operator` (the super admin of `.env` has no row) |
| `contacts` | `invite_link_id` | uuid, FK `invite_links`, nullable | set exactly when `origin = link` (check) |
| `contacts` | `origin` | string, not null | `alias` or `link` (check) |

Indexes: `invite_links (owner_id)`; a partial unique index on `invite_links (owner_id)`
where `revoked_at is null`, so a user never has two links not revoked (an expired one is
revoked when the next is created); `contacts (invite_link_id)`.

## API

Client schema:

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL mutation | `myInviteLink` | user | | `InviteLink { url, expiresAt }`: the active link, created when there is none |
| GraphQL mutation | `resetInviteLink` | user | | `InviteLink`: the old one revoked, a new one created |
| GraphQL query | `inviteLink` | public (session optional) | `token: String!` | `InviteLinkView { state, inviter: User, person: Person }`; `state`: `VALID`, `INVALID`, `OWN`, `CONTACT`, `BLOCKED_BY_VIEWER`; `inviter` null when `INVALID`; `person` only with a session |
| GraphQL mutation | `joinByInviteLink` | user | `token: String!` | `Person` or `INVALID_LINK` (also for a block by the owner and for the day's cap), `SELF`, `ALREADY_CONTACT`, `BLOCKED_BY_VIEWER` |

`inviteLink` without a session answers only `VALID` or `INVALID` with the inviter's
public card; the general limits per IP of 0045 apply to it. Its operations are trusted
documents of the three clients (ADR 0016).

Admin schema (`USERS`): `inviteLinks(query)` (ADR 0007 section 9 listing: owner,
created, expires, joins, state; filter by state, search by owner); `revokeInviteLink(id)`;
the settings group Red de contactos gains the two settings.

Web: `GET /.well-known/assetlinks.json` (public, JSON, from the environment).

## Where the rule lives

- Links: `NetworkService.active_link(owner)`, `NetworkService.reset_link(owner)`,
  `NetworkService.revoke_link(link_id, actor)`, `NetworkService.read_link(token,
  viewer)`; the token is signed and checked only in `modules/network/links.py`.
- Joining: `NetworkService.join_by_link(token, viewer)`, the only place that applies the
  transitions to `active` by link and consumes `network.link_join`.
- Validity of a link (expired, revoked, owner deactivated or deleted, blocked):
  `NetworkService.read_link`, used by both the query and the join.

## Configuration

`.env`:

| Project | Variable | Default | Notes |
|---|---|---|---|
| backend | `INVITE_LINK_SIGNING_KEY` | none, required | secret; only in the environment (ADR 0007 section 5) |
| backend | `WEB_ORIGINS` (existing) | none | its first origin is where the links point |
| web | `APP_ID` | `com.sebastianartaza.fulbito` | the apps' shared id (Android applicationId, iOS bundle id): `assetlinks.json`, the scheme on both phones and the Play badge |
| web | `ANDROID_CERT_SHA256` | none | comma-separated fingerprints; taken by the developer, never read by Claude from `secrets/` |
| web | `APP_DISPLAY_NAME` | `MatchFulbito` | for the Open Graph title and the share text |
| android | `WEB_HOST` | none | the App Links host of the debug build (the staging web) |
| android | `WEB_HOST_RELEASE` | none | the App Links host of the release build; the release build fails without it, as with `BACKEND_URL_RELEASE` |

Settings in `app_config`, edited in the backoffice section Red de contactos:

| Setting | Default |
|---|---|
| `link_expiry_days` | 7 |
| `link_joins_per_day` | 20 |

## Acceptance criteria

Backend:

- [x] AC-1: `myInviteLink` creates a link the first time and returns the same URL on
  every later call while it is active; after `link_expiry_days` it returns a new one.
- [x] AC-2: `resetInviteLink` revokes the active link and returns a new one; the old
  token answers `INVALID` and `INVALID_LINK`.
- [x] AC-3: a token with a wrong signature, an unknown id, an expired or revoked link, or
  a deactivated or deleted owner answers `INVALID` and `INVALID_LINK`; the database holds
  no token.
- [x] AC-4: `inviteLink` without a session answers `VALID` with the inviter's card, or
  `INVALID` with no inviter; with a session it answers `OWN`, `CONTACT`,
  `BLOCKED_BY_VIEWER` or `VALID`, and `INVALID` when the owner blocked the viewer.
- [x] AC-5: `joinByInviteLink` makes the pair `active` from no row, from `pending` in
  either direction, from `declined` and from `removed` (clearing `reinvite_after`), with
  `origin = link`, `invite_link_id`, one `contact_changes` row and
  `network.contact_accepted` (`origin: link`) in the same transaction; both users get the
  live signal `CONTACTS`.
- [x] AC-6: joining one's own link answers `SELF`; an `active` pair `ALREADY_CONTACT`; a
  viewer who blocked the owner `BLOCKED_BY_VIEWER`; an owner who blocked the viewer
  `INVALID_LINK`; none of them changes a row.
- [x] AC-7: the join number `link_joins_per_day + 1` of a day through one link answers
  `INVALID_LINK`; another user's link is not affected.
- [x] AC-8: the database refuses `origin = link` without `invite_link_id` and the reverse,
  and a second link not revoked for one owner.
- [x] AC-9: the admin `inviteLinks` lists, filters and searches; `revokeInviteLink`
  revokes with the operator as `Actor`; both settings take effect without a deploy.

Web:

- [x] AC-10: `/i/<token>` renders on the server with the Open Graph tags of a valid link,
  its generated 1200 x 630 preview image included, and generic ones for an invalid link
  (whose image has no personal data); loading it never joins.
- [x] AC-11: signed out, the page shows the card and the sign-in buttons; after signing
  in (popup, or the tab with `?next=`) it is back on the same page; a `next` that is not a
  path of the web goes home.
- [x] AC-12: the page shows each state of the invitation screen, joins on the tap, and
  after joining shows the confirmation, Abrir en la app and, on Android, the Play badge.
- [x] AC-13: `/.well-known/assetlinks.json` answers the package and the fingerprints of
  the environment.
- [x] AC-14: Invitar shares the link (WhatsApp opens `wa.me` with the share text,
  Instagram copies and opens its inbox, Copiar enlace copies), and Restablecer asks, then
  replaces it.

Android and iOS:

- [ ] AC-15: an opened link (`https://<web host>/i/<token>` on Android, the app's scheme on
  both) leads to the invitation screen, after sign-in when there is no session.
- [ ] AC-16: the invitation screen shows each state, joins on the tap, then shows the
  inviter's person screen; offline the primary is disabled.
- [ ] AC-17: Invitar shares the link with the system share sheet, and Restablecer asks,
  then replaces it; offline both are disabled.

Screens (white and dark, screenshot tests per theme): the invitation screen in each state,
Invitar with the new actions, and the backoffice list.

## Open questions

- None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend: `invite_links`, `modules/network/links.py`, service, client and admin API,
  quota, settings
- [x] Migration generated with autogenerate and applied
- [x] Web: `/i/[token]`, `?next=` return, `assetlinks.json`, Invitar, backoffice section,
  texts
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web

Mobile phase:

- [x] Android: App Links, scheme path, invitation screen, Invitar
- [x] iOS: URL type, `onOpenURL`, invitation screen, Invitar
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

Web phase (task `0047-invite-links-web`):

- Backend: `InviteLink` model and the two checks on `contacts` in
  `modules/network/models.py`; `InviteLinkSigner` in `modules/network/links.py`; link
  methods in the repository; `active_link`, `reset_link`, `read_link`, `join_by_link`,
  `links_page` and `revoke_link` in the service; client API (`inviteLink`,
  `myInviteLink`, `resetInviteLink`, `joinByInviteLink`) and admin API (`inviteLinks`,
  `revokeInviteLink`, permission `USERS`); settings `link_expiry_days` and
  `link_joins_per_day` in `app_config`; `INVITE_LINK_SIGNING_KEY` in the environment,
  the links' host from the first of `WEB_ORIGINS` (`Settings.web_origin`).
- Migration `20261222_1817_3a52ea5a4cf3_invite_links.py`, autogenerated; the two check
  constraints (`ck_contacts_origin`, `ck_contacts_link_when_link_origin`) were added by
  hand with the developer's approval, since autogenerate does not detect checks.
- Web: `/i/[token]` (server metadata and `InvitationScreen`), `invitationPlatform`,
  `?next=` kept in the cookie `app_return` through the provider round trip (`samePath`),
  `SignInButtons` taken out of `SignInScreen`, `/.well-known/assetlinks.json`,
  `InviteLinkActions` and `useInviteShareText`; shared sharing pieces, reusable by any
  feature: `components/ShareLinkButtons` (link and message as props; Invitar and the
  own-link page), `core/share/share-link.ts` (`wa.me`, Instagram inbox, clipboard),
  `components/BrandIcon` (single-colour WhatsApp and Instagram marks from Simple Icons,
  CC0), `components/SharePreview` and `core/share/preview-image.tsx`
  (`sharePreviewImage`: fonts, picture turned into a PNG data URL with `sharp` since the
  renderer does not draw the WebP variants, 1200 x 630, cache; token group
  `share-preview`, static Inter `woff` files in `web/assets/fonts`, `TOKEN_VALUES` added
  to the generated `tokens.ts`), `core/share/preview-text.ts` (`previewText`,
  `absoluteUrl`); text keys `share.*`; the route `/i/[token]/image`; backoffice section
  `invite-links`, the two settings in "Red de contactos", catalogue entries
  `InvitationScreen`, `InviteLinkActions` and `SignInButtons`, token group
  `invitation-card`.

Deviations, reported to the developer (the first one agreed):

- The Open Graph preview uses `es-AR` when the request has no chosen language and no
  `Accept-Language`, as link previewers send neither.
- Reading a link does not report the daily cap; only the join answers `INVALID_LINK`.
- `revoked_by_operator` is the operator's name as text (`super-admin` or the operator's
  email), as in the other histories.
- The admin endpoint without a session answers 404 (ADR 0007).
- The join result union is named `JoinResult`; the public read uses a `NOBODY` viewer for
  the people loader.
- The signing key is not in the startup validator.

Mobile phase (task `0047-invite-links-mobile`):

- Android: `WEB_HOST` (debug) and `WEB_HOST_RELEASE` (release, required by the release
  check) in `.env`, as the `WEB_HOST` build field and the `webHost` manifest placeholder;
  an `autoVerify` intent filter for `https://<host>/i/`; the scheme path through
  `deliverRedirect`. `InviteLinks.graphql` (fragment `InviterFields`, `InviteLink`,
  `JoinByInviteLink`, `MyInviteLink`, `ResetInviteLink`); `InviteLinkRepository` behind
  `InviteLinkApi` (`ApolloInviteLinkApi`); `PendingInvite` and `PendingInviteHost` over
  the shell in `MainActivity`; `InvitationScreen`, `InvitationViewModel` and
  `InvitationDestination`; Invitar's `LinkActions` with `InviteLinkActions` in
  `ContactsViewModel`; previews in `InvitationScreenPreviews.kt` and
  `InviteSheetPreviews.kt`; `Question` takes an optional cancel label.
- iOS: the app's scheme in `project.yml` (`CFBundleURLTypes`, the bundle id);
  `onOpenURL` in `MainApp` offers the token to `PendingInvite`; `RootView` shows
  `InvitationDestination` full screen once signed in; `InviteLinkRepository` behind
  `InviteLinkAPI` (`ApolloInviteLinkAPI`), `InvitationViewModel`, `InvitationScreen`
  (catalogue entry), `InviteLinkSharing` in `NetworkViewModel` (link asked when Invitar
  opens, so `ShareLink` has the text), `InviteLinkActions` in Invitar;
  `AppConfiguration.displayName` for the share text.
- Text key `invitation.offline` for the offline line of the invitation screen.
- `UI.Button` centres a wrapped label on both apps (R-ACTION-5).

Deviations, reported to the developer:

- Android's view model state starts eagerly and the join answers before the local write
  (`answered`), so the screen does not wait for Room's thread.
- The 0044 Invitar captures were recorded again on iOS (they now draw the link
  buttons); on Android the 0044 previews keep no link buttons and did not change.
