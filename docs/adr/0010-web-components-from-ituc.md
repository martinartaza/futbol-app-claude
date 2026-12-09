---
id: "0010"
title: "Web components: the iTuc catalog on shadcn/ui, Base UI and Tailwind 4, fed by the design tokens"
status: accepted
date: 2026-11-19
supersedes: null
superseded_by: null
---

# 0010. Web components: the iTuc catalog on shadcn/ui, Base UI and Tailwind 4, fed by the design tokens

## Context

- The web client was built with hand-written components and CSS modules over the
  generated token variables (ADR 0008). After E01 and requirement 0010 it holds few
  components: `src/ui/` (Button, ComingSoon, Message, Navigation, BellIcon) and
  `src/backoffice/ui/` (Button, TextField, Message, SideMenu), plus their pages.
- This project was born from iTuc (`/Users/smas/trabajo/fastapi/chatbot-ituc`), whose
  frontend runs the same stack (Next.js 16, React 19, TypeScript) on shadcn/ui, Base UI
  and Tailwind 4 (iTuc ADR 0002 §8 and §9). Its components are built and tested:
  - primitives in `frontend/src/components/ui/`: `button`, `input`, `label`,
    `textarea`, `native-select`, `checkbox`, `switch`, `dialog`, `sheet`, `table`,
    `tabs`, `chart`, `phone-input`;
  - admin pieces in `frontend/src/features/admin/components/`: `data-list/`
    (`DataList`, filter panel and chips, URL query), `list-pager`,
    `confirm-remove-dialog`, `admin-shell`, `admin-sidebar`, `admin-user-menu`,
    `login-dialog`, `login-providers-settings`, `copy-button`, and the tabbed pages.
- The backoffice of E02 needs exactly those pieces (the operators `DataList`, dialogs,
  tabs for the login providers with their callback URL to copy). Writing them again
  would repeat work already done and tested.
- The tokens stay the single source of style for the three clients (ADR 0008):
  Android and iOS have no CSS, and seasonal themes override token values at run time.

## Decision

```mermaid
flowchart LR
    BJ[design-tokens/base.json] -->|sync_contracts| TC[generated tokens.css and Tailwind theme]
    TC --> MAP[styles/theme.css: shadcn names over our tokens]
    MAP --> TW[Tailwind 4 utilities]
    IT[iTuc components] -->|copied, adapted| UI[src/components/ui]
    TW --> UI
    UI --> APP[app pages and features]
    UI --> BO[backoffice pages, under .backoffice]
```

### 1. The web uses shadcn/ui on Base UI and Tailwind 4, as iTuc

- Components are shadcn/ui (`base-nova` style, built on Base UI), copied into the
  repository and edited as our own code; icons from `lucide-react`.
- Styles are Tailwind 4 utilities. CSS modules remain only where a utility cannot
  express it (a keyframe, a `:has()` selector), and use token variables.

*Why*: the same stack as iTuc lets its components come over with minimal change, and
Base UI gives the accessibility of dialogs, selects and tabs (focus trap, Esc, keyboard,
ARIA) without writing it.

### 2. iTuc is the first source of the backoffice and the shared primitives

The order depends on where the component goes:

| Where | Order |
|---|---|
| Backoffice (`src/backoffice/`) and shared primitives (`src/components/ui/`) | iTuc, then shadcn/ui, then written |
| Product web (`src/features/`, floorplans in `src/components/screen/`) | what already exists in `src/components/ui/`, then shadcn/ui, then written following ADR 0012 and the modern web guidance (ADR 0012 section 8) |

What is already copied from iTuc and tested stays as it is: it is changed only when a
bug or a requirement touches it, and then only that part. The interaction rules that
iTuc's components embody are written in ADR 0012, so they apply to the three clients.

The iTuc order, step by step:

1. **Copy it from iTuc** (`components/ui/` or `features/admin/components/`), with its
   tests, changing only what the stack forces:
   - the data source: Apollo or the backoffice GraphQL route instead of `openapi-fetch`;
   - the token names, when ours differ;
   - shop-specific texts and helpers (`shopTime` becomes our Argentina-time helper).
   Behaviour, structure, props and Spanish texts stay as in iTuc. The TSDoc block says
   `From iTuc <path>`.
2. If iTuc does not have it, add it from shadcn/ui (`pnpm dlx shadcn@latest add <name>`).
3. Only then write it, composing the above.

*Why*: what iTuc already solved and tested is not designed again, and the product
screens, which iTuc does not have, are designed against written standards instead.

### 3. Where components live

| Path | What |
|---|---|
| `src/components/ui/` | shadcn and iTuc primitives, shared by the app and the backoffice |
| `src/backoffice/` | backoffice compositions from iTuc's `features/admin/components/` (`data-list/`, shell, sidebar, dialogs, settings forms), grouped as ADR 0007 section 7 says |
| `src/components/screen/` | the floorplan components of ADR 0012 section 2 |
| `src/features/<feature>/` | app features, using `src/components/ui/` and `src/components/screen/` |

The import boundaries of the web (ESLint `boundaries`) treat `src/components/ui/` like
`src/ui/` today: it imports no feature, no backoffice code and no `app/`.

### 4. Tokens feed Tailwind; shadcn names map onto our roles

- `scripts/sync_contracts.py` keeps generating `tokens.css` (every token as a CSS
  variable, white and dark) and also generates a Tailwind theme file with
  `@theme inline` entries for every colour, radius, font and shadow token, so
  component tokens of ADR 0008 (`home.title.color`) are utilities too.
- `src/styles/theme.css` (hand-written, the only file besides the generated ones with
  token assignments) gives the shadcn names (`background`, `foreground`, `card`,
  `popover`, `primary`, `secondary`, `muted`, `accent`, `destructive`, `border`,
  `input`, `ring`, each with its `-foreground`) values that **reference our semantic
  roles** (`--background: var(--surface)`), never literal values. Missing roles are
  added to `base.json` in white and dark.
- Tailwind's default palette, fonts, radii and shadows are removed
  (`--color-*: initial` and the rest), so only our tokens compile.
- Seasonal themes keep working: they override token variables, and every utility reads
  them.

*Why*: shadcn components need no edits to read our tokens, and ADR 0008 stays the one
source of style.

### 5. The backoffice re-binds the same names to its fixed tokens

The backoffice root carries a `backoffice` class that assigns the shadcn names to the
`backoffice.*` tokens (ADR 0007 section 7). The backoffice uses the same
`src/components/ui/` primitives and never reads the app's roles or a seasonal theme.
This replaces the separate catalog `src/backoffice/ui/` of ADR 0007 section 7.

*Why*: one set of primitives, and the backoffice still looks the same whatever theme
the app shows.

### 6. Moving what exists

One direct-change ticket in E02, before the operators ticket, moves the web to this
stack:

- `src/ui/` and its users, and the backoffice of requirement 0010 (sign-in, shell, side
  menu, home), are rebuilt from the iTuc pieces (`button`, `input`, `label`,
  `admin-shell`, `admin-sidebar`, `admin-user-menu`);
- the behaviour, texts and roles the existing tests check do not change; Playwright
  reference screenshots are generated again, in white and dark;
- `design-tokens/base.json` gains the roles the shadcn names need.

### 7. How it is enforced

- ESLint: iTuc's `no-literal-style` rule (no arbitrary colours, radii, shadows or fonts
  in Tailwind classes such as `bg-[#c9a040]` or `rounded-[7px]`, no colours in inline
  `style`; layout lengths and grid templates such as `h-[18.4px]` or
  `grid-cols-[auto_1fr]` are allowed, as iTuc's components use them), next to the existing
  `local/no-literal-design-values`; Stylelint stays for the remaining CSS files.
- `components.json` of shadcn in `web/`, pointing to `src/components/ui/`.
- Skill `reuse-components`: the order of section 2, with the iTuc paths; the reuse
  guard of `workflow.json` covers `src/components/ui/` and `src/backoffice/`.
- `architecture-reviewer`: a web component written when iTuc or shadcn had one; a copy
  of an iTuc component that changed its behaviour without a requirement saying so; a
  literal style value; a backoffice screen reading app roles.

## Consequences

Good:

- The E02 pieces (`DataList`, dialogs, tabs, login provider settings, copy button)
  come over working and tested; later backoffice sections too.
- Accessible dialogs, selects and tabs from Base UI.
- One stack and one catalog in the two projects the developer maintains.
- Seasonal themes and the fixed backoffice theme keep working through variables.

Bad:

- Three new dependencies (`tailwindcss`, `@base-ui/react`, `lucide-react`) and the
  shadcn helpers (`class-variance-authority`, `cn`), to keep up to date.
- One ticket to move what exists, with its screenshots generated again.
- Two names for some colours (the shadcn name and our role), mapped in one file.
- Copied components drift from iTuc over time; fixes are carried by hand both ways.

## References

- shadcn/ui: "open code" components copied into the project instead of installed as a
  package (ui.shadcn.com).
- Base UI: unstyled, accessible React components (base-ui.com, by the MUI and Radix
  authors).
- Tailwind CSS 4: utility-first CSS with `@theme` variables (tailwindcss.com).
- iTuc ADR 0002 §8 and §9, the setup this copies.
- ADR 0012: the screen rules and the order for product web components.

## Alternatives considered

- **Hand-written components with CSS modules**: what E01 used; every iTuc component
  would be rewritten and its accessibility done by hand.
- **Only a headless library with CSS modules**: accessible primitives, but iTuc's
  components are written with Tailwind classes and would still be restyled one by one.
- **A styled component library with its own theme system**: a second source of style
  next to the design tokens, and nothing to copy from iTuc.
