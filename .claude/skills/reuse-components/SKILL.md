---
name: reuse-components
description: Reuse before creating a UI component in android/, ios/ or web/. Load BEFORE creating a new component, view or composable. Search the ui catalog first, extend an existing component with a parameter instead of copying it, keep the same component names across the three clients.
---

# Reuse components

## Web: which source first (ADR 0010 section 2)

| Where | Order |
|---|---|
| Backoffice (`src/backoffice/`) and shared primitives (`src/components/ui/`) | iTuc, then shadcn, then written (below) |
| Product web (`src/features/`, floorplans in `src/components/screen/`) | what exists in `src/components/ui/`, then shadcn, then written with skills `interface-design` and `modern-web-guidance` |

What is already copied from iTuc and tested is not reworked; only a bug or a
requirement that touches it changes that part.

### iTuc first, for the backoffice and the primitives

Before writing a backoffice component or a shared primitive, look in iTuc
(`/Users/smas/trabajo/fastapi/chatbot-ituc/frontend/src/`): `components/ui/`
(shadcn primitives) and `features/admin/components/` (`data-list/`, `list-pager`,
`confirm-remove-dialog`, `admin-shell`, `admin-sidebar`, `admin-user-menu`,
`login-dialog`, `login-providers-settings`, `copy-button`, tabbed pages).

1. **Copy it with its tests**, changing only what the stack forces (GraphQL instead of
   `openapi-fetch`, our token names, shop-specific helpers). Behaviour, props and
   Spanish texts stay. Its TSDoc says `From iTuc <path>`.
2. Not in iTuc: `pnpm dlx shadcn@latest add <name>` into `src/components/ui/`.
3. Only then write it, composing the above.

## Before creating a component

1. Look in the client's `ui` layer and in the feature's own components: the component
   catalogue lists them all with their states (backoffice section Catálogo on web,
   `@Preview` in Android Studio, `Catalogue.entries` previews in Xcode; ADR 0008
   section 9), and `docs/agent/codebase-map.md` says where they live.
2. If one does almost what is needed, **extend it with a parameter**; never copy it
   under a new name.
3. Create a new one only when no existing component fits; generic ones go to `ui`,
   feature-specific ones to the feature.

The edit guard enforces step 1: the first creation of a file under the `reuse_guard`
globs of `workflow.json` is denied with the list of similar files; the second attempt
passes. Read the list, then decide.

## Rules

- Generic components take data, not GraphQL types or feature models.
- **Same name in the three clients** for the same component (`RadarChart`,
  `PlayerCard`, `ComingSoon`), so a requirement names one component and each client
  implements it.
- Only tokens inside (skill `theming`).
- Every new generic component is added to the catalog in `docs/agent/codebase-map.md`.

## Floorplans (ADR 0012 section 2)

Every screen fills one floorplan component, with the same name in the three clients:
`ListScreen`, `DetailScreen`, `FormScreen`, `WizardScreen`, `OverviewScreen`. The first
requirement that needs one builds it in the three clients; later screens reuse it.

## Backoffice (web only, ADR 0007 sections 9 and 10)

- Every backoffice list is a `DataList` (`src/backoffice/data-list/`, from iTuc), declared by
  its columns and actions; never a table written by hand.
- One part per page or tab: one `DataList` or one form; more parts go into `Tabs`.
- Adding and editing open a dialog; `Quitar` asks for confirmation.
- The backoffice uses the shared `src/components/ui/` primitives under its `backoffice`
  root class, which re-binds the shadcn names to the fixed backoffice tokens; never the
  app's roles or a seasonal theme.

## Guarded folders (added to `workflow.json` with each skeleton)

| Client | `reuse_guard` globs |
|---|---|
| android | `app/src/main/java/**/ui/**/*.kt`, `app/src/main/java/**/features/**/components/**/*.kt` |
| ios | `Packages/UI/**/*.swift`, `Packages/Features*/**/Components/**/*.swift` |
| web | `src/components/**/*.tsx`, `src/features/**/components/**/*.tsx`, `src/backoffice/**/*.tsx` |
