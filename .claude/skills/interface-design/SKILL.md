---
name: interface-design
description: Professional screen design for the three clients (android/, ios/, web/, backoffice included) - the five floorplans, where actions go per platform and the numbered interaction rules of ADR 0012. Load BEFORE writing the Screens section of a requirement, designing or building any screen, dialog or form, or reviewing one. Rules come from professional standards (CUA, Windows and Apple guidelines, Nielsen, Fiori, Material 3, WCAG), never from what amateur code usually does.
---

# Interface design

Decision and sources: `docs/adr/0012-screen-design-floorplans-and-interaction-rules.md`.
Read its sections 2 to 4 before designing; this skill is the checklist.

## Before a screen exists: the screen sheet

Every requirement with UI has, per screen, in its *Screens* section:

| Field | What to write |
|---|---|
| Floorplan | `ListScreen`, `DetailScreen`, `FormScreen`, `WizardScreen` or `OverviewScreen` |
| Primary action | One verb, or none |
| Parts and tabs | One part; or the tabs and what each holds (one form or one list) |
| Saving model | Explicit (`Guardar`) or immediate |
| States | Loading, empty, error, offline, no permission, "Próximamente": which apply and what each says |
| Rule exceptions | None; or `R-xxx-n` and why |

The developer approves it with the requirement. A screen is never built without it.

## Checklist (ADR 0012 section 4)

- **One part per screen or tab**; more parts go into tabs; a list never sits under
  other content (R-SCREEN-1, 2).
- Growing set of records = list; fixed set of values = form (R-SCREEN-3).
- Title and predictable back; place kept on the way back, in the URL on the web
  (R-SCREEN-4, 5).
- **One `Guardar` and one `Cancelar` per form**; leaving with unsaved changes asks
  (R-FORM-1). One saving model per form (R-FORM-2).
- Buttons say their verb, never `OK` or `Aceptar` (R-FORM-3).
- Visible label above each field, optional fields marked, one column (R-FORM-4).
- Validation after leaving the field or on `Guardar`; error under the field; focus to
  the first error (R-FORM-5). `Guardar` shows progress, cannot be pressed twice,
  confirms with a snackbar or toast (R-FORM-6). The values of one screen are edited the same way;
  a short value of the screen's own record is edited in place with its pencil (R-FORM-7).
- **At most one primary action** (R-ACTION-1). Destructive actions confirm naming verb
  and object, or run with `Deshacer` (R-ACTION-2). Add and edit records in a dialog or
  sheet, never inline (R-ACTION-3). Hidden when never allowed, disabled with the
  reason when allowed later (R-ACTION-4). Button labels short and fixed, never with a
  name, alias, date or place: `Sumarme a su red`, `Sumarme al partido`; the data goes in
  the content above, and a label that does not fit wraps, never cut (R-ACTION-5, every
  invitation).
- Every state designed (R-STATE-1); feedback in 0.1 s, progress from 1 s, cancel over
  10 s (R-STATE-2); each message in its place, success never in a dialog (R-STATE-3).
- WCAG 2.2 AA, accessible names, visible focus (R-A11Y-1); targets 48 dp / 44 pt /
  44 CSS px (R-A11Y-2); system text size, reduced motion, dark (R-A11Y-3).

## Where actions go

The table of ADR 0012 section 3 (Android Material 3, iOS HIG, web). The floorplan
component places them; a screen never places its title, back or primary action itself.

## Building

- Use the floorplan component (Android `ui/screen/`, iOS `UI/Screen/`, web
  `src/components/screen/`); if it does not exist yet, the requirement that first needs
  it builds it in the three clients (skill `reuse-components`).
- Platform components first (ADR 0012 section 7): Material 3 in Compose, standard
  SwiftUI controls, native HTML and Base UI on the web (skill `modern-web-guidance`
  for new product web UI).
- Existing backoffice screens (ADR 0007 sections 9 and 10) are already this design;
  they are not reworked.

## When the developer finds a mistake

If no rule covers it, the ticket's fix adds a numbered rule to ADR 0012 section 4 (next
free id of its group, source "developer, date" or the standard) and a line here.
