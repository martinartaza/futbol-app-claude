---
id: "0017"
title: Seasonal themes stored with their base and applied by the three clients
status: done
kind: feature
projects: [backend, web, android, ios]
created: 2026-11-24
approved: 2026-11-24
done: 2026-11-25
depends_on: ["0013", "0015"]
epic: E03
tag: v0.3.3
---

# 0017 - Seasonal themes stored with their base and applied by the three clients

## Goal

An operator creates a seasonal theme (Halloween) from the backoffice, says which base it
inherits from (white or dark) and between which dates and times it is active, and the apps on
Android, iOS and web show it without a store release, whatever the device's light or
dark setting. A theme sets no token of its own yet, so it looks exactly like its base:
editing the theme's tokens, and applying them in the clients, comes in the next ticket
(T5).

## Scope

**In scope**

- Backend, module `app_config` (ADR 0008 section 4):
  - tables `seasonal_themes` and `seasonal_theme_changes` (history), an outbox event
    per change;
  - add, edit (name, base, start and end), activate, deactivate and remove (status `removed`,
    ADR 0002) through the service with an `Actor`;
  - `activeTheme` in the client schema (ADR 0008 section 5): the theme in force now,
    with its overrides (always empty in this ticket);
  - admin GraphQL under a new permission `THEMES`.
- Web backoffice section **Temas**: the list, add, edit, activate or deactivate, remove.
- The theme layer of the three clients (ADR 0008 section 5): cached theme first, then
  the server's; read again when the app returns to the foreground; the base forces white
  or dark over the device setting.

**Out of scope** (each in its own ticket)

- Editing tokens, applying the overrides in the clients, the contrast check (WCAG AA), the preview, duplicate and the list's
  miniature: T5.
- Decoration slots and the favicon: T6. App icons: T7.
- Testers first: E05. The live signal when a theme changes: E08.

## Behaviour

```mermaid
sequenceDiagram
    actor Op as Operator
    participant BO as Backoffice
    participant API as Backend
    participant App as App (Android, iOS, web)
    Op->>BO: Agregar Halloween, hereda de oscuro, fechas, activo
    BO->>API: addSeasonalTheme
    App->>App: start with the cached theme (or none)
    App->>API: activeTheme
    API-->>App: Halloween, version, base DARK, overrides
    App->>App: draw dark over the bundled tokens, save in cache
```

### A seasonal theme

- Name (required, unique among the themes not removed), base (`white` or `dark`), start
  and end, each a date and a time (both required, end after start), active (yes or
  no). Start and end are entered and shown in Argentina time, to the minute.
- **In force** when it is active and now is at or after its start and before its end
  (a half-open interval: a theme ending at 00:00 of 1 November is no longer in force at
  that minute).
- When two or more themes are in force, `activeTheme` answers the one with the **latest
  start** (the latest created when they start at the same moment). Two themes in force
  are a data problem the operator solves by deactivating one; nothing prevents it.
- `version` starts at 1 and grows with every change; clients compare it with their
  cache.
- One look for every device: the base decides white or dark for everyone, whatever
  each device's setting.
- Overrides: a list of token and value, stored and answered by `activeTheme` so that
  T5 does not change the API; always empty in this ticket, and the clients do not read
  them yet.

### Changes

- Each change (added, edited, activated, deactivated, removed) writes a history row with
  the `Actor` and the outbox event `seasonal_theme.changed` (id, version), in the same
  transaction.
- A removed theme leaves the list, is never in force again and cannot be edited.

### The clients' theme layer

1. On start, the app draws with the cached seasonal theme if there is one (and it is
   before its `endsAt`), otherwise with the bundled white or dark of the device setting.
2. It asks `activeTheme`; when it arrives it is applied and cached (stale-while-
   revalidate); when it is empty the cache is cleared and the app follows the device
   again.
3. It asks again when the app returns to the foreground (Android `ON_START`, iOS
   `scenePhase` active, web `visibilitychange` to visible).
4. Base `WHITE` draws white and base `DARK` draws dark, whatever the device setting.
5. When `activeTheme` fails (no connection), the cached theme stays.
6. Web: the root layout asks `activeTheme` on the server and renders `data-theme` on
   `<html>`, so the first paint already has the
   theme; the browser asks again when the tab becomes visible. Android: cached in
   DataStore. iOS: cached in `UserDefaults`.

## Screens

Backoffice section **Temas** (web only; the backoffice keeps its fixed theme, ADR 0007),
in the menu for the permission `THEMES`.

- **List** (`DataList`, one list alone in its page): columns name, active ("Sí" or
  "No"), from, to (`dd/mm/aaaa hh:mm`, Argentina); newest start first; filter by active. Themes in force are
  **highlighted** (a mark "Vigente" and the row's background), so two in force are seen
  at once.
  - loading: the `DataList` skeleton; empty: "Todavía no hay temas"; error: the
    `DataList` error with "Reintentar".
- **Agregar** (list action, dialog): Nombre, Hereda de (Blanco, Oscuro), Desde, Hasta
  (each a date and a time, the browser's date and time field until the `DateTimePicker`
  ticket replaces it), Activo. Errors in Spanish: name missing or already used, a date
  or time missing, "Hasta" not after "Desde".
- **Editar** (row action, the same dialog with the theme's values).
- **Activar** / **Desactivar** (row action, by its current state).
- **Quitar** (row action, confirmation "El tema deja de mostrarse en la app.").
- Without the permission: "No tenés acceso a esta sección".

The apps have no new screen: every existing screen is drawn with the theme in force.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `seasonal_themes` | `id` | uuid | primary key |
| `seasonal_themes` | `name` | string | unique among the themes not removed (partial unique index) |
| `seasonal_themes` | `base` | string | `white`, `dark` |
| `seasonal_themes` | `starts_at` | timestamptz | included |
| `seasonal_themes` | `ends_at` | timestamptz | excluded |
| `seasonal_themes` | `active` | boolean | |
| `seasonal_themes` | `status` | string | `current`, `removed` |
| `seasonal_themes` | `overrides` | jsonb | list of `{token, value}`, empty in this ticket |
| `seasonal_themes` | `version` | integer | starts at 1 |
| `seasonal_themes` | `created_at` | timestamptz | |
| `seasonal_themes` | `updated_at` | timestamptz | |
| `seasonal_theme_changes` | `id` | integer | primary key |
| `seasonal_theme_changes` | `theme_id` | uuid | foreign key, indexed |
| `seasonal_theme_changes` | `change` | string | `added`, `edited`, `activated`, `deactivated`, `removed` |
| `seasonal_theme_changes` | `version` | integer | the theme's version after the change |
| `seasonal_theme_changes` | `actor_kind` | string | |
| `seasonal_theme_changes` | `changed_by_id` | uuid, null | |
| `seasonal_theme_changes` | `changed_by_operator` | string, null | |
| `seasonal_theme_changes` | `changed_at` | timestamptz | |

## API

Client GraphQL (`schema.graphql`, additive):

| Kind | Field | Response |
|---|---|---|
| query | `activeTheme` | `ActiveTheme` or null: `id`, `version`, `base` (`WHITE`, `DARK`), `endsAt` (`DateTime`), `overrides` (`token`, `value`) |

Admin GraphQL (`admin_schema.graphql`), every field with the permission `THEMES`:

| Kind | Field | Request | Response |
|---|---|---|---|
| query | `seasonalThemes` | list arguments of `app/core/listing.py` (filter `active`) | page of `AdminSeasonalTheme` (id, name, base, startsAt, endsAt, active, inForce, version) |
| mutation | `addSeasonalTheme` | name, base, startsAt, endsAt (`DateTime` with offset), active | `AdminSeasonalTheme` or `ThemeRefused` (`NAME_REQUIRED`, `NAME_TAKEN`, `DATES_REVERSED`) |
| mutation | `editSeasonalTheme` | id, name, base, startsAt, endsAt | idem, or `NOT_FOUND` |
| mutation | `setSeasonalThemeActive` | id, active | `AdminSeasonalTheme` or `NOT_FOUND` |
| mutation | `removeSeasonalTheme` | id | `AdminSeasonalTheme` or `NOT_FOUND` |

## Where the rule lives

- `app_config.service`: `add_theme`, `edit_theme`, `set_theme_active`, `remove_theme`,
  each with an `Actor`; `active_theme(now)` decides which theme is in force.

## Configuration

None.

## Acceptance criteria

- [x] AC-1: `addSeasonalTheme` stores a theme with version 1, a history row with the
  operator and the event `seasonal_theme.changed`; a missing name, a name already used
  by a theme not removed, or "Hasta" not after "Desde" is refused with its code and
  changes nothing.
- [x] AC-2: editing, activating, deactivating and removing raise the version by one,
  each with its history row and event; a removed theme cannot be edited and frees its
  name.
- [x] AC-3: `activeTheme` answers the theme that is active and whose start is at or
  before now and whose end is after now, and null when none is; an inactive or removed
  theme, or one outside its interval, is never answered.
- [x] AC-4: with two themes in force, `activeTheme` answers the one with the latest
  start (the latest created when they start at the same moment).
- [x] AC-5: every themes admin field needs `THEMES`; the super admin and the operators
  hold it; `activeTheme` is public like the other client fields.
- [x] AC-6: web **Temas**: the list shows loading, empty, error and data, with start
  and end as `dd/mm/aaaa hh:mm` in Argentina; the themes in force are highlighted with
  "Vigente"; Agregar and Editar take a date and a time for Desde and Hasta; Agregar,
  Editar, Activar, Desactivar and Quitar work with their errors and confirmation;
  without `THEMES` the section is hidden.
- [x] AC-7: on Android, iOS and web, with the device in light mode and a theme in force
  with base dark, the app draws the dark tokens; with base white and the device in dark
  mode, it draws the white ones; with no theme in force it follows the device.
- [x] AC-8: on the three clients the theme is cached: the next start draws it before
  `activeTheme` answers unless its `endsAt` has passed; an empty answer clears it; a
  failed request keeps it; returning to the foreground asks again and applies a newer
  version.
- [x] AC-9: web renders the theme on the server (`data-theme` on `<html>` in the first
  HTML), with no flash of the device's theme.
- [x] AC-10: screenshot tests on the three clients, white and dark device settings, with
  a theme in force of base white and of base dark (home screen catalogue entry), and the
  section **Temas** in the backoffice theme.

## Open questions

- Applying the overrides in the clients, and whether an override of a role (`primary`)
  flows to the component tokens that reference it, move to T5 (decided 2026-11-24).
- Operators hold `THEMES`, like `CATALOGUE` and `IMAGES` (decided 2026-11-24); one
  look for every device, white or dark (decided 2026-11-24).
- Start and end carry a time, as a half-open interval (decided 2026-11-24); the
  `DateTimePicker` of the three clients replaces the browser's field in its own ticket.

## Implementation notes

- **Backend**: module `app_config` gains the tables `seasonal_themes` and
  `seasonal_theme_changes` (migration `90a1cc0694d9_add_seasonal_themes`; start and end
  become `starts_at` and `ends_at` in `09da05cffa6b_seasonal_themes_moments`), the service
  functions of the themes, the client query `activeTheme` (`app_config/api.py`, new) and
  the admin fields guarded by `THEMES`; the GraphQL context carries the settings service.
- **Web**: `src/core/theme/` (`getActiveTheme` with `"use cache"`, `ThemeRefresher`);
  the root layout writes `data-theme` from the theme's base; the backoffice section
  `src/backoffice/themes/` and its page. `DataList` gains `highlight` (a marked row with
  `data-<name>`) and `onRetry` ("Reintentar"). codegen maps `DateTime` to `string`;
  `argentina-time.ts` gains the conversions of the `datetime-local` field.
- **Android**: `ui/theme/SeasonalTheme.kt`, `AppTheme(seasonal=)`; the feature
  `appconfig` gains `ThemeViewModel`, its repository, its cache and `OnForeground`, and
  the entry `rememberSeasonalTheme()`; DataStore (`datastore-preferences` 1.3.0) is
  reached only through `core/preferences/DevicePreferences`, as the architecture rules
  require. Apollo maps `DateTime` to `String`, read as an `Instant`.
- **iOS**: `UI/Theme/SeasonalTheme.swift`, `AppTheme(seasonal:)` (the drawn scheme also
  goes to `colorScheme` and `preferredColorScheme`); `FeaturesAppConfig` gains
  `ThemeViewModel`, the Apollo repository, `UserDefaultsThemeCache` and the operation
  `ActiveTheme`; `MainApp` asks again on `scenePhase` `.active`. The package tests run
  with `-parallel-testing-enabled NO`, because the suites share the stubbed
  `URLProtocol`.
