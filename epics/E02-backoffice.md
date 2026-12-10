---
id: E02
title: Backoffice and app configuration
status: done
version: v0.2
origin: Bootstrap session, 2026-11-03 (the Django admin of the previous app was how the developer tested the whole system)
adrs: ["0002", "0005", "0007", "0010"]
requirements: ["0010", "0011", "0012", "0013", "0014"]
depends_on: [E01]
---

# E02 - Backoffice and app configuration

## What is wanted

A backoffice in the web client to see and operate the whole system and to configure
the app. This epic builds its base: access for a super admin and operators, the list
component every later section uses, and the first settings (social login providers and
minimum app versions).
"En Django cada interacción que hacía en la red la podía ver en el admin, manejarla,
simular comportamiento… fue la manera de probar todo el sistema."

## Why

It is the developer's main tool to test and operate a social system with many crossed
states, and the place where the app's credentials and settings are loaded without a
deploy.

## What is already decided

- Access as in iTuc: a secret path; a super admin whose user and password come from
  the backend's `.env`; operators stored in the database with their own password and a
  role. Neither is a user account, so the backoffice works before social login exists.
- Roles: `super_admin` (everything) and `operator`. In this epic an operator can sign
  in but holds no permission yet: its menu is empty. Later sections decide what
  operators get.
- Hardening: rate limit and temporary lockout on the backoffice sign-in, `HttpOnly`
  short-lived session cookie over HTTPS, the internal web route answers 404 when asked
  directly.
- Every backoffice action goes through the owning module's service: history, outbox
  events, notifications and live updates happen exactly as for a user action. History
  rows record the actor `backoffice` and who acted (an operator's email or
  `super-admin`).
- Every backoffice list is a `DataList`; one list or one form per page or tab; adding
  and editing in a dialog (ADR 0007 sections 9 and 10). The operators section is the
  first `DataList`.
- Settings store: settings cached 30 seconds per process; provider secrets encrypted
  with a key from the environment, write-only in the backoffice.
- Social login settings: one tab per provider, **GitHub and Google** first, each with
  its credentials, an enabled switch and the callback URL to paste in the provider's
  console, built from the host in use (never stored). The rest of the providers come
  later.
- Minimum app version per platform (ADR 0003 section 5), as a form.
- A fixed backoffice theme (never the dynamic themes of E03). Its components are
  copied from iTuc's admin on shadcn/ui (ADR 0010).
- **Every later epic adds its backoffice section**, so the backoffice always covers the
  newest feature.
- The event machinery views (outbox, consumers, dead letters) belong to E09.

## Requirements (planned)

| # | Requirement |
|---|---|
| 0010 | Backoffice access: super admin sign-in, sessions, roles and permissions, admin schema, web shell with the fixed theme |
| 0011 | Web components from iTuc: the web moves to shadcn/ui, Base UI and Tailwind 4 (ADR 0010); the app's `ui` and the backoffice of 0010 rebuilt from the iTuc pieces |
| 0012 | Operators: table, the first `DataList` with add, edit and remove in dialogs, operator sign-in, the `Actor` with who acted |
| 0013 | Settings: login providers (GitHub, Google) with encrypted secrets and the callback URL, minimum versions, 30-second cache |
| 0014 | Closing ticket |

## Open questions

- None at the moment.

## Impact on the architecture

ADR 0007, ADR 0010; module `backoffice_auth` (super admin, operators, roles, sessions); module
`app_config` (settings, secrets, minimum version); `app/core/listing.py`; admin
operations in each module; the backoffice routes and `src/backoffice/` of `web/`.
