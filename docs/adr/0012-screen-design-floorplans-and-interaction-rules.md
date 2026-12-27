---
id: "0012"
title: "Screen design: fixed floorplans and numbered interaction rules from professional standards, in the three clients"
status: accepted
date: 2026-11-28
supersedes: null
superseded_by: null
---

# 0012. Screen design: fixed floorplans and numbered interaction rules from professional standards, in the three clients

## Context

- The product has screens on Android, iOS and web (ADR 0004) and a web backoffice
  (ADR 0007). Most of the screens are still to be designed: sign-in and profile (E06),
  contacts (E08), the radar (E09), groups and the weekly match (E11, E12) and the rest.
- Coding agents design screens from what they saw most: amateur code. In iTuc the
  developer corrected the same mistakes more than once (two forms or two lists sharing a
  page, a list under other content, records typed inline, several save buttons) and
  wrote the corrections down afterwards (iTuc ADR 0015 and ADR 0019). This project
  copied those corrections with the iTuc components (ADR 0010) and wrote them for the
  backoffice only (ADR 0007 sections 9 and 10).
- What the developer wants, in their words: "ten en cuenta los escritos profesionales,
  estándares profesionales al momento de diseñar las ventanas y/o interfaces y deja de
  lado el amateurismo". These problems were solved by enterprise software from the
  1980s on, and every decade since has added to the standards (references below).
- No tool checks interface design the way a linter checks code, so the rules must be
  written, short and numbered, and some of them checked by tests and by structure.
- Each platform has its own guidelines (Material 3, Apple Human Interface Guidelines,
  WAI-ARIA Authoring Practices for the web), and users expect each app to feel native.

## Decision

```mermaid
flowchart TB
    R[Requirement: Screens section] --> S[Screen sheet: floorplan, primary action, parts, save model, states]
    S -->|approved with the requirement| C[Screen built on its floorplan component]
    C --> T[Screen tests: structural rules]
    C --> A[architecture-reviewer: rules checklist at epic close]
    M[A mistake found by the developer] --> N[New numbered rule in this ADR]
    N --> S
```

### 1. Order of authority

When designing a screen, in this order:

1. The rules of this ADR (structure and behaviour, the same in the three clients).
2. The platform's own guidelines for how it looks and moves: Material 3 on Android,
   Apple Human Interface Guidelines on iOS, WAI-ARIA Authoring Practices and the web
   platform guidance (section 8) on the web.
3. The tokens of ADR 0008 for every colour, size, radius, font and spacing.

*Why*: structure is a product decision that must not differ per platform; look and
navigation idioms must feel native on each one.

### 2. Every screen is one of five floorplans

| Floorplan | What it is | Example |
|---|---|---|
| `ListScreen` | A set of records that grows: search or filter, rows, one create action | Contacts, groups, backoffice operators |
| `DetailScreen` | One object: its data read-only, its actions, related parts in tabs | A player, a match |
| `FormScreen` | One form: create or edit one object or one set of values | Edit profile, a setting |
| `WizardScreen` | One task in ordered steps, finished with one verb | Create a group, first sign-in |
| `OverviewScreen` | A summary of several things, each one linking to its own screen | Home, match day |

- Each floorplan is a component with the same name in the three clients: Android
  `ui/screen/`, iOS `UI/Screen/`, web `src/components/screen/`. Each is built by the
  first requirement that needs it, from the platform's standard parts (top app bar,
  navigation bar, header).
- A floorplan fixes where the title, the back action, the primary action, the
  secondary actions and the content go (section 3). A screen fills it; it does not
  place those things itself.
- The backoffice shell and `DataList` (ADR 0007 sections 9 and 10, ADR 0010) are the
  backoffice form of `ListScreen` and of rule R-SCREEN-1; existing backoffice screens
  stay as they are.

*Why*: when the structure comes from the component, the right layout is the default and
every screen of a kind behaves the same.

### 3. Where actions go, per platform

| Place | Android (Material 3) | iOS (HIG) | Web |
|---|---|---|---|
| Create in a `ListScreen` | Floating action button | `+` in the navigation bar, trailing | List action at the right of the toolbar |
| Save in a `FormScreen` | Top app bar: close at the leading side, `Guardar` at the trailing side | Navigation bar: `Cancelar` leading, `Guardar` trailing | Footer at the end of the form: `Cancelar` at the left edge and the primary `Guardar` at the right edge; sticky when the form is longer than the screen |
| Edit in a `DetailScreen` | Top app bar action | `Editar` in the navigation bar, trailing | Header, at the right |
| Secondary actions | Overflow menu of the top app bar | `...` menu in the navigation bar | Menu button in the header |
| Confirmation | `AlertDialog`: dismissive, then confirming action at the right | Alert or confirmation dialog, destructive role | `AlertDialog`: `Cancelar`, then the confirming action at the right |
| Parts of one screen | Tab row under the top app bar | Segmented control under the navigation bar | `Tabs` under the header |
| Add or edit a record of a list | Full-screen dialog or bottom sheet | Sheet | Dialog |

*Why*: each platform's users look for actions in that platform's place.

### 4. The rules

Each rule has a stable id; a removed rule keeps its id with a "removed" note. A screen
that breaks a rule says which one and why in its screen sheet (section 5), and the
developer approves it there.

**Screens**

- **R-SCREEN-1** A screen or a tab holds **one** part: one list or one form with its own
  saving. Small pieces that belong to the part may sit next to it: a status or error
  message, a short legend, a link. *(iTuc ADR 0019; IBM CUA; Windows property sheets)*
- **R-SCREEN-2** A screen with more than one part splits them into tabs (section 3); a
  list placed under other content is a tab of its own. *(iTuc ADR 0019)*
- **R-SCREEN-3** A set of records that grows is a list (`ListScreen`, `DataList` in the
  backoffice); a set of values that does not grow is a form, even when drawn as rows.
  *(iTuc ADR 0019)*
- **R-SCREEN-4** Every screen has a title that names what it shows and a predictable
  way back: system back and predictive back on Android, swipe and back button on iOS,
  the browser's back on the web. *(Material 3 navigation; HIG navigation)*
- **R-SCREEN-5** The place of the user is kept on the way back: scroll, selected tab,
  filters, sort. On the web they live in the URL, so a reload or a shared link keeps
  them. *(Nielsen, user control and freedom)*

**Forms**

- **R-FORM-1** One form has one `Guardar` and one `Cancelar`. Each tab with a form has
  its own; leaving a tab or the screen with unsaved changes asks to discard or keep
  editing. *(Windows UX guidelines, property sheets; Material 3 full-screen dialogs)*
- **R-FORM-2** A form uses one saving model: explicit (`Guardar`) or immediate (each
  control applies on change, like a switch in system settings), never both in the same
  form. *(Material 3 switches; Apple HIG toggles)*
- **R-FORM-3** Buttons say the verb of what they do (`Guardar`, `Crear partido`,
  `Quitar jugador`), never `OK` or `Aceptar`. *(Windows Vista UX guidelines, commit
  buttons; Apple HIG alerts)*
- **R-FORM-4** Every field has a visible label above it; a placeholder is an example,
  never the label. Optional fields are marked, required ones are the default. One
  column; related fields grouped under a heading. *(Wroblewski, Web Form Design)*
- **R-FORM-5** Validation shows after the user leaves a field or on `Guardar`, never
  while typing the first time; the error sits under its field, says how to fix it, and
  on `Guardar` the focus moves to the first error. Server errors that belong to no field
  show at the top of the form. *(WCAG 2.2 3.3.1 and 3.3.3; `:user-invalid`)*
- **R-FORM-6** `Guardar` shows that it is working and cannot be pressed twice; when it
  ends, a short message confirms it (snackbar or toast) and the form stays as saved.
  *(Nielsen, visibility of system status)*
- **R-FORM-7** The values of one screen are edited the same way. A short value of the
  screen's own record (the name, the alias in Perfil) is edited in place: its pencil
  turns it into a field and itself into a save button, with the help or the error
  under the field; never one value in place and its neighbour in a dialog or sheet.
  *(developer, 2026-12-20; Nielsen, consistency and standards; inline edit in
  Atlassian Design System and Salesforce Lightning)*

**Actions**

- **R-ACTION-1** A screen has at most one primary action; the rest are secondary or in
  the overflow menu. *(Material 3; SAP Fiori; IBM Carbon)*
- **R-ACTION-2** A destructive or hard-to-undo action asks for confirmation naming the
  verb and the object (`¿Quitar a Juan del grupo?` with `Quitar`), in the destructive
  style; an action that can be undone runs at once and offers `Deshacer` instead.
  *(Nielsen, error prevention; Apple HIG)*
- **R-ACTION-3** Records of a list are added and edited in a dialog or sheet (section
  3), never in rows typed inline. *(iTuc ADR 0019)*
- **R-ACTION-4** An action the user cannot take now is hidden when it never applies to
  them, and shown disabled with the reason nearby when it applies later (a role, a
  date). *(Apple HIG; Nielsen Norman Group on disabled buttons)*
- **R-ACTION-5** A button label is short and fixed: the verb and, at most, a generic
  object (`Sumarme a su red`, `Sumarme al partido`), never data of variable length (a
  name, an alias, a date, a place). The data shows in the content above the button,
  which the label refers to. A label that still does not fit (another language, a text
  edited in the backoffice) wraps onto a second line, never overflows nor is cut. This
  holds for every invitation (network, group, match, tournament). *(developer,
  2026-12-23; Material 3 buttons, labels short and on one line; Apple HIG buttons)*

**States and feedback**

- **R-STATE-1** Every screen designs its states: loading, empty, error, offline, no
  permission and, when not built, "Próximamente". An empty state says why it is empty
  and offers the primary action; an error says what happened and offers to retry.
  *(Material 3 empty states; Carbon)*
- **R-STATE-2** Feedback within 0.1 s for any touch or click; a progress indicator from
  1 s; for waits over 10 s, progress with a way to cancel. *(Nielsen, response times)*
- **R-STATE-3** Each message goes where it belongs: a field error under its field, a
  form error at the top of the form, the result of an action as a snackbar or toast;
  success never opens a dialog. *(Material 3 snackbars; HIG alerts)*

**Access and touch**

- **R-A11Y-1** WCAG 2.2 AA in the three clients: text contrast (checked by the theme
  editor, ADR 0008), visible focus, every control with an accessible name (icon-only
  buttons too), reading order equal to the visual order. *(WCAG 2.2; WAI-ARIA
  Authoring Practices)*
- **R-A11Y-2** Touch targets of at least 48 dp on Android, 44 pt on iOS and 44 CSS px
  on the web. *(Material 3; Apple HIG; WCAG 2.2 2.5.8)*
- **R-A11Y-3** Screens follow the system text size, reduced motion and dark setting.
  *(Material 3; Apple HIG Dynamic Type; ADR 0008)*

### 5. The screen sheet in every requirement

The *Screens* section of a requirement (`requirements/_template.md`) gives, per screen:

| Field | Example |
|---|---|
| Floorplan | `FormScreen` |
| Primary action | `Guardar` |
| Parts and tabs | One form; or tabs `Datos` (form) and `Jugadores` (list) |
| Saving model | Explicit |
| States | Loading, error, no permission |
| Rule exceptions | None; or `R-xxx-n`: why |

The developer approves the screen sheet with the requirement, before any test is
written. *Why*: the design is agreed before code, as every other part of the work.

### 6. A mistake becomes a rule

When the developer finds a design mistake that no rule covers, the fix of that ticket
adds a numbered rule to section 4, with its source (a standard, or "developer,
date" when it is a decision of this product). *Why*: corrections stay written, as iTuc's
did, instead of living only in copied code.

### 7. Platform first

Each client builds with its platform's own components before writing one: Material 3
for Compose on Android, the standard SwiftUI controls on iOS, native HTML elements and
the Base UI primitives of ADR 0010 on the web. A custom control is written only when
the platform's one cannot carry the design, and keeps its accessibility (role, focus,
keyboard). *Why*: native parts bring accessibility, platform behaviour and updates for
free.

### 8. The web follows Baseline and the modern web guidance

- The web targets Baseline "Widely available" browsers; features that are Baseline
  "Newly available" are used as progressive enhancement behind `@supports` or a
  feature check.
- New product web UI follows the Modern Web Guidance corpus (Google Chrome, Microsoft
  Edge, Mozilla and MDN), kept in `.claude/skills/modern-web-guidance/` at a fixed
  version: one or two guides are read for the task at hand, inside the rules of this
  ADR and the tokens. Existing backoffice screens and the components copied from iTuc
  stay as they are.

*Why*: the web uses the platform's current solutions instead of the legacy patterns
most code shows, with a browser target that is written down.

### 9. How it is enforced

- **Skill `interface-design`**: loaded before writing a screen sheet or any screen; it
  points to this ADR's rules and the floorplan table.
- **Floorplan components**: a screen file of a feature uses one floorplan component;
  checked by Konsist on Android, by a rule checker in `scripts/` on iOS and the web.
- **Screen tests**: a shared helper per client asserts R-SCREEN-1 (at most one form or
  one list per screen or tab) and R-ACTION-1 (at most one primary action) on each new
  screen's test.
- **Requirement review**: a requirement with UI and no screen sheet, or with a rule
  exception without its reason, is not approved.
- **`architecture-reviewer`** at each epic close: the rules of section 4 over the
  epic's screens.

## Consequences

Good:

- Screens are designed against written professional standards, the same on the three
  clients, and the developer reviews a short screen sheet instead of finding the
  mistake in the built screen.
- A new screen of a known kind is a floorplan filled in, which costs fewer tokens and
  less review.
- Corrections accumulate as rules and survive changes of components or projects.

Bad:

- Every requirement with UI carries a screen sheet to write and approve.
- Five floorplan components to build in three clients, each the first time it is
  needed.
- Some rules (R-STATE-2, R-A11Y-1) are checked only partly by tests; the rest relies on
  the review.
- A screen that fits none of the five floorplans needs a rule exception or a new
  floorplan in this ADR.

## References

- IBM Common User Access (CUA), 1987: window types and fixed places for actions.
- Apple Human Interface Guidelines, 1987 to today.
- Ben Shneiderman, the eight golden rules of interface design, 1986.
- The Windows Interface Guidelines for Software Design, 1995; Windows Vista User
  Experience Guidelines, 2007 (property sheets, commit buttons, dialogs).
- Jakob Nielsen, ten usability heuristics, 1994; response time limits, 1993.
- Alan Cooper, About Face, 1995.
- Steve Krug, Don't Make Me Think, 2000.
- Jenifer Tidwell, Designing Interfaces, 2005.
- Luke Wroblewski, Web Form Design, 2008; Mobile First, 2011.
- SAP Fiori design guidelines, 2013: floorplans (list report, object page, wizard,
  overview page).
- Material Design, 2014; Material 3, 2021.
- IBM Carbon Design System, 2017.
- WCAG 2.2, 2023; WAI-ARIA Authoring Practices Guide.
- Baseline, W3C WebDX Community Group (`web-features`).
- Modern Web Guidance (Google Chrome, Microsoft Edge, Mozilla, MDN), 2026.
- iTuc ADR 0015 (admin data list) and ADR 0019 (admin lists alone in a tab).

## Alternatives considered

- **Rules carried by copied components**: copying a project whose components already
  embody the corrections. It worked for the backoffice, but the rules stay implicit,
  cover only the copied screens and do not reach Android and iOS.
- **One external design system applied whole**: one company's system on the three
  clients. It gives a complete rule set, but imposes one platform's look on the others.
- **Free design per screen, reviewed when built**: no sheet and no floorplans. Cheaper
  per requirement, but mistakes are found after the work and repeat.
