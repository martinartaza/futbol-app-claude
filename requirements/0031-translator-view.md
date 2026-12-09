---
id: "0031"
title: Every text of a language in one place, the translator view
status: done
kind: feature
projects: [backend, web]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-09
depends_on: ["0028", "0029"]
epic: E04
tag: v0.4.8
---

# 0031 - Every text of a language in one place, the translator view

## Goal

An operator or translator reviews and edits every text of the app for one language in a
single list, next to a reference language, instead of opening each catalogue entry.

## Scope

**In scope**

- From the Idiomas section, each language opens its **translator view**:
  `Idiomas → <language>`.
- Every key of the contract, grouped by where it is edited (`AppShell`, `ComingSoon`,
  ...), each with the key, the reference language's text (read only) and the editor of
  the language being translated, with `Guardar` and `Restablecer` per text (the same
  editor as the Textos part).
- The reference language: the fallback of a created language; `en` for `es-AR` and
  `es-AR` for `en`.
- A search box filters the keys by key or by text, in either language.
- The share translated at the top (`12 de 40 traducidos`), only for a created language,
  and a filter **Solo sin traducir**.
- Each group links to its catalogue entry.
- Admin query `languageTexts(language)`: every key with its `where`, type, variables,
  the reference value and the value (bundled and override) in the language.

**Out of scope**

- Feature sections as text places (they come with the features).

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Idiomas → language | `ListScreen` of keys | None (each text has its `Guardar`) | One list grouped by place; search and filter in the toolbar | Explicit, one `Guardar` per text | Loading, error, no permission, data, nothing found (the search finds no key) | R-ACTION-1 as in 0024 |

## Data model

No change.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| Query | admin `languageTexts` | `TEXTS` | `language` | `LanguageTexts { language, reference, keys: [LanguageTextKey { key, where, type, variables, reference: JSON, bundled: JSON, override: JSON }] }`; an unknown or inactive language gives an empty `keys` and `language` null |

## Acceptance criteria

- [x] AC-1: `languageTexts(pt-BR)` returns every key of the contract with its place,
  the `es-AR` text as reference and the pt-BR value; `languageTexts(es-AR)` uses `en` as
  reference; it needs `TEXTS`.
- [x] AC-2: the translator view lists the keys grouped by place, with a link to each
  catalogue entry, the reference text and an editor per key.
- [x] AC-3: `Guardar` and `Restablecer` of a key call `saveText` for the language.
- [x] AC-4: the search filters by key or text; with nothing found it says so.
- [x] AC-5: for a created language it shows `N de M traducidos`, and `Solo sin
  traducir` leaves only the keys without an override.
- [x] AC-6: each language row of Idiomas opens its translator view.

## Open questions

- None.

## Implementation checklist

- [x] Backend: `languageTexts`, schema exported
- [x] Web: translator view, link from Idiomas
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Backend: `ConfigService.language_texts(language)` and `reference_language` in
  `app_config/service.py`; `LanguageTextKeyData` and `LanguageTextsData` in
  `schemas.py`; admin types `LanguageTexts` and `LanguageTextKey` and the field
  `languageTexts` (permission `TEXTS`) in `admin_api.py`; admin schema exported again.
  An unknown or inactive language answers `language: null` and no keys.
- Web: `src/backoffice/languages/TranslatorView.tsx` on the route
  `languages/[tag]`; it reuses `LanguageEditor` and `documentText`, now exported from
  `catalogue/TextsPart.tsx`. Each language name in Idiomas is a link to its view.
- The backend commit also carries the generated texts of 0030 (`language.system`),
  synced into the backend by `sync_contracts.py`.
