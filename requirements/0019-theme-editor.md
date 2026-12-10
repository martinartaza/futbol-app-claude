---
id: "0019"
title: Theme editor in the backoffice catalogue, overrides applied in the clients
status: done
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-11-27
approved: 2026-11-27
done: 2026-11-28
depends_on: ["0015", "0017", "0018"]
epic: E03
tag: v0.3.5
---

# 0019 - Theme editor in the backoffice catalogue, overrides applied in the clients

## Goal

An operator dresses the app for a season (Halloween, Christmas) without code or a store
release: in the backoffice catalogue they pick a seasonal theme, change any token of any
component and see, next to it, the same component in the base it inherits from. When
the theme is in force, Android, iOS and web draw it.

## Scope

**In scope**

- **Theme selector** in the backoffice catalogue section (requirement 0015): "Blanco y
  oscuro" (today's view) or one seasonal theme.
- With a seasonal theme chosen, each entry is drawn in **two frames**: the theme with
  the draft on the left, its base (white or dark) on the right. The theme's frame is
  drawn over its base whatever the device setting (requirement 0017).
- **Editing panel** under the frames: the tokens of the entry, one control per token
  type, the draft drawn live, a reset per token and **Guardar**.
- Two entries before the components, only while a seasonal theme is chosen:
  **Paleta** (primitives: `color.*`, `space.*`, `radius.*`, `icon.*`, `font.*`) and
  **Roles** (semantic roles: `surface`, `primary`, `on-primary`, `team.*`, `radar.*`,
  `pitch`...). Every token of the contract can be overridden except the backoffice's own
  (`backoffice.*`, ADR 0008 section 8).
- Each web catalogue entry declares the token groups it edits (`Navigation` → `nav`,
  `AppShell` → `page`, `ConnectionError` → `connection-gate`); a check fails when an
  editable group belongs to no entry.
- The token contract published to the backend by `scripts/sync_contracts.py` (types,
  white and dark values as written, references and pairs), so the backend checks and
  resolves overrides.
- **WCAG AA contrast** of every declared pair (`$extensions.pair`): shown while editing,
  refused on save.
- **The three clients apply the overrides** of `activeTheme`, over the theme's base;
  tokens they do not know are ignored.

**Out of scope**

- The themes list miniature and **Duplicate**: ticket T6 of E03.
- Assets and decoration slots (`home.background-image`, `app.favicon`): ticket T7.
- App icons: ticket T8.
- Activating a theme for testers first: E06, with users.
- Editing white and dark themselves: they live in `design-tokens/base.json`.

## Behaviour

### Catalogue with a seasonal theme

```mermaid
sequenceDiagram
    actor Operator
    participant Catalogue as Backoffice catalogue
    participant Backend
    Operator->>Catalogue: Tema = Halloween, entry Button
    Catalogue->>Backend: themeTokens(Halloween)
    Backend-->>Catalogue: button tokens with base value and override
    Catalogue-->>Operator: frames Halloween and Oscuro, tokens of button
    Operator->>Catalogue: button.background = {team.red}
    Catalogue->>Backend: previewSeasonalTheme(Halloween, draft)
    Backend-->>Catalogue: resolved values and contrast of the pairs
    Catalogue-->>Operator: left frame redrawn, pair button.background marked
    Operator->>Catalogue: Guardar
    Catalogue->>Backend: saveSeasonalThemeOverrides(Halloween, version, draft)
    Backend-->>Catalogue: saved, new version, or refused with the failing pairs
```

- The selector lists the seasonal themes by name; its choice stays in the URL
  (`?tema=<id>`), so an entry can be shared and survives a reload.
- The frames' captions read the theme's name (left) and its base, "Blanco" or "Oscuro"
  (right).
- **Tokens of an entry**: the tokens of its declared groups, by name
  (`button.background`, `button.label.color`...), each with its control, its base value
  and, when overridden, a mark and a reset ("⟲") that drops the override.
- **Controls by type**:
  - colour: a colour picker with its hex (`#RRGGBB`), or a reference to another colour
    token (`{primary}`, `{color.red.500}`);
  - dimension: a number of pixels (dp on Android, points on iOS);
  - font weight: 100 to 900 in steps of 100;
  - font family: the families bundled in the apps (ADR 0008 section 6).
- **Draft**: changes are kept in the page as a draft, shared by every entry of the same
  theme; the left frame draws it at once. Leaving the page or choosing another theme with
  unsaved changes asks for confirmation. **Guardar** saves the whole draft; "Descartar"
  goes back to the saved overrides.
- **References**: an override of a token flows to every token that references it and is
  not overridden itself: overriding `primary` changes `button.background`, which writes
  `{primary}`. The backend resolves them, so the clients receive literal values.
- **Contrast**: each pair whose background or foreground the theme changes is measured
  in the theme; below 4.5:1 it is shown next to its tokens ("Contraste 3.1:1, mínimo
  4.5:1") while editing, and Guardar is refused with every failing pair.
- **Concurrent edits**: Guardar sends the theme's version; when another operator saved
  first, it is refused with "Otro operador cambió este tema. Recargá para ver sus
  cambios."
- With "Blanco y oscuro" chosen, the catalogue is as today, with no editing panel.

### Clients

- `activeTheme.overrides` answers every token whose value in the theme differs from its
  base, resolved to a literal value: `{token: "button.background", value: "#D63B32"}`.
- Android, iOS and web draw the base's bundled tokens with those values on top; a token
  the build does not know, or a value it cannot read, is ignored. The cache of 0017 keeps
  the overrides with the theme.

## Screens

**Backoffice, Catálogo** (permission `CATALOGUE` to see it; the selector and the
editing panel also need `THEMES`):

- loading: the list and the frames as today, the panel with "Cargando tokens…";
- no seasonal theme: the selector only offers "Blanco y oscuro";
- data: two frames and the panel;
- an entry with no editable tokens (a screen whose tokens are all in its components):
  "Esta entrada no tiene tokens propios; se editan en sus componentes.";
- error loading or saving: the message of the backoffice and "Reintentar";
- refused save: the failing pairs and tokens marked, the draft kept.

**Apps** (Android, iOS, web): the home screen with a theme in force that overrides
`primary`, `page.background` and `button.radius`, in a theme of base white and of base
dark.

## Data model

No change: `seasonal_themes.overrides` (jsonb, requirement 0017) keeps the overrides as
the operator writes them: `[{"token": "primary", "value": "#D63B32"}, {"token":
"button.background", "value": "{team.red}"}]`. Each save increases `version`.

## API

Admin schema (permission `THEMES`):

| Kind | Name | Request | Response |
|---|---|---|---|
| query | `themeTokens` | `id` | the editable tokens: `token`, `type`, `baseValue` (as written in the base), `resolvedBase`, `override` (as written, or null), `pair` (its foreground, or null) |
| query | `previewSeasonalTheme` | `id`, `overrides` | `resolved` (`token`, `value`: every token the draft changes), `contrast` (`background`, `foreground`, `ratio`, `passes`), `invalid` (`token`, `reason`) |
| mutation | `saveSeasonalThemeOverrides` | `id`, `version`, `overrides` | `SeasonalTheme` with its new `version`, or `ThemeOverridesRefused`: `code` (`TOKEN_UNKNOWN`, `VALUE_INVALID`, `CONTRAST_TOO_LOW`, `VERSION_CHANGED`, `NOT_FOUND`), the failing tokens and pairs |

Client schema: `activeTheme.overrides` keeps its shape; its values are now every
resolved token the theme changes (the field's description says so).

## Where the rule lives

Module `app_config`: `resolve_overrides(base, overrides)` and `contrast_problems(base,
resolved)` in its service, over the published contract. `previewSeasonalTheme`,
`saveSeasonalThemeOverrides` and `activeTheme` call them; no other module does.

## Configuration

No new variables. `scripts/sync_contracts.py` writes the contract for the backend
(a generated file, listed in `workflow.json`).

## Acceptance criteria

- [x] AC-1: the backoffice catalogue has a theme selector with "Blanco y oscuro" and the
  seasonal themes; with "Blanco y oscuro" it shows the white and dark frames as today;
  with a theme it shows two frames captioned with the theme's name and its base, the
  theme's drawn over its base whatever the device setting. The choice is kept in the URL.
- [x] AC-2: with a theme chosen, an entry shows its editable tokens with their base
  value, a control per type (colour with hex or reference, dimension, font weight, font
  family) and the overridden ones marked; Paleta and Roles come before the components;
  `backoffice.*` tokens never appear.
- [x] AC-3: a change goes to the draft and the theme's frame draws it at once, including
  the tokens that reference the changed one; the base's frame does not change;
  "⟲" drops one override and "Descartar" the whole draft; leaving with unsaved changes
  asks.
- [x] AC-4: Guardar saves the draft as the theme's overrides and increases its version;
  a reload shows them; an unknown token, an invalid value or a stale version is refused
  with its message and the draft is kept.
- [x] AC-5: a pair below 4.5:1 is shown while editing and Guardar is refused with every
  failing pair marked; pairs at or above 4.5:1 save.
- [x] AC-6: every web catalogue entry declares its token groups and a check fails when an
  editable group of the contract belongs to no entry.
- [x] AC-7: `activeTheme.overrides` answers the resolved value of every token the theme
  changes, references followed (overriding `primary` answers `button.background` too).
- [x] AC-8: Android, iOS and web draw the theme's overrides over its base; an unknown
  token or an unreadable value is ignored; screenshot tests of the home screen with
  overrides, base white and base dark, on the three clients.
- [x] AC-9: screenshot tests of the backoffice catalogue with a theme chosen: the two
  frames and the panel, a pair below the contrast minimum.

## Open questions

- Theme editor in the catalogue page, every token overridable except the backoffice's,
  two frames (the theme and its base), draft with Guardar (decided 2026-11-27).
- The selector and the panel need `THEMES` besides `CATALOGUE`; the backend resolves
  references and checks contrast over the contract published by `sync_contracts.py`, so
  the three clients receive literal values; the draft preview is asked from the backend
  (`previewSeasonalTheme`) so the resolution lives in one place (decided 2026-11-27).
- Implementation decisions (2026-11-28):
  - `base.json` marks each top-level group's kind in `$extensions.kind`: `palette`
    (`color`, `space`, `radius`, `icon`, `font`) or `role` (`team`, `radar`); top-level
    tokens are roles; every other group is a component group.
  - Paleta and Roles are drawn in the frames as a board of samples: colours as swatches
    with their name, dimensions as bars, weights as a sample text.
  - The web `DateTimePicker` declares `date-time-picker`; its web frame draws the
    backoffice names (requirement 0018), so the panel says its changes are seen on
    Android and iOS.
  - A reference `{token}` is accepted for every type when it names a token of the same
    type outside `backoffice.*`; the panel offers references for colours.
  - Values: colour `#RRGGBB` or `#RRGGBBAA`, dimension `16px`, font weight `"600"`,
    font family `"Inter"`; the clients always receive those literals.
  - The contract for the backend is `backend/app/modules/app_config/token_contract.json`;
    the native `Tokens` get a generated `withOverrides`; the draft lives in the
    catalogue's layout and reaches the theme's frame by `postMessage`.

## Implementation checklist

- [x] Contract published for the backend by `sync_contracts.py`, generated file in
  `workflow.json`
- [x] Backend: resolution, contrast, `themeTokens`, `previewSeasonalTheme`,
  `saveSeasonalThemeOverrides`, expanded `activeTheme.overrides`, schemas exported
- [x] Web: selector, two frames, Paleta and Roles, editing panel, draft, entries' token
  groups and their check
- [x] Android, iOS and web: overrides applied over the base
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Contract: `scripts/sync_contracts.py` writes
  `backend/app/modules/app_config/token_contract.json` (type, kind, white and dark
  values, pair; no backoffice tokens), the `TOKEN_TYPES` and `TOKEN_KINDS` maps for the
  web, and `withOverrides` for the native `Tokens` (Swift fields are `private(set) var`).
  `--check` reports an editable group no web entry declares.
- Backend (`app_config`): `resolve_overrides`, `pair_contrasts` and `contrast_problems`
  in the service over the contract; `theme_tokens`, `preview_theme`,
  `save_theme_overrides` (row locked, version compared, history `overrides_saved`);
  `activeTheme.overrides` answers `applied_overrides` (resolved, changed tokens only).
  Admin schema: `themeTokens`, `previewSeasonalTheme`, `saveSeasonalThemeOverrides`.
  No migration: overrides were already stored by requirement 0017.
- Web: `ThemeDraftProvider` in the catalogue layout (theme from `?tema=`, one draft per
  theme), `ThemePanel`, `TokenBoard` for Paleta and Roles, `token-pages.ts`;
  `CatalogueFrame` takes `draft` and draws what it receives by `postMessage`;
  `overrideStyle` and `applyOverrideStyle` in `core/theme`, used by `RootLayout` and
  `ThemeRefresher`. Entries declare `tokens`; `Button` and `DateTimePicker` declare
  `nativeOnlyTokens`, so their panel says the changes are seen on Android and iOS.
- Android and iOS: `SeasonalTheme.overrides`, the `ActiveTheme` operation asks for them,
  the theme layer applies `withOverrides` over the base, the caches keep them (a theme
  cached before this version reads with none).
