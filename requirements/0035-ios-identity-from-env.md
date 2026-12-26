---
id: "0035"
title: iOS identity from ios/.env through a generated Local.xcconfig
status: done
kind: feature
projects: [ios, workspace]
created: 2026-12-10
approved: 2026-12-10
done: 2026-12-10
depends_on: ["0034"]
epic: E05
tag: v0.5.3
---

# 0035 - iOS identity from ios/.env through a generated Local.xcconfig

## Goal

The developer wants the iOS app to build any product from the same code: the bundle id,
the display name and the backend URLs come from `ios/.env`, written into the build
settings by a script (ADR 0013 section 3). This product keeps its bundle id
`com.sebastianartaza.fulbito`.

## Scope

**In scope**

- `ios/.env` (git-ignored) and `ios/.env.example` (this product's values):
  `APP_BUNDLE_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `APP_STORE_URL`.
- `ios/tools/env-to-xcconfig.sh [env file]` writes `Config/Local.xcconfig` (git-ignored,
  generated, with a header) from `.env`: one `KEY = value` line per variable, `//` written
  as `/$()/`. A missing file, `APP_BUNDLE_ID` or `APP_DISPLAY_NAME` stops it with
  "copy .env.example to .env" and the missing names.
- `project.yml` runs it as XcodeGen's `preGenCommand`, so every `xcodegen generate`
  refreshes it; `tools/run-tests.sh` runs it first too.
- `project.yml`: `PRODUCT_BUNDLE_IDENTIFIER: $(APP_BUNDLE_ID)`, UI tests
  `$(APP_BUNDLE_ID).uitests`, `CFBundleDisplayName: $(APP_DISPLAY_NAME)`.
- `Config/App.xcconfig` declares `APP_BUNDLE_ID` and `APP_DISPLAY_NAME` empty and includes
  `Local.xcconfig` as a required file; `Config/Local.example.xcconfig` is removed.
- `Config/Local.xcconfig` joins the `generated` entries of `ios` in `workflow.json`;
  `check_identity.py` becomes a check of `ios`.
- Literals: `FirstTextKeyTests.swift` uses `https://example.com/help` (approved test,
  literal only). `ios/README.md` and `docs/agent/bug-reproduction.md` name the variables.
- The iOS files `release.py` rewrote in 0034 (build counter 12, release icons) are
  committed with this ticket.

**Out of scope**

- Web (0036). The Xcode target and the Swift module stay `App`.

## Behaviour

```mermaid
flowchart LR
    ENV["ios/.env"] --> S["tools/env-to-xcconfig.sh"]
    S --> L["Config/Local.xcconfig, generated"]
    X["xcodegen generate"] -->|preGenCommand| S
    T["tools/run-tests.sh"] --> S
    L --> A["App.xcconfig includes it"]
    A --> B["bundle id, display name, BackendURL"]
    S -->|file or value missing| STOP["copy .env.example to .env"]
```

## Configuration

| Variable | Example value | Notes |
|---|---|---|
| `APP_BUNDLE_ID` | `com.sebastianartaza.fulbito` | Store identity; required |
| `APP_DISPLAY_NAME` | `MatchFulbito` | Home-screen name; required |
| `BACKEND_URL` | staging GraphQL URL | Written plain, the script escapes `//` |
| `APP_STORE_URL` | empty | The App Store listing, once the app exists there |

## Acceptance criteria

- [x] AC-1: `env-to-xcconfig.sh` writes `Local.xcconfig` with every variable of `.env`,
  a generated-file header, and URLs with `//` written as `/$()/`.
- [x] AC-2: without the `.env` file, or without `APP_BUNDLE_ID` or `APP_DISPLAY_NAME`, it
  exits non-zero with "copy .env.example to .env" and the missing names, and writes
  nothing.
- [x] AC-3: after `xcodegen generate`, `xcodebuild -showBuildSettings` of the app target
  gives `PRODUCT_BUNDLE_IDENTIFIER` = `APP_BUNDLE_ID` and `APP_DISPLAY_NAME` and
  `BACKEND_URL` (escaped) of `ios/.env`; the UI tests target gives
  `APP_BUNDLE_ID.uitests`.
- [x] AC-4: `project.yml` names no identity value, uses `$(APP_BUNDLE_ID)` and
  `$(APP_DISPLAY_NAME)`, and runs the script as `preGenCommand`; `App.xcconfig` includes
  `Local.xcconfig`; `Local.example.xcconfig` no longer exists.
- [x] AC-5: `ios/.env.example` holds the four variables with this product's identity,
  `.env` is git-ignored, `Config/Local.xcconfig` is a generated entry of `ios`, and
  `check_identity.py ios` exits 0 and is in the `ios` checks.
- [x] AC-6: the existing iOS package tests pass unchanged apart from the listed literal.

## Open questions

- None.

## Implementation checklist

- [x] iOS: script, `project.yml`, xcconfigs, `.gitignore`, `.env.example`, README, test literal
- [x] Workspace: `workflow.json`, documents
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- iOS: `tools/env-to-xcconfig.sh` (new, Bash 3.2 compatible: macOS ships that one),
  `project.yml` (`preGenCommand`, variables), `Config/App.xcconfig` (declarations and the
  required include), `Config/Local.example.xcconfig` removed, `.gitignore`,
  `.env.example`, `tools/run-tests.sh`, `README.md`, the literal of
  `FirstTextKeyTests.swift`; `project.yml` also carries the build counter 12 written by
  `release.py` in 0034.
- Workspace: `workflow.json` (generated `Config/Local.xcconfig`, `identity` check of
  ios); `docs/agent/bug-reproduction.md`.
- AC-6: lint rules and package tests pass. Two UI tests (`AppTextsUITests`, English)
  fail on this simulator before and after the change (checked on the 0032 commit): the
  app keeps the language chosen by hand in Perfil (`es-AR`), which wins over
  `-AppleLanguages`. Not a regression of this ticket; reported to the user.
