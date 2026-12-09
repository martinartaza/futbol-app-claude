---
id: "0028"
title: Languages created from the backoffice
status: done
kind: feature
projects: [backend, web]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-08
depends_on: ["0027"]
epic: E04
tag: v0.4.5
---

# 0028 - Languages created from the backoffice

## Goal

An operator opens the app to players who read another language (Brazilian Portuguese
first) by creating that language in the backoffice, without a release: the apps show
its translated texts and, for a key not translated yet, the text of its fallback.

## Scope

**In scope**

- A **closed list** of Latin-script, left-to-right languages that may be created, each
  named in itself:

  | Tag | Name |
  |---|---|
  | `pt-BR` | Português (Brasil) |
  | `pt-PT` | Português (Portugal) |
  | `es-ES` | Español (España) |
  | `es-MX` | Español (México) |
  | `es-UY` | Español (Uruguay) |
  | `es-CL` | Español (Chile) |
  | `en-GB` | English (United Kingdom) |
  | `fr` | Français |
  | `de` | Deutsch |
  | `it` | Italiano |
  | `nl` | Nederlands |
  | `ca` | Català |

- A created language has a **fallback** (`es-AR` or `en`), chosen when it is created and
  editable, and a **status**: `draft` (edited in the backoffice, not offered to the
  apps) → `active` (offered), and `inactive` (not offered; a user who had chosen it gets
  its fallback). A language is never deleted (ADR 0002).
- Languages are kept in the settings store of `app_config` (one declared setting
  `language:<tag>` with `fallback` and `status`), so they get its cache, history and
  events; every change changes the texts version, so the apps ask again.
- Client query `languages`: the languages offered to the apps, the bundled ones first
  (`es-AR`, `en`) then the active created ones, each with its tag, its name in itself
  and its fallback (none for a bundled one).
- Client query `texts(language)` also accepts an active or inactive created language:
  it returns its overrides plus `fallback` and `fallbackOverrides` (the overrides of the
  fallback), so the app resolves a key as ADR 0011 section 4 says. A bundled language
  has no fallback.
- Admin: `languages` (every created language with status and fallback, and the two
  bundled ones), `addLanguage(tag, fallback)`, `editLanguage(tag, fallback, status)`,
  permission `TEXTS`.
- `saveText` and `catalogueTexts` accept a created language that is not inactive: for
  it, `bundled` is the text it shows without an override (its fallback's override or
  bundled value).
- Backoffice section **Idiomas**: the list of languages (name, tag, fallback, status,
  share translated) and a dialog **Nuevo idioma** (language from the closed list not yet
  created, fallback); the edit dialog changes fallback and status. The bundled languages
  are listed and cannot be changed.

**Out of scope**

- Testers first (E05 brings testers).
- The Textos tabs per language (0029), the apps choosing a created language (0030), the
  translator view (0031).
- Translatable data such as radar skill names (E07).

## Behaviour

```mermaid
sequenceDiagram
    actor Operator
    participant BO as Backoffice Idiomas
    participant API as Admin API
    participant App as Client app
    Operator->>BO: Nuevo idioma pt-BR, fallback es-AR
    BO->>API: addLanguage
    API-->>BO: pt-BR in draft
    Operator->>BO: edits status to active
    BO->>API: editLanguage
    App->>API: languages
    API-->>App: es-AR, en, pt-BR
    App->>API: texts pt-BR
    API-->>App: pt-BR overrides, fallback es-AR and its overrides
```

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Idiomas | `ListScreen` | `Nuevo idioma` | One list | Each dialog saves with its `Guardar` | Loading, error, no permission, data (never empty: the bundled languages) | None |
| Backoffice, dialog Nuevo idioma | Dialog form | `Guardar` | Idioma, Idioma de respaldo | Explicit | Refused (the reasons under the field), saving | None |
| Backoffice, dialog Editar idioma | Dialog form | `Guardar` | Idioma de respaldo, Estado | Explicit | Refused, saving | None |

- Every list row shows the name in itself, the tag, the fallback, the status
  (`Borrador`, `Activo`, `Inactivo`, `Incluido` for a bundled one) and the share
  translated (`12 de 40`); a bundled one shows `Incluido` and no edit action.
- With every language of the closed list created, `Nuevo idioma` is disabled with the
  reason as its description.

## Data model

No new table: the setting `language:<tag>` of `app_settings`, value
`{"fallback": "es-AR", "status": "draft"}`, with its history in `app_setting_changes`.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| Query | `/graphql` `languages` | Client headers | none | `[Language { tag, name, fallback: String }]` |
| Query | `/graphql` `texts` | Client headers | `language` | `Texts { language, version, overrides, fallback: String, fallbackOverrides: [TextOverride] }`; a language not bundled and not created gives `BAD_LANGUAGE` |
| Query | admin `languages` | `TEXTS` | none | `[AdminLanguage { tag, name, fallback, status, bundled, translated, total }]` |
| Query | admin `languageChoices` | `TEXTS` | none | `[LanguageChoice { tag, name }]`, the closed list not yet created |
| Mutation | admin `addLanguage` | `TEXTS` | `tag`, `fallback` | `AdminLanguage` or `LanguageRefused { problems }` |
| Mutation | admin `editLanguage` | `TEXTS` | `tag`, `fallback`, `status` | `AdminLanguage` or `LanguageRefused { problems }` |

## Where the rule lives

`app_config` service: `languages`, `add_language`, `edit_language`, `texts`; the text
layer of the clients resolves the fallback (0030).

## Configuration

None.

## Acceptance criteria

- [x] AC-1: `addLanguage` creates a language of the closed list in `draft` with a
  bundled fallback; a tag outside the list, an existing one or a fallback that is not
  bundled is refused with its reason.
- [x] AC-2: `editLanguage` changes fallback and status (`draft`, `active`, `inactive`);
  a bundled language or an unknown status is refused; each change is recorded with its
  actor and changes the texts version.
- [x] AC-3: client `languages` returns `es-AR` and `en` with their names, then the active
  created languages with name and fallback; draft and inactive ones are not listed.
- [x] AC-4: `texts(language)` of a created language that is not draft returns its
  overrides, `fallback` and `fallbackOverrides`; a draft or unknown language gives
  `BAD_LANGUAGE`; a bundled one has `fallback` null.
- [x] AC-5: `saveText` accepts a created language that is not inactive;
  `catalogueTexts` lists a value per bundled and per not-inactive created language,
  whose `bundled` is the fallback's text.
- [x] AC-6: admin `languages` lists the bundled and created languages with the share
  translated; `languageChoices` lists the closed list minus the created ones; the
  fields need `TEXTS`.
- [x] AC-7: the backoffice Idiomas section lists the languages, creates one with
  `Nuevo idioma` and edits fallback and status, showing the refused reasons; the menu
  shows it to operators with `TEXTS`.

## Open questions

- None.

## Implementation checklist

- [x] Backend: closed list, `language:<tag>` setting, service, client and admin API,
  schemas exported
- [x] Web: backoffice Idiomas section (list, dialogs), menu entry
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Backend (`app_config`): `LANGUAGE_CHOICES`, `LanguageStatus`, `LanguageProblem`,
  `LanguageData`, `LanguageRefused` in `schemas.py`; the service gains `languages`,
  `admin_languages`, `language_choices`, `add_language`, `edit_language`; `texts` and
  `catalogue_texts` take the created languages (`created_languages`,
  `editable_languages`, `text_key_data`); `declared` accepts `language:<tag>` and text
  overrides of the closed list; `texts_version` counts the languages too. The bundled
  names come from the bundled `language.name` values. Client `languages` and the
  `Texts.fallback`/`fallbackOverrides` fields; admin `languages`, `languageChoices`,
  `addLanguage`, `editLanguage`. Both schemas exported.
- Web: `src/backoffice/languages/` (`Languages`, `LanguageDialog`, `language-text.ts`,
  `operations.ts`), route `(shell)/languages`, menu entry `Idiomas` (permission
  `TEXTS`).
- One test of this ticket changed while green: the Spanish row is found by its tag,
  since "Español (Argentina)" is also the Portuguese fallback.

