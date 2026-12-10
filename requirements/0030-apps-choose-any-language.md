---
id: "0030"
title: The apps follow the system language and the user may choose any active language
status: done
kind: feature
projects: [workspace, web, android, ios]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-09
depends_on: ["0028"]
epic: E04
tag: v0.4.7
---

# 0030 - The apps follow the system language and the user may choose any active language

## Goal

A player sees the app in their device's language when the app offers it, and may
change it from Perfil, on Android, iOS and web alike, to any language the backoffice
made active.

## Scope

**In scope**

- **Default language**: the device's (or browser's) preferred languages, in order,
  matched against the offered languages (`languages` query, else the bundled ones): an
  exact tag first, then the same primary language (`pt-PT` matches `pt-BR` when only
  that one is offered); else `en`.
- **Choice in the app**: Perfil shows the field **Idioma** on the three clients, a
  select with the option **Idioma del sistema** first and then every offered language,
  each named in itself. Choosing a language keeps it on the device (Android DataStore
  through `core` preferences, iOS `UserDefaults` through `core` preferences, web the
  cookie `language`); **Idioma del sistema** forgets the choice and the default applies
  again. The whole app changes at once, without restarting.
- A chosen language that is no longer offered (inactive) shows its fallback; one that
  no longer exists gives the default.
- **Resolution of a created language**, in the three text layers: override in the
  language → override in its fallback → bundled value of its fallback (ADR 0011
  section 4). Dates and numbers use the language's tag.
- The Android per-app language setting and the iOS per-app language in Settings keep
  working: they change the device language the app sees, which **Idioma del sistema**
  follows.
- New plain key:

  | Key | es-AR | en | Where |
  |---|---|---|---|
  | `language.system` | Idioma del sistema | System language | `catalogue:LanguagePicker` |

- `sync_contracts.py --check` proves that the bundled font files (Android and iOS
  `inter.ttf`, web Inter `latin` and `latin-ext`) cover Latin-1 Supplement and Latin
  Extended-A (ADR 0011 section 10), now that a created language may use them.

**Out of scope**

- Keeping the choice in the user's profile on the server (E06, with accounts).

## Behaviour

```mermaid
flowchart TD
    A[App starts] --> B{choice kept?}
    B -- yes --> C{still offered?}
    C -- yes --> L[that language]
    C -- inactive --> F[its fallback]
    C -- unknown --> D
    B -- no --> D[device languages matched against offered]
    D --> L
```

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Android, iOS and web, Perfil | The section's `ComingSoon` and one field | None | One form with one field, `Idioma` | Immediate (R-FORM-2) | "Próximamente" for the rest of the profile; offline: only the bundled languages | None |

- Android: an exposed dropdown menu (Material 3); iOS: a `Picker` with menu style; web:
  the `NativeSelect` of 0026.

## Data model

No change.

## API

No change (0028).

## Acceptance criteria

- [x] AC-1: `texts/base.json` holds `language.system`; the font check passes for the
  bundled fonts and refuses a font without `ç`, `ã`, `ß` or `ő`.
- [x] AC-2: the default language matches the device languages against the offered
  ones: `pt-BR` → `pt-BR`; `pt-PT` → `pt-BR` when only `pt-BR` is offered; `fr` with no
  French → the next device language, else `en` (each client).
- [x] AC-3: a created language resolves override → fallback override → fallback
  bundled (each client).
- [x] AC-4: `LanguagePicker` on the three clients shows `Idioma del sistema` and the
  offered languages; choosing one keeps it and redraws the app in it; choosing
  `Idioma del sistema` forgets it.
- [x] AC-5: a kept choice that is inactive shows its fallback; an unknown one gives the
  default.
- [x] AC-6: Perfil shows the field on Android and iOS, with screenshots in white and
  dark; the web field adds the system option.

## Open questions

- None.

## Implementation checklist

- [x] Workspace: key `language.system`, font check
- [x] Web, Android, iOS: languages query, default matching, kept choice, fallback
  resolution, `LanguagePicker` on Perfil
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Workspace: `texts/base.json` key `language.system`; `scripts/fonts.py` reads the
  `cmap` of the Android and iOS Inter and reports any missing Latin-1 Supplement or
  Latin Extended-A character (the soft hyphen and the deprecated `ŉ` excepted), and a
  web subset missing next to the other; `sync_contracts.py --check` adds these problems.
  Fonts that are not there are left to the build, so a workspace without clients checks.
- The bundled Inter lacked Latin Extended-A: it was rebuilt from the Inter 4.1 release
  (variable, `opsz` fixed at 14, subset to the old characters plus both ranges), keeping
  the old font's family names, vertical metrics, `gasp` and `prep`, so every older
  screenshot on Android and iOS stays the same.
- Web: `languageOf(header, offered)`, `requestLanguageChoice` (kept cookie, an inactive
  language's fallback through `texts`, else Accept-Language), `getLanguages` and
  `offeredLanguages` (`"use cache"`, bundled without a backend), `chooseLanguage("")`
  forgets the cookie; `TextLayer` takes `fallback`, `fallbackOverrides`, `languages` and
  `chosen`; the date picker's calendar uses the bundled base language.
- Android: `OfferedLanguage`, `matchLanguage`, `appLanguageOf`, `LanguageChoiceState`
  and `LocalLanguageChoice` in `ui/text`; `LanguagePicker` (Material 3 exposed dropdown)
  in `ui`; `LanguageViewModel`, `DataStoreLanguageChoice`, `ApolloLanguagesRepository`
  in `features/appconfig`; Perfil draws the field.
- iOS: the same names in `UI` and `FeaturesAppConfig`, `LanguagePicker` with a menu
  `Picker` and its catalogue entry, `AppShell(initialRoute:)`, `MainApp` switches the
  texts view model when the language changes.
- The `Texts` operation of the mobile clients asks `fallback` and `fallbackOverrides`
  only for a created language (`@include(if: $created)`).
- Tests changed with the user's permission: `ComponentCatalogueTests.swift` (iOS, 0015)
  lists `LanguagePicker`; `e2e/choose-app-language.spec.ts` (web, 0026) expects the
  empty value "Idioma del sistema" with no choice, and its two captures were recorded
  again. The iOS test of this ticket marks `doc` `nonisolated` to compile.
