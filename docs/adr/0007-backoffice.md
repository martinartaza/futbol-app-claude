---
id: "0007"
title: "Backoffice: operators outside user accounts, acting through the services"
status: accepted
date: 2026-11-04
supersedes: null
superseded_by: null
---

# 0007. Backoffice: operators outside user accounts, acting through the services

## Context

- In the previous version, the Django admin was how the developer tested the whole
  system: see a connection, accept it, watch the change. This product has even more
  crossed states (contacts, members, invitations, ratings, events).
- The backoffice comes before social login (epic E02 before E05), so it cannot depend
  on user accounts.
- In the iTuc project the backoffice lived under a secret path read from the backend
  `.env`, with a user and a password from the same file, and gave full access; later
  it added operators stored in the database, with roles (iTuc ADR 0022).
- The developer wants operators who can enter the backoffice with fewer rights than
  the super admin (2026-11-18).
- Writing directly to tables would skip the history, the outbox events and the
  invariants of ADR 0002: the backoffice would test a different system from the one
  users run.
- The backoffice must keep working whatever dynamic theme the apps show (epic E03).

## Decision

```mermaid
flowchart LR
    BR[Browser] -->|secret path| NX[Next.js backoffice pages]
    NX -->|admin session| AG["/secret/graphql admin schema"]
    AG --> AA[module admin_api.py]
    AA -->|Actor backoffice| SVC[module services]
    SVC --> DB[(PostgreSQL)]
    SVC --> OB[(Outbox)]
```

### 1. A super admin in the environment, operators in the database

| Kind | Who | Identifier | Where it lives |
|---|---|---|---|
| Super admin | The environment's operator | `BACKOFFICE_USER` (a name) | The backend `.env` only |
| Operator | People added from the backoffice | Their email, lowercased | Table `backoffice_operators` |

- The backend reads `BACKOFFICE_PATH`, `BACKOFFICE_USER`, `BACKOFFICE_PASSWORD` and
  `BACKOFFICE_SESSION_SECRET` (it signs the sessions) from its environment; the web
  reads the same `BACKOFFICE_PATH`. Both read `BACKOFFICE_PROXY_SECRET` (section 2).
- The super admin cannot be deleted or changed from the backoffice; its password
  changes in the `.env`. It is the way in when every operator is gone. An operator's
  email never equals `BACKOFFICE_USER`.
- Operators' passwords are hashed with Argon2id, never stored or logged in clear.
- Neither kind is a user: no row in `users`.

*Why*: the backoffice exists before social login and never depends on it, and more
than one person can work in it with their own rights.

#### Roles and named permissions

- Roles are a closed set in code; each role is a set of named permissions
  (`app/core/backoffice_permissions.py`, shared by every `admin_api.py`: the enum
  `Permission` and the map `ROLE_PERMISSIONS`). An operator's role is stored on its
  row and its sessions take it from there. Roles and permissions are not editable from
  the backoffice.

| Role | Permissions |
|---|---|
| `super_admin` | all |
| `operator` | none yet; each later section decides whether operators get it |

| Permission | Covers |
|---|---|
| `operators` | The operators section |
| `settings` | The settings sections (login providers, minimum versions) |

- Every admin query and mutation names exactly one permission (sign-in and the
  session query excepted); a test walks the admin schema and fails when a field has
  none or more than one.
- The backend refuses, the web hides: a field without the permission answers a
  `FORBIDDEN` error; the session query returns the role and the permissions, and the
  menu shows only the sections the session holds. A section opened without its
  permission shows "No tenés acceso a esta sección".
- Adding a section for operators is moving its fields to a permission the role holds;
  adding a role is one more entry in the map.

### 2. Sign-in hardening

- The super admin's password is compared in constant time; operators' passwords are
  verified against their Argon2id hash.
- Five failed attempts from one IP, or for one typed user name, lock it for 15
  minutes. The IP is the browser's: the web's server reads it from its own edge and
  forwards it in `X-Forwarded-For` with `X-Backoffice-Proxy-Secret`, and the backend
  trusts the header only when that secret equals its `BACKOFFICE_PROXY_SECRET`; any
  other caller is counted by its peer address, so nobody chooses its own counter.
- A successful sign-in returns a signed session valid 8 hours that names its subject
  (`super-admin`, or `operator:<id>:<session_version>`). On every admin request an
  operator is loaded by id and its `session_version` compared: a removed operator, or
  one whose password changed, loses every open session at once. In the browser it lives
  in an `HttpOnly`, `Secure`, `SameSite=Strict` cookie on the path
  `/<BACKOFFICE_PATH>` only, held by the Next.js server, which forwards admin calls
  (the same backend-for-frontend pattern as ADR 0005 section 5). Sign-in has its own
  web route; the GraphQL route answers 404 without the cookie, so no token ever reaches
  page JavaScript.
- The backend answers 404 on every backoffice route without a valid session, so the
  secret path is not revealed by an error.

*Why*: the secret path keeps scanners away; the password, the lockout and the short
session are the actual protection.

### 3. A separate admin GraphQL schema

Each module contributes its backoffice queries and mutations in
`modules/<m>/admin_api.py`; `app/api/admin_schema.py` assembles them into a schema
served at `/<BACKOFFICE_PATH>/graphql`. It is not part of the client schema of
ADR 0003: no persisted operations, no version gate, and it may change with the
backoffice. It is exported to `backend/admin_schema.graphql` (generated, never edited)
for the web's generated types. *Why*: the backoffice browses freely across modules
without widening the public API.

### 4. The backoffice acts through the services, as an actor

Services receive the acting party as an `Actor`: a user, `backoffice` with the
identifier of who acted (an operator's email or `super-admin`), or `system` (a change
made by code or a script, never by a person). Admin
resolvers call the same service functions as the client API, so every action writes its
history row, its outbox event and its notifications exactly as a user action would.
Permission questions (ADR 0002 section 8) let the `backoffice` actor through; domain
invariants (one active owner, unique memberships, contacts rule) still apply. History
rows record `actor_kind` (`user`, `backoffice` or `system`); for the backoffice they leave
`changed_by_id` empty and store the identifier as text in `changed_by_operator`, so
removing an operator never touches history. *Why*: testing from the backoffice
exercises the real system, and every change says who made it.

### 5. Settings store

Module `app_config` owns a settings store for values the backoffice can change
(login providers and their credentials, minimum app version per platform, the active
theme...). Settings are declared in code with key, type, default and validation; the
backoffice edits only declared keys; services read them through the `app_config`
service.

- **Cache with a 30-second expiry.** Each process keeps the values it read for 30
  seconds and then reads them again, so a change made in one process reaches every
  process within 30 seconds; the writing process clears its own cache at once.
- **Secret settings are encrypted.** A setting declared `secret` (a provider's client
  secret) is stored encrypted with `SETTINGS_ENCRYPTION_KEY` from the environment
  (Fernet, from the `cryptography` library). It is write-only: the admin schema never
  returns it, only whether one is saved and its last four characters; an empty value
  keeps the saved one. A secret that cannot be decrypted (the key changed) reads as
  missing and the backoffice asks to load it again.
- Infrastructure secrets stay in the environment and never go into the store: signing
  keys, database passwords, `SETTINGS_ENCRYPTION_KEY` and the super admin's password.

*Why*: configuration, provider credentials included, changes without a deploy, with
types, and a database dump alone reveals no secret.

### 6. Event machinery is visible

The backoffice lists outbox events, each consumer's position and the dead letters of
ADR 0006, and can retry a dead letter. *Why*: the developer sees how the system moves
and unblocks a consumer without a database console.

### 7. The web side

- Next.js middleware rewrites `/<BACKOFFICE_PATH>/...` to the internal
  `src/app/backoffice/...` routes; a direct request to the internal path answers 404.
- The backoffice has its own fixed theme (a token set of `design-tokens/` that dynamic
  themes never change). It uses the shared primitives of `src/components/ui/`, with
  the shadcn names re-bound to the `backoffice.*` tokens under its root, and its
  compositions come from iTuc's admin (ADR 0010 sections 3 and 5).
- Backoffice screens are grouped by section (`src/backoffice/<section>/`:
  `operators/`, `settings/`), next to the shared pieces (`shell/`, `auth/`,
  `data-list/`); each section calls the admin fields of the backend module that owns
  its data.
- It runs only on web, never in the mobile apps.

### 8. Every epic adds its backoffice section

From E02 on, a requirement that adds a feature adds its backoffice queries and actions
in the same ticket, so the backoffice always covers the newest feature. *Why*: it is the
test tool of every ticket.

### 9. Backoffice lists: one `DataList`, sorting and filtering in the backend

Every backoffice list is one component, `DataList`, in `src/backoffice/data-list/`,
copied from iTuc (ADR 0010).
A list here is a set of saved records that grows (users, invitations, outbox events,
dead letters). A list is **declared**, not written: each screen passes its columns,
how to load a page and its actions. A column says:

| Field | Meaning |
|---|---|
| `key` | The name the admin schema knows the column by |
| `label` | The header text, in Spanish |
| `type` | `text`, `choice`, `date`, `number`: decides its filter input and its sorting |
| `sortable`, `filterable` | Whether the header sorts and the filter lists it |
| `choices` | For `choice`: the values and their labels |
| `cell` | Optional: how to draw the cell (a badge, a picture, a link); text when absent |

```mermaid
flowchart TB
    T["Toolbar: magnifier at the left, list actions at the right"] --> C[Active filter chips and Limpiar]
    C --> H[Headers: a click sorts by the column]
    H --> R[Rows: a click opens a modal or a page, last column of row actions]
    R --> P[N resultados and the pager]
```

- **List actions** are optional buttons at the right of the toolbar for what acts on
  the whole list (`Agregar`); each declares its label and a page or a function.
- **Row actions** are the last column (`Editar`, `Quitar`, `Reintentar`); a click on
  one does not open the row.
- **A click on a row** opens a `modal` with every field of the row, read-only, or a
  `page` of its own when the row is a business object with its own screen; a `page`
  row stays a real link.
- **The filter** opens from the magnifier with one input per filterable column:
  `text` contains (ignoring case and Spanish accents), `choice` one of the values,
  `date` and `number` a range (from, to, both optional and included; dates are whole
  days in Argentina time). Filters of different columns combine with AND, show as
  removable chips, and `Limpiar` removes them all.
- Sort, filters and page live in the page URL's query string, so a reload or a shared
  link keeps them.

On the backend, every admin list query takes one shared input and returns one shared
page shape:

| Admin schema | Shape |
|---|---|
| Input `ListQuery` | `sort` (`created_at` or `-created_at`), `page` (from 1), `filters: [ListFilter]` |
| Input `ListFilter` | `key`, and one of `contains`, `equals`, `from`, `to` |
| Each list's page type | `items`, `page`, `pages`, `total` |

- A shared helper checks a `ListQuery` against the columns the query **declares** (key,
  type) and applies it to a SQLAlchemy select with the expression the repository gives
  each column (`app/core/admin_listing.py` the GraphQL input, `app/core/listing.py`
  the check, `app/db/listing.py` the SQL side); a key the query did not declare is an
  error, so nobody sorts or filters by a column the query did not allow. The same
  helper works over a list in memory for lists that are not tables.
- A computed column sorts by its real value (a status by its order), never by the
  rendered text.
- The page size is one constant of the helper (50).
- Admin lists are paged by page number, since the operator needs the total and jumps
  between pages; the client schema keeps the cursor connections of ADR 0003.

*Why*: every list looks and behaves the same, a new list is a declaration of columns,
and sorting on the server works the same with 50 rows or 50,000.

### 10. One part per page or tab, adding and editing in a dialog

```mermaid
flowchart TB
    P[Backoffice page] --> H[Header]
    H --> T{More than one part?}
    T -->|no| L[One DataList or one form alone]
    T -->|yes| R[Row of tabs]
    R --> F[Tab: one form]
    R --> L2[Tab: one DataList]
    L2 --> D[Agregar and Editar open a dialog]
```

- A page or a tab holds **one** part: one `DataList` or one form with its own saving.
  Two forms or two lists never share a page or a tab. Small pieces that belong to the
  part may sit next to it: a status or error message, a short legend, a download link.
- A page that needs more than one part splits them into tabs (`Tabs`).
- Adding and editing a record happen in a dialog, never in rows typed inline:
  `Agregar` is a list action, `Editar` and `Quitar` are row actions, `Quitar` with a
  confirmation.
- A set of values that does not grow is a form, even when it is drawn as rows (the
  minimum version per platform).
- A requirement that adds a list or a form names the page or tab it lives in.

*Why*: every list keeps its sorting and filtering, and the operator finds lists and
forms in the same place on every screen.

These are the backoffice form of the screen rules of ADR 0012 (R-SCREEN-1 to 3,
R-ACTION-3), which apply to the three clients.

### 11. How it is enforced

- Tests: sign-in success and failure (super admin and operator), lockout after five
  failures, 404 without a session, a session cut when its operator is removed or its
  password changes, every admin field naming exactly one permission, `FORBIDDEN`
  without it, a secret setting stored encrypted and never returned, a backoffice
  action producing the same history row and outbox event as the user action, settings
  rejected when undeclared or invalid.
- `generated` entry for `backend/admin_schema.graphql` with `"edit": "deny"`.
- Import-linter: `admin_api.py` follows the rules of `api.py` (service, schemas and
  dependencies of its module only).
- `architecture-reviewer`: a backoffice action writing through a repository or a model
  instead of the service; an infrastructure secret in the settings store, or a
  provider secret stored without encryption; a backoffice screen using
  dynamic theme tokens; a feature requirement without its backoffice section; a
  backoffice list that is not a `DataList` or an admin list query that does not go
  through `app/core/listing.py`; a page or tab with two forms or two lists; a record
  added or edited inline.
- Tests of the listing helper: sorting, each filter type, an undeclared key refused,
  pages and totals.

## Consequences

Good:

- The backoffice is available from the second epic and tests the real behaviour.
- Configuration, provider credentials included, changes without deploys.
- Each operator signs in with their own credentials and every change names who made it.
- Event problems are visible and fixable from the browser.

Bad:

- Every feature costs a little more: its backoffice section.
- Losing `SETTINGS_ENCRYPTION_KEY` makes every saved secret unreadable; they are
  loaded again from the backoffice.
- A settings change takes up to 30 seconds to reach every process.
- Roles are fixed in code: a new role is a code change.
- A second GraphQL schema to assemble and export.
- Every admin list needs a backend query that pages, sorts and filters, even a short
  one.
- A page with a form and a list needs one more click (a tab).
- A `text` filter runs `ILIKE '%...%'`, which no index serves; fine for backoffice
  volumes, and a trigram index is a maintenance task if a list grows too much.

## References

- CRUD list with master-detail: the classic data-entry screen of Delphi and Access;
  Django admin's change list.
- Declarative column configuration: Django admin's `list_display` and `list_filter`;
  react-admin's `<Datagrid>` columns.
- Server-side sorting and filtering against an allow-list of columns: no formal name;
  OWASP's advice to validate sort and filter parameters against an allow-list.
- iTuc ADR 0015 (admin data list) and ADR 0019 (admin lists alone in a tab), the
  project this convention comes from.
- Trusted proxy for the client address: RFC 7239 (Forwarded HTTP Extension), security
  considerations; OWASP Authentication Cheat Sheet.
- Cookie scoped by path: RFC 6265, the `Path` attribute.

## Alternatives considered

- **A generic CRUD admin over the tables**: fast to set up, but it writes around the
  services and skips history, events and invariants.
- **Backoffice access through user accounts with a staff role**: needs social login
  first and mixes operators with players.
- **Backoffice operations in the client schema**: widens the public, versionless API
  with operations no app uses.
- **Sorting and filtering in the browser** over a list downloaded once: instant, but
  events, history and users grow without limit.
- **A table library**: it solves sorting and filtering in the browser, which is not
  where they happen here.
