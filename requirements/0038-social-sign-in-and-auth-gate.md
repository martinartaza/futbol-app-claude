---
id: "0038"
title: Social sign-in, sessions and the auth gate
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-11
approved: 2026-12-11
done: 2026-12-11
depends_on: []
epic: E06
tag: v0.6.1
---

# 0038 - Social sign-in, sessions and the auth gate

## Goal

A player opens the app, signs in once with Google or GitHub, and stays signed in on
that device for as long as they keep using it; without a session the app shows only the
sign-in screen. In local, the developer and Claude sign in as any of several test users
without real credentials.

## Scope

**In scope**

- Backend module `accounts`: tables `users`, `user_identities`, `sign_in_attempts`,
  `sessions`, `session_refresh_tokens`; the `IdentityProvider` port with the Google and
  GitHub adapters, a fake and their contract tests (ADR 0005 section 1).
- Sign-in through the system browser for every client and provider, brokered by the
  backend (authorization code with PKCE between client and backend).
- First sign-in creates the user (name, email, language) and the identity; a later
  identity with a provider-verified email equal to a user's email is linked to that user
  (ADR 0005 section 3).
- Backend tokens: 15-minute signed access token, rotating refresh token, 90 days
  sliding, one session per device, reuse detection (ADR 0005 section 4).
- Sign-out of the current device.
- Development login in `local` only, over seeded test users (ADR 0005 section 6).
- Client query `signInProviders` (the enabled providers, and the development login in
  `local`) and `me` (the signed-in user's id and name).
- Android and iOS: tokens in the Keystore and the Keychain, automatic refresh, auth
  gate (no session: sign-in screen; session: the app shell).
- Web: the Next.js server holds the tokens in `HttpOnly` cookies, refreshes them and
  forwards GraphQL calls with the access token; the app's routes redirect to
  `/sign-in` without a session.
- The Perfil section shows the signed-in user's name and **Cerrar sesión**.
- The provider's picture URL is kept on the identity for the profile ticket; it is not
  shown or copied here.
- The `DetailScreen` floorplan component on Android and iOS (the web one exists).
- The adapters use the login provider settings the backoffice already keeps
  (requirement 0013): enabled, client id and the encrypted client secret, read through
  one public function of `app_config`; Google and GitHub are marked implemented in the
  Configuración section.
- Backoffice section **Usuarios**, read only: the list of users and each user's
  detail with their identities and sessions, under a new permission `USERS` held by
  both roles.

**Out of scope**

- Showing and editing the profile, the photo and its copy into storage: ticket 3 of
  E06.
- The local database and sync of the profile: ticket 2 of E06 (ADR 0014).
- Account deletion and the list of one's sessions: ticket 4 of E06.
- Testers, and any action on a user from the backoffice: ticket 5 of E06.
- Sign in with Apple: when the paid Apple account exists.
- Invitations that wait for a new user: E08.

## Behaviour

Every client follows the same flow (RFC 8252, OAuth 2.0 for Native Apps): the client
opens the system browser on the backend, the backend talks to the provider, and the
client receives a one-time code that only it can exchange.

```mermaid
sequenceDiagram
    actor Player
    participant C as Client
    participant BR as System browser
    participant B as Backend accounts
    participant P as Provider
    Player->>C: Continuar con Google
    C->>C: code verifier and state
    C->>BR: open /accounts/oauth/google/start with redirect, challenge, state
    BR->>B: start
    B->>B: store the sign-in attempt
    B-->>BR: redirect to the provider
    BR->>P: consent
    P-->>BR: redirect to /accounts/oauth/google/callback
    BR->>B: callback with the provider code
    B->>P: exchange and verify
    B->>B: find, link or create the user, one-time code
    B-->>BR: redirect to the client with code and state
    BR-->>C: code and state
    C->>B: completeSignIn(code, codeVerifier, device)
    B-->>C: access token and refresh token
```

- **Clients' redirect targets**: Android and iOS use their own scheme
  `<APP_ID>:/oauth` and `<APP_BUNDLE_ID>:/oauth` (from each `.env`); the web uses
  `https://<WEB_HOST>/api/auth/callback`, a Next.js route that completes the sign-in on
  the server and sets the cookies. The backend accepts only the targets listed in
  `SIGN_IN_REDIRECT_URIS`.
- **Browser**: Android Custom Tabs and iOS `ASWebAuthenticationSession`, both shown
  as a sheet over the app. The web opens a popup window (about 500 by 600) on
  `/api/auth/start/{provider}`; when the callback has set the cookies, the popup tells
  the opener with `postMessage` (same origin only) and closes, and the page enters the
  app. If the browser blocks the popup, the same tab navigates instead and returns to
  the app after the callback.
- **The sign-in attempt** expires after 10 minutes; the one-time code after 1 minute
  and works once, with the matching code verifier.
- **Finding the user**: the identity `(provider, subject)` if it exists; else a user
  whose email equals the provider's verified email (the identity is linked); else a new
  user with the provider's name and email and the client's language.
- **Refresh**: the client refreshes when the access token is about to expire or a
  request answers `UNAUTHENTICATED`, one refresh at a time; a rejected refresh ends the
  session on the device and shows the sign-in screen.
- **Public operations**: `health`, `activeTheme`, `texts`, `languages` and
  `signInProviders` work without a session; everything else needs one.
- **Development login** (`local` only): the sign-in screen adds **Entrar como usuario
  de prueba**, which lists the seeded test users; choosing one signs in as that user.
  `python -m app.modules.accounts.seed_test_users` creates 10 test users (Jugador 1 to
  Jugador 10) and refuses to run outside `local`.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Sign-in | `DetailScreen`, no back | None: one button per enabled provider, same weight | One part: the app's name and the provider buttons | None | Loading, empty, error, offline | None |
| Test users (local) | `ListScreen` | None: choosing a row signs in | One list | None | Loading, error | None |
| Usuarios (backoffice) | `ListScreen` (`DataList`) | None | One list | None | Loading, empty, error, no permission | None |
| Usuario (backoffice) | `DetailScreen` | None | Tabs: Datos, Sesiones (one list) | None | Loading, error, no permission | None |
| Perfil (section) | the existing section | None | The user's name, the language picker and **Cerrar sesión** | Immediate | Loading, error | None |

- **Sign-in**
  - Loading: while `signInProviders` answers, a progress indicator in place of the buttons.
  - Data: "Continuar con Google", "Continuar con GitHub", in that order, only the enabled
    ones; in `local` also "Entrar como usuario de prueba".
  - While the browser sheet or the popup is open, the buttons are disabled; closing it
    returns to the screen with no message.
  - Error: "No pudimos iniciar sesión. Probá de nuevo." under the buttons (failed
    exchange, expired code, provider error).
  - Empty (no provider enabled): "Todavía no hay formas de entrar configuradas."
  - Offline: the existing connection error.
- **Test users**: the ten names; choosing one shows progress on that row.
- **Usuarios** (backoffice): `DataList` with Nombre, Email, Proveedores and Alta,
  searched by name or email, newest first; empty: "Todavía no hay usuarios."
- **Usuario** (backoffice): title with the user's name; tab **Datos** (name, email,
  language, test user, created) and tab **Sesiones** (device, platform, created, last
  used, state: activa, cerrada, reutilizada, vencida).
- **Perfil**: **Cerrar sesión** is a destructive action, confirmed with "¿Cerrar sesión
  en este dispositivo?" and the buttons **Cerrar sesión** and **Cancelar**; after it,
  the sign-in screen.

All texts are keys of `texts/base.json` (ADR 0011), in `es-AR` and `en`. Every screen in
white and dark with screenshot tests (ADR 0008 section 7).

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `users` | `id` | uuid | primary key |
| | `name` | string | from the provider at the first sign-in |
| | `email` | string, nullable | unique when present |
| | `language` | string | the client's language at the first sign-in |
| | `is_test_user` | boolean | true only for the seeded test users |
| | `created_at` | timestamptz | |
| `user_identities` | `id` | uuid | |
| | `user_id` | uuid | FK to `users` |
| | `provider` | string | `google`, `github` |
| | `provider_subject` | string | unique with `provider` |
| | `email` | string, nullable | as the provider gave it |
| | `email_verified` | boolean | |
| | `picture_url` | string, nullable | the provider's picture, for the profile ticket; never sent to clients |
| | `created_at`, `last_sign_in_at` | timestamptz | |
| `sign_in_attempts` | `id` | uuid | also the `state` sent to the provider |
| | `provider` | string | |
| | `redirect_uri` | string | one of `SIGN_IN_REDIRECT_URIS` |
| | `client_state` | string | returned to the client |
| | `code_challenge` | string | S256 |
| | `provider_verifier` | string, nullable | PKCE towards the provider when it supports it |
| | `user_id` | uuid, nullable | set at the callback |
| | `code_hash` | string, nullable | hash of the one-time code |
| | `expires_at`, `code_expires_at`, `used_at` | timestamptz | |
| `sessions` | `id` | uuid | one per device |
| | `user_id` | uuid | FK to `users` |
| | `device_name`, `platform` | string | sent by the client |
| | `created_at`, `last_used_at` | timestamptz | `last_used_at` slides the 90 days |
| | `revoked_at` | timestamptz, nullable | |
| | `revoke_reason` | string, nullable | `signed_out`, `reused`, `expired` |
| `session_refresh_tokens` | `token_hash` | string | primary key |
| | `session_id` | uuid | FK to `sessions` |
| | `created_at` | timestamptz | |
| | `used_at` | timestamptz, nullable | a second use revokes the session |

Events through the outbox (ADR 0006): `accounts.user_created` and
`accounts.identity_linked`, in the same transaction.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/accounts/oauth/{provider}/start` | none | `redirect_uri`, `code_challenge`, `state` | redirect to the provider |
| GET | `/accounts/oauth/{provider}/callback` | none | the provider's `code`, `state` | redirect to `redirect_uri?code=…&state=…` or `?error=…` |
| GraphQL query | `signInProviders` | none | | `[SignInProvider { id, name }]`, `development` in `local` |
| GraphQL mutation | `completeSignIn` | none | `code`, `codeVerifier`, `deviceName`, `language` | `SignInSuccess { accessToken, refreshToken, expiresIn }` or `SignInFailed { reason }` |
| GraphQL mutation | `refreshSession` | none | `refreshToken` | `SignInSuccess` or `SessionEnded` |
| GraphQL mutation | `signOut` | user | | `SignedOut` |
| GraphQL query | `testUsers` | none, `local` only | | `[TestUser { id, name }]` |
| GraphQL mutation | `signInAsTestUser` | none, `local` only | `userId`, `deviceName` | `SignInSuccess` |
| GraphQL query | `me` | user | | `User { id, name }` |
| admin GraphQL query | `users(query: ListQuery)` | operator, `USERS` | | page of `AdminUser { id, name, email, providers, createdAt }` |
| admin GraphQL query | `user(id)` | operator, `USERS` | | `AdminUser` with `language`, `isTestUser`, `identities`, `sessions` |
| web route | `/api/auth/start/{provider}`, `/api/auth/callback`, `/api/auth/sign-out`, `/api/auth/test-user` (local) | Next.js server | | sets or clears the cookies |

Without a valid access token, a protected operation answers the GraphQL error
`UNAUTHENTICATED` (`extensions.code`).

## Where the rule lives

- Finding, linking or creating the user: `AccountsService.resolve_identity`, called
  only from the callback.
- Reading a provider's credentials: `AppConfigService.login_credentials(provider)`
  (enabled, client id, decrypted secret), called only by the `accounts` adapters'
  factory.
- Issuing, rotating and revoking tokens: `SessionsService` in `accounts`, called by the
  mutations and by the GraphQL context, which reads the access token.

## Configuration

| Variable | Project | Default | Notes |
|---|---|---|---|
| `ACCESS_TOKEN_SIGNING_KEY` | backend | none, required | signs access tokens |
| `SIGN_IN_REDIRECT_URIS` | backend | none, required | comma-separated targets accepted at `start` |
| `DEVELOPMENT_LOGIN` | backend | `false` | turns the development login on; settings refuse it outside `local` |
| `BACKEND_HOST` | web | exists | builds the backend start URL the browser opens |
| `WEB_HOST` | web | exists | builds the web callback |

The enabled providers and their client id and secret are the existing login provider
settings of the backoffice (requirement 0013); the callback URL it shows,
`https://<backend host>/accounts/oauth/<provider>/callback`, is the route this
requirement serves, and is the one pasted in the Google and GitHub consoles.

## Acceptance criteria

- [x] AC-1: A first sign-in with a provider creates one user and one identity with the
  provider's name and email and the client's language, and publishes
  `accounts.user_created`.
- [x] AC-2: A later sign-in with the same identity returns the same user and creates no
  other.
- [x] AC-3: A new identity with a verified email equal to a user's email is linked to
  that user and publishes `accounts.identity_linked`; with an unverified email it
  creates a new user.
- [x] AC-4: `start` rejects a `redirect_uri` outside `SIGN_IN_REDIRECT_URIS` and a
  provider that is not enabled.
- [x] AC-5: The callback rejects an unknown or expired `state`, and redirects with
  `error` when the provider fails.
- [x] AC-6: `completeSignIn` works once per code, only with the matching verifier and
  within 1 minute.
- [x] AC-7: A signed-in device gets an access token valid 15 minutes; a protected
  operation without it, or with an expired one, answers `UNAUTHENTICATED`; public
  operations work without it.
- [x] AC-8: `refreshSession` returns new tokens and invalidates the old refresh token;
  using an old refresh token again revokes the session (`reused`).
- [x] AC-9: A session unused for 90 days cannot be refreshed; using it moves the 90
  days forward.
- [x] AC-10: Signing in on a second device leaves the first device's session working;
  `signOut` revokes only the current device's session.
- [x] AC-11: `signInAsTestUser`, `testUsers` and `seed_test_users` exist only in
  `local`; startup fails if the development login is enabled elsewhere.
- [x] AC-12: `signInProviders` lists only the enabled providers, plus `development` in
  `local`.
- [x] AC-13: The Google and GitHub adapters pass the `IdentityProvider` contract tests
  against recorded provider answers, like the fake.
- [x] AC-14: Android and iOS open on the sign-in screen without a session and on the
  shell with one; the tokens are stored only in the Keystore and the Keychain.
- [x] AC-15: Android and iOS refresh the access token once when it expires and retry
  the request; a rejected refresh shows the sign-in screen.
- [x] AC-16: The web redirects the app's routes to `/sign-in` without a session; the
  tokens live only in `HttpOnly` cookies and page scripts cannot read them; the
  backoffice routes are not affected.
- [x] AC-17: On the web the sign-in opens in a popup that closes itself and lets the
  page enter the app; a message from another origin is ignored; with the popup blocked,
  the same tab completes the sign-in.
- [x] AC-18: Perfil shows the user's name, and **Cerrar sesión** after its confirmation
  returns to the sign-in screen on the three clients.
- [x] AC-19: The sign-in screen, the test users list and Perfil have screenshot tests
  in white and dark, and every state of the screen sheet, on the three clients.
- [x] AC-20: The adapters take the client id and secret from the backoffice settings;
  a provider disabled there, or without its secret, is not offered and its `start` is
  rejected; Configuración shows Google and GitHub as implemented.
- [x] AC-21: The admin `users` and `user` queries need the `USERS` permission, held by
  both roles; the list searches by name or email, newest first, and the detail lists
  identities and sessions with their state.
- [x] AC-22: The backoffice Usuarios list and Usuario detail show their states (loading,
  empty, error, no permission) and the tabs Datos and Sesiones.

## Open questions

- None.

## Implementation checklist

- [x] Backend: module `accounts` (skill `new-module`), port, adapters, fake, contract
  tests, services, admin-free client API, seed command
- [x] Migration generated with autogenerate and applied
- [x] Android: `DetailScreen`, sign-in, test users, Custom Tabs redirect, Keystore
  token store, refresh, auth gate, Perfil
- [x] iOS: `DetailScreen`, sign-in, test users, `ASWebAuthenticationSession`, Keychain
  token store, refresh, auth gate, Perfil
- [x] Backoffice: `USERS` permission, admin `users` and `user`, Usuarios section
- [x] Web: auth routes, cookies, refresh in the GraphQL route, redirect of the app's
  routes, sign-in, test users, Perfil
- [x] Text keys in `texts/base.json`, `sync_contracts.py`
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- The exported `schema.graphql` includes the development login fields (`testUsers`,
  `signInAsTestUser`) so the clients generate their operations; the server serves them
  only with `DEVELOPMENT_LOGIN=true`.
- `DEVELOPMENT_LOGIN` for the local backend is set in `compose.override.yml`, never in
  `.env`, so tests on the host that build staging settings never read it. It ships
  `"false"`; set it to `"true"` there to use the development login in local.
- Test users in local: `docker compose exec backend python -m
  app.modules.accounts.seed_test_users`.
- The web refresh is single-flight per server instance: with several instances, two
  simultaneous refreshes of one device can cross and the second ends the session as
  reused.
- iOS: the session operations live in `Core/Operations/` (added to
  `apollo-codegen-config.json`); the package tests run as the app-hosted
  `SkeletonTests` bundle of `project.yml`, so they reach the Keychain, and their
  snapshots were recorded again in that host (a safe-area offset of about 7 points).
- Approved tests changed with the user's permission: backend
  `test_ac21_the_users_fields_name_the_users_permission` (`field_permissions` takes the
  schema and returns lists); web unit "shows Cargando… while loading" (waits for the
  shell first); web e2e `appBackend` (matches whole operation names); iOS
  `SocialSignInTests` (`GraphQLSchema.HealthQuery`).
- Older tests changed with the user's permission because Perfil and the sign-in screen
  are no longer "Próximamente": Android `AndroidSkeletonTest` (two AC-5 tests), iOS
  `ComponentCatalogueTests` (four new entries), `NavigationUITests` and
  `AppTextsUITests` (Perfil skipped in the title check), and the iOS snapshots of the
  sign-in screen and Perfil recorded again.
