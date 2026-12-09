---
id: "0032"
title: Close E04 (languages)
status: done
kind: epic-close
projects: [workspace, backend, web, android, ios]
created: 2026-12-09
approved: 2026-12-09
done: 2026-12-09
depends_on: ["0028", "0029", "0030", "0031"]
epic: E04
tag: v0.4.9
---

# 0032 - Close E04 (languages)

## Goal

Close E04 again after its reopening (requirements 0028 to 0031): full suite and
architecture review of the whole epic.

## Scope

**In scope**

- The full suite of every project (`python3 scripts/tdd.py suite`).
- One run of the `architecture-reviewer` on the whole diff of E04 (`v0.4`), from the
  first close (`v0.4.4`) on.

**Out of scope**

- New behaviour: a finding that needs it becomes a possible requirement of a later
  epic.

## Findings

Full suite: every suite passes (workspace 167, backend 395, web, android, ios). Every
row comes from the `architecture-reviewer`; nothing is must-fix.

| Id | Kind | Source | What fails or what is wrong | Proposed fix |
|---|---|---|---|---|
| F-1 | refactor | web `backoffice/languages/Languages.tsx:90` | Idiomas is a hand-built `Table`, not `DataList` (ADR 0007 sections 9 and 11, ADR 0012 section 2) | Declare it as a `DataList`: `Nuevo idioma` list action, `Editar` row action, admin `languages` through the in-memory path of `app/core/listing.py` |
| F-2 | regression | Android `LanguageViewModel.kt`, iOS `MainApp.swift` | A kept created language (pt-BR) starts against the bundled list: the device default is drawn first and its texts overwrite pt-BR's in the one-language cache (ADR 0011 section 4) | Keep the last `languages` answer in the device preferences and start from it |
| F-3 | refactor | web `backoffice/languages/language-text.ts:4` | `FALLBACKS` copies the bundled languages and their names | Take them from the admin `languages` rows with `bundled: true` |
| F-4 | regression | web `TranslatorView.tsx:84,166` | Searching, filtering or leaving drops unsaved drafts (R-FORM-1); search and filter are not in the URL (R-SCREEN-5) | Track dirty keys with `useUnsavedGuard` as the catalogue does, ask before a search or filter hides a dirty key; `q` and `sin-traducir` in the query string |
| F-5 | regression | Android `ui/LanguagePicker.kt` | The field has no accessible name: TalkBack reads only the value (R-A11Y) | `semantics { contentDescription }` with `language.label` on the field |
| F-6 | regression | web `LanguageDialog.tsx:173` | A failed `languageChoices` shows "Ya están creados todos los idiomas disponibles" (R-STATE-1) | A failed state with its message and Reintentar |
| F-7 | regression | web `LanguageDialog.tsx:~140` | Refused reasons at the end of the form; 0028's sheet says under the field (R-STATE-3) | Each problem under its field |
| F-8 | regression | web `TextsPart.tsx:172,272` | A created language's tab may mount before `languages` answers, with the fallback text as draft, which Guardar would save | Draw the tabs once both queries answered |
| F-9 | question | web `TranslatorView.tsx:144` | The title shows the tag (R-SCREEN-4) | "Textos de Português (Brasil)", from the admin `languages` |
| F-10 | question | web `TranslatorView.tsx:171` | "Ver en el catálogo" would break for a future `feature:` place | Only for `catalogue:` places |
| F-11 | question | Android and iOS `Texts.graphql` | `$created` with `@include` | Keep it: bundled answers keep their shape and older client tests stay valid; the reason is in 0030's notes |
| F-12 | question | Android `AppConfigNavigation.kt` | `AppTextLayer` decides the language and its fallback | Move it into `LanguageViewModel`, with the device locales passed in (together with F-2) |
| F-13 | question | backend `app_config/service.py:551` | `already-created` reads the cached values: a stale cache in another process could reset an active language to draft | Read the stored values for that check |

## Implementation notes

Every finding was fixed as proposed (approved 2026-12-09); one closing test file per
project: `backend/tests/test_close_e04_languages.py`,
`web/tests/close-e04-languages.test.tsx`,
`android/.../CloseE04LanguagesTest.kt`,
`ios/Packages/Tests/SkeletonTests/CloseE04LanguagesTests.swift`.

- [x] F-1: admin `languageList(query)` (`LANGUAGE_COLUMNS`, `list_languages` paginated
  in memory) and `Languages.tsx` as a `DataList`; the name opens the translator view.
  `Nuevo idioma` is hidden, not disabled, when every language exists (a `DataList`
  action has no disabled state); the message stays.
- [x] F-2: Android `LanguagesCache` (`DataStoreLanguagesCache`), iOS `LanguagesCache`
  (`UserDefaultsLanguagesCache`); each view model starts from the kept languages and
  saves every answer.
- [x] F-3: fallbacks from the admin `languages` rows with `bundled: true`
  (`use-languages.ts`); `FALLBACKS` removed.
- [x] F-4: `leave-guard.ts` (`useLeaveGuard`, shared with the catalogue's
  `useUnsavedGuard`); dirty keys stay shown; `q` and `sin-traducir` in the URL.
- [x] F-5: `contentDescription` on the Android field anchor.
- [x] F-6: a failed `languageChoices` shows its message and Reintentar.
- [x] F-7: each problem under its field (`problemField`).
- [x] F-8: a tab is created or bundled by its tag (`isBundled`), not by the
  `languages` answer; a created tab is named by its tag. This also fixed a tab named
  "English" for a created language when `languages` failed (from 0030).
- [x] F-9: "Textos de {name}" and "Referencia: {name}".
- [x] F-10: the catalogue link only for `catalogue:` places.
- [x] F-11: kept.
- [x] F-12: `LanguageState.language(preferred)`, `fallbackOf`, `shownChoice`;
  `AppTextLayer` only passes the locales.
- [x] F-13: `already-created` reads the stored values.

Older tests changed with the user's permission: four of
`web/tests/languages-from-the-backoffice.test.tsx` (0028: the list answers through
`LanguageList`; "hides Nuevo idioma"), one of `web/tests/translator-view.test.tsx`
(0031: `LanguageList`), the `client` fixture of `backend/tests/test_translator_view.py`
(0031: `sessionmaker`, an empty database whatever the order).
