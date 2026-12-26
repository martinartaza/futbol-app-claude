---
id: "0045"
title: API protection
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-20
approved: 2026-12-20
done: 2026-12-21
depends_on: ["0044"]
epic: E08
tag: v0.8.3
---

# 0045 - API protection

## Goal

Someone who copies a valid session token, or writes a script, can only do what the
apps already do, at the pace of a person: no single request builds an unbounded
answer, no invented operation runs, and repeating a valid one thousands of times is
slowed down per account and per address (ADR 0016).

## Scope

**In scope**

- Bounded shape of every operation of the client schema and of the admin schema:
  depth, cost, page size and aliases, each refused with its code before running;
  introspection off outside `local` (ADR 0016 section 1).
- `first` required and bounded on every paged list of the client schema (`syncUsers`,
  `syncContacts`), changed now while there are no real users; the user allowed adding
  `first` to the older tests that omit it.
- Trusted documents (ADR 0016 section 2): the operation manifest of each client build,
  the client sending only the hash, the admin mutation `registerOperations` with its
  own key, the tables of operations and builds, `UNKNOWN_OPERATION` when the setting
  is on. Registration from the web's build on Vercel, from `scripts/release.py` for the
  store builds and from `scripts/register_operations.py` for a debug build pointed at
  staging.
- General rate limits per account and per client IP on `/graphql` and the sign-in
  routes, over the existing counters table, answered `429` with `Retry-After` and
  `RATE_LIMITED` (ADR 0016 section 3); the client IP taken from `X-Forwarded-For` only
  when the request comes from our Traefik.
- The backoffice tab **API** in Configuración with every limit and, in staging, the
  trusted documents switch.
- `scripts/check_operation_costs.py` in the workspace checks (ADR 0016 section 6).

**Out of scope**

- The network edge (ADR 0016 section 5): stays in `docs/production-readiness.md`.
- A backoffice list of registered operations and builds; the tables are read when a
  deprecated field is retired (ADR 0003 section 4).
- New screens in the apps: `RATE_LIMITED` already shows the shared message (0044,
  AC-26).

## Behaviour

### Limits on the shape of an operation

Every operation is validated before it runs, against settings read at request time:

| Rule | Setting | Default | Refusal |
|---|---|---|---|
| Depth | `graphql.max_depth` (`GRAPHQL_MAX_DEPTH` is its default until saved) | 10 | existing depth error |
| Cost: each field that selects an object or a list costs 1, scalars cost 0; `first` multiplies the cost of its selection (node count, GitHub GraphQL resource limits) | `graphql.max_cost` | 1000 | `QUERY_TOO_COSTLY` |
| Page size: `first` at most the setting | `graphql.max_page_size` | 100 | `PAGE_TOO_LARGE` |
| Aliased fields per operation | `graphql.max_aliases` | 15 | `TOO_MANY_ALIASES` |
| Introspection | off outside `local` | off | refused |

The admin schema gets the same depth, cost, page size and alias rules; its
introspection follows the same rule.

### Trusted documents

```mermaid
sequenceDiagram
    participant Build as Client build
    participant Reg as registerOperations
    participant DB as persisted_operations
    participant App as Installed app
    participant API as /graphql
    Build->>Reg: platform, version, manifest (registration key)
    Reg->>DB: each operation once, and the build that uses it
    App->>API: operation hash and variables
    API->>DB: look up the hash
    DB-->>API: the operation's text
    API-->>App: the answer
    Note over API: unknown hash or text with the setting on: UNKNOWN_OPERATION
```

- Android and iOS send only `extensions.persistedQuery.sha256Hash` and the variables,
  never the operation's text, in every environment.
- The web's browser keeps talking to its own server (`/api/graphql`, ADR 0005); the
  web's server looks the operation up in its build's manifest and sends the backend
  only the hash, or refuses an operation that is not in the manifest with
  `UNKNOWN_OPERATION` without calling the backend. The server's own operations (theme,
  texts, session refresh, sign-in) go by hash too. Pattern: backend for frontend (Sam
  Newman, 2015).
- The backend answers a known hash from its table; a request with text runs only
  while `graphql.trusted_documents` is off.
- `graphql.trusted_documents`: always on in `production`, always off in `local`, a
  backoffice switch in `staging`, off until the three clients register their builds
  there.
- `registerOperations` is idempotent: registering the same manifest twice changes
  nothing; a manifest whose hash does not match its text is refused.
- The backoffice keeps sending text; its schema is bounded by the shape rules and the
  rate limits.

### Rate limits

- Each request to `/graphql` and to the sign-in routes adds one to the counter of the
  client IP and, when signed in, to the counter of the account, in a fixed window.
- Over either limit: HTTP `429` with `Retry-After`, and the GraphQL error
  `RATE_LIMITED` with `retryAfter`; the clients show the shared message and do not
  retry before that time (0044).
- The client IP is the first address of `X-Forwarded-For` only when the request's own
  address belongs to the trusted proxies (`TRUSTED_PROXIES`, our Traefik) or the
  request carries `X-Web-Proxy-Secret` equal to `WEB_PROXY_SECRET` (the web's server,
  which forwards the browser's address); otherwise the request's own address. Traefik
  replaces the `X-Forwarded-For` of a caller it does not trust (the web's host), so the
  web's server also sends the browser's address in `X-Web-Client-Address`, which wins
  when the secret is right (the `True-Client-IP` pattern of CDNs). A forged
  header from outside is ignored. `BACKOFFICE_PROXY_SECRET` is renamed
  `WEB_PROXY_SECRET` and serves both the backoffice lockout and the rate limits.

| Setting | Default |
|---|---|
| `rate_limit.per_account` | 300 requests per window |
| `rate_limit.per_ip` | 600 requests per window |
| `rate_limit.window_seconds` | 60 |

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Configuración › API (backoffice) | existing Configuración, one more tab | `Guardar` | One form | Explicit | Loading, error, no permission, field errors | None |

- Fields, each with its label and unit: **Profundidad máxima**, **Costo máximo**,
  **Tamaño máximo de página**, **Alias por consulta**, **Pedidos por cuenta**,
  **Pedidos por IP**, **Ventana (segundos)**; whole numbers from 1. In staging only,
  the switch **Solo operaciones registradas** with the help "Encendelo cuando Android,
  iOS y el web hayan registrado sus operaciones en staging."; hidden in `local` and
  `production`, where it never applies (R-ACTION-4).
- The tab lives in the URL (`?tab=api`), as the other tabs; saving confirms with the
  existing toast and writes the history of settings.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `persisted_operations` | `hash` | text | primary key, SHA-256 of the text |
| | `text` | text | the operation |
| | `created_at` | timestamptz | |
| `build_operations` | `platform` | text | `android`, `ios`, `web` |
| | `version` | text | the build (versionCode, build number, web deployment) |
| | `hash` | text | references `persisted_operations` |
| | `registered_at` | timestamptz | primary key (`platform`, `version`, `hash`) |

The counters use the existing `rate_limit_counters`.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| POST | `/<BACKOFFICE_PATH>/graphql` `registerOperations(platform, version, manifest)` | `OPERATIONS_REGISTRATION_KEY` header, nothing else | the manifest (hash and text per operation) | count of operations, count of new ones; or `ManifestRefused` |
| POST | `/graphql` (every client operation) | as today | `extensions.persistedQuery.sha256Hash` and variables | as today; `UNKNOWN_OPERATION`, `QUERY_TOO_COSTLY`, `PAGE_TOO_LARGE`, `RATE_LIMITED` |
| admin | `apiLimits`, `saveApiLimits` | operator with `settings` | the limits | the saved limits or field errors |
| client | `syncUsers(first: Int!, after)`, `syncContacts(first: Int!, after)` | session | `first` required | as today |

## Where the rule lives

- Shape rules: `app/api/` validation rules, reading the settings of `app_config`.
- Trusted documents: a new module `operations` (the registered operations of the
  client builds: models, repository, service, `admin_api.py` with
  `registerOperations`); its one lookup function `OperationsService.text_of(hash)` is
  called from the GraphQL router only.
- Rate limits: one middleware over `/graphql` and the sign-in routes, using
  `app/db/rate_limits.py`.

## Configuration

- `OPERATIONS_REGISTRATION_KEY` in the backend `.env`, `.env.release` and Vercel
  (secret; never in tracked files).
- `TRUSTED_PROXIES` in the backend `.env` (Traefik's network), example in
  `.env.example`.
- `WEB_PROXY_SECRET` replaces `BACKOFFICE_PROXY_SECRET` in the backend and web `.env`,
  staging and Vercel.
- `GRAPHQL_MAX_DEPTH` stays in the `.env` as the default of `graphql.max_depth` until
  the setting is saved.
- The registration key opens a session of the `build` role, which holds only
  `RELEASES` and can only call `registerOperations`.
- The web registers its manifest when its server starts (Next.js instrumentation),
  with `BACKEND_ADMIN_URL` and `OPERATIONS_REGISTRATION_KEY`.
- The limits and the staging switch are backoffice settings (table above).

## Acceptance criteria

Web phase (backend, web, backoffice):

- [x] AC-1: an operation deeper than `graphql.max_depth`, costlier than
  `graphql.max_cost`, with `first` above `graphql.max_page_size` or with more aliased
  fields than `graphql.max_aliases` is refused before running, each with its code; a
  changed setting applies to the next request.
- [x] AC-2: `syncUsers` and `syncContacts` require `first`; the schema test fails for
  any paged list without a required, bounded `first`.
- [x] AC-3: introspection is refused outside `local`, in both schemas.
- [x] AC-4: `registerOperations` with the registration key stores each operation once
  and the build that uses it; registering again changes nothing; a wrong key or a hash
  that does not match its text is refused.
- [x] AC-5: with `graphql.trusted_documents` on, a known hash runs, an unknown hash or
  an operation's text answers `UNKNOWN_OPERATION`; with it off, both run.
- [x] AC-6: the setting is always on in `production` and always off in `local`,
  whatever the stored value.
- [x] AC-7: requests over `rate_limit.per_account` or `rate_limit.per_ip` in one window
  answer `429` with `Retry-After` and `RATE_LIMITED` with `retryAfter`; the next
  window accepts again; the sign-in routes count per IP.
- [x] AC-8: `X-Forwarded-For` sets the client IP only from a trusted proxy or with the
  right `X-Web-Proxy-Secret`; otherwise it is ignored. With the right secret,
  `X-Web-Client-Address` sets it even when a proxy rewrote `X-Forwarded-For`.
- [x] AC-9: the web's server sends the backend only hashes and refuses an operation
  outside its manifest without calling the backend; it forwards the browser's address
  with the secret; its build generates the manifest and registers it on Vercel.
- [x] AC-10: Configuración › API shows and saves every limit with field errors under
  each field; the switch shows only in staging; a screenshot test of the tab (the
  backoffice's fixed theme, ADR 0007).
- [x] AC-11: `scripts/check_operation_costs.py` fails when an operation of a client's
  manifest is over the default limits, and runs in the workspace checks.

Mobile phase:

- [x] AC-12: Android and iOS send only hashes; their builds generate the manifest;
  `scripts/release.py` registers the store builds and
  `scripts/register_operations.py` a debug build pointed at staging.

## Open questions

- None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend
- [x] Migration generated with autogenerate and applied
- [x] Web
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web

Mobile phase:

- [x] Android
- [x] iOS
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

Web phase:

- Backend: new module `operations` (persisted operations and the builds that use
  them, `registerOperations`, `costs.py` with the shape measure shared by the server
  and `scripts/check_operation_costs.py`); `app/api/shape.py` (shape limits and
  trusted documents as Strawberry extensions, replacing `depth.py`);
  `app/api/rate_limits.py` (HTTP middleware on `/graphql` and `/accounts/oauth/`,
  fixed windows in `rate_limit_counters`); `app/api/client_address.py`; the API limits
  in `app_config`; the `build` role and session kind; `syncUsers` and `syncContacts`
  take a required `first`.
- Migration `add_registered_operations`: two new tables only, compatible with the
  previous commit.
- Web: `tools/codegen-persisted-documents.mjs` writes the manifest
  (`src/generated/graphql/persisted-documents.json`) with the `__typename` fields
  Apollo Client adds, printed by `@graphql-tools/documents`; the server
  (`src/core/operations/trusted-documents.ts`) hashes the browser's text the same
  way; `src/core/operations/register.ts` and `src/instrumentation.ts` register the
  manifest; Configuración › API (`ApiLimitsForm.tsx`).
- Deviations agreed or found while building: the cost counts only fields that select
  an object or a list (with "every field costs 1", the real sync of 100 contacts cost
  1001); `GRAPHQL_MAX_DEPTH` stays as the default of the depth setting; the alias
  refusal has its own code `TOO_MANY_ALIASES`; the registration session is a `build`
  role holding `RELEASES`.
- Approved tests changed with the developer's permission: `first: 100` in the sync
  operations of `test_contacts.py`, `test_profile_account_and_testers.py`,
  `test_profile_sync.py`; `first=100` in `test_ac30` of `test_contacts.py`; the
  setting and header renamed in `test_backoffice_access.py`, `test_close_e02.py` and
  `backoffice-close-e02.test.tsx`; the fake backends of seven web test files read the
  operation from the manifest when only the hash arrives (`tests/support/operation-text.ts`);
  real manifest operations in `social-sign-in.test.tsx` and `web-skeleton.test.tsx`
  (the latter checks that only the hash reaches the backend); the `Settings` answer in
  the AC-10 tests; and, out of date since 0044, `alias` in the fake `Me` of
  `profile-account.test.tsx`, the Alias column, the Contactos tab and the Sesiones tab
  opened by the URL in `social-sign-in.test.tsx` AC-22, and the new catalogue entries in
  `theme-editor.test.tsx` AC-6.
- The breaking-change check reports `first` without a default in `syncUsers` and
  `syncContacts`: accepted, the apps send it.

Mobile phase:

- Android: Apollo writes its persisted query manifest (`operationManifestFormat`
  `persistedQueryManifest`); the task `:app:operationsManifest` (run by `preBuild`)
  copies it to `app/build/generated/manifest/operations.json`; the client sends
  `sendApqExtensions(true)` and `sendDocument(false)`.
- iOS: `apollo-codegen-config.json` generates the operations with their id only
  (`operationDocumentFormat: ["operationId"]`) and the manifest
  `Packages/API/operations.json` (declared generated in `workflow.json`); the transport
  has `autoPersistQueries` on.
- Scripts: `scripts/register_operations.py local|staging` (local from `web/.env`, with
  the local mkcert authority; staging from `STAGING_ADMIN_URL` and
  `STAGING_OPERATIONS_REGISTRATION_KEY`); `scripts/release.py` registers both
  manifests with the release's build counter before writing anything and needs
  `OPERATIONS_REGISTRATION_KEY`.
- Approved test changed with the developer's permission: the fixtures of
  `tests/test_release_script.py` (both manifests in the workspace, the registration
  key, the fake answers `registerOperations`); `OPERATIONS` of `ApiProtectionTest.kt`
  widened to `src/main/graphql` (it missed the session operations of `core/`).
- Found in staging: Traefik rewrites the `X-Forwarded-For` of untrusted callers, so the
  web's server also sends `X-Web-Client-Address` (from `/api/graphql` and the backoffice
  sign-in); the backend uses it only with the right secret. With permission: a new
  AC-8 test in `test_api_protection.py` and one more expectation in the AC-9 test of
  `api-protection.test.tsx`.
- Staging: the backend `.env` holds `OPERATIONS_REGISTRATION_KEY`, `WEB_PROXY_SECRET`
  and `TRUSTED_PROXIES` (Traefik's network); Vercel holds `OPERATIONS_REGISTRATION_KEY`
  and `WEB_PROXY_SECRET`. The web registered itself on its first deploy with the key;
  the Android and iOS debug builds were registered with
  `scripts/register_operations.py staging`. `graphql.trusted_documents` stays off in
  staging while developing.
