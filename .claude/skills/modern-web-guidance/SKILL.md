---
name: modern-web-guidance
description: Modern web platform guidance (Google Chrome, Microsoft Edge, Mozilla, MDN), vendored at a fixed version. Load when writing NEW product web UI in web/ (HTML, CSS, client-side behaviour - dialogs, popovers, forms, transitions, layout, colour, accessibility, performance), after theming, reuse-components and interface-design. Not for src/backoffice/, not for components already copied from iTuc, not for Android or iOS.
---

# Modern web guidance

Decision: ADR 0012 section 8. The web targets **Baseline "Widely available"**; Baseline
"Newly available" features are progressive enhancement behind `@supports` or a feature
check.

## Source

- Upstream: `GoogleChrome/modern-web-guidance`, commit
  `2b4aa13a72dd47cd135b06ce5abfccd92e19b24f` (2026-11), Apache-2.0 (`LICENSE`).
- `guides/` is the upstream corpus unchanged; `INDEX.md` lists each guide with what it
  covers. Never run the upstream CLI (`npx modern-web-guidance`): the guides are read
  here, at this version.
- Updating: the developer asks; the folder is replaced from a new commit and this
  section names it.

## When it applies

| Applies | Does not apply |
|---|---|
| New screens and components of the product web (`src/features/`, new `src/components/`) | `src/backoffice/` and the components copied from iTuc (ADR 0010), unless a bug or a requirement touches them, and then only that part |
| A product web bug whose fix is HTML, CSS or client behaviour | Android, iOS (they follow ADR 0012 section 7) |

## How to use it

1. Find the guides for the task in `INDEX.md` with Grep (an English capability: `dialog`,
   `entry exit`, `tabs`, `color`). Read **one or two** guides, plus the discipline guide
   of the area (`css/css.md`, `forms/forms.md`, `accessibility/accessibility.md`) only
   when the task is mainly about it. Never read the corpus whole.
2. Apply them inside the project's rules, which win on conflict:
   - ADR 0012: the floorplan and the interaction rules;
   - ADR 0010: Base UI keeps the behaviour of dialogs, popovers, menus, selects and
     tabs (focus, keyboard, ARIA); the guides shape the CSS and what is written new;
   - ADR 0008 and skill `theming`: every value is a token; no literal colours, sizes or
     durations, no arbitrary Tailwind values;
   - CLAUDE.md rule 4: no comments inside function bodies.
3. A guide's feature outside Baseline "Widely available" goes behind `@supports` or a
   feature check, with the plain behaviour as the fallback.
4. In the report of the change, one line per guide that shaped the code: its path and
   the rule applied, in Spanish. No separate section.
