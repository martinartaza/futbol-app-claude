---
id: "0026"
title: The user chooses the app's language
status: done
kind: feature
projects: [workspace, backend, web, android, ios]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-08
depends_on: ["0025"]
epic: E04
tag: v0.4.3
---

# 0026 - The user chooses the app's language

## Goal

A player whose device or browser is in one language can use the app in the other one,
Spanish (Argentina) or English, and the app keeps that choice.

## Scope

**In scope**

- Web: a field **Idioma** in the Profile section, a native select with the bundled
  languages, each named in its own language (`Español (Argentina)`, `English`). Choosing
  one applies it at once: the server keeps it in a cookie `language` for a year, and
  the whole app is drawn again in that language (`<html lang>`, texts, overrides,
  `DateTimePicker`).
- Web: the app's language is the cookie's when it names a bundled language, else the
  browser's `Accept-Language` (0024), else `en`.
- Android and iOS: the user chooses the app's language with the system's per-app
  language setting (Android 13 and above: Settings, Apps, MatchFulbito, Language; iOS:
  Settings, MatchFulbito, Language), declared since 0024 (`locales_config.xml`,
  `CFBundleLocalizations`). The apps follow it.
- New plain keys:

  | Key | es-AR | en | Where |
  |---|---|---|---|
  | `language.label` | Idioma | Language | `catalogue:LanguagePicker` |
  | `language.name` | Español (Argentina) | English | `catalogue:LanguagePicker` |

  `language.name` is the name of a language in itself: each option of the select draws
  it in its own language, whatever the app's language.

**Out of scope**

- Keeping the choice in the profile on the server and sending it at sign-in (accounts,
  E05).
- An in-app control on Android and iOS (the system setting is the platform's place).
- More languages (E16).

## Behaviour

```mermaid
sequenceDiagram
    participant U as Player
    participant P as LanguagePicker
    participant S as Next.js server
    U->>P: chooses English
    P->>S: chooseLanguage("en") server action
    S->>S: cookie language=en, one year
    S-->>P: the route drawn again
    P-->>U: the app in English, html lang en
```

- A cookie with a language that is not bundled is ignored.
- The text layer takes the new language and its overrides when the route is drawn
  again.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Web, Profile | The section's `ComingSoon` and one field | None | One form with one field, `Idioma` | Immediate (R-FORM-2) | "Próximamente" for the rest of the profile | None: the "Próximamente" message is a status next to the form (R-SCREEN-1) |

## Data model

No change.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| Next.js server action | `chooseLanguage(language)` | None | a bundled language | sets the cookie; anything else is refused |

## Where the rule lives

`web/src/core/texts`: the language of a request (`requestLanguage`) and the server
action that keeps the choice.

## Configuration

None.

## Acceptance criteria

- [x] AC-1: `texts/base.json` holds `language.label` and `language.name` (plain, edited
  on `LanguagePicker`).
- [x] AC-2: the language of a request is the cookie's when it is bundled, else the
  `Accept-Language`'s, else `en`; an unknown cookie value is ignored.
- [x] AC-3: `LanguagePicker` shows the label `Idioma` above a select with
  `Español (Argentina)` and `English`, the app's language selected; choosing one calls
  `chooseLanguage` with it.
- [x] AC-4: `chooseLanguage` keeps a bundled language in the cookie `language` (one
  year, path `/`, `SameSite=Lax`) and refuses any other value.
- [x] AC-5: in the browser, choosing English on Profile draws the navigation in English
  with `<html lang="en">`, and a reload keeps it; choosing Español (Argentina) brings
  Spanish back.
- [x] AC-6: the catalogue has the entry `LanguagePicker`, with screenshots in white and
  dark (taken by the catalogue's own test, 0015); the Profile page shows the field.

## Open questions

- None.

## Implementation checklist

- [x] Workspace: the two keys in `texts/base.json`
- [x] Web: `requestLanguage` reads the cookie, `chooseLanguage` server action,
  `LanguagePicker` with its catalogue entry, Profile page, the text layer follows a new
  language
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Workspace: `language.label` and `language.name` in `texts/base.json`; tokens
  `language-picker` (label colour, gap, block padding) in `design-tokens/base.json`.
  The generated files of the backend, Android and iOS change with them; no hand-written
  code there.
- Web: `src/core/texts/language-cookie.ts` (name and age), `actions.ts` (server action
  `chooseLanguage`), `requestLanguage` reads the cookie first in `get-texts.ts` (apart
  from the headers, so a missing cookie store still reads `Accept-Language`);
  `TextsProvider` starts again when the server gives a new language;
  `src/components/LanguagePicker.tsx` (shared `Label` and `NativeSelect`, centred,
  `max-w-sm`); the Profile page draws it under its `ComingSoon`.
- Catalogue: entries `LanguagePicker`, `Label` and `NativeSelect` (the rule of 0015
  lists every primitive the app imports), with their screenshots.
- Older tests changed with the user's permission: the entry lists of
  `web/tests/component-catalogue.test.tsx` and `web/tests/theme-editor.test.tsx`.
- Only Mac (`darwin`) screenshots were recorded; the Linux ones come with the epic's
  closing ticket.
