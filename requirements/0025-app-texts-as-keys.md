---
id: "0025"
title: Every text of the apps as a key
status: done
kind: feature
projects: [workspace, backend, web, android, ios]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-08
depends_on: ["0024"]
epic: E04
tag: v0.4.2
---

# 0025 - Every text of the apps as a key

## Goal

Every text a player reads in the apps comes from the text contract in the app's
language, Spanish or English, and an operator changes any of them on the catalogue
entry of the component that shows it, as with `ComingSoon` in 0024.

## Scope

**In scope**

- A second key type, **plain**: a document of one paragraph with text and variables and
  no marks, drawn as a plain string (labels, buttons, titles).
- The keys of every text of the three apps today, `es-AR` and `en`, each edited on the
  catalogue entry that shows it:

  | Key | es-AR | en | Where |
  |---|---|---|---|
  | `navigation.home` | Inicio | Home | `catalogue:AppShell` |
  | `navigation.groups` | Grupos | Groups | `catalogue:AppShell` |
  | `navigation.network` | Contactos | Contacts | `catalogue:AppShell` |
  | `navigation.feed` | Novedades | News | `catalogue:AppShell` |
  | `navigation.profile` | Perfil | Profile | `catalogue:AppShell` |
  | `navigation.notifications` | Notificaciones | Notifications | `catalogue:AppShell` |
  | `connection-error.message` | No pudimos conectar con el servidor | We could not reach the server | `catalogue:ConnectionError` |
  | `connection-error.retry` | Reintentar | Try again | `catalogue:ConnectionError` |
  | `update.message` | Hay una versión nueva de la app | A new version of the app is available | `catalogue:UpdateScreen` |
  | `update.action` | Actualizar | Update | `catalogue:UpdateScreen` |
  | `sign-in.title` | Ingresar | Sign in | `catalogue:SignInScreen` |
  | `date-time-picker.title-date` | Elegí una fecha | Choose a date | `catalogue:DateTimePicker` |
  | `date-time-picker.title-time` | Elegí una hora | Choose a time | `catalogue:DateTimePicker` |
  | `date-time-picker.title-date-time` | Elegí fecha y hora | Choose a date and time | `catalogue:DateTimePicker` |
  | `date-time-picker.accept` | Aceptar | OK | `catalogue:DateTimePicker` |
  | `date-time-picker.cancel` | Cancelar | Cancel | `catalogue:DateTimePicker` |
  | `date-time-picker.time` | Hora | Time | `catalogue:DateTimePicker` |

- `DateTimePicker` formats dates and times for the app's language instead of `es-AR`.
- The Textos part edits a plain key without the Negrita, Cursiva and Enlace buttons.
- A lint rule per client refuses a literal text in the interface.

**Out of scope**

- The backoffice's own texts (operators read Spanish, ADR 0007) and the sample values
  of catalogue entries and previews.
- The app's name (store listing and display-name setting).
- The user choosing the app's language (0026).

## Behaviour

```mermaid
flowchart LR
    C["texts/base.json, plain keys"] -->|sync_contracts| A[accessors in each client]
    A --> P["plain text of the call (override, else bundled, else en)"]
    P --> UI[Navigation labels, messages, buttons, titles]
    BO[Textos part of the entry] -->|saveText| AC[app_config]
    AC -->|texts query| P
```

- A plain value is stored and sent as the same document as a rich one; the client draws
  it as one string: its text nodes and its variables, in order.
- The section titles of the shell (the `ComingSoon` title of each section, and the
  title of the notifications screen) are the navigation keys.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Catálogo, entries `AppShell`, `ConnectionError`, `UpdateScreen`, `SignInScreen`, `DateTimePicker`, part **Textos** | `DetailScreen` (existing entry page) | `Guardar` of each text | One editor per key, tabs `Español (Argentina)` and `English` | Explicit, one `Guardar` per text | As in 0024 | None |

A plain key's editor has no formatting buttons; its variables, if any, are chips.

## Data model

No change: overrides are `app_settings` rows `text:<key>:<lang>` (0024).

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL admin | `catalogueTexts(entry)` | `TEXTS` | entry | `type` may be `PLAIN` |
| GraphQL admin | `saveText(key, language, value)` | `TEXTS` | as in 0024 | a plain value with a mark or more than one paragraph is refused |

## Where the rule lives

`app_config.service.text_problems` checks a plain value.

## Configuration

None.

## Acceptance criteria

- [x] AC-1: the contract accepts the type `plain`; `sync_contracts.py --check` fails,
  naming the key, when a plain value has a mark or more than one paragraph; it passes on
  `texts/base.json`, which holds every key of the table with its `where`.
- [x] AC-2: `saveText` refuses a plain value with a mark or with two paragraphs, saying
  why; `catalogueTexts("AppShell")` returns the six navigation keys of type `PLAIN`.
- [x] AC-3: on web, Android and iOS, the shell's navigation, the section titles, the
  connection error, the update screen, the sign-in screen and the date and time picker
  show the keys' `es-AR` texts in Spanish and the `en` texts in English.
- [x] AC-4: on the three clients, an override of a plain key replaces its text.
- [x] AC-5: on the three clients, `DateTimePicker` shows a date in the app's language
  (`25/10/2026` in `es-AR`, `10/25/2026` in `en`).
- [x] AC-6: the Textos part of a plain key has no Negrita, Cursiva or Enlace button.
- [x] AC-7: a literal text in the interface is refused by the lint of each client (ESLint
  on web, detekt on Android, `lint-rules` on iOS); a key's text, the backoffice and the
  catalogue samples are accepted; the three apps pass it.
- [x] AC-8: the screenshots of the catalogue entries in `es-AR` white and dark do not
  change.

## Open questions

- None.

## Implementation checklist

- [x] Workspace: `plain` in `scripts/texts.py`, the keys in `texts/base.json`
- [x] Backend: `TextKind.PLAIN`, plain checks in `text_problems`, exported schemas
- [x] Web: plain text in the text layer, keys in the components, Textos part for plain
  keys, `DateTimePicker` language, ESLint rule
- [x] Android: plain text in the text layer, keys in the components, `DateTimePicker`
  language, detekt rule
- [x] iOS: plain text in the text layer, keys in the components, `DateTimePicker`
  language, `lint-rules` rule
- [x] Tests for every acceptance criterion (one new test file per project, plus the
  lint-rule module's)
- [x] Lint, types and the requirement's tests green
- [x] `docs/agent/codebase-map.md` updated

## Implementation notes

- Workspace: `plain` type with its checks in `scripts/texts.py`; 17 plain keys in
  `texts/base.json`; the TypeScript accessor of a key without variables takes no
  argument.
- Backend: `TextKind.PLAIN`; `text_problems` refuses a plain value with two paragraphs
  or a mark; the admin schema exported again.
- Web: `plainText` in `src/core/texts/resolve.ts`, `usePlainText` and `usePlainTexts` in
  `TextsProvider.tsx`; `AppShell` (now a client component), the shell pages,
  `ConnectionError`, `UpdateScreen`, `SignInScreen` and `DateTimePicker` read keys (the
  picker's calendar and format in the app's language); the backoffice is wrapped in an
  `es-AR` `TextsProvider`; `RichTextEditor` takes `plain` (no marks, no toolbar without
  variables); ESLint rule `local/no-literal-text` (`tools/no-literal-text.mjs`).
- Android: `plainText(call)` in `ui/text/TextLayer.kt`; the `AppShell` sections hold
  keys; `ConnectionError`, `UpdateScreen`, `SignInScreen`; `DateTimeMode.placeholder`
  is a `TextCall`, `shownText` takes the language, the dialogs read Aceptar and Cancelar
  from keys and draw Material's pickers in the app's language; detekt rule
  `NoLiteralText` (`detekt-rules`); `TooManyFunctions` no longer counts tests or the
  generated texts.
- iOS: `TextResolver.plain`; the shell's `Section` holds its key; `ConnectionError`,
  `UpdateScreen`, `SignInScreen`; `DateTimeMode.placeholder` is a `TextCall`,
  `shownText(in:language:)`, the sheet's buttons and system picker in the app's
  language; lint rule `NoLiteralText` in `LintRules`.
- Tests: one new file per runner (workspace, backend, web vitest, Android app and
  detekt rules, iOS package, lint rules and UI test). Older tests changed with the
  user's permission: the ESLint sample of `web/tests/web-skeleton.test.tsx` (`hola` to
  `{null}`), the English expectations of `web/e2e/first-text-key.spec.ts` (`Grupos` to
  `Groups`), the capture `catalogue-theme-image-control.png` re-recorded (AppShell's
  doc and the RichText entry), and the placeholder lines of `DateTimePickerTest.kt` and
  `DateTimePickerTests.swift` (they expect the mode's key).
- AC-8: checked by the screenshot verification of every client; the es-AR captures
  did not change.
