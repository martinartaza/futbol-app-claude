---
id: "0013"
title: Backoffice settings - login providers and minimum versions
status: done
kind: feature
projects: [backend, web]
created: 2026-11-20
approved: 2026-11-20
done: 2026-11-20
depends_on: ["0008", "0010", "0011", "0012"]
epic: E02
tag: v0.2.4
---

# 0013 - Backoffice settings: login providers and minimum versions

## Goal

The super admin loads the credentials of the social login providers (GitHub and Google)
and the minimum app version per platform from the backoffice, without a deploy and
without the secrets ever being readable again. Every change says who made it.

## Scope

**In scope**

- Backend, module `app_config` (ADR 0007 section 5):
  - secret settings: declared `secret`, stored encrypted with Fernet (`cryptography`)
    and `SETTINGS_ENCRYPTION_KEY` from the environment; write-only;
  - the declared settings of each provider: `login.<provider>.enabled`,
    `login.<provider>.client_id`, `login.<provider>.client_secret` (secret), for
    `github` and `google`;
  - the minimum versions already declared in E01 (`min_version_code.<platform>`),
    now editable;
  - every change through the service with an `Actor` (0012): one history row per
    changed key and one outbox event, in the same transaction;
  - the admin API below, all with permission `SETTINGS`.
- Web, the "Configuración" page (`/<path>/settings`) with three tabs, one form each
  (ADR 0007 section 10): "GitHub", "Google", "Versiones mínimas". The tab lives in the
  URL (`?tab=github`).
  - The provider forms are iTuc's `login-providers-settings` (one `ProviderForm` per
    tab) with its `copy-button`, reduced to GitHub and Google.
  - The minimum versions form is ours, built with the same primitives.

**Out of scope**

- The sign-in with GitHub or Google itself (E06): the forms say the provider does not
  appear in sign-in yet.
- Other providers (Apple with iOS, the rest later): one more declared setting group
  and one more tab each.
- The dynamic themes editor (E03) and the event machinery views (E09).
- Settings history in the backoffice (a list of the changes): the rows are written now,
  their `DataList` comes when a section needs it.

## Behaviour

### Secrets

- Saved encrypted; the admin schema never returns them, only whether one is saved,
  its last four characters (`secretHint`) and whether it can be read.
- An empty secret keeps the saved one.
- A secret that cannot be decrypted (the key changed) reads as missing:
  `secretReadable: false`, and the form says "No se puede leer: cargalo de nuevo".
- Without `SETTINGS_ENCRYPTION_KEY`, saving a secret answers
  `SettingsInvalid { field: "secret", code: ENCRYPTION_KEY_MISSING }` and nothing of
  that save is stored; saving without a secret still works.

### Login providers

- Enabling a provider needs a client id and a saved, readable secret; otherwise
  `SettingsInvalid { field: "enabled", code: CREDENTIALS_MISSING }`.
- The callback URL to paste in the provider's console is built from the backend's host
  in use (`BACKEND_HOST`) and the provider:
  `https://<BACKEND_HOST>/accounts/oauth/<provider>/callback`. Never stored. E06 serves
  that path.
- Until E06, each provider form shows iTuc's notice: "Los datos se guardan, pero este
  proveedor todavía no aparece en el inicio de sesión: falta programar su conexión."

### Minimum versions

- One whole number per platform (Android, iOS, web), at least 1; it is the
  `versionCode` (ADR 0003 section 5). A lower or invalid value answers
  `SettingsInvalid { field: <platform>, code: VERSION_INVALID }`.
- The gate of E01 reads them through the 30-second cache; the writing process clears
  its own cache at once.

### History and events

Each save writes, in the same transaction:

- a row in `app_setting_changes` per changed key; secret keys store neither value,
  only that they changed;
- one outbox event `app_config.settings_changed`, version 1, aggregate key the first
  part of the keys (`login.github`, `min_version_code`), payload `{ keys }` (names
  only, never values).

## Screens

Web only, backoffice tokens only, fixed theme.

- **Configuración** (`/<path>/settings`, permission `settings`): tabs "GitHub",
  "Google", "Versiones mínimas"; loading "Cargando…"; error "No se pudo cargar la
  configuración. Probá de nuevo.".
- **GitHub / Google** (iTuc's provider form): notice above; "Activado" switch; "Client
  ID"; "Client secret" (password field, "Guardado (····abcd)" or "No se puede leer:
  cargalo de nuevo" under it); "Authorization callback URL" (GitHub) or "Authorized
  redirect URIs" (Google) read-only with "Copiar" / "Copiado"; "Guardar" with
  "Guardando…", "Guardado", "No se pudo guardar"; field errors from the backend under
  their field.
- **Versiones mínimas**: "Android", "iOS", "Web", one number each; "Guardar" with the
  same states; field errors under their field. An empty field is not sent.
- Error texts: `CREDENTIALS_MISSING` "Para activarlo cargá el Client ID y el secret."
  (under "Activado"); `ENCRYPTION_KEY_MISSING` "El servidor no tiene
  SETTINGS_ENCRYPTION_KEY: el secret no se puede guardar." (under the secret);
  `VERSION_INVALID` and an empty field "Escribí un número de 1 o más.".
- The tab without `?tab` is "GitHub"; the URL values are `github`, `google`,
  `versions`.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `app_settings` | `updated_by_operator` | text, nullable | New: `super-admin` or the operator's email |
| `app_setting_changes` | `id` | integer | Primary key |
| | `key` | text | The setting's key |
| | `old_value` | jsonb, nullable | Empty for a secret |
| | `new_value` | jsonb, nullable | Empty for a secret |
| | `actor_kind` | text | `backoffice` (`user` and `system` later) |
| | `changed_by_id` | uuid, nullable | Empty for the backoffice |
| | `changed_by_operator` | text, nullable | `super-admin` or the operator's email |
| | `changed_at` | timestamptz | |

A secret's stored value is the Fernet token (text inside the JSON).

## API

Admin schema, all with permission `SETTINGS`:

| Operation | Request | Response |
|---|---|---|
| query `loginProviders` | | `[LoginProvider]` |
| mutation `saveLoginProvider` | `provider`, `enabled`, `clientId`, `secret` (optional) | `LoginProvider \| SettingsInvalid { field, code }` |
| query `minimumVersions` | | `MinimumVersions { android, ios, web }` |
| mutation `saveMinimumVersions` | `android`, `ios`, `web` | `MinimumVersions \| SettingsInvalid` |

- `LoginProvider { id, name, enabled, clientId, secretSaved, secretHint, secretReadable,
  callbackUrl, implemented }`; `implemented` is false until E06.
- `SettingsInvalid.code`: `CREDENTIALS_MISSING`, `ENCRYPTION_KEY_MISSING`,
  `VERSION_INVALID`.

## Where the rule lives

- Declarations, encryption, validation, history and events: `app_config` service
  (`login_providers`, `save_login_provider`, `minimum_versions`,
  `save_minimum_versions`), called only from its `admin_api.py`.
- The callback URL: one function of `app_config` that E06's `accounts` router uses for
  the same path.

## Configuration

- `SETTINGS_ENCRYPTION_KEY` in the backend's `.env` (a Fernet key; one per
  environment, generated with `python -c "from cryptography.fernet import Fernet;
  print(Fernet.generate_key().decode())"`), and in `.env.example` empty.
- `cryptography` added with `uv add`.

## Acceptance criteria

Backend:

- [x] AC-1: a saved secret is stored as a Fernet token (never in clear), and
  `loginProviders` returns only `secretSaved`, its last four characters and
  `secretReadable`; an empty secret keeps the saved one.
- [x] AC-2: with another `SETTINGS_ENCRYPTION_KEY` the secret reads as missing
  (`secretReadable: false`); without a key, saving a secret answers
  `ENCRYPTION_KEY_MISSING` and nothing is saved.
- [x] AC-3: enabling a provider without a client id or a readable secret answers
  `CREDENTIALS_MISSING`; with both it saves.
- [x] AC-4: `callbackUrl` is `https://<BACKEND_HOST>/accounts/oauth/<provider>/callback`
  for GitHub and Google.
- [x] AC-5: `saveMinimumVersions` saves the three versions, refuses a value under 1
  with `VERSION_INVALID` per field, and the version gate uses the new value at once in
  the writing process.
- [x] AC-6: each save writes one change row per changed key (no values for secrets)
  with the actor, `updated_by_operator` on `app_settings`, and one outbox event with
  key names only, in the same transaction; no row or event holds a secret.
- [x] AC-7: the four fields answer `FORBIDDEN` to an operator's session (the schema
  walk of 0010 covers them).

Web:

- [x] AC-8: "Configuración" shows the three tabs; the tab is kept in the URL and
  survives a reload; loading and error states.
- [x] AC-9: a provider tab shows the notice, its fields, the saved secret's hint or
  "No se puede leer", and the callback URL with "Copiar"; "Guardar" sends the secret
  only when typed and shows the backend's errors under their field.
- [x] AC-10: "Versiones mínimas" loads and saves the three numbers, with field errors.
- [x] AC-11: screenshot tests of a provider tab and of "Versiones mínimas", using only
  `backoffice` tokens.

## Open questions

None. Decided with the user (2026-11-20): every settings save writes history and an
event; the callback path `/accounts/oauth/<provider>/callback` on the backend is fixed
now; enabling a provider needs its credentials; the web keeps its own minimum version.

## Implementation checklist

- [x] Backend: secret settings with Fernet, provider declarations, history and events,
  admin API, admin schema exported
- [x] `cryptography` added with `uv add`; `SETTINGS_ENCRYPTION_KEY` in `.env.example`
- [x] Migration generated with autogenerate and applied
- [x] Web: `login-providers-settings` and `copy-button` copied from iTuc, the
  "Versiones mínimas" form, the "Configuración" page with tabs, admin types generated
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Files: 21 of backend, 9 of web and 6 of tests (plus 4 new reference screenshots,
  2 removed).
- Backend: `app_config` gained secret settings (Fernet, `SETTINGS_ENCRYPTION_KEY`), the
  GitHub and Google declarations, `login_providers`, `save_login_provider`,
  `minimum_versions`, `save_minimum_versions`, the history table and the event, and
  `admin_api.py`; the settings cache now expires after 30 seconds; `callback_url` in
  `app_config/schemas.py` for E06. `Settings` reads `BACKEND_HOST` and
  `SETTINGS_ENCRYPTION_KEY`. Migration `add_app_setting_changes` autogenerated.
  `cryptography` added with `uv add`.
- Web: `copy-button.tsx` copied from iTuc; `settings/login-providers-settings.tsx`
  (iTuc's `ProviderForm`, one per tab), `settings/MinimumVersionsForm.tsx`,
  `settings/Settings.tsx` (tabs in the URL) and the operations.
- Agreed with the user (2026-11-20):
  - the field error texts and the tab values listed under *Screens*;
  - `backoffice_auth/permissions.py` moved to `app/core/backoffice_permissions.py`
    (every module's `admin_api.py` guards its fields with `requires`, and a module may
    not import another one's internals); the three approved backend test files changed
    that import line;
  - two 0010 e2e tests: "Configuración shows Próximamente" became "Configuración opens
    its section", and the "Próximamente" screenshot was removed with its PNGs.
- Found while testing by hand: both settings fields in one operation shared the
  request's session at once; the settings cache now loads one at a time, with a test
  for the page's operation (`test_ac8_both_settings_load_in_one_operation`).
