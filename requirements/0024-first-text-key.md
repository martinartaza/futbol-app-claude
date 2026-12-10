---
id: "0024"
title: First text key, Coming soon in Spanish and English
status: done
kind: feature
projects: [workspace, backend, web, android, ios]
created: 2026-12-07
approved: 2026-12-07
done: 2026-12-08
depends_on: ["0015", "0023"]
epic: E04
tag: v0.4.1
---

# 0024 - First text key, Coming soon in Spanish and English

## Goal

The operator edits the "Próximamente" text of every screen not built yet from the
backoffice, in Spanish and in English, and sees it change on Android, iOS and web
without a release. It is the tracer bullet of E04: one key that goes through the whole
text path of ADR 0011 (contract, generation, client text layer, overrides, backoffice
editor), so the next tickets only add keys and languages over a path that works.

## Scope

**In scope**

- The contract `texts/base.json` with its first key, `coming-soon.body`: rich, the
  variables `screen` (text) and `app.version` (text), edited on the catalogue entry
  `ComingSoon`, with its `es-AR` and `en` values (ADR 0011 section 2).
- `scripts/sync_contracts.py` validates the contract and generates the typed accessor
  and the bundled values into the backend and the three clients (ADR 0011 sections 2
  and 12).
- Overrides of `es-AR` and `en` stored as declared settings of `app_config`, with their
  checks, history and event (ADR 0011 section 3).
- The client query `texts(language)` and the client text layer in the three apps:
  language from the device, cached overrides, re-read on foreground (ADR 0011 section
  4).
- The rich text renderer of each client: paragraph, text, bold, italic, link and
  variable (ADR 0011 section 5).
- `ComingSoon` draws `coming-soon.body` in the three clients, with `screen` filled by
  its title and `app.version` by the app's build number (see *The key*).
- The backoffice part `TextsPart` (rich), with iTuc's TipTap
  `RichTextEditor`, shown on the catalogue entry `ComingSoon` (ADR 0011 section 7).
- Permission `TEXTS`.

**Out of scope** (later tickets of E04)

- Languages created in the backoffice (`pt-BR` and the closed list), their fallback,
  stages and the Languages section with the translator view.
- The user's choice of language inside the web app (selector and cookie) and the
  user's language in `users` (it arrives with E06).
- Plural keys and plain keys.
- Turning the other literal texts of the apps into keys (section names, titles,
  messages), the lint rules against literal texts and the pseudo-locale pass.
- Translatable data (ADR 0011 section 8) and texts composed by the backend.

## Behaviour

### The key

| Field | Value |
|---|---|
| id | `coming-soon.body` |
| type | rich |
| variables | `screen` (text), `app.version` (text) |
| where | `catalogue:ComingSoon` |
| `es-AR` | "**Próximamente.** Estamos preparando {screen}; tenés la versión {app.version}." |
| `en` | "**Coming soon.** We are getting {screen} ready; you have version {app.version}." |

`app.version` is the build number in the three clients: Android `versionCode` and iOS
`CURRENT_PROJECT_VERSION` (one shared counter, written by `scripts/release.py`), web
`BUILD_NUMBER` (the same value the version gate uses).

The values are stored in the contract as TipTap/ProseMirror JSON documents; the table
shows them as read.

### Language of the app

The app follows the device's language (the browser's `Accept-Language` on web),
matched against `es-AR` and `en` by RFC 4647 lookup on the base language: any Spanish
(`es`, `es-ES`, `es-MX`) gives `es-AR`, any English gives `en`, any other language gives
`en`. Android declares both languages for its per-app language setting
(`locales_config`) and iOS declares both localizations, so the system's per-app
language setting works on both.

### Resolution and refresh

```mermaid
sequenceDiagram
    actor Operator
    participant Backoffice
    participant Backend
    participant App
    Operator->>Backoffice: edits coming-soon.body in English and saves
    Backoffice->>Backend: saveText(key, language, value)
    Backend->>Backend: checks key, type, variables, marks
    Backend-->>Backoffice: saved, new texts version
    App->>Backend: texts(language) on start and on foreground
    Backend-->>App: overrides of the language and version
    App->>App: override, else bundled value
```

- The text layer starts with the cached overrides of the language, or none, over the
  bundled values; applies the server's when they arrive and keeps them in the device
  cache; asks again when the app returns to the foreground (web: when the tab becomes
  visible), as the seasonal theme does.
- Resolution of a key: override in the language, else bundled value in the language.
- An override of a key the client does not know is ignored; a document node or mark
  the renderer does not know is drawn as its text (ADR 0011 section 4, TolerantReader).
- Variables are filled by the accessor's parameters; a variable node with no value is
  never reached, because the accessor requires every variable.

### Backend checks on save

A value is refused, with the problems listed, when: the key does not exist; the
language is not `es-AR` or `en`; the value is not a rich document; it uses a node or a
mark outside the schema (paragraph, text, bold, italic, link, variable); a link is not
`https` or an app route; a variable of the key is missing or an unknown variable
appears. A saved value is recorded in `app_setting_changes` and publishes the settings
store's change event (ADR 0007 section 5). **Restablecer** removes the override (stored
value `null`, recorded in the history too), so the bundled value applies again.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Catálogo, entry `ComingSoon`, part **Textos** | `DetailScreen` (existing entry page) | `Guardar` of the text | One `TextsPart` editor per key of the entry, tabs `Español (Argentina)` and `English` | Explicit, one `Guardar` per text | Loading, error, refused, no permission, data | R-ACTION-1: each text has its own primary `Guardar`, since each text is saved alone, as each setting is (requirement 0027) |
| Apps, `ComingSoon` (every section not built yet) | Existing component | None | Title and body | None | Data | None |

**Backoffice, Catálogo, `ComingSoon`** (permission `CATALOGUE` to see the entry, `TEXTS`
to see the Textos part):

- loading: "Cargando textos…" under the frames;
- data: the key's name and where it is shown, the two tabs, the editor with the
  value in force (override or bundled), the key's variables as chips to insert,
  `Guardar` and `Restablecer` (only when an override exists); after saving, the frames
  reload with the new text;
- refused: the problems listed above the editor, the draft kept;
- error loading or saving: the backoffice message and "Reintentar";
- no permission `TEXTS`: the Textos part is not shown;
- unsaved changes: the page asks before leaving, as the theme editor does.

**Apps** (Android, iOS, web): `ComingSoon` shows its title and, under it, the resolved
`coming-soon.body` with the bold part bold, in white and in dark.

## Data model

No new table. Each override is a row of `app_settings` with the key
`text:<key>:<language>` (`text:coming-soon.body:en`) and the rich document as its
`value`; its history goes to `app_setting_changes`. The declarations of these settings
come from the generated contract, not from backend code (ADR 0011 section 3).

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| Query | `/graphql` `texts` | Client headers | `language: String!` (`es-AR` or `en`) | `Texts { language, version, overrides: [TextOverride { key, value: JSON }] }`; an unknown language gives `BAD_LANGUAGE` |
| Query | admin `catalogueTexts` | Permission `TEXTS` | `entry: String!` | `[AdminTextKey { key, type, variables: [TextVariable { name, type }], values: [TextValue { language, bundled: JSON, override: JSON }] }]` |
| Mutation | admin `saveText` | Permission `TEXTS` | `key: String!`, `language: String!`, `value: JSON` (`null` restores the bundled value) | `TextSaved { value, version }` or `TextRefused { problems: [String] }` |

`version` changes whenever any override changes, so the client knows its cache is
stale.

## Where the rule lives

Module `app_config`: `AppConfigService.save_text` (checks and store) and
`AppConfigService.texts` (overrides of a language), called only from `admin_api.py` and
`api.py`. The check of a rich document against a key lives in one function of the module
(`text_problems`), used by `save_text`.

## Configuration

No new `.env` variable. Permission `TEXTS` is added to the roles that hold `THEMES`
(super admin and operator).

Generated files, each added to `generated` in `workflow.json`:

| Project | File |
|---|---|
| backend | `app/modules/app_config/text_contract.json`, `app/modules/app_config/generated_texts.py` |
| web | `src/generated/texts.ts` |
| android | `ui/text/generated/Texts.kt` |
| ios | `Packages/UI/Text/Generated/Texts.swift` |

## Acceptance criteria

- [x] AC-1: `sync_contracts.py --check` fails, naming the key, when a key lacks its
  `es-AR` or `en` value, lacks `where`, has different variables in the two languages,
  uses a variable it does not declare, or a rich value uses a node or mark outside the
  schema; it passes on `texts/base.json`.
- [x] AC-2: `sync_contracts.py` generates, in the backend, web, Android and iOS, the
  accessor `comingSoonBody(screen, appVersion)` (Python: `coming_soon_body`) and the
  bundled values of both languages; a call without a variable does not compile (type
  check on web and Python).
- [x] AC-3: `saveText` refuses, with its problem, an unknown key, a language other than
  `es-AR` and `en`, a value that is not a rich document, a node or mark outside the
  schema, a link that is not `https` or an app route, a missing variable and an unknown
  variable; nothing is stored.
- [x] AC-4: a valid `saveText` stores the override, records it in
  `app_setting_changes` with the operator, publishes the settings change event and
  changes the `version`; `saveText` with `null` removes it the same way.
- [x] AC-5: `texts(language)` returns the overrides of that language only, with the
  version; an unknown language gives `BAD_LANGUAGE`.
- [x] AC-6: `catalogueTexts` and `saveText` name the permission `TEXTS` and, without a
  backoffice session, answer 404 (ADR 0007); `catalogueTexts("ComingSoon")` returns `coming-soon.body` with its
  variables and both languages' bundled and override values.
- [x] AC-7: on Android, iOS and web, `ComingSoon` shows the bundled `es-AR` text with
  the title and the build number filled in when the device is in Spanish, the `en`
  text when it is in English, and `en` when it is in any other language.
- [x] AC-8: on the three clients, the text layer shows the cached override at once,
  replaces it with the server's when it arrives and keeps it in the cache; it asks again
  on foreground (web: tab visible).
- [x] AC-9: on the three clients, an override of an unknown key is ignored, and an
  unknown node or mark in a document is drawn as its text.
- [x] AC-10: the renderer of each client draws paragraph, bold, italic, link (opens it)
  and variable; screenshot tests of the `ComingSoon` catalogue entry in white and dark.
- [x] AC-11: in the backoffice, the `ComingSoon` entry shows the Textos part with the
  two tabs and the value in force; the editor offers the two variables as chips;
  `Guardar` saves and the frames show the new text; a refused value shows its problems
  and keeps the draft; `Restablecer` brings back the bundled text; without `TEXTS` the
  part is not shown.

## Open questions

- None.

## Implementation checklist

- [x] Workspace: `texts/base.json`, its JSON schema, validation and generation in
  `scripts/sync_contracts.py`, `generated` entries in `workflow.json`
- [x] Backend: text contract, `save_text`, `texts`, `text_problems`, permission
  `TEXTS`, client and admin API, exported schemas
- [x] Web: text layer, renderer, `ComingSoon`, `TextsPart` with the copied
  `RichTextEditor`, Textos part of the catalogue entry
- [x] Android: text layer with DataStore cache, `AnnotatedString` renderer,
  `ComingSoon`, `locales_config`
- [x] iOS: text layer with the `DevicePreferences` cache, `AttributedString` renderer,
  `ComingSoon`, both localizations declared
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Files touched: 7 in backend, 19 in web, 14 in android, 11 in ios, 5 in the workspace
  (`texts/base.json`, `scripts/texts.py`, `scripts/sync_contracts.py`,
  `scripts/catalogue.py`, `workflow.json`) and 6 test files; generated accessors and
  schemas by `sync_contracts.py`, `strawberry export-schema` and each client's Apollo
  codegen. No migration: overrides are `app_settings` rows.
- AC-6 follows ADR 0007: without a backoffice session the admin endpoint answers 404
  (the approved test was changed with the user's permission).
- Web: the root layout reads `Accept-Language`, so it declares `instant = false`
  (Next.js `cacheComponents`); the texts are fetched in a `"use cache"` function
  (`cacheLife("minutes")`). The editor is `RichTextEditor` (TipTap 3, copied from iTuc)
  inside the catalogue's Textos part. Playwright runs with locale `es-AR` by default.
- iOS: the Apollo `JSON` custom scalar is edited by hand once (a struct holding the
  document as a string), allowed by a new `generated` rule in `workflow.json` for the
  custom scalars folder of the API package (approved by the user).
- `scripts/catalogue.py`: wrappers ending in `Layer` (as `TextLayer`, `AppTextLayer`)
  need no catalogue entry, like `Destination` and `Gate`.
- Older tests changed with the user's permission: the exact "Próximamente" assertions
  became contains matches (web, Android, iOS), `RichText` was added to the catalogue
  lists of `component-catalogue.test.tsx` and `theme-editor.test.tsx`, and the
  ComingSoon screenshots were recorded again on the three clients.
