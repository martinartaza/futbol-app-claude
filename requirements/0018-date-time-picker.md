---
id: "0018"
title: DateTimePicker component in the three clients
status: done
kind: feature
projects: [android, ios, web, workspace]
created: 2026-11-25
approved: 2026-11-26
done: 2026-11-27
depends_on: ["0015", "0017"]
epic: E03
tag: v0.3.4
---

# 0018 - DateTimePicker component in the three clients

## Goal

People choose dates and times in many places of the product: when a seasonal theme
starts and ends today, and later when a match is played or a tournament runs. One
`DateTimePicker` component, with the same name and the same options in Android, iOS
and web, lets them choose a date, a time or both with the picker each platform's users
already know, in their language and their time zone. Its first use replaces the
browser's date-time field in the backoffice **Temas** dialog.

## Scope

**In scope**

- The `DateTimePicker` component in the generic UI layer of each client (Android `ui/`,
  iOS `UI`, web `src/components/ui/`), with the options of "Options" below.
- The platform's own picker inside it: Material 3 `DatePicker` and `TimePicker` in
  dialogs on Android; SwiftUI `DatePicker` on iOS; on web the shadcn `Calendar` (React
  DayPicker) in a `Popover` with a time field, following ADR 0010 (iTuc has no date
  picker, so it comes from shadcn, on Base UI and Tailwind 4 like the other
  primitives).
- Component tokens `date-time-picker.*` in `design-tokens/base.json`, in white and dark,
  over the existing roles; the backoffice draws it with its fixed theme (ADR 0007).
- One catalogue entry `DateTimePicker` per client (requirement 0015), with its states,
  in white and dark, and its screenshot tests.
- The backoffice **Temas** dialog (requirement 0017) uses it for Desde and Hasta, in
  date-and-time mode, in Argentina's time zone, with Hasta's minimum at Desde.

**Out of scope**

- Date ranges in one control (two pickers are used, as in Temas), recurring dates and
  calendars with marked days.
- Uses in the app's own screens: each later ticket that needs a date or a time uses
  this component.
- Text keys and the language choice: the texts layer and the language the user picks
  arrive with the texts epic (ADR 0011). Until then the component formats with the
  platform's locale for `es-AR`, and the few texts it owns are `es-AR`.

## Behaviour

### Options

The same options in the three clients; each platform writes them in its own style
(Kotlin parameters, Swift initializer arguments, React props).

| Option | Values | Default |
|---|---|---|
| `mode` | `date`, `time`, `dateTime` | `dateTime` |
| `value` | empty, or a day (`date`), a time of day (`time`) or a moment (`dateTime`) | empty |
| `onChange` | called with the new value | required |
| `label` | the field's label, read by screen readers too | required |
| `placeholder` | the text while it is empty | per mode: "Elegí una fecha", "Elegí una hora", "Elegí fecha y hora" |
| `timeZone` | an IANA zone (`America/Argentina/Buenos_Aires`) in which the moment is shown and chosen | the device's (the browser's on web) |
| `min`, `max` | optional bounds of the same kind as the value, included | none |
| `error` | an error text shown under the field, which marks it invalid | none |
| `disabled` | whether it can be changed | false |

- **Value by mode**: `date` gives a calendar day, `time` a time of day (hours and
  minutes), `dateTime` an exact moment (an instant), read and chosen as a day and a
  time in `timeZone`. Minutes are the smallest step; seconds are always zero.
- **Shown value**: formatted by the platform for the app's language (ADR 0011 section
  4: numbers and dates by the platform). In `es-AR`: `25/10/2026`, `20:30`,
  `25/10/2026 20:30`, 24-hour clock, weeks starting on Monday.
- **Choosing**: tapping or clicking the field opens the platform's picker. In
  `dateTime` mode the date is chosen first and then the time (Android: the date dialog,
  then the time dialog; iOS: the date and time of the compact `DatePicker`; web: the
  calendar and the time field in the same popover). Closing without confirming keeps the
  previous value.
- **Bounds**: days and times outside `min` and `max` cannot be chosen; on web a typed
  time outside them is not accepted. When the bound is a moment, it is compared in
  `timeZone`.
- **Keyboard and screen readers**: the field has its label; on web the calendar moves
  with the arrow keys, Enter chooses and Escape closes, and the time is typed.

```mermaid
sequenceDiagram
    actor Person
    participant Field as DateTimePicker
    participant Picker as Platform picker
    participant Screen
    Person->>Field: tap or click
    Field->>Picker: open with value, timeZone, min and max
    Person->>Picker: choose a day, then a time
    Picker-->>Field: day and time in timeZone
    Field->>Screen: onChange(moment)
    Field-->>Person: 25/10/2026 20:30
```

## Screens

**Component** (catalogue entry `DateTimePicker`, white and dark):

- empty, with its placeholder, in each mode;
- with a value, in each mode;
- open: the date picker, and the time picker;
- with `min` and `max`: the days outside them can't be chosen;
- with an error: the field marked invalid and the text under it;
- disabled.

**Backoffice Temas dialog** (requirement 0017): Desde and Hasta are two
`DateTimePicker` in `dateTime` mode with `timeZone` `America/Argentina/Buenos_Aires`;
Hasta's `min` is Desde. The dialog keeps its messages ("Elegí fecha y hora.", "Hasta
tiene que ser posterior a Desde.") and sends the same values to the backend.

## Data model

No change.

## API

No change.

## Where the rule lives

No cross-module rule.

## Configuration

No new variables.

## Acceptance criteria

- [x] AC-1: on Android, iOS and web, `DateTimePicker` in `date`, `time` and `dateTime`
  mode shows its placeholder while empty and the chosen value formatted for `es-AR`
  (`25/10/2026`, `20:30`, `25/10/2026 20:30`).
- [x] AC-2: choosing a day and a time calls `onChange` with the value of the mode; in
  `dateTime` mode the moment is the chosen day and time in `timeZone` (20:30 on
  25/10/2026 in Argentina is `2026-10-25T23:30:00Z`); with no `timeZone` the device's
  is used. Closing without confirming changes nothing.
- [x] AC-3: days and times outside `min` and `max` cannot be chosen.
- [x] AC-4: `error` marks the field invalid and shows its text; `disabled` does not
  open the picker.
- [x] AC-5: on web the field has its label, the calendar is used with the keyboard
  (arrows, Enter, Escape) and the time can be typed.
- [x] AC-6: the catalogue entry `DateTimePicker` exists in the three clients with the
  states of "Screens", and its screenshot tests pass in white and dark.
- [x] AC-7: the backoffice Temas dialog uses `DateTimePicker` for Desde and Hasta in
  Argentina's time zone with Hasta's minimum at Desde; adding and editing a theme send
  the same values as in requirement 0017, and its screenshots are taken again.

## Open questions

- Native pickers per platform, the value formatted by the platform for the app's
  language, a `timeZone` option with the device's as default, and optional `min` and
  `max` (decided 2026-11-25).
- The web tests of 0017 that fill Desde and Hasta through the browser's field are
  changed to the new component in this ticket, with the user's permission for each
  test.

## Implementation checklist

- [x] Tokens `date-time-picker.*` in `design-tokens/base.json` and generated
- [x] Android component, catalogue entry and screenshots
- [x] iOS component, catalogue entry and snapshots
- [x] Web component (shadcn `Calendar` and `Popover`), catalogue entry and screenshots
- [x] Backoffice Temas dialog
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- **Web**: `src/components/ui/popover.tsx` and `calendar.tsx` from the shadcn CLI
  (base-nova, Base UI), which added `react-day-picker` 10 and `date-fns` 4; the day
  button gets the `ref` DayPicker focuses (missing in the shadcn copy).
  `src/components/ui/date-time-picker.tsx` holds `DateTimePicker` and
  `DateTimePickerPanel` (the calendar and the time field), which the catalogue draws
  open. The value is a string: `2026-10-25`, `20:30` or a moment with its zone's
  offset, `2026-10-25T20:30:00-03:00`. In a short window the popover opens beside the
  field instead of under it (Base UI's collision handling).
- **Backoffice**: `ThemeDialog` uses two pickers in `America/Argentina/Buenos_Aires`;
  `argentina-time.ts` exports `ARGENTINA_ZONE` and `argentinaMoment` in place of the
  browser field's helpers.
- **Android**: `ui/DateTimeValue.kt` (types, formatting with
  `DateFormat.getBestDateTimePattern`, bounds), `ui/DateTimeDialogs.kt` (Material
  `DatePickerDialog` and a time `AlertDialog` drawn in the app's language),
  `ui/DateTimePicker.kt` (the field) and `ui/DateTimePickerPreviews.kt` (the 11
  catalogue states, with `@file:Suppress("TooManyFunctions")`).
- **iOS**: `UI/DateTimeValue.swift` (types, formatting with
  `setLocalizedDateFormatFromTemplate`, bounds) and `UI/DateTimePicker.swift` (the
  field, a sheet with the graphical `DatePicker`, date and time together, or the
  wheels for a time, and `DateTimePickerEntry`).
- **Workspace**: `scripts/catalogue.py` writes the doc block of every catalogue entry's
  component, also those the app does not import yet.
- Old tests changed with the user's permission: web `component-catalogue.test.tsx`
  and iOS `ComponentCatalogueTests.swift` (the component list), web
  `seasonal-themes.test.tsx` (`fill` and the Editar prefill) and
  `seasonal-themes.spec.ts` (the add-error dialog and its screenshot).
