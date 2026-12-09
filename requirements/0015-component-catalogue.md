---
id: "0015"
title: Component catalogue in the three clients
status: done
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-11-21
approved: 2026-11-21
done: 2026-11-22
depends_on: ["0003", "0004", "0005", "0006", "0011", "0012"]
epic: E03
tag: v0.3.1
---

# 0015 - Component catalogue in the three clients

## Goal

Every UI component and screen of the app has one catalogue entry that draws it in its
states, in white and in dark. On web the entries are a backoffice section, where the
developer sees every piece together with its rules and where, in later tickets, the
theme editor previews a theme; on Android and iOS the entries are the IDE previews. In
the three clients the entries are the screenshot tests, so the catalogue never falls
behind the code and a near-duplicate is seen next to the existing component (ADR 0008
section 9).

## Scope

**In scope**

- One catalogue per client (ADR 0008 section 9):
  - **web**: a backoffice section **Catálogo**, for the permission `CATALOGUE`, held by
    the super admin and the operators;
  - **android**: the `@Preview` functions, seen in the Android Studio preview panel;
  - **ios**: one `CatalogueEntry` (a `PreviewProvider` with its name and states) per
    component and screen, seen in the Xcode canvas and listed in the registry of a
    package target `Catalogue` that the app does not import.
- Entries for what exists today:

An entry is named after the component it renders, the same name in the three clients:

| Entry | Kind | States shown | Clients |
|---|---|---|---|
| `Button` | component | enabled, disabled (web: the variants the app uses, from `components/ui/button`) | android, ios, web |
| `Message` | component | each tone | android, ios, web |
| `ComingSoon` | component | with a section title | android, ios, web |
| `Navigation` | component | the sections and the bell, one section selected | android, ios, web |
| `AppShell` | screen | Home ("Inicio", connected) and without connection | android, ios, web |
| `ConnectionError` | screen | the error with "Reintentar" | android, ios, web |
| `UpdateScreen` | screen | the update screen (iOS: with and without the store URL) | android, ios, web |
| `SignInScreen` | screen | "Próximamente" | android, ios, web |

- To give the three clients the same components:
  - web: the shell of `src/app/(shell)/layout.tsx` becomes the component `AppShell` in
    `src/components/`; the error drawn by `ConnectionGate` becomes the stateless
    `ConnectionError`, and `ConnectionGate` keeps the health query; the sign-in page
    draws a new `SignInScreen` in `src/features/accounts/`;
  - ios: `AppShell` moves from the `App` target to a package target `Shell`, which the
    app imports.

- Web: each entry shows the component's **doc block** (TSDoc), generated from the source
  by `scripts/sync_contracts.py` into `web/src/generated/` (a `generated` entry of
  `workflow.json`, `"edit": "deny"`). Android Studio and Xcode show the KDoc and DocC of
  the component next to its preview.
- **Screenshot tests over the catalogue entries**, in white and dark: Roborazzi
  (android), swift-snapshot-testing (ios), Playwright screenshots (web).
- **The catalogue check**: `sync_contracts.py --check` (the workspace check `contracts`,
  run on every turn) fails naming each UI component or screen without an entry.
- A screen whose content reads its view model or the network inside is split into a
  stateful wrapper and a stateless content that takes its state as parameters (state
  hoisting); the entry renders the content with sample data.
- Backend: the permission `CATALOGUE`, held by the super admin and the operator role;
  admin schema exported.
- The E01 screenshot tests (`AndroidSkeletonTest` AC-6, the `IOSSkeletonTests`
  snapshots, the `web-skeleton.spec.ts` screenshots) stay as they are; the epic's
  closing ticket removes the ones the catalogue repeats, each one with the user's
  permission.
- ADR 0008 section 9: Android and iOS entries are the IDE previews.
- `docs/agent/codebase-map.md`, skills `theming` and `reuse-components`: where the
  catalogue is and how an entry is added.

**Out of scope**

- Seasonal themes applied to the entries (T3, T4) and the home miniature of the themes
  list (T4).
- Texts as keys and the pseudo-locale pass (E04); the entries use today's Spanish
  literals.
- Backoffice components (`web/src/backoffice/`) and the primitives only the backoffice
  uses: the catalogue draws the app's components (ADR 0008 section 8). A primitive gets
  its entry in the ticket that first uses it in the app.
- Any visual change to existing components.

## Behaviour

```mermaid
flowchart LR
    SRC[component or screen source] --> ENTRY[catalogue entry: real component in its states]
    SRC -->|sync_contracts| DOCS[web: generated doc blocks]
    DOCS --> SECTION[web: backoffice section Catálogo]
    ENTRY --> SECTION
    ENTRY --> IDE[android and ios: IDE previews]
    ENTRY --> SHOT[screenshot tests in white and dark]
    SRC -->|sync_contracts check| CHECK{every component has an entry}
```

### What an entry is

- An entry names the component it renders (the name shared by the three clients, skill
  `reuse-components`), its kind (component or screen) and its states. It renders the
  **real** component, imported from where the screens import it.
- An entry is drawn once per theme, white and dark.

### Where the entries live

| Client | Entries | Seen in |
|---|---|---|
| web | one file per entry in `src/catalogue/entries/`, listed in `src/catalogue/index.ts` | backoffice section `catalogue` |
| android | the `@Preview` functions in the component's or screen's file, one per state, named `<Component><State>Preview`, each annotated for white and for dark | Android Studio preview panel |
| ios | one `<Component>Entry: CatalogueEntry` in the component's or screen's file (the protocol in `UI`: a `PreviewProvider` with the component's name and its states), listed in `Catalogue.entries` of the target `Catalogue` | Xcode canvas |

The iOS entries compile only in debug (`#if DEBUG`), and the app does not import
`Catalogue`.

### Web: entries in their own frame

Each entry is drawn in an `iframe`, as Storybook draws each story apart from its
manager. The frame has its own window, so a screen is drawn at phone width with the
breakpoints of a phone; its own `body`, so the portals of dialogs and popovers stay in
the entry's theme; and its own theme, so white and dark are drawn side by side while the
backoffice keeps its fixed theme (ADR 0007, ADR 0010) and stays readable whatever theme
it previews. The frame loads `/<BACKOFFICE_PATH>/catalogue/<entry>/frame?theme=white|dark`
with the app's tokens and styles (not the `.backoffice` binding) and forces the theme
given, whatever the device setting. The frame needs the backoffice session like any
backoffice page. `tokens.css` adds the white and dark values under `[data-theme="white"]`
and `[data-theme="dark"]`, besides the device-setting rule it has today. The fixed
backoffice theme moves from `src/app/backoffice/layout.tsx` to the layouts of
`(shell)` and `sign-in`, so the frame route is outside it.

### The check

`sync_contracts.py --check` lists, per client, the UI components and screens and the
entries, and fails with one line per missing entry (`android: ComingSoon has no catalogue
entry`):

| Client | Components and screens | Entries |
|---|---|---|
| web | exported components (capitalised functions) of `src/components/*.tsx` and `src/features/**/*.tsx`; the components of `src/components/ui/` only when a file outside `src/backoffice/` and `src/app/backoffice/` imports them | `component` of each file in `src/catalogue/entries/` |
| android | public `@Composable` functions with a capitalised name in `ui/` (not `ui/theme/`), `features/` and `AppShell.kt` | `@Preview` functions named `<Component><State>Preview` |
| ios | public `View` types in `Packages/UI/` (not `Theme/`), `Packages/Features*/` and `Packages/Shell/` | `<Component>Entry` types listed in `Catalogue.entries` |

Left out: a private helper of a component's own file; the stateful wrappers, which read
a view model or the network and draw a component that has its entry (Android
`*Destination`, web `*Gate`); the web route files (`page.tsx`, `layout.tsx`), which
draw components that have their entries.

### Screenshot tests

- One screenshot per entry state and theme, taken from the entry, on the device size the
  E01 screenshots use (Android Robolectric default, iPhone 13, a phone viewport for the
  web frame page).
- Android: Roborazzi over the `@Preview` functions (ComposablePreviewScanner). iOS: one
  test iterates `Catalogue.entries`. Web: one Playwright test iterates the entries'
  frame pages. A new entry gets its screenshot with no new test code.

## Screens

**Web, backoffice section Catálogo** (menu entry "Catálogo", permission `CATALOGUE`):

- **Data**: a list of entries on the left (grouped "Componentes", "Pantallas", each group
  in alphabetical order); the chosen entry on the right with its name, its doc block and
  its states in white and in dark, side by side on a wide screen and one under the other
  on a narrow one. The chosen entry is in the URL (`/catalogue/<entry>`), so a link
  opens it.
- **Loading**: the frame shows the backoffice's loading state until the entry is drawn.
- **Empty**: not reachable (the check fails while a component has no entry).
- **Error**: an unknown entry in the URL shows "No existe esa entrada del catálogo" and
  the list.
- **Without a session**: its URL and its frame pages answer as every backoffice page
  does (ADR 0007).

Android and iOS add no screen.

## Data model

No tables.

## API

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL (admin) | `/<BACKOFFICE_PATH>/graphql` | backoffice session | `me` | `permissions` now may include `CATALOGUE` |

## Configuration

None.

## Acceptance criteria

- [ ] AC-1: Each client has one entry for each component and screen of the scope table,
  each one rendering the real component in the states listed.
- [ ] AC-2: Web: each entry shows its component's doc block, generated from the source;
  after changing a doc block and running `sync_contracts.py`, the entry shows the new
  text.
- [ ] AC-3: Each entry is drawn in white and in dark, whatever the device setting.
- [ ] AC-4: `sync_contracts.py --check` fails naming the client and the component when a
  component or screen has no entry, and passes when every one has it.
- [ ] AC-5: Screenshot tests exist for every entry state in white and in dark on
  Android, iOS and web, and a new entry gets its screenshot with no new test code.
- [ ] AC-6: Web: the backoffice section Catálogo is shown to the super admin and to an
  operator; without a backoffice session, its URL and its frame pages answer as every
  backoffice page does.
- [ ] AC-7: Web: an entry's URL opens that entry; an unknown entry shows its message
  with the list.
- [ ] AC-8: Web: an entry's frame draws the app's tokens, not the backoffice ones.
- [ ] AC-9: Backend: `CATALOGUE` is a permission of the super admin and of the operator
  role; the admin schema is exported with it. The test of 0010 that expected no
  permission for the operator role expects `CATALOGUE` (changed with the user's
  permission).
- [ ] AC-10: The screens and the app behave as before: the stateless contents of the
  split screens render the same as the screenshots of E01.

## Open questions

- None.

## Implementation checklist

- [x] Backend: `Permission.CATALOGUE` for both roles, admin schema exported
- [x] Workspace: web doc blocks generated, the catalogue check, `[data-theme]` in `tokens.css`, `workflow.json` generated entry
- [x] Web: `src/catalogue/`, backoffice section and frame page
- [x] Android: `@Preview` per entry state and theme, Roborazzi over the previews
- [x] iOS: `CatalogueEntry` in `UI`, `<Component>Entry` per component, targets `Shell` and `Catalogue`, snapshot test over `Catalogue.entries`
- [x] Web: `AppShell`, `ConnectionError` and `SignInScreen` extracted; backoffice theme moved to the `(shell)` and `sign-in` layouts
- [x] Split screens into stateful wrapper and stateless content where needed
- [x] ADR 0008 section 9 updated
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] `docs/agent/codebase-map.md`, skills `theming` and `reuse-components` updated
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Backend: `Permission.CATALOGUE`, held by both roles; admin schema exported.
- Workspace: the catalogue rules live in `scripts/catalogue.py`, called by
  `sync_contracts.py` (docs output, and the check under `--check`); the docs file is
  generated when `web/src/components/` exists.
- Web: entries in `src/catalogue/entries/`, registry `src/catalogue/index.ts`; section
  `src/backoffice/catalogue/Catalogue.tsx`, frame `CatalogueFrame.tsx`; routes
  `backoffice/(shell)/catalogue/`, `backoffice/(shell)/catalogue/[entry]/` and
  `backoffice/catalogue/[entry]/frame/`. The backoffice theme moved to
  `src/backoffice/theme.module.css`, used by the `(shell)` and `sign-in` layouts; the
  app's sections moved into `AppShell`.
- Android: multipreview `@ThemePreviews` and `PreviewTheme` in `ui/theme/ThemePreviews.kt`.
  ComposablePreviewScanner is 0.9.3 (0.10 is binary-incompatible with Roborazzi 1.79.0).
- iOS: `CatalogueEntry` requirements are `nonisolated` and each state builds its view on
  the main actor; the registry returns `CatalogueListing` values, because reading
  static members through `any CatalogueEntry.Type` crashes the Swift 6.4.2 compiler.
- Button gained a disabled state on Android and iOS (`enabled`), drawn at half
  opacity like the web's shadcn button; the token tree has no opacity type.
