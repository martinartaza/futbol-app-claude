---
id: "0034"
title: Android code under app.base and its identity from android/.env
status: done
kind: feature
projects: [android, workspace]
created: 2026-12-10
approved: 2026-12-10
done: 2026-12-10
depends_on: ["0033"]
epic: E05
tag: v0.5.2
---

# 0034 - Android code under app.base and its identity from android/.env

## Goal

The developer wants the Android app to build any product from the same code: the code
lives under the fixed namespace `app.base`, and the store identity, the launcher name and
the backend URLs come from `android/.env` (ADR 0013 section 2). This product keeps its
`applicationId` `com.sebastianartaza.fulbito`.

## Scope

**In scope**

- Every Kotlin package of `app`, `release-icons` and `detekt-rules` moves to `app.base`
  (main and test sources, folders and `package`/`import` lines); `namespace` of both
  Android modules; the Apollo package `app.base.graphql`; the detekt rule provider file;
  `rootProject.name = "base"` (a root named like its `:app` module gives two projects the
  same coordinates).
- `android/.env` (git-ignored) and `android/.env.example` (this product's values):
  `APP_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `BACKEND_URL_RELEASE`.
- `build.gradle.kts` reads `.env`: `applicationId`, `resValue("string", "app_name")`,
  `BACKEND_URL` per build type. A `-P` Gradle property (`backend.url`,
  `backend.url.release`) still overrides a URL. `-PenvFile=<path>` reads another file.
  `strings.xml` loses `app_name`. `local.properties` keeps only `sdk.dir`.
- A missing `.env`, or a missing `APP_ID` or `APP_DISPLAY_NAME`, stops Gradle with
  "copy .env.example to .env" and the missing names.
- The scripts that write into the Android source use `app/base`: `sync_contracts.py`,
  `texts.py`, `catalogue.py`, `release.py` (activity aliases and the generated
  `ReleaseIcons.kt` under the namespace `app.base`), and the Android globs of
  `workflow.json`.
- Tests with literals: Android tests use `app.base` and reserved example names
  (`com.example.app`, `https://example.com/help`); workspace tests that name Android paths
  use `app/base`. Approved tests changed by this requirement (literals only):
  `AndroidSkeletonTest`, `AppIconsPerReleaseTest`, `FirstTextKeyTest`,
  `AppsChooseAnyLanguageTest`, `DateTimePickerTest`, `ComponentCatalogueTest`, the
  detekt rule tests and the architecture fixtures of `app/src/test/resources`;
  `tests/test_component_catalogue.py`, `tests/test_release_script.py`,
  `tests/test_theme_editor.py`, `tests/test_theme_decorations.py`,
  `tests/test_sync_contracts_android.py`, `tests/test_first_text_key.py`.
- `check_identity.py` becomes a check of `android` in `workflow.json`.
- `android/README.md` and the documents that name the old package path or the
  `adb` component (`docs/agent/bug-reproduction.md`).

**Out of scope**

- iOS (0035) and web (0036).
- Any behaviour change of the app: screens, screenshots and texts stay the same.

## Behaviour

```mermaid
flowchart LR
    ENV["android/.env"] --> G["build.gradle.kts"]
    G --> ID["applicationId = APP_ID"]
    G --> NAME["app_name = APP_DISPLAY_NAME"]
    G --> URL["BuildConfig.BACKEND_URL per build type"]
    P["-P backend.url"] -.->|overrides| URL
    G -->|.env or a value missing| STOP["copy .env.example to .env"]
```

- The launcher activity and the aliases are `app.base.MainActivity`,
  `app.base.UsualIcon` and `app.base.ReleaseIcon<id>`; code that needs the installed
  package reads `context.packageName` (already so for the store listing and the aliases).
- The release check names the missing `BACKEND_URL_RELEASE` of `.env`.

## Configuration

| Variable | Example value | Notes |
|---|---|---|
| `APP_ID` | `com.sebastianartaza.fulbito` | Store identity; required |
| `APP_DISPLAY_NAME` | `MatchFulbito` | Launcher name; required |
| `BACKEND_URL` | staging GraphQL URL | Debug builds |
| `BACKEND_URL_RELEASE` | staging GraphQL URL | Release builds; required by the release check |

## Acceptance criteria

- [x] AC-1: the built app's `applicationId` (`BuildConfig.APPLICATION_ID` and
  `context.packageName`) equals `APP_ID` of `android/.env`.
- [x] AC-2: the launcher name (`R.string.app_name`) equals `APP_DISPLAY_NAME` of
  `android/.env`, and `strings.xml` has no `app_name`.
- [x] AC-3: `BuildConfig.BACKEND_URL` of the debug build equals `BACKEND_URL` of
  `android/.env`.
- [x] AC-4: every Kotlin file of `app`, `release-icons` and `detekt-rules` declares a
  package under `app.base` and lives in the matching folder; both module namespaces are
  `app.base` and `app.base.releaseicons`.
- [x] AC-5: Gradle with `-PenvFile` pointing to a missing file fails with
  "copy .env.example to .env"; with a file lacking `APP_ID` it fails naming `APP_ID`.
- [x] AC-6: `sync_contracts.py` and `texts.py` write the generated tokens and texts
  under `app/src/main/java/app/base/ui/`, and `release.py` writes aliases
  `app.base.ReleaseIcon<id>` targeting `app.base.MainActivity` and `ReleaseIcons.kt` in
  package `app.base.releaseicons`.
- [x] AC-7: `android/.env.example` holds the four variables with this product's identity,
  `android/.gitignore` ignores `.env`, and `check_identity.py android` exits 0 and is in
  the `android` checks.
- [x] AC-8: the existing Android unit and screenshot tests pass unchanged apart from the
  listed literals.

## Open questions

- None.

## Implementation checklist

- [x] Android: package move, Gradle `.env`, strings, README, `.gitignore`, `.env.example`
- [x] Workspace: scripts, `workflow.json`, documents
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Android: 71 Kotlin files moved with `git mv` from `com/sebastianartaza/fulbito` to
  `app/base` (package and import lines rewritten, imports re-sorted) in `app` and
  `detekt-rules`; architecture fixtures of `app/src/test/resources`; `build.gradle.kts`
  (`.env` reader, `-PenvFile`, `applicationId`, `resValue` with `resValues = true`,
  Apollo package, release check message); `settings.gradle.kts`; `strings.xml` empty;
  `.gitignore`; `.env.example`; `README.md`.
- `AppIconsPerReleaseTest` splits the namespace (`app.base`, alias and activity names)
  from the package (`BuildConfig.APPLICATION_ID`, component owner).
- `release-icons/src/main/` regenerated with `python3 scripts/release.py 1.1.0` against
  staging (the user chose it): the build counter rose from 11 to 12 in
  `app/build.gradle.kts` and `ios/project.yml`; the iOS files it wrote are committed
  with 0035.
- Workspace: `sync_contracts.py`, `texts.py`, `catalogue.py`, `release.py`,
  `workflow.json` (globs and the `identity` check of android); generated tokens and
  texts rewritten by `sync_contracts.py`; documents `docs/agent/bug-reproduction.md`,
  `docs/agent/codebase-map.md`.
- A stale Hilt build needed `./gradlew clean` once after the move.
