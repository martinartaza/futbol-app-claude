---
id: "0008"
title: "Dynamic themes: white and dark in code, seasonal themes edited in the backoffice"
status: accepted
date: 2026-11-04
supersedes: null
superseded_by: null
---

# 0008. Dynamic themes: white and dark in code, seasonal themes edited in the backoffice

## Context

- The product will have seasonal themes (Christmas, Halloween, New Year, end of season,
  Copa América, events...) switched without a store release (epic E03).
- The developer wants themes built from the first screen: every new component is added
  to the themes in its own ticket and checked on Android, iOS and web, so the product is
  themable by construction instead of retrofitted.
- Seasonal themes must be created and edited entirely from the backoffice, without code.
- Seasonal themes add decorations the everyday look does not have (a badge in the corner
  of an avatar, a background illustration).
- A seasonal theme also changes the favicon and the app icon. Web may change its
  favicon at any moment; Android and iOS can only switch among icons bundled in the
  build (Android `activity-alias`, iOS alternate app icons), so a new icon needs a store
  release.
- ADR 0004 section 5 generates the design tokens of each client from one source in
  `design-tokens/`. Generated constants cannot change at run time.
- Old and new app versions coexist (ADR 0003): a theme published today must not break
  an app built before a token existed.
- Android and iOS have no CSS: the theme format must generate CSS, Compose and SwiftUI.
- The backoffice keeps a fixed theme (ADR 0007).

## Decision

```mermaid
flowchart LR
    BASE["design-tokens/base.json: white and dark"] -->|sync_contracts| GEN[typed tokens and white and dark values in each client]
    BASE -->|publish contract| AC[app_config]
    BO[Backoffice theme editor] -->|seasonal themes| AC
    REL[Backoffice releases] -->|icon per theme| AC
    AC -->|activeTheme query| APP[Client theme layer]
    AC -->|release script| ICONS[icons bundled in the build]
    GEN --> APP
    ICONS --> APP
```

This refines ADR 0004 section 5: tokens are still generated from `design-tokens/`, but
what is generated is the contract (names and types) and the white and dark values, not
constants.

### 1. One token contract, organised as a tree of components

`design-tokens/base.json` follows the W3C Design Tokens Community Group format: tokens
are grouped by component (`home`, `home.title`, `tab`, `tab.label`, `avatar`...), each
with a type (colour, dimension, font weight, font family from the bundled set, asset)
and a value for **white** and for **dark**. Shared primitives and semantic roles
(`surface`, `on-surface`, `team.red`) sit above the component tokens, which reference
them. `scripts/sync_contracts.py` generates, in each client, typed accessors for every
token (a missing token does not compile) and the white and dark values bundled in the
app: CSS custom properties on web (also a Tailwind theme, ADR 0010), a Compose theme
on Android, a SwiftUI theme on iOS.
*Why*: one tree describes every element of every platform, and the compiler finds a
component that uses a token that does not exist.

### 2. White and dark live in code; the apps follow the system setting

White and dark are the two themes in the repository, bundled in the apps, and the apps
choose one according to the device's light or dark setting. *Why*: they are the
everyday look, reviewed and tested with every ticket.

### 3. Decoration slots

A component may declare decoration slots in the contract (`avatar.corner-badge`,
`home.background-image`): asset tokens that are empty in white and dark, so nothing is
drawn. The ticket that creates a component decides which slots it supports and draws
them when a value is present. *Why*: seasonal themes decorate components that, in
everyday use, have no decoration, without new code.

### 4. Seasonal themes are data, edited in the backoffice

- A seasonal theme is a set of overrides stored in `app_config` over a **base**, chosen
  when it is created:
  - **white**: everyone sees the theme over white, whatever the device setting, and
    each token gets one value;
  - **dark**: the same over dark.

  Every token the theme does not set keeps the base's value. A seasonal theme never
  inherits from another seasonal theme: one level of inheritance.
- A new seasonal theme may be a **duplicate** of another one: a copy of its base and
  overrides that is edited apart from then on.
- The backoffice **themes list** is a `DataList` (ADR 0007) whose first column draws the
  home screen's catalogue entry (section 9), scaled down, with the theme applied.
- The backoffice theme editor lives in the **component catalogue** (section 9) and edits
  **token by token**: a theme selector; the entries listed on the left, with the palette
  and the semantic roles first and the components after; each entry drawn in two frames,
  the theme with its draft and the base it inherits from; under them the entry's tokens
  with a control per type (colour picker or reference, number, font weight, font family,
  image for assets and decoration slots). Each entry declares its token groups, so a
  component added by a ticket appears with no change to the editor. Every token can be
  overridden except the backoffice's own (section 8).
- The backend publishes no client-specific shapes: it receives the token contract from
  `sync_contracts.py`, resolves references (an override of `primary` reaches every token
  that writes `{primary}`) and answers the clients literal values.
- Before publishing, the editor checks every text and background pair against WCAG AA
  contrast and refuses a theme that fails; the preview is the component catalogue
  (section 9) with the theme applied.
- A theme is activated for testers first, then for everyone, between a start and an end
  date.

*Why*: seasons are created without code or releases, and the checks replace the code
review and tests a data change does not get. A season changes a few semantic roles and
slots, so the base carries everything else.

### 5. The apps apply the active theme at run time

- Clients query `activeTheme` (id, version, base, overrides) from the client schema.
- The theme layer starts with the cached seasonal theme, or none, over the bundled white
  or dark; applies the server's theme when it arrives; and re-reads it when the app
  returns to the foreground or a live signal says it changed (ADR 0006). A theme with
  base white or dark is drawn over that base whatever the device setting.
- An override for a token the client does not know (added after its build) is ignored;
  a missing override keeps the bundled value. *Why*: any app version works with any
  theme, in the spirit of ADR 0003.

### 6. Assets, fonts and favicon

Asset tokens and decoration slots hold image references stored and served as ADR 0009
decides. Fonts are not downloaded: a theme chooses among the font families bundled in
the apps. The favicon is the asset token `app.favicon`, empty in white and dark (the
favicon of the web build is shown); a seasonal theme that sets it changes the web
favicon at once. *Why*: seasonal images without releases, and no run-time font loading
on native platforms.

### 7. Every UI ticket covers white and dark

A ticket that adds or changes a component adds its tokens (and decoration slots, if any)
to `base.json` in white and dark, adds its catalogue entry (section 9), and is done only
when it works on Android, iOS and web in both (six checks): the web phase checks the
web in both, the mobile phase Android and iOS (ADR 0004 section 6). Screenshot tests per theme
back the manual checks, taken from the catalogue entries: Roborazzi (Android),
swift-snapshot-testing (iOS) and Playwright screenshots (web). Seasonal themes are
covered by the editor's contrast check and preview, not by ticket tests.
*Why*: the themes grow with the product, one component at a time.

### 8. The backoffice is outside dynamic themes

The backoffice uses its own fixed token set (ADR 0007 section 7) and never reads
`activeTheme`. The component catalogue it shows (section 9) draws the app's components,
not the backoffice's.

### 9. Component catalogue

- Each client has one catalogue: one entry per UI component, and one per screen, that
  renders the **real** component, imported from where the screens import it, in its
  states. Web: a backoffice section that draws each entry in its own frame with the
  app's theme, also the theme editor's preview. Android: the `@Preview` functions, seen
  in the Android Studio preview panel. iOS: one `PreviewProvider` per component, seen in
  the Xcode canvas and listed in one registry.
- The component's doc block holds the rules a developer follows when using it (skill
  `comment-style`), so the rules live with the code: the web entry shows it, generated
  from the source; Android Studio and Xcode show it next to the preview.
- The screenshot tests of section 7 run over the catalogue entries, in white and dark.
- A check fails when a UI component has no entry.

*Why*: one entry is the catalogue, the theme preview and the screenshot test, so it
never falls behind the code; and every component shows up next to the existing ones,
where a near-duplicate is seen (skill `reuse-components`).

### 10. App icon and store releases

```mermaid
erDiagram
    THEME ||--o{ RELEASE_ICON : "is given an icon in"
    RELEASE ||--o{ RELEASE_ICON : "lists"
    ICON ||--o{ RELEASE_ICON : "is used in"
```

- An **app icon** is an image of the backoffice's library (ADR 0009), square and at
  least 1024 px, and a background colour; one icon serves both platforms. Its files are
  derived from the image's master: on Android the adaptive icon (the image scaled to the
  safe zone as foreground, the colour as background, the foreground's silhouette as
  monochrome), on iOS one opaque 1024 px PNG with the image over the colour. An icon
  can be used in many releases.
- A **release** is a store version (`1.2.0`, ADR 0004 section 6) stored in
  `app_config`. It lists the seasonal themes and gives each one, optionally, one icon.
  A new release starts with the icons of the previous one.
- Each platform of a release is `draft` until the developer marks it `uploaded` to its
  store. Once either platform is marked, the release's icons are locked, so both
  stores get the same icons for the same version.
- A theme knows nothing about releases; its dates alone decide when it is active. The
  theme page shows, read-only, the releases that carry its icon.
- The release script (ADR 0004 section 6) reads the release from the backend the build
  talks to (theme ids belong to one backend) and generates, in each client, the icon
  resources and a map from theme id to icon: on Android one `activity-alias` per icon
  in the manifest; on iOS one alternate app icon per icon in the asset catalogue.
- When the active theme is in its build's map, the app switches to its icon; when no
  theme of its map is active, it goes back to the usual icon. A theme created after the
  build is not in the map and leaves the usual icon. The app reads the theme in force,
  so the icon changes the first time the app is opened during the theme. Android
  switches the alias when the app goes to the background, and a scheduled job goes back
  at the theme's end date; some launchers then drop the home-screen shortcut, which is
  accepted. iOS switches with `setAlternateIconName` while the app is in the
  foreground, and the system shows its notice each time, with no user setting.

*Why*: the developer, who builds and uploads the binary, decides what each release
carries; the build carries its own map, so the `uploaded` mark only locks and informs,
and nothing breaks if it is late; themes stay pure data, with no dependency on
releases.

### 11. How it is enforced

- Generated token code, icon resources and icon maps in each client with
  `"edit": "deny"` in `workflow.json`.
- A check in `sync_contracts.py`: `base.json` is valid, every token has a white and a
  dark value, every text token has a contrasting background pair.
- The catalogue check of each client: every UI component has an entry.
- Backend tests: a seasonal theme with an unknown token, a wrong type, failing contrast
  or a value for white or dark that its base does not take is rejected; an uploaded
  platform of a release cannot be changed.
- Screenshot tests per catalogue entry in white and dark in each client.
- Lint rules of the skill `theming` (no literal values).
- `architecture-reviewer`: a component with a literal value; a component token without
  its white or dark value; a decoration slot drawn when empty; a UI component without
  its catalogue entry; a UI ticket without screenshots in white and dark.

## Consequences

Good:

- Seasonal themes are created and go live from the backoffice, without store releases.
- The theme editor and the catalogue grow by themselves with each component.
- Old app versions keep working with new seasonal themes.
- A season reaches the home screen through the app icon, with the release the developer
  chooses.

Bad:

- Every UI ticket costs more: tokens in white and dark, decoration slots decided up
  front, a catalogue entry, screenshots in both.
- Screenshot baselines must be updated when a design changes on purpose.
- A seasonal theme can only use bundled fonts and the decoration slots components
  declare.
- A seasonal theme is data: a poor choice the contrast check cannot see (an ugly
  colour) reaches users unless the preview and the tester stage catch it.
- A seasonal theme with base white or dark overrides the user's light or dark setting
  while it is active.
- A new app icon reaches users only with a store release, and only those who update.
- On iOS the user sees the system notice when the season starts and when it ends, and
  the icon goes back only when the app is opened after the end date. On some Android
  launchers switching the alias removes the home-screen shortcut.

## Alternatives considered

- **A stylesheet language as the source (CSS)**: natural on web, but Android and iOS
  cannot read it.
- **Seasonal themes authored only in the repository**: reviewed and tested, but every
  season needs a developer and a deploy.
- **Generated constants and one release per theme**: every season waits for store
  review and old versions never see it.
- **Themes as complete token sets without a base**: every theme repeats every value,
  and a token added later breaks every existing theme.
- **A palette generated from a seed colour**: quick, but the result looks generic; it
  suits a first-theme wizard, not a season edited on purpose.
- **Chains of themes inheriting from themes**: hard to tell where a value comes from.
- **A minimum app version on the theme, or icon availability reported by the apps**:
  ties the theme to releases, or leaves the decision to telemetry instead of the
  developer who uploads the build.
- **Hand-written component documentation**: falls behind the code.

## References

- W3C Design Tokens Community Group, Design Tokens Format Module (groups, types,
  aliases).
- Material Design 3: reference, system and component tokens.
- Style Dictionary (Amazon): generating tokens for several platforms.
- W3C, Web Content Accessibility Guidelines 2.x, contrast level AA.
- Pete Hodgson, "Feature Toggles" (martinfowler.com, 2017): release toggles and staged
  rollout.
- Martin Fowler, "TolerantReader" (bliki, 2011): unknown tokens ignored by old apps.
- The CSS cascade (W3C): a theme as overrides over a base.
- Android themes and styles (`parent`); WordPress child themes: one theme inheriting
  from another. Shopify themes, "Duplicate": a theme copied from another.
- Decoration slots: no formal name; akin to slots in UI component models (Web
  Components `<slot>`, Vue slots).
- Component-Driven Development (Tom Coleman, Chromatic, around 2017) and Storybook: one
  story per component, stories as screenshot tests, each story drawn in its own iframe
  apart from the manager; Roborazzi with ComposablePreviewScanner (Sergio Sastre):
  screenshot tests generated from Compose previews.
- Storybook, "Controls" addon: a component's properties edited under it and drawn at
  once; the catalogue as theme editor.
- Apple, alternate app icons (`setAlternateIconName`, iOS 10.3); Android
  `activity-alias` with `PackageManager.setComponentEnabledSetting`.
- Release manifest per store version and immutable releases (Semantic Versioning 2.0.0,
  "once a versioned package has been released, the contents of that version MUST NOT be
  modified"). Seasonal app icons chosen per release in a backoffice: no formal name.
