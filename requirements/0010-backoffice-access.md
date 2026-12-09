---
id: "0010"
title: Backoffice access
status: done
kind: feature
projects: [backend, web]
created: 2026-11-18
approved: 2026-11-18
done: 2026-11-18
depends_on: ["0001", "0003", "0004"]
epic: E02
tag: v0.2.1
---

# 0010 - Backoffice access

## Goal

The developer enters a backoffice on the web, under a secret path, with the super
admin's user and password from the backend's `.env`, and sees an empty shell with a
menu by permission, ready for the sections of the next tickets (operators, settings).
Everything later in E02 hangs from this door.

## Scope

**In scope**

- Backend module `backoffice_auth` (ADR 0007 section 1):
  - the super admin from `BACKOFFICE_USER` and `BACKOFFICE_PASSWORD`, compared in
    constant time;
  - roles and permissions in code: `Permission` (`operators`, `settings`) and
    `ROLE_PERMISSIONS` (`super_admin`: all; `operator`: none);
  - the signed session token (8 hours) naming its subject (`super-admin`);
  - the sign-in lockout (ADR 0007 section 2).
- The admin GraphQL schema (ADR 0007 section 3): `app/api/admin_schema.py` assembling
  each module's `admin_api.py`, served at `/<BACKOFFICE_PATH>/graphql`, exported to
  `backend/admin_schema.graphql` (generated), with its first fields: `signIn` and
  `backofficeSession`.
- The permission rule: every admin field names exactly one permission, except
  `signIn` and `backofficeSession`; a test walks the schema.
- The 404 rule: the admin endpoint answers 404 to every request without a valid
  session, except the `signIn` mutation.
- The admin schema copied into `web/` by `scripts/sync_contracts.py`, with its
  generated types.
- Web (ADR 0007 section 7):
  - middleware rewriting `/<BACKOFFICE_PATH>/...` to the internal
    `src/app/backoffice/...` routes; the internal path asked directly answers 404;
  - a backend-for-frontend route that holds the session in an `HttpOnly`, `Secure`,
    `SameSite=Strict` cookie and forwards admin calls with it;
  - the sign-in page, the shell (header with who is signed in and "Cerrar sesión", a
    side menu by permission) and the home page;
  - the fixed backoffice theme: a `backoffice` token group in
    `design-tokens/base.json`, never changed by dynamic themes, generated into the web
    by `sync_contracts.py`;
  - the first components of `src/backoffice/ui/` this needs (`Button`, `TextField`,
    `Message`, `SideMenu`), under the reuse guard.

**Out of scope**

- Operators: their table, their sign-in and their section come in 0011. The `operator`
  role exists here with no permission; the session subject `operator:<id>:<version>`
  is defined in 0011.
- The sections behind the menu: "Operadores" (0011) and "Configuración" (0012) are
  listed for the super admin and open "Próximamente".
- `DataList`, `Dialog`, `Tabs` (0011 and 0012).
- The `Actor` in the services (0011, with the first action that writes).
- Android and iOS: the backoffice is web only (ADR 0007 section 7).

## Behaviour

### Sign-in

```mermaid
sequenceDiagram
    actor O as Super admin
    participant W as Web (Next.js)
    participant B as Backend /secret/graphql
    O->>W: GET /secret/ (no cookie)
    W-->>O: redirect to /secret/sign-in
    O->>W: user and password
    W->>B: signIn(user, password), client IP forwarded
    alt valid and not locked
        B-->>W: token and expiry
        W-->>O: HttpOnly cookie, redirect to /secret/
    else wrong or locked
        B-->>W: SignInFailed or SignInLocked
        W-->>O: the same message for both wrong cases
    end
    O->>W: GET /secret/ (cookie)
    W->>B: backofficeSession (token)
    B-->>W: kind, name, role, permissions
    W-->>O: shell with the menu of its permissions
```

- **`signIn(user, password)`** returns one of:
  - `SignedIn { token, expiresAt }`;
  - `SignInFailed`: wrong user or password (one result for both, so the user name is
    not revealed);
  - `SignInLocked { until }`: too many failures.
- **Lockout**: five failed attempts lock for 15 minutes, counted both per client IP and
  per user name typed, so changing either alone does not reset the count. A success
  clears the counters of that IP and that name. While locked, even the right password
  answers `SignInLocked`. The web forwards the browser's IP (the address Traefik puts
  in `X-Forwarded-For`).
- **Session**: a token signed with `BACKOFFICE_SESSION_SECRET`, holding the subject
  (`super-admin`) and its expiry (8 hours from sign-in, not renewed). The backend
  checks the signature and expiry on every admin request.
- **`backofficeSession`** returns `{ kind: SUPER_ADMIN, name, role: super_admin,
  permissions: [OPERATORS, SETTINGS] }`, where `name` is `BACKOFFICE_USER`.
- **404 without a session**: any request to `/<BACKOFFICE_PATH>/graphql` without a
  valid token answers 404 with an empty body, except a request whose only operation is
  the `signIn` mutation. An expired or tampered token is "no session".
- **Permission per field**: each admin field declares its `Permission`; a request for a
  field whose permission the session lacks answers a GraphQL error with code
  `FORBIDDEN`.
- **The backoffice is off** when `BACKOFFICE_PATH`, `BACKOFFICE_USER`,
  `BACKOFFICE_PASSWORD` or `BACKOFFICE_SESSION_SECRET` is empty: the admin endpoint is
  not mounted (every path 404s) and the web middleware answers 404 too.
- **Sign-out** ("Cerrar sesión"): the web deletes its cookie and goes to the sign-in
  page. The token is stateless and simply expires.

### Web routes

| Visible path | Internal route | Without a session | With a session |
|---|---|---|---|
| `/<path>/sign-in` | `backoffice/sign-in` | Sign-in page | Redirect to `/<path>/` |
| `/<path>/` | `backoffice/(shell)/page` | Redirect to sign-in | Home |
| `/<path>/operators` | `backoffice/(shell)/operators` | Redirect to sign-in | "Próximamente" (0011) |
| `/<path>/settings` | `backoffice/(shell)/settings` | Redirect to sign-in | "Próximamente" (0012) |
| `/<path>/api/graphql` | `backoffice/api/graphql` | 404 (except `signIn`) | Forwards to the backend |
| `/backoffice/...` | — | 404 | 404 |

A page whose permission the session lacks shows "No tenés acceso a esta sección".
When a forwarded call answers 404 (the session expired), the web deletes the cookie and
goes to the sign-in page.

## Screens

All with the backoffice tokens only (fixed theme, light), web only.

- **Sign-in**: title "Backoffice", fields "Usuario" and "Contraseña", button
  "Ingresar".
  - Sending: the button disabled with "Ingresando…".
  - Wrong: "Usuario o contraseña incorrectos."
  - Locked: "Demasiados intentos. Probá de nuevo a las HH:MM." (Argentina time).
  - Backend unreachable: "No se pudo conectar. Probá de nuevo."
- **Shell**: header with "Backoffice", the signed-in name and "Cerrar sesión"; side
  menu with "Inicio" and one entry per section the session holds: "Operadores"
  (`operators`), "Configuración" (`settings`); the current entry marked.
- **Home**: "Hola, <name>." and, below, the menu's sections as a short list. With no
  permission (operators, from 0011): "Todavía no tenés secciones asignadas."
- **Operadores** and **Configuración**: the `ComingSoon` text "Próximamente".
- **No access**: "No tenés acceso a esta sección."

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `backoffice_sign_in_failures` | `key` | text | Primary key: `ip:<address>` or `user:<name lowercased>` |
| | `failures` | integer | Failed attempts in the current window |
| | `locked_until` | timestamptz, nullable | Set on the fifth failure |
| | `updated_at` | timestamptz | Last failure |

The counters live in the database so every backend process sees the same lockout.

## API

Admin schema, at `/<BACKOFFICE_PATH>/graphql` (not part of the client schema).

| Operation | Auth | Request | Response |
|---|---|---|---|
| mutation `signIn` | none | `user: String!`, `password: String!` | `SignedIn \| SignInFailed \| SignInLocked` |
| query `backofficeSession` | session | — | `BackofficeSession { kind, name, role, permissions }` |

Web, internal routes (same origin, cookie):

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/<path>/api/graphql` | GraphQL body | The backend's answer; 404 without a session except `signIn` |
| POST | `/<path>/api/sign-in` | `user`, `password` | Sets the cookie on `SignedIn`; returns the result kind |
| POST | `/<path>/api/sign-out` | — | Deletes the cookie |

## Where the rule lives

- Who may enter and with which permissions: `backoffice_auth` service
  (`sign_in`, `session_from_token`), called only by the admin endpoint's context.
- The permission of each field: a Strawberry permission class from
  `backoffice_auth`, the only one admin fields use.

## Configuration

Backend `.env` (`backend/.env.example` lists the names, never the values):

| Variable | Default | Notes |
|---|---|---|
| `BACKOFFICE_PATH` | empty (backoffice off) | A long random segment, no slashes |
| `BACKOFFICE_USER` | empty | The super admin's name |
| `BACKOFFICE_PASSWORD` | empty | The super admin's password |
| `BACKOFFICE_SESSION_SECRET` | empty | Signs the session tokens; at least 32 characters |

Web `.env` (`web/.env.example`):

| Variable | Default | Notes |
|---|---|---|
| `BACKOFFICE_PATH` | empty (backoffice off) | The same value as the backend |
| `BACKEND_ADMIN_URL` | empty | `https://<BACKEND_HOST>/<BACKOFFICE_PATH>/graphql` |

None can be changed from the backoffice. Staging needs them in its `.env` too.

## Acceptance criteria

Backend:

- [x] AC-1: `signIn` with the super admin's user and password returns `SignedIn` with a
  token that expires 8 hours later.
- [x] AC-2: a wrong password and an unknown user both return `SignInFailed`.
- [x] AC-3: the fifth failure from one IP locks it for 15 minutes (`SignInLocked` with
  `until`), even with the right password; the same holds for five failures on one user
  name from different IPs; after 15 minutes the right password signs in, and a success
  clears both counters.
- [x] AC-4: `backofficeSession` with the super admin's token returns kind
  `SUPER_ADMIN`, its name, role `super_admin` and the permissions `OPERATORS` and
  `SETTINGS`.
- [x] AC-5: without a token, with an expired one or with a tampered one, every request
  to the admin endpoint answers 404 with an empty body, except one with only the
  `signIn` mutation.
- [x] AC-6: with any of the four `BACKOFFICE_*` variables empty, the admin endpoint
  answers 404 to every request, `signIn` included.
- [x] AC-7: a test walks the admin schema: every field except `signIn` and
  `backofficeSession` names exactly one permission; a field without the session's
  permission answers `FORBIDDEN` (checked with a test-only field held by the `operator`
  role's missing permission).
- [x] AC-8: `backend/admin_schema.graphql` is generated by the export command, and
  the breaking-change check of the client schema does not include it.

Web:

- [x] AC-9: `/<path>/` without a cookie redirects to `/<path>/sign-in`;
  `/backoffice/...` asked directly answers 404; with `BACKOFFICE_PATH` empty every
  backoffice path answers 404.
- [x] AC-10: signing in with the right data sets an `HttpOnly`, `Secure`,
  `SameSite=Strict` cookie and shows the home page with "Hola, <name>." and the menu
  "Inicio", "Operadores", "Configuración".
- [x] AC-11: the sign-in page shows the wrong, locked and unreachable messages for each
  backend answer.
- [x] AC-12: "Operadores" and "Configuración" show "Próximamente"; a section without
  the session's permission shows "No tenés acceso a esta sección".
- [x] AC-13: "Cerrar sesión" deletes the cookie and shows the sign-in page; a forwarded
  call answered with 404 does the same.
- [x] AC-14: the backoffice screens use only `backoffice` tokens (a lint rule or test
  refuses any other token group under `src/backoffice/` and `src/app/backoffice/`), and
  have screenshot tests of sign-in, home and "Próximamente".

## Open questions

- None.

## Implementation checklist

- [x] Backend: module `backoffice_auth`, admin schema, endpoint, export
- [x] Migration generated with autogenerate and applied
- [x] `workflow.json`: `generated` entry for `backend/admin_schema.graphql`; export in
  the schema commands
- [x] `design-tokens/base.json`: `backoffice` group; `sync_contracts.py` copies the
  admin schema and the tokens into `web/`
- [x] Web: middleware, BFF routes, pages, `src/backoffice/ui/` components, catalog in
  `docs/agent/codebase-map.md`
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Files: 19 of backend, 39 of web and 3 test files (plus 6 reference screenshots);
  workspace: `design-tokens/base.json` (`color.slate` primitives and the `backoffice`
  group), `scripts/sync_contracts.py` (copies the admin schema into the web),
  `workflow.json` (two generated entries of the web).
- Migration `20261119_0051_2622cd21ca6f_backoffice_sign_in_failures` (autogenerated).
- Backend: module `backoffice_auth` (`permissions.py` holds `Permission`, `Role`,
  `ROLE_PERMISSIONS` and `requires`); `app/api/admin_router.py` serves the admin
  endpoint as a plain route that executes `app/api/admin_schema.py`, so the 404 rule
  runs before GraphQL; tokens are HMAC-SHA256 signed with the standard library.
  `breaking_changes fresh` checks `admin_schema.graphql` too.
- Web: `src/proxy.ts` (Next 16 name of the middleware); backoffice pages read
  `BACKOFFICE_PATH` at request time (`connection()` inside `Suspense`, required by
  `cacheComponents`); the shell asks the session from the browser and, on a 404 or
  "Cerrar sesión", goes through the sign-out route before loading sign-in; codegen
  has a second target `src/generated/admin-graphql/` for the backoffice documents.
- Agreed with the user (2026-11-18): the e2e check of "Próximamente" in AC-12 finds the
  paragraph by role, because `cacheComponents` keeps the previous page hidden in the
  DOM after a client navigation.
