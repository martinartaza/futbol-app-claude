---
id: "0012"
title: Backoffice operators
status: done
kind: feature
projects: [backend, web]
created: 2026-11-19
approved: 2026-11-20
done: 2026-11-20
depends_on: ["0002", "0010", "0011"]
epic: E02
tag: v0.2.3
---

# 0012 - Backoffice operators

## Goal

The super admin adds the people who work in the backoffice, each with their own email
and password, and sees them in a list that sorts, filters and pages. Each operator
signs in with their own credentials, and every change says who made it. The list is the
first `DataList`, the component every later backoffice list reuses.

## Scope

**In scope**

- Backend, module `backoffice_auth` (ADR 0007 sections 1 and 2):
  - table `backoffice_operators`, passwords hashed with Argon2id (`argon2-cffi`);
  - operator sign-in through the same `signIn`, with the lockout of 0010;
  - the session subject `operator:<id>:<session_version>`, checked on every admin
    request;
  - add, edit and remove an operator through the service, with an `Actor`, a history
    row and an outbox event in the same transaction;
  - the admin list query `operators`, the first one through `app/core/listing.py`.
- The `Actor` (ADR 0007 section 4) in `app/core/actor.py`: `Actor.backoffice(<who>)`,
  where `<who>` is `super-admin` or the operator's email. `Actor.user(<id>)` comes with
  the first user action.
- `app/core/listing.py` (ADR 0007 section 9): `ListQuery`, `ListFilter`, the column
  declaration, sorting, the four filter kinds, the page size (50), pages and total.
- Web:
  - copied from iTuc (ADR 0010 section 2), with their tests: `data-list/` (`DataList`,
    filter panel and chips, URL query) and `list-pager` into
    `src/backoffice/data-list/`, `confirm-remove-dialog` into `src/backoffice/`; they
    use the `dialog`, `table` and `native-select` primitives that 0011 brought;
  - the "Operadores" page: one `DataList` with "Agregar", "Editar" and "Quitar".

**Out of scope**

- Permissions for operators: the `operator` role keeps none (decided in E02), so an
  operator who signs in sees the home page with "Todavía no tenés secciones
  asignadas.".
- An operator changing their own password: the super admin sets it when adding or
  editing.
- The settings section (0013).
- `Tabs` (0013, where a page first needs more than one part).
- Android and iOS (the backoffice is web only).

## Behaviour

### Operators

- **Fields**: email (lowercased, unique, never equal to `BACKOFFICE_USER` lowercased),
  name, password (at least 12 characters), status (`active` or `removed`).
- **Add**: email, name, password. An email that belongs to a removed operator
  reactivates that row with the new name and password (the row is never duplicated).
- **Edit**: name and, optionally, a new password (empty keeps the current one). The
  email cannot change. A new password increases `session_version`.
- **Remove**: status `removed` and `session_version` increased; the row stays (no hard
  delete), so its history keeps pointing to it. A removed operator cannot sign in.
- **Who may**: only fields with the `OPERATORS` permission, so today only the super
  admin.

### Sign-in and session

```mermaid
sequenceDiagram
    actor O as Operator
    participant W as Web
    participant B as Backend admin endpoint
    O->>W: email and password
    W->>B: signIn(user, password)
    B->>B: user equals BACKOFFICE_USER? super admin path (0010)
    B->>B: else active operator by email, Argon2id verify
    B-->>W: SignedIn with subject operator id and session_version
    O->>W: any backoffice page
    W->>B: request with the token
    B->>B: load operator by id, active and same session_version?
    alt yes
        B-->>W: answer
    else removed or password changed
        B-->>W: 404, the web goes to sign-in
    end
```

- `signIn` takes the email in `user`, compared lowercased. A wrong password, an unknown
  email and a removed operator all answer `SignInFailed`; failures count for the
  lockout exactly as in 0010.
- An unknown email still runs one Argon2id verification against a fixed hash, so the
  answer time does not reveal whether the email exists.
- `backofficeSession` for an operator returns `{ kind: OPERATOR, name: <email>, role:
  operator, permissions: [] }`.
- A successful verification whose hash parameters are older than the current ones
  saves a new hash (Argon2 "needs rehash").

### History and events

Each add, edit and remove writes, in the same transaction:

- a row in `backoffice_operator_changes` per changed field (`email`, `name`, `status`,
  `password`; the password row stores neither value, only that it changed);
- one outbox event: `backoffice_auth.operator_added`, `backoffice_auth.operator_changed`
  or `backoffice_auth.operator_removed`, version 1, aggregate key the operator id,
  payload `{ operator_id, fields }` (field names only, never values).

### The list (`DataList`, ADR 0007 section 9)

| Column | Key | Type | Sortable | Filterable |
|---|---|---|---|---|
| Email | `email` | text | yes | yes |
| Nombre | `name` | text | yes | yes |
| Estado | `status` | choice (`Activo`, `Quitado`) | yes | yes |
| Alta | `created_at` | date | yes | yes |

- Default sort `-created_at`; removed operators are listed too, filtered out with the
  `Estado` filter.
- List action "Agregar"; row actions "Editar" and "Quitar" (only on active rows,
  "Quitar" asks confirmation); a click on a row opens a modal with every field,
  read-only.
- Sort, filters and page live in the URL's query string.

## Screens

Web only, backoffice tokens only, fixed theme.

- **Operadores** (`/<path>/operators`, permission `operators`): one `DataList`.
  - Loading: "Cargando…" until the first page arrives.
  - Empty: "Todavía no hay operadores." (no filters) or iTuc's "No hay resultados para
    estos filtros" (with filters, and "Limpiar").
  - Error: "No se pudo cargar la lista. Probá de nuevo." (iTuc's `DataList` error
    line).
  - Data: rows, "N resultados" and the pager ("Anterior", "Página X de Y",
    "Siguiente").
- **Agregar operador** (dialog): "Email", "Nombre", "Contraseña"; "Guardar" and
  "Cancelar". Errors under each field: "Ya existe un operador con ese email.", "Ese
  email está reservado.", "El email no es válido.", "Escribí un nombre.", "La contraseña
  necesita al menos 12 caracteres.". Saving
  disables the button ("Guardando…"); on success the dialog closes and the list
  reloads.
- **Editar operador** (dialog): email shown, read-only; "Nombre", "Contraseña nueva"
  (hint "Dejala vacía para no cambiarla").
- **Quitar operador** (confirmation): "¿Quitar a <email>? Pierde el acceso al
  backoffice." with "Quitar" and "Cancelar".
- **Row modal** (iTuc's `DataList` modal, titled with the email): Email, Nombre,
  Estado, Alta, Última modificación.
- **Filter** (from the magnifier): one input per filterable column; chips of the active
  filters and "Limpiar".

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `backoffice_operators` | `id` | integer | Primary key |
| | `email` | text | Unique, lowercased |
| | `name` | text | |
| | `password_hash` | text | Argon2id |
| | `role` | text | `operator` |
| | `status` | text | `active` or `removed` |
| | `session_version` | integer | Starts at 1 |
| | `created_at` | timestamptz | |
| | `updated_at` | timestamptz | |
| `backoffice_operator_changes` | `id` | integer | Primary key |
| | `operator_id` | integer | FK `backoffice_operators.id` |
| | `field` | text | `email`, `name`, `status`, `password` |
| | `old_value` | text, nullable | Empty for `password` |
| | `new_value` | text, nullable | Empty for `password` |
| | `actor_kind` | text | `backoffice` (`user` comes later) |
| | `changed_by_id` | uuid, nullable | Empty for the backoffice |
| | `changed_by_operator` | text, nullable | `super-admin` or the operator's email |
| | `changed_at` | timestamptz | |

## API

Admin schema (`/<BACKOFFICE_PATH>/graphql`), all with permission `OPERATORS`:

| Operation | Request | Response |
|---|---|---|
| query `operators` | `query: ListQuery` | `OperatorPage { items: [Operator], page, pages, total }` |
| mutation `addOperator` | `email`, `name`, `password` | `Operator \| OperatorInvalid { field, code }` |
| mutation `editOperator` | `id`, `name`, `password` (optional) | `Operator \| OperatorInvalid` |
| mutation `removeOperator` | `id` | `Operator` |

- `Operator { id, email, name, status, createdAt, updatedAt }`; never the hash.
- `OperatorInvalid.code`: `EMAIL_TAKEN`, `EMAIL_RESERVED`, `PASSWORD_TOO_SHORT`,
  `EMAIL_INVALID`, `NAME_EMPTY`.
- Shared inputs (ADR 0007 section 9): `ListQuery { sort, page, filters: [ListFilter] }`
  and `ListFilter { key, contains, equals, from, to }`; an undeclared key or a bad
  value answers a GraphQL error with code `BAD_LIST_QUERY`.
- `signIn` and `backofficeSession` keep their shape; `SessionKind` gains `OPERATOR` if
  it does not have it.

## Where the rule lives

- Operators and their sign-in: `backoffice_auth` service (`add_operator`,
  `edit_operator`, `remove_operator`, `list_operators`, `sign_in`,
  `session_from_token`), called only from `admin_api.py` and the admin endpoint's
  context.
- Who acted: the admin context builds the `Actor` from the session; resolvers pass it
  to the service.
- Paging, sorting and filtering: `app/core/listing.py`, called by the repository.

## Configuration

None new. `argon2-cffi` is added with `uv add`.

## Acceptance criteria

Backend:

- [x] AC-1: `addOperator` saves the operator with its email lowercased and an Argon2id
  hash (never the password), and refuses a taken email, `BACKOFFICE_USER`, a password
  under 12 characters, an invalid email and an empty name, each with its code.
- [x] AC-2: an operator signs in with their email (any case) and password and gets
  `backofficeSession` `{ OPERATOR, <email>, operator, [] }`; a wrong password, an
  unknown email and a removed operator answer `SignInFailed` and count for the lockout.
- [x] AC-3: removing an operator, or editing their password, makes every token issued
  before answer 404; editing only the name keeps it valid.
- [x] AC-4: `editOperator` changes the name, and the password only when one is sent;
  adding the email of a removed operator reactivates the same row.
- [x] AC-5: each add, edit and remove writes one change row per changed field with
  `actor_kind` `backoffice` and `changed_by_operator` `super-admin`, and one outbox
  event with field names only, in the same transaction; no row or event holds a
  password or a hash.
- [x] AC-6: `operators`, `addOperator`, `editOperator` and `removeOperator` answer
  `FORBIDDEN` to an operator's session (the schema walk of 0010 covers them).
- [x] AC-7: `app/core/listing.py`: sorting both ways by each declared column, `text`
  contains ignoring case and accents, `choice` equals, `date` from and to as whole
  days in Argentina time, filters combined with AND, pages of 50 with `pages` and
  `total`, an undeclared key refused with `BAD_LIST_QUERY`.
- [x] AC-8: `operators` returns pages through the helper, with `-created_at` by
  default.

Web:

- [x] AC-9: "Operadores" shows the `DataList` with its columns, loading, empty, error
  and data states, "N resultados" and the pager.
- [x] AC-10: a click on a header sorts by it (again reverses); the magnifier opens the
  filter, each filter shows as a chip and "Limpiar" removes them; sort, filters and
  page are kept in the URL and survive a reload.
- [x] AC-11: "Agregar" opens the dialog, shows each field error from the backend, and
  on success closes and reloads the list.
- [x] AC-12: "Editar" opens the dialog with the email read-only; an empty password is
  not sent.
- [x] AC-13: "Quitar" asks confirmation and reloads the list; removed rows show
  "Quitado" and no "Editar" or "Quitar".
- [x] AC-14: a click on a row opens its read-only modal; a click on a row action does
  not.
- [x] AC-15: screenshot tests of the list with data, the empty list, the add dialog
  with an error and the remove confirmation, using only `backoffice` tokens.

## Open questions

None. Decided with the user (2026-11-20): removing keeps the row as `removed` and
re-adding the email reactivates it; passwords need at least 12 characters (OWASP ASVS
level 1 for passwords without a second factor); every operator gets the `operator`
role and the add dialog has no role field.

## Implementation checklist

- [x] Backend: `app/core/actor.py`, `app/core/listing.py`, operators in
  `backoffice_auth` (models, repository, service, admin API), admin schema exported
- [x] `argon2-cffi` added with `uv add`
- [x] Migration generated with autogenerate and applied
- [x] Web: `DataList`, `ListPager`, `ConfirmRemoveDialog` copied from iTuc, the
  "Operadores" page, admin types generated
- [x] Backoffice roles the copied components need in `design-tokens/base.json` (none
  new: 0011's shadcn roles cover them)
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Files: 19 of backend, 18 of web and 4 of tests (plus 8 reference screenshots).
- Backend: `app/core/actor.py`; `app/core/listing.py` and `app/db/listing.py` copied
  from iTuc (its query-string shape: `sort`, `page`, `f.<key>`, `f.<key>.from/to`);
  `app/api/admin_listing.py` holds the shared `ListQuery` and `ListFilter` inputs and
  turns them into that shape (`BAD_LIST_QUERY` on refusal); operators in
  `backoffice_auth` (models, repository with history and outbox event, service,
  admin API with resolvers passed through `strawberry.field(resolver=...)` for mypy);
  `session_from_token` became async (it reads the operator). Migration
  `add_backoffice_operators` autogenerated. `argon2-cffi` added with `uv add`.
- Web: `data-list/` (`data-list.tsx`, `filter-panel.tsx`, `query.ts`), `list-pager.tsx`,
  `confirm-remove-dialog.tsx` copied from iTuc; `shop-time.ts` renamed
  `argentina-time.ts`; ours: `data-list/list-input.ts` (URL query to `ListQuery`),
  `auth/admin-request.ts`, `operators/` (`Operators`, `OperatorDialog`, operations);
  `leave` moved to `auth/navigation.ts`.
- Agreed with the user (2026-11-20):
  - iTuc's list texts (empty with filters, error without "Reintentar", loading);
    two more field errors ("El email no es válido.", "Escribí un nombre.");
  - two 0010 e2e tests now use "Configuración" for "Próximamente", since "Operadores"
    is built;
  - the approved test helpers `call` and `data` renamed their `query` parameter to
    `document` (it clashed with the list's `query` variable);
  - the import-linter contract on the event bus internals got
    `allow_indirect_imports = true`: `app.events.publish` is the public entry and uses
    the outbox repository itself; direct imports of the internals stay forbidden.
