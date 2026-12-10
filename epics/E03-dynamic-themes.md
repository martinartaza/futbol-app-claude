---
id: E03
title: Dynamic themes
status: done
version: v0.3
origin: Bootstrap session, 2026-11-03; theme editor, component catalogue and app icons, 2026-11-21
adrs: ["0004", "0008", "0009"]
requirements: ["0015", "0016", "0017", "0018", "0019", "0020", "0021", "0022", "0023"]
depends_on: [E01, E02]
---

# E03 - Dynamic themes

## What is wanted

Two everyday themes in code, **white** and **dark**, that the apps pick from the
device's setting; and seasonal themes (Christmas, Halloween, New Year, end of season,
Copa América, events...) created and edited entirely from the backoffice and applied
without a store release. A seasonal theme also changes the favicon at once and, from
the next store release on, the app icon on Android and iOS.

"Si hacemos todo el sistema y después queremos crear la parte dinámica en todos lados,
sería demasiado grande; es lo mismo que pretender hacer todo el sistema y después
iPhone."

"La idea es poder crear un theme de manera dinámica, elegir hasta el ícono de la
aplicación y luego, cuando se considere, subir la versión de Android y publicarla con
el nuevo ícono incluido."

## Why

Seasonal themes keep the app alive, and building the theme structure from the first
screen keeps every component themable by construction. A seasonal app icon carries the
season outside the app, on the home screen.

## What is already decided

- ADR 0008: a token contract organised as a tree of components (W3C Design Tokens
  format), white and dark values in `design-tokens/base.json`, generated for CSS,
  Compose and SwiftUI.
- First ticket: the basic home screen in white and dark on Android, iOS and web, with a
  background-image decoration slot that white and dark leave empty.
- From then on, **every new component is added to the contract** with its white and
  dark values (and its decoration slots, if any) in the same ticket, and is checked in
  both themes on the three platforms (6 checks) before moving on. Screenshot tests back
  the manual checks.
- **Component catalogue**: every UI component has one catalogue entry that renders the
  real component, in each client. The same entry is the component's screenshot test in
  white and dark, the theme editor's preview, and the page where the component's rules
  (its doc block) are read. A check fails when a component has no entry, so every new
  component shows up next to the existing ones and a duplicate is seen.
- **Themes list** in the backoffice (`DataList`), with a miniature of the home screen
  drawn with each theme.
- **Base of a seasonal theme**: white (everyone sees it light) or dark (everyone sees it
  dark), whatever the device setting. One level of
  inheritance: a seasonal theme never inherits from another seasonal theme.
- **Duplicate**: a new seasonal theme may start as a copy of another one (Christmas 2027
  from Christmas 2026).
- Seasonal themes are overrides edited **token by token** in the backoffice component
  catalogue: a theme selector, each entry drawn with the theme and with its base side by
  side, and the entry's tokens under them (palette and roles first, then the
  components); every token except the backoffice's can be overridden; decoration slots
  (corner badges, thumbnails, backgrounds) that the everyday themes leave empty.
- Contrast check (WCAG AA), preview, and activation between a start and an end date.
  The stage for testers first arrives with users, in E06.
- The apps re-read the active theme when they return to the foreground; the live
  signal of ADR 0006 arrives with E09.
- **This epic builds the `images` module** (ADR 0009): storage on the server disk,
  signed uploads, the worker's variants and the static server. It is the first epic
  that needs images; E06 reuses it for profile photos.
- Fonts come from the set bundled in the apps.
- The backoffice does not use dynamic themes.
- Decorative images are images of the backoffice's library (ADR 0009); a decoration slot
  lists only the images that meet its requirements.
- **Favicon**: an asset token of the contract (`app.favicon`), empty in white and dark;
  a seasonal theme sets it and web shows it at once.
- **App icon on Android and iOS**: chosen per **store release** in the backoffice.
  A release (`1.2.0`) lists the seasonal themes and gives each one icon for both
  platforms: one square image and a background colour, from which the Android and iOS
  files are derived. A new release starts with the icons of the previous one. Each
  platform of a release is marked uploaded by the developer; once one is, the
  release's icons are locked. The release script bundles the
  release's icons in the build; an app changes its icon while a theme its build knows
  is active, and goes back to the usual one when it ends. A theme shows, read-only, the
  releases that carry its icon.
- On iOS the system shows its notice each time the icon changes; the app changes it by
  itself, with no user setting.
- **Store versions**: one version name for both platforms (`1.2.0`) and one shared
  build counter (Android `versionCode`, iOS Build), written by the release script
  (ADR 0004 section 6).

## Tickets

1. **T1 Component catalogue**: the catalogue in the three clients with entries for what
   exists (home, `ComingSoon`, tabs), screenshot tests taken from it, and the check that
   every UI component has an entry.
2. **T2 Images module** (ADR 0009).
3. **T3 Seasonal themes**: storage in `app_config` with their base, validations,
   `activeTheme`, and the theme layer of the three clients with its cache.
4. **T4 DateTimePicker**: one component in the three clients (date, time or both, the
   platform's picker, time zone, bounds), first used in the Temas dialog.
5. **T5 Theme editor**: token-by-token editor in the backoffice catalogue (theme and
   base side by side, draft, contrast check) and the overrides applied in the clients.
6. **T6 Themes list**: the list's miniature of the home screen and Duplicate.
7. **T7 Decorations**: the `home.background-image` slot and the `app.favicon` token.
8. **T8 App icons** (0022): store releases in the backoffice, one icon per theme and
   release for both platforms, lock on upload, `scripts/release.py`, Android `activity-alias` and iOS alternate icons.
9. **T9 Close** (skill `close-epic`).

## Open questions

- None yet.

## Impact on the architecture

ADR 0008; ADR 0004 section 6 (release script); `design-tokens/base.json`; the theme
layer and the component catalogue of the three clients; module `app_config` stores
seasonal themes and releases and serves the active theme; app icons chosen among the
images (ADR 0009); the backoffice sections Themes and Releases.
