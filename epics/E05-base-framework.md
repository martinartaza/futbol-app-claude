---
id: E05
title: Base framework
status: done
version: v0.5
origin: Developer's plan, 2026-12-09
adrs: ["0004", "0013"]
requirements: ["0033", "0034", "0035", "0036", "0037"]
depends_on: [E01, E02, E03, E04]
---

# E05 - Base framework

## What is wanted

The state after E04 (skeleton, backoffice, dynamic themes, configurable texts and
languages, images, on Android, iOS, web and the backend) becomes the starting point of
any new project. No file of code names this product: the identity lives in each
project's `.env`, and `.env.example` carries this product's values as the example.

"Este considero un punto de partida para un proyecto nuevo sea de lo que sea."

"Eliminame todo el hardcodeo de fulbito con variables en el .env y agregale los valores
que necesito en cada .env.example para que lo copie y siga funcionando." (2026-12-09)

## Why

Every new product needs the same foundations; rebuilding them costs four epics. With the
identity out of the code, a new project is a copy of the base with four `.env` files
edited, and fixes to the shared scripts move between projects unchanged.

## What is already decided

- ADR 0013: one `.env` per code project; Android code under the fixed namespace
  `app.base` and `applicationId` from `android/.env`; iOS bundle id and display name
  from `ios/.env` through a generated `Local.xcconfig`; compose and Traefik names from
  `COMPOSE_PROJECT_NAME`; scripts read the same values; tests use reserved example
  names; `scripts/check_identity.py` keeps it true.
- This product keeps its store identity (`com.sebastianartaza.fulbito`) through
  `android/.env` and `ios/.env`, and works the same after the epic.
- After the closing ticket, the developer checks the product by hand; then the base is
  copied into `~/trabajo/base-framework/` from the epic's tags, with a fresh history,
  the product's documents removed (epics E06 onwards, bugs), the general memories seeded,
  and a `NEW_PROJECT.md` with the steps to start a project from it.

## Open questions

- Tickets: one per project (backend and scripts, Android, iOS, web) or one for the whole
  identity move.
- Which documents of E01-E04 the base keeps (requirements, explications) besides the
  ADRs.
- The display name in the base and its neutral app icon.
- Whether `~/trabajo/workflow-kit` is archived once the base exists.

## Impact on the architecture

Every code project and `scripts/`: package move in Android, `project.yml` and the
xcconfig generation in iOS, both docker compose files, `release.py`, `texts.py`,
`sync_contracts.py`, `catalogue.py`, `glossary.py`, `workflow.json`. New
`scripts/check_identity.py` and `glossary.json`. `CLAUDE.md` "Store identity" names the
`applicationId`. No business module and no screen change.
