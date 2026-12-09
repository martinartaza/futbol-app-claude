---
id: "0011"
title: Web components from iTuc
status: done
kind: direct-change
projects: [web]
created: 2026-11-19
approved: 2026-11-20
done: 2026-11-20
depends_on: ["0004", "0010"]
epic: E02
tag: v0.2.2
---

# 0011 - Web components from iTuc

## Goal

The web moves to the stack of iTuc (shadcn/ui on Base UI and Tailwind 4, ADR 0010), so
the backoffice pieces iTuc already built and tested (`DataList`, dialogs, tabs, login
provider settings) come over with minimal change in the next tickets. What exists today
is rebuilt from the iTuc pieces and keeps working the same.

## Scope

**In scope**

- Install and configure, as in iTuc's `frontend/`:
  - `tailwindcss` 4 with `@tailwindcss/postcss`, `tw-animate-css`, `shadcn`,
    `@base-ui/react`, `lucide-react`, `class-variance-authority`, `cn`
    (`cn` in `src/lib/utils.ts`);
  - `components.json` (`base-nova` style, aliases to `src/components/ui/`);
  - iTuc's ESLint rule `no-literal-style` in `tools/eslint-plugin-local.mjs`.
- Tokens (ADR 0010 section 4):
  - `scripts/sync_contracts.py` also generates `web/src/generated/tailwind-theme.css`
    (`@theme inline` entries for every colour, radius, font and shadow token), a
    `generated` entry in `workflow.json`;
  - `web/src/styles/theme.css`: the shadcn names over our roles, and under
    `.backoffice` over the `backoffice.*` tokens;
  - `globals.css` imports Tailwind and removes its default palette, fonts, radii and
    shadows, as iTuc's `globals.css`;
  - the roles the shadcn names need, added to `design-tokens/base.json` in white and
    dark (and to the `backoffice` group).
- Primitives copied from iTuc `components/ui/` into `web/src/components/ui/`:
  `button`, `input`, `label`, `dialog`, `table`, `tabs`, `native-select`, `switch`,
  `checkbox`, `textarea`, with iTuc's `dialog.test.tsx`.
- What exists, rebuilt from those pieces:

| Today | Becomes |
|---|---|
| `src/ui/Button` | iTuc `button` |
| `src/ui/Message`, `src/ui/ComingSoon` | the same components, with Tailwind utilities (iTuc `layout/coming-soon`) |
| `src/ui/Navigation`, `src/ui/BellIcon` | the same components with Tailwind utilities; the bell from `lucide-react` |
| `src/features/health/ConnectionGate` | the same component with Tailwind utilities |
| `src/backoffice/ui/Button`, `TextField` | iTuc `button`, `input`, `label` |
| `src/backoffice/ui/Message` | iTuc's message pattern (`p role="alert"`) |
| `src/backoffice/ui/SideMenu` | iTuc `admin-sidebar`, fed by our `SECTIONS` |
| `src/backoffice/shell/BackofficeShell` | iTuc `admin-shell` layout, with our session loading and sign-out |
| `src/backoffice/auth/SignInForm`, `shell/Home` | iTuc `input`, `label`, `button` |

  `src/ui/` and `src/backoffice/ui/` are removed once empty; the ESLint boundaries and
  the `reuse_guard` of `workflow.json` move to `src/components/ui/` and
  `src/backoffice/`.
- Every `.module.css` is removed, except where a utility cannot express it.
- Playwright reference screenshots generated again (white and dark).

**Out of scope**

- New behaviour: routes, data, session handling, texts and roles stay as requirements
  0004 and 0010 define them.
- `DataList`, `list-pager`, `confirm-remove-dialog` (0012); `login-providers-settings`,
  `copy-button` (0013).
- Android and iOS.

## Behaviour

Nothing changes for the user except the look: the same pages, texts, buttons and
links, now drawn with the iTuc components. The app pages keep their white and dark
themes from the tokens; the backoffice keeps its fixed theme.

## Screens

The existing ones: app shell, sign-in, update, "Próximamente" pages; backoffice
sign-in, shell, home, "Próximamente", "No tenés acceso a esta sección". Same states as
in 0004 and 0010.

## Data model

None.

## API

None.

## Where the rule lives

Not applicable.

## Configuration

None new.

## Acceptance criteria

- [x] AC-1: the unit and e2e tests of 0004 and 0010 (`tests/web-skeleton.test.tsx`,
  `tests/backoffice-access.test.tsx`, `e2e/web-skeleton.spec.ts`,
  `e2e/backoffice-access.spec.ts`) pass without changes, except the reference
  screenshots, generated again and reviewed by the user.
- [x] AC-2: iTuc's `dialog.test.tsx` passes in `web/`.
- [x] AC-3: `bg-yellow-500` (default palette) and `bg-[#c9a040]` (arbitrary value) fail
  the build or the lint; only token utilities compile.
- [x] AC-4: `sync_contracts.py --check` covers `tailwind-theme.css`; changing a token in
  `base.json` changes its utility.
- [x] AC-5: the backoffice under `.backoffice` keeps its fixed colours in white and dark
  (body background `rgb(244, 245, 247)`, as the 0010 e2e checks).
- [x] AC-6: no `src/ui/` or `src/backoffice/ui/` left; every copied file's TSDoc says
  `From iTuc <path>`.
- [x] AC-7: lint, Stylelint, typecheck and `next build` pass.

## Open questions

- None. Decided with the user (2026-11-20): only the look changes; the visible "Cerrar
  sesión" button and the sign-in page of 0010 stay (iTuc's `admin-user-menu` and
  `login-dialog` are not brought in this ticket).

## Implementation checklist

- [x] Dependencies and `components.json`
- [x] `sync_contracts.py`, `workflow.json` generated entry, `base.json` roles
- [x] `theme.css`, `globals.css`, `cn`
- [x] iTuc primitives copied with their test
- [x] App and backoffice components rebuilt; old folders removed
- [x] ESLint `no-literal-style`, boundaries and `reuse_guard` moved
- [x] Screenshots generated again and reviewed
- [x] Lint, types, build and the tests of 0004 and 0010 green

## Implementation notes

- Files: 68 of web (21 new, 26 changed, 21 removed), 1 of android and 1 of ios (generated
  tokens) and 1 test file (plus 12 reference screenshots generated again);
  workspace: `design-tokens/base.json` (primitives `color.neutral.200` and `700`, roles
  `outline` and `corner-radius`, the `backoffice` group rebuilt with the shadcn names),
  `scripts/sync_contracts.py` (generates `web/src/generated/tailwind-theme.css`; the
  `backoffice` group goes only to the web), `workflow.json` (generated entry and
  `reuse_guard` globs). The native generated tokens (`Tokens.kt`, `Tokens.swift`) gain the
  new primitives and roles and lose nothing they use.
- Web: `src/components/ui/` holds the ten iTuc primitives; `src/components/` the app's
  `ComingSoon`, `Message` and `Navigation` with Tailwind utilities over their component
  tokens; the bell comes from `lucide-react`. The backoffice sidebar
  (`src/backoffice/shell/BackofficeSidebar.tsx`) is iTuc's `AdminSidebar` and
  `AdminNavLink` without groups (no section has children yet); the shell follows
  `admin-shell`'s layout. The backoffice's short texts are paragraphs with the shadcn
  utilities, as in iTuc, instead of a `Message` component.
- `src/app/backoffice/layout.module.css` is the one CSS module left: it re-binds the
  shadcn names to the `backoffice.*` tokens on the body.
- Unit and e2e tests of 0004 and 0010 passed unchanged; the macOS reference screenshots
  were generated again. The Linux screenshots of 0004 were not regenerated here.
- `docker-compose.yml` runs `pnpm install --frozen-lockfile` on start (asked by the user,
  2026-11-20): the named `node_modules` volume follows the lockfile after `up --build`.
- The three backoffice shell pages export `instant = false` (Next's instant-navigation
  check cannot render them behind the shell's request-time layout); operators and
  settings became server components to export it.
- Agreed with the user (2026-11-20): only the look changes; iTuc's user menu and sign-in
  dialog stay out.
