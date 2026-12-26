---
id: "0036"
title: The web project holds no product name
status: done
kind: feature
projects: [web, workspace]
created: 2026-12-10
approved: 2026-12-10
done: 2026-12-10
depends_on: ["0033"]
epic: E05
tag: v0.5.4
---

# 0036 - The web project holds no product name

## Goal

The developer wants the web client to work for any product: its local compose project
and Traefik router are named from `web/.env`, and its code, tests and README name nothing
of this product (ADR 0013 section 4).

## Scope

**In scope**

- `web/.env.example` gains `COMPOSE_PROJECT_NAME=fulbito-web` (different from the
  backend's, so the two compose projects never mix their containers).
- `docker-compose.yml`: `name: ${COMPOSE_PROJECT_NAME:?copy .env.example to .env}`, and
  the router and service named `${COMPOSE_PROJECT_NAME}` (the project name is unique
  among the projects on the shared Traefik, and `fulbito-web` keeps today's router name).
- Unit and e2e tests use reserved example names (`api.example.test`, `img.example.test`,
  `https://example.com/help`); the regex comment of `src/backoffice/rich-text-editor.tsx`
  too. Approved tests changed by this requirement (literals only):
  `first-text-key.test.tsx`, `seasonal-themes.test.tsx`, `theme-decorations.test.tsx`,
  `backoffice-settings.test.tsx`, `theme-editor.test.tsx`, `backoffice-images.test.tsx`,
  `e2e/backoffice-settings.spec.ts`, `e2e/backoffice-images.spec.ts`,
  `e2e/backoffice-access.spec.ts`.
- `web/README.md` names no product; `check_identity.py` becomes a check of `web`.

**Out of scope**

- Vercel: it does not use compose, nothing changes there.
- The web page titles: they already come from the text keys (ADR 0011).

## Configuration

| Variable | Example value | Notes |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | `fulbito-web` | Local compose project and Traefik router; required; different from the backend's |

## Acceptance criteria

- [x] AC-1: `docker compose config` of the web, with `COMPOSE_PROJECT_NAME=example-web`,
  names the project `example-web` and has the router and service `example-web` routed by
  `WEB_HOST`.
- [x] AC-2: without `COMPOSE_PROJECT_NAME`, `docker compose config` fails with
  "copy .env.example to .env".
- [x] AC-3: `web/.env.example` has `COMPOSE_PROJECT_NAME`, different from the backend's.
- [x] AC-4: `check_identity.py web` exits 0 and is in the `web` checks.
- [x] AC-5: the changed unit tests pass.

## Open questions

- None.

## Implementation checklist

- [x] Web: compose, `.env.example`, README, comment, test literals
- [x] Workspace: `workflow.json`
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Web: `docker-compose.yml`, `.env.example`, `README.md`, the regex comment of
  `src/backoffice/rich-text-editor.tsx`, the literals of the listed unit and e2e tests.
- Workspace: `workflow.json` (`identity` check of web); ADR 0013 section 4 names the web
  router `${COMPOSE_PROJECT_NAME}`.
- The test file of the ticket is `tests/test_web_identity.py` (workspace): the compose
  and the check are read from there, the web keeps only literal changes.
- Checked by hand: with `web/.env`, `docker compose config` resolves the project
  `fulbito-web` and the router `fulbito-web`, as before.
