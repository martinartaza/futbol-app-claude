---
id: "0020"
title: Themes list with a home miniature per theme, and Duplicate
status: done
kind: feature
projects: [backend, web]
created: 2026-11-28
approved: 2026-11-28
done: 2026-11-28
depends_on: ["0015", "0017", "0019"]
epic: E03
tag: v0.3.6
---

# 0020 - Themes list with a home miniature per theme, and Duplicate

## Goal

An operator tells the seasonal themes apart at a glance: each row of the Temas list
shows the app's home screen drawn with that theme, and a click on it opens the theme in
the editor. A new season starts from the previous one (Christmas 2027 from Christmas
2026) with Duplicate, instead of overriding every token again.

## Scope

**In scope**

- A **miniature column** first in the Temas list: the catalogue frame of the `AppShell`
  entry, state "Inicio" (requirement 0015), drawn over the theme's base with its saved
  overrides resolved (requirement 0019), scaled down and not interactive.
- The miniature is a **link to the theme editor**: the catalogue entry `AppShell` with
  the theme chosen (`?tema=<id>`).
- **Duplicar** as a row action: the Agregar dialog, titled with the source, with the
  name, base and active prefilled, empty dates; saving adds a new theme with a copy of
  the source's overrides.
- `AdminSeasonalTheme.resolvedOverrides` in the admin schema, for the miniature.
- `addSeasonalTheme` takes an optional `copyFrom`.

**Out of scope**

- Assets and decoration slots (`home.background-image`, `app.favicon`): ticket T7. Once
  they exist, the miniature draws them and Duplicate copies them, through the same
  overrides.
- App icons and the releases that carry them: ticket T8.
- Miniatures in Android and iOS: the backoffice is web only (ADR 0007).

## Behaviour

### Miniature

```mermaid
sequenceDiagram
    actor Operator
    participant List as Temas list
    participant Frame as Miniature frame
    participant Backend
    Operator->>List: open Temas
    List->>Backend: seasonalThemes with resolvedOverrides
    Backend-->>List: page of themes, each with its base and resolved overrides
    List->>Frame: AppShell Inicio in the theme's base
    Frame-->>List: ready
    List->>Frame: the theme's resolved overrides
    Frame-->>Operator: home drawn with the theme
    Operator->>List: click on the miniature
    List-->>Operator: catalogue AppShell with tema chosen
```

- The miniature is the same frame the catalogue draws (`CatalogueFrame`), forced to the
  theme's base ("Blanco" or "Oscuro") whatever the device setting, with the theme's
  saved overrides written as the tokens' custom properties, as the editor's draft frame
  does.
- It is a fixed box of 160 × 100 CSS px with the frame drawn at a phone width (390 CSS
  px) and scaled down to fit; it takes no pointer, focus or keyboard input (`inert`).
- Frames load only for the rows on screen (`loading="lazy"`); until a frame is ready the
  box shows the base's page background.
- The box is a link with the accessible name "Editar los colores de <name>". With the
  permission `CATALOGUE` it opens the catalogue entry `AppShell` with `?tema=<id>`;
  without it the miniature is drawn and is not a link.
- A theme with no overrides draws its base as it is.
- After a save in the editor, the list shows the new overrides the next time it loads.

### Duplicate

```mermaid
sequenceDiagram
    actor Operator
    participant List as Temas list
    participant Dialog as Duplicar dialog
    participant Backend
    Operator->>List: Duplicar on Navidad 2026
    List->>Dialog: name, base and active prefilled, empty dates
    Operator->>Dialog: name Navidad 2027 and its dates, Duplicar
    Dialog->>Backend: addSeasonalTheme with copyFrom Navidad 2026
    Backend-->>Dialog: the new theme, or refused
    Dialog-->>List: closed, list loaded again
```

- The dialog is the Agregar dialog of requirement 0017 with:
  - title "Duplicar <source name>";
  - Nombre: "<source name> (copia)";
  - Hereda de: the source's base;
  - Desde and Hasta: empty (both required, as in Agregar);
  - Activo: off;
  - the confirming button reads "Duplicar"; "Cancelar" closes with no change.
- The new theme gets the source's overrides **as written** (references kept, so
  `button.background = {team.red}` stays a reference), version 1 and its own history.
- The source does not change.
- The same refusals as Agregar apply (`NAME_REQUIRED`, `NAME_TAKEN`, `DATES_REVERSED`),
  each under its field; a source removed meanwhile is refused with "El tema que querías
  duplicar ya no existe." and the dialog stays open.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Temas | `ListScreen` (the backoffice `DataList`, ADR 0007) | `Agregar` | One list | Each change in its dialog | Loading, empty, error, miniature loading, no `CATALOGUE` | None |
| Backoffice, Duplicar dialog | Dialog form | `Duplicar` | One form | Explicit | Saving, refused, source gone | None |

**Temas**

- loading: "Cargando…", as today;
- empty: "Todavía no hay temas", as today;
- error: "No se pudo cargar la lista. Probá de nuevo." with "Reintentar", as today;
- data: columns miniature (no header text, accessible name "Vista previa"), Nombre
  (with "Vigente"), Activo, Desde, Hasta; row actions Editar, Duplicar, Activar or
  Desactivar, Quitar;
- miniature loading: the box in the base's page background;
- no `CATALOGUE`: the miniature is drawn and is not a link (R-ACTION-4: hidden because
  it never applies to this operator).

**Duplicar dialog**

- saving: "Duplicar" shows its progress and cannot be pressed twice (R-FORM-6);
- refused: the message under its field, focus on the first one (R-FORM-5);
- source gone: the message at the top of the dialog;
- saved: the dialog closes and a toast says "Tema duplicado" (R-STATE-3).

## Data model

A duplicate is a new row of `seasonal_themes` whose `overrides` are a copy of the
source's; its history row in `seasonal_theme_changes` has kind `duplicated` and names
the source; its outbox event carries `source_id` besides `id` and `version`.

| Table | Column | Type | Notes |
|---|---|---|---|
| `seasonal_theme_changes` | `source_id` | uuid, nullable | FK to `seasonal_themes.id`; set only on `duplicated` |

## API

Admin schema (permission `THEMES`):

| Kind | Name | Request | Response |
|---|---|---|---|
| field | `AdminSeasonalTheme.resolvedOverrides` | none | `token`, `value`: every token the theme changes over its base, resolved to a literal value, as `activeTheme.overrides` answers it |
| mutation | `addSeasonalTheme` | adds the optional argument `copyFrom: ID` | as today; `ThemeRefused` adds the code `SOURCE_NOT_FOUND` |

Both changes are additive (ADR 0003).

## Where the rule lives

Module `app_config`: `add_theme` in its service takes the optional source and copies its
overrides; `resolve_overrides` (requirement 0019) answers `resolvedOverrides`, as it
answers `activeTheme`. No other module is involved.

## Configuration

No new variables.

## Acceptance criteria

- [ ] AC-1: each row of Temas shows a miniature of the `AppShell` "Inicio" state drawn
  over the theme's base with its saved overrides; a theme of base dark draws dark on a
  device in light, and the reverse.
- [ ] AC-2: a theme with overrides (`primary`, `page.background`) draws them in its
  miniature, including the tokens that reference them; a theme with none draws its base.
- [ ] AC-3: with `CATALOGUE`, the miniature is a link named "Editar los colores de
  <name>" to the catalogue entry `AppShell` with `?tema=<id>`; without it, the miniature
  is drawn and is not a link; the miniature itself takes no input.
- [ ] AC-4: `AdminSeasonalTheme.resolvedOverrides` answers the same tokens and values
  as `activeTheme.overrides` would for that theme.
- [ ] AC-5: "Duplicar" opens the dialog titled "Duplicar <name>" with "<name> (copia)",
  the source's base, empty dates and Activo off; "Cancelar" changes nothing.
- [ ] AC-6: saving the dialog adds a theme with the given name, base and dates, version
  1 and the source's overrides as written; the source keeps its overrides and version;
  the history row has kind `duplicated` with the source's id.
- [ ] AC-7: Duplicar is refused with `NAME_REQUIRED`, `NAME_TAKEN`, `DATES_REVERSED`
  under their fields, and with `SOURCE_NOT_FOUND` when the source was removed, the
  dialog kept open.
- [ ] AC-8: screenshot tests of the Temas list with a white-based and a dark-based
  theme, and of the Duplicar dialog.

## Open questions

- Miniature from the real catalogue frame of the web `AppShell` entry, scaled, its
  click opening the editor (decided 2026-11-28).
- Duplicar copies name (with "(copia)"), base and overrides, leaves the dates empty and
  Activo off (proposed 2026-11-28, to confirm with the requirement).

## Implementation checklist

- [x] Backend: `copyFrom` in `addSeasonalTheme`, `resolvedOverrides`, history kind
  `duplicated`
- [x] Migration generated with autogenerate and applied (`source_id`)
- [x] Schema exported (`strawberry export-schema`, admin schema)
- [x] Web: miniature column, Duplicar action and dialog
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- **Backend**: `app_config` schemas (`DUPLICATED`, `SOURCE_NOT_FOUND`), models
  (`SeasonalThemeChange.source_id`, foreign key named
  `seasonal_theme_changes_source_id_fkey` so the migration's downgrade can drop it),
  repository (`add_theme` copies the source's overrides as written, `_record_theme`
  writes `source_id` in the history row and the event), service (`add_theme(...,
  copy_from)`), admin API (`AdminSeasonalTheme.resolvedOverrides` through
  `AppConfigService.applied_overrides`, `copyFrom`). Migration
  `d889318b2624_seasonal_theme_changes_source`. `admin_schema.graphql` exported.
- **Web**: `ThemeMiniature` (new, `src/backoffice/themes/`), `useFrameValues` (extracted
  from the catalogue's themed frame and shared with the miniature; it also tells when
  the frame is ready, so the miniature stays hidden until the frame has forced its
  theme), `CatalogueFrame` and its route take `state` to draw one state, `DataList`
  columns take `hiddenLabel`, `ThemeDialog` takes `source` (Duplicar), `Themes` adds the
  column, the action and the confirmation, `operations.ts` asks `resolvedOverrides` and
  sends `copyFrom`.
- **Confirmation "Tema duplicado"**: shown in a `role="status"` line above the list, as
  the backoffice settings confirm a save; the backoffice has no toast component.
- **Tests of 0017 changed with the developer's permission**: the column headers start
  with "Vista previa", the theme fixtures carry `resolvedOverrides: []`, and the list
  screenshots (`backoffice-themes`, `-add-error`, `-remove`) were recorded again.
- **Projects**: backend and web only; the backoffice is web.
