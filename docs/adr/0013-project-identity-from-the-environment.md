---
id: "0013"
title: "Project identity from each project's .env, code under the fixed namespace app.base"
status: accepted
date: 2026-12-09
supersedes: null
superseded_by: null
---

# 0013. Project identity from each project's .env, code under the fixed namespace app.base

## Context

- After E04 the four code projects hold no product feature: skeleton, backoffice, dynamic
  themes, configurable texts and languages, images. The developer wants this state to be
  the starting point of any new project, copied into `~/trabajo/base-framework/`.
- The product's identity is written into the code today:
  - Android: `namespace` and `applicationId` (`com.sebastianartaza.fulbito`), the
    package declaration and folder of every Kotlin file, the Apollo package, the
    `release-icons` module, the detekt rule provider, `rootProject.name`, `app_name`;
  - iOS: `PRODUCT_BUNDLE_IDENTIFIER` (app and UI tests) and `CFBundleDisplayName` in
    `project.yml`;
  - web and backend: the docker compose project names and Traefik router names;
  - scripts: `release.py`, `texts.py`, `sync_contracts.py`, `catalogue.py` and the
    generated-file globs of `workflow.json` name the Android package path;
    `glossary.py` mixes the general rules with football words;
  - tests: example hosts such as `api.fulbito.test` and `https://fulbito.app/ayuda`.
- Each project already has a file of local values: `backend/.env`, `web/.env`,
  `android/local.properties` (`backend.url`), `ios/Config/Local.xcconfig`
  (`BACKEND_URL`). Host names already live only in the environment (`CLAUDE.md`).
- What the stores bind to is the Android `applicationId` and the iOS bundle id. The
  Kotlin package of the code is a separate value since the Android Gradle plugin
  separated `namespace` from `applicationId`; Kotlin cannot take its package from a
  variable, because every file declares it and lives in the matching folder.

## Decision

### 1. One `.env` per code project holds the project's values

Each of `backend/`, `web/`, `android/` and `ios/` has a git-ignored `.env` and a tracked
`.env.example`. The `.env` is the one place for every value that changes from one product
to another or from one machine to another: identity (application id, bundle id, display
name, compose project name) and the backend URLs. Why: one file per project, the same
shape in the four, and starting a new product means editing four `.env` files.

`.env.example` carries this product's real values (`com.sebastianartaza.fulbito`,
`MatchFulbito`, `fulbito`), never secrets, so it is the worked example of the next
project. Passwords and keys stay in `secrets/` and in the backend `.env` placeholders as
today.

| Project | Variables of identity |
|---|---|
| android | `APP_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `BACKEND_URL_RELEASE` |
| ios | `APP_BUNDLE_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `APP_STORE_URL` |
| web | `COMPOSE_PROJECT_NAME`, besides its current variables |
| backend | `COMPOSE_PROJECT_NAME`, besides its current variables |

### 2. Android: code under `app.base`, `applicationId` from `.env`

- Every Kotlin package of `app`, `release-icons` and `detekt-rules` moves once to the
  fixed namespace `app.base` (`app.base.ui`, `app.base.features`...), and so does the
  Apollo package (`app.base.graphql`). `rootProject.name` becomes `base` (a root
  named like its `:app` module would give two projects the same coordinates). The namespace
  is the same in every project born from the base and never changes again. Why: Kotlin
  needs it written in each file, so it must hold no product name.
- `build.gradle.kts` reads `android/.env` (`KEY=value` lines) and sets `applicationId`
  from `APP_ID`, the launcher name with `resValue("string", "app_name", ...)` from
  `APP_DISPLAY_NAME`, and `BACKEND_URL` / `BACKEND_URL_RELEASE` as today. A `-P` Gradle
  property still overrides a value. `local.properties` keeps only what Android Studio
  writes (`sdk.dir`).
- Activity aliases and component names follow the namespace (`app.base.MainActivity`,
  `app.base.ReleaseIcon<id>`); code that needs the installed package reads
  `context.packageName`, never a constant.

The store identity of `CLAUDE.md` is the `applicationId`; it keeps its value through
`android/.env`.

### 3. iOS: `ios/.env` generates `Config/Local.xcconfig`

- `ios/tools/env-to-xcconfig.sh` writes `Config/Local.xcconfig` (git-ignored, generated)
  from `ios/.env`, escaping `//` in URLs as `/$()/`. It runs before `xcodegen generate`
  and at the start of `tools/run-tests.sh`. `Local.example.xcconfig` is removed;
  `.env.example` replaces it.
- `project.yml` uses `PRODUCT_BUNDLE_IDENTIFIER: $(APP_BUNDLE_ID)`, the UI tests
  `$(APP_BUNDLE_ID).uitests`, and `CFBundleDisplayName: $(APP_DISPLAY_NAME)`.
  `App.xcconfig` declares the variables empty, as it does with `BACKEND_URL` today. The
  Xcode target and Swift module stay `App`.

### 4. Web and backend: compose names from `COMPOSE_PROJECT_NAME`

Both docker compose files name the project
`name: ${COMPOSE_PROJECT_NAME:?copy .env.example to .env}`, so the name comes from `.env`
and a missing value stops Compose (section 7). The value of an existing deployment never
changes, because Compose names the volumes after it. Traefik router and service labels
are written as `${COMPOSE_PROJECT_NAME}-backend` and `${COMPOSE_PROJECT_NAME}-images` in
the backend (local and staging), and `${COMPOSE_PROJECT_NAME}` in the web, whose project
name differs from the backend's (this product: `fulbito` and `fulbito-web`), so two
projects never share containers and every router name is unique on the shared Traefik.

### 5. Scripts read the same values

- `release.py`, `texts.py`, `sync_contracts.py`, `catalogue.py` and `workflow.json` use
  the fixed namespace `app.base` and its path `app/base`; none of them needs the
  `applicationId`, because component names follow the namespace.
- `scripts/glossary.py` keeps the general rules; the product's own words (Spanish
  domain word to English identifier) move to `glossary.json` at the workspace root,
  which the base ships empty.

### 6. Tests and examples use reserved names

Example hosts and URLs in tests, comments and documents use the names reserved for that
purpose: `example.test`, `api.example.test`, `img.example.test`,
`https://example.com/help`. Tests that need the identity read it from the project's
`.env`, never a literal. Package names in tests use `app.base`.

### 7. A missing `.env` stops the build with one message

Gradle, `env-to-xcconfig.sh`, the scripts and both compose files fail at once when the
`.env` or one of its identity variables is missing, with the message "copy .env.example
to .env". Why: a silent empty value builds an app with a wrong identity.

### 8. How it is enforced

`scripts/check_identity.py` is a check of each code project and of the workspace
(`scripts/`, `tests/`, `.claude/`) in `workflow.json`. It reads the identity values of
the four `.env.example` files, and each `APP_ID` or `APP_BUNDLE_ID` also as a package
path, and fails when one appears as a whole word in a tracked file other than
`.env.example` and the generated files; tests assert that a value exists and is well
formed, never the value itself. An identity value that is part of the namespace
`app.base` is refused. The architecture review checks the rule in the closing ticket.

```mermaid
flowchart LR
    E[".env per project"] --> G["Gradle: applicationId, app_name, BACKEND_URL"]
    E --> X["env-to-xcconfig.sh"] --> L["Local.xcconfig: bundle id, display name"]
    E --> C["docker compose: project and router names"]
    E --> S["check_identity.py: values of .env.example"]
    K["check_identity.py"] -.->|no identity literal| CODE["tracked code"]
```

## Consequences

Good:

- A new project is the base copied plus four `.env` files edited; no file of code
  names the product.
- The four projects share one shape for their local values; the iOS `//` escaping is
  done by the script, not by hand.
- The base and this product run the same scripts, so a fix moves between them unchanged.

Bad:

- A large one-time diff in Android (every Kotlin file changes its package line and
  folder), mechanical and checked by the screenshot tests.
- Opening the iOS project in Xcode without running `env-to-xcconfig.sh` after a change
  of `ios/.env` uses the previous values.
- No build works without a `.env`; a fresh clone needs the copy step first.
- Approved tests of E01-E04 that hold `fulbito` literals change, under the requirement
  of this epic.

## Alternatives considered

- **Renaming the product with a search-and-replace script per new project**: the
  product name stays in hundreds of files and every rename is a risky edit; it lost to
  holding no name in the code at all.
- **Each platform's native file of local values** (`local.properties`, `.xcconfig`):
  already there, but four different shapes; it lost to one `.env` shape in every project,
  with the native file generated where the platform needs it.
- **A project template engine with variables in the file paths**: it keeps the product
  name in the code of each project and needs its own tooling; it lost because a fixed
  namespace makes paths constant.

## References

- The Twelve-Factor App, factor III "Config" (Adam Wiggins, 2011).
- The dotenv convention (Brandon Keepers, Ruby `dotenv`, 2012).
- Android Developers, "Configure the app module": `namespace` and `applicationId`.
- Apple, Xcode Help, "Adding a build configuration file to your project" (`.xcconfig`).
- RFC 2606 and RFC 6761, reserved top-level domain names (`.test`, `.example`).
