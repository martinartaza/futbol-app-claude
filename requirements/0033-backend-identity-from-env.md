---
id: "0033"
title: The backend and the workspace tooling hold no product name
status: done
kind: feature
projects: [backend, workspace]
created: 2026-12-09
approved: 2026-12-09
done: 2026-12-10
depends_on: []
epic: E05
tag: v0.5.1
---

# 0033 - The backend and the workspace tooling hold no product name

## Goal

The developer wants the backend and the shared tooling to work for any product: the
product's name comes from `backend/.env`, and the code, compose files and tests name
nothing of this product, so a new project only edits its `.env` (ADR 0013).

## Scope

**In scope**

- Backend docker compose (local and staging) named from `COMPOSE_PROJECT_NAME`.
- Backend tests and comments with reserved example names.
- The product's own words of the glossary in `glossary.json`.
- `scripts/check_identity.py`, run as a check of the backend.

**Out of scope**

- The scripts that write into the Android source (`sync_contracts.py`, `texts.py`,
  `catalogue.py`, `release.py`) and the generated-file globs of Android in
  `workflow.json`: they move with the Android package, requirement 0034.
- iOS (0035) and web (0036).
- The values of `POSTGRES_USER` and `POSTGRES_DB`: they already live in `.env`.

## Behaviour

### 1. Compose project and Traefik names

- `backend/.env.example` gains `COMPOSE_PROJECT_NAME=fulbito`.
- `docker-compose.yml` names the project `name: ${COMPOSE_PROJECT_NAME:?copy .env.example to .env}`,
  so a missing value stops Compose with that message (ADR 0013 section 7).
- Every Traefik label of `docker-compose.yml` and `compose.staging.yml` names its
  router and service `${COMPOSE_PROJECT_NAME}-backend` and
  `${COMPOSE_PROJECT_NAME}-images`.
- The value stays `fulbito` in local and on the staging server: Compose names the
  database volume after the project, so another value would start an empty database.
  The server's `.env` gains `COMPOSE_PROJECT_NAME=fulbito` before the next deploy (the
  developer adds it; the deploy steps of the backend README say so).

### 2. Reserved example names

- Backend tests use `api.example.test`, `img.example.test`, `https://example.com/help`,
  `example.com` instead of `fulbito` hosts and URLs, and `app` as the example database
  user and name.
- Compose tests set `COMPOSE_PROJECT_NAME=example` and assert routers named
  `example-backend` and `example-images`.
- The regex comment of `app_config/service.py` reads
  `# "https://example.com/help" -> match; "/groups" -> match; "http://x" -> no match`.

These are changes to approved tests, authorised by this requirement:
`test_backoffice_settings.py`, `test_staging_compose.py`, `test_first_text_key.py`,
`test_images_module.py` (only their literals and the compose fixtures; no assertion is
weakened).

### 3. Glossary of the product

- `glossary.json` at the workspace root holds the product's words (a JSON object,
  Spanish key to English name): from `fulbito` to `cancha` in today's list.
- `scripts/glossary.py` keeps the generic words (from `usuario` to `procesar`) and adds
  the entries of `glossary.json`; a word in both stops with an error. `GLOSSARY` keeps its
  name and type, so `check_language.py` does not change.

### 4. `scripts/check_identity.py`

- `python3 scripts/check_identity.py <project folder>` reads the identity values of the
  four `.env.example` files (`APP_ID`, `APP_BUNDLE_ID`, `APP_DISPLAY_NAME`,
  `COMPOSE_PROJECT_NAME`; those not yet present are skipped) and the old Android package
  path `com/sebastianartaza/fulbito`.
- It lists the files git tracks in that folder and reports `file:line: value` for each
  value found (case-insensitive), skipping `.env.example` and the files of `generated`
  in `workflow.json`. Exit 1 when one is found, 0 otherwise.
- `workflow.json` adds it to the `checks` of `backend`; each later ticket adds it to its
  project.

```mermaid
flowchart LR
    ENV[".env.example of the four projects"] --> CHK["check_identity.py backend"]
    GIT["git ls-files backend"] --> CHK
    CHK -->|value found| FAIL["file:line: value, exit 1"]
    CHK -->|none| OK["exit 0"]
```

## Configuration

| Variable | Project | Example value | Notes |
|---|---|---|---|
| `COMPOSE_PROJECT_NAME` | backend | `fulbito` | Compose project, volume prefix and Traefik router names; required |

## Acceptance criteria

- [x] AC-1: `docker compose config` of the backend, with `COMPOSE_PROJECT_NAME=example`,
  names the project `example` and has the routers and services `example-backend` and
  `example-images` (local and staging files).
- [x] AC-2: without `COMPOSE_PROJECT_NAME`, `docker compose config` fails with
  "copy .env.example to .env".
- [x] AC-3: `backend/.env.example` has `COMPOSE_PROJECT_NAME=fulbito`.
- [x] AC-4: `glossary.GLOSSARY` holds the generic words and the words of
  `glossary.json`; `"partido"` maps to `"match"`, `"usuario"` to `"user"`.
- [x] AC-5: a word present in both the generic list and `glossary.json` makes
  `glossary.py` raise an error naming the word.
- [x] AC-6: `check_identity.py` reports `file:line: value` and exits 1 for a tracked
  file holding an identity value or the old package path, in any letter case.
- [x] AC-7: `check_identity.py` ignores `.env.example`, generated files and untracked
  files, and exits 0 when nothing is found.
- [x] AC-8: `check_identity.py backend` exits 0 on the backend after this ticket, and it
  is in the backend `checks` of `workflow.json`.

## Open questions

- None.

## Implementation checklist

- [x] Backend: compose files, `.env.example`, comment, test literals, deploy note
- [x] Workspace: `glossary.json`, `glossary.py`, `check_identity.py`, `workflow.json`
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Backend: `docker-compose.yml`, `compose.staging.yml`, `.env.example`,
  `tools/deploy.sh` (the deploy note: the backend has no README, so the note is in the
  deploy script's header), `app/modules/app_config/service.py` (regex comment).
- Workspace: `glossary.json` (new), `scripts/glossary.py` (`GENERIC` plus the product's
  words), `scripts/check_identity.py` (new), `scripts/check_comments.py` (the
  `identity-ok` pragma), `scripts/texts.py` (regex comment), `workflow.json` (backend
  check `identity`).
- Approved tests changed as listed in Behaviour 2.
- Deviation: a line ending in `identity-ok` is skipped by `check_identity.py`, for a
  test that asserts an example value of `.env.example` (AC-3).
