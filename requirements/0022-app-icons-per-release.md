---
id: "0022"
title: App icons per store release, bundled by the release script and switched by the apps
status: done
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-12-03
approved: 2026-12-03
done: 2026-12-05
depends_on: ["0016", "0017", "0021"]
epic: E03
tag: v0.3.8
---

# 0022 - App icons per store release

## Goal

A seasonal theme carries the season outside the app: while the Christmas theme is in
force, the app icon on the phone's home screen is the Christmas icon. Android and iOS
can only switch among icons bundled in the build, so the operator chooses, for each
store release, the icon each theme gets, and the release script puts them in the build
(ADR 0008 section 10, ADR 0004 section 6).

## Scope

**In scope**

- **Releases** in the backoffice: a new section **Versiones** that lists the store
  releases (`1.2.0`), adds one, and opens one to give each seasonal theme, optionally,
  an **app icon**.
- **One icon per theme per release**, used on both platforms: one square image of the
  Imágenes library (requirement 0016) and a background colour. From it the backend
  derives the Android adaptive icon (foreground, background colour and monochrome) and
  the iOS icon (one opaque 1024 px PNG). No dark or tinted iOS variants: the system
  derives them.
- A new release starts with the icons of the previous one.
- **Uploaded mark per platform**: the developer marks Android and iOS as uploaded to
  their store; once one platform is marked, the release's icons cannot change.
- The **Temas** dialog shows, read-only, the releases that carry the theme's icon.
- **`scripts/release.py <version>`**: raises the shared build counter, writes the
  version name and the counter in both clients, downloads the release's icons from the
  admin API and generates the icon resources and the map from theme id to icon in
  Android and iOS.
- **Android and iOS switch their icon** while a theme of their build's map is in force,
  and go back to the usual icon when it ends.

**Out of scope**

- The web favicon: already the `app.favicon` token (requirement 0021).
- Building, signing and uploading the store binaries: the developer does it by hand
  (`docs/production-readiness.md`, "Releases"); the uploaded mark only records it.
- Changing the usual app icon: it stays the one bundled today in each client.
- Telling in Imágenes which releases use an image, or blocking a reject because an icon
  uses it.

## Behaviour

### Releases and icons

```mermaid
erDiagram
    RELEASE ||--o{ RELEASE_ICON : "lists"
    SEASONAL_THEME ||--o{ RELEASE_ICON : "is given an icon in"
    APP_ICON ||--o{ RELEASE_ICON : "is used in"
    IMAGE ||--o{ APP_ICON : "is drawn by"
```

- A **release** has a version name `MAJOR.MINOR.PATCH` (ADR 0004 section 6). It must
  be above every existing release and at least `1.1.0` (the store identity, CLAUDE.md).
  Its name never changes once added; it is never removed.
- Adding a release copies the theme icons of the release with the highest version.
- The release page lists the seasonal themes that have not ended (their `ends_at` is
  after now) and every theme the release already gives an icon to, each with its icon or
  "Sin ícono". A removed theme does not appear unless the release carries its icon.
- An **app icon** is an image and a background colour `#RRGGBB`. Choosing the same image
  and colour again reuses the same icon, so an icon can be used in many releases.
- The image must be **square and at least 1024 × 1024 px**, and `ready`. Its master
  (ADR 0009) gives the files:
  - Android foreground: the image scaled to the adaptive icon's safe zone (the central
    66 dp of 108 dp) and centred on a transparent 108 dp canvas, at the five densities
    (`mdpi` 108 px to `xxxhdpi` 432 px), PNG;
  - Android monochrome: the foreground's silhouette (its alpha channel, white), at the
    same densities; when the image has no transparent pixel there is no monochrome
    layer, and the launcher shows the full-colour icon in themed mode;
  - Android background: the colour;
  - iOS: the image laid over the background colour, 1024 × 1024 px, PNG without an
    alpha channel (App Store rule).
- The files are derived by the worker when an icon is created: the icon is
  `processing` until they exist, then `ready`; a failure leaves it `failed` with
  "No se pudo generar el ícono. Probá con otra imagen." They are stored with the
  `ObjectStorage` port under `app-icons/<icon id>/` and served by the image server like
  the variants (immutable).

### Uploaded mark and lock

- Each platform of a release is `draft` until the developer marks it `uploaded`
  ("Marcar Android como subida", "Marcar iOS como subida"), which asks first:
  "¿Marcar la versión 1.2.0 de Android como subida a la tienda? Los íconos de esta
  versión no se van a poder cambiar." The mark cannot be undone.
- Once either platform is `uploaded`, the release's icons are locked: setting or
  removing one is refused with `RELEASE_LOCKED`, and the page shows the icons
  read-only. The other platform can still be marked.
- Every change (release added, icon set, icon removed, platform uploaded) is kept in the
  release's history with who made it, and emits an outbox event (ADR 0002).

### Release script

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant Script as scripts/release.py
    participant Admin as Admin API
    participant Files as Image server
    Dev->>Script: release.py 1.2.0
    Script->>Admin: signIn, then release(version 1.2.0)
    Admin-->>Script: themes with their icon files (URLs) and colours
    Script->>Files: download the PNGs
    Script->>Script: counter = max(versionCode, CURRENT_PROJECT_VERSION) + 1
    Script->>Script: write versions, icon resources and the theme to icon maps
```

- `python3 scripts/release.py 1.2.0` reads the admin GraphQL URL, user and password from
  the environment (see *Configuration*), signs in, and asks for the release.
- It refuses, changing nothing, when the release does not exist, when an icon is not
  `ready`, or when a download fails, with the reason.
- It sets Android `versionName` and iOS `MARKETING_VERSION` to the version, and Android
  `versionCode` and iOS `CURRENT_PROJECT_VERSION` to one above the higher of the two
  (`android/app/build.gradle.kts`, `ios/project.yml`).
- It replaces every generated icon file of the previous run:
  - Android: per icon, the foreground and monochrome PNGs per density, its background
    colour, its adaptive icon XML, one `activity-alias` of the main activity with that
    icon (disabled), and a generated Kotlin map from theme id to alias;
  - iOS: per icon, one alternate app icon set in the asset catalogue, the build setting
    that includes the alternate icons, and a generated Swift map from theme id to icon
    name.
- A release with no icons generates empty maps: the build keeps only the usual icon.
- The generated files are listed as `generated` in `workflow.json` and are never edited
  by hand. The script prints what it wrote; the developer reviews and commits.

### Switching the icon in the apps

- The app knows the theme in force from its seasonal theme cache (requirement 0017),
  so the icon changes the first time the app is opened while the theme is in force,
  on both platforms; the apps are not told about future themes.
- When the theme in force is in the build's map, the wanted icon is its icon;
  otherwise, the usual icon. A theme created after the build is not in the map and
  leaves the usual icon.
- **Android**: the launcher entry is an `activity-alias` per icon plus the usual one.
  When the app goes to the background and the wanted alias differs from the enabled
  one, it enables the wanted alias and disables the others, without killing the app.
  When it switches to a theme's icon it schedules a job (WorkManager) at the theme's
  `endsAt` that goes back to the usual alias, so the icon ends on time even if the app
  is not opened. Some launchers take the switch of alias as a new app and drop its
  shortcut from the home screen (it stays in the app drawer); the developer checks it
  on a phone before uploading a release with icons.
- **iOS**: when the app becomes active and the wanted icon differs from
  `alternateIconName`, it calls `setAlternateIconName` (nil for the usual icon). The
  system shows its notice each time; there is no user setting. After the theme ends,
  the icon goes back the next time the app is opened.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Versiones | `ListScreen` (admin DataList, as Temas) | `Agregar versión` | One list | Explicit (dialog) | Loading, empty, error, no permission | None |
| Backoffice, Agregar versión dialog | Dialog with a form | `Agregar` | One form | Explicit | Saving, field error | None |
| Backoffice, Versión `1.2.0` | `DetailScreen` | None | Header (version, Android and iOS status with their mark actions), one list of themes | Immediate per row (through the icon dialog) | Loading, error, not found, locked, no permission | None |
| Backoffice, Ícono del tema dialog | Dialog with a form | `Usar ícono` | One form | Explicit | Saving, field error, processing | None |
| Backoffice, Temas, edit dialog (requirement 0017) | As today | As today | As today | As today | As today | None |
| Apps | No screen | None | None | None | None | None |

**Versiones list**: columns Versión, Android, iOS (each "Borrador" or "Subida el
03/12/2026"), Íconos (how many themes have one), Creada. Newest version first. Clicking
a row opens the release.

- empty: "Todavía no hay versiones." and `Agregar versión`;
- error: "No se pudo cargar la lista. Probá de nuevo." with "Reintentar";
- no permission: the section is not in the menu and its URL answers as not found
  (R-ACTION-4: hidden when never allowed).

**Agregar versión dialog**: one field "Versión" (`1.2.0`, help "Mayor que 1.1.0", with
the highest existing version), `Agregar` and `Cancelar`. Errors under the field:
"Usá el formato 1.2.0." and "Tiene que ser mayor que 1.1.0." Saving opens the new
release; the toast says "Versión 1.2.0 agregada, con los íconos de la 1.1.0." (or
"agregada." when there was no previous one).

**Versión page**:

- header: the version, "Android: Borrador" with "Marcar como subida", "iOS: Borrador"
  with "Marcar como subida" (secondary buttons; each confirms as in *Behaviour*); a
  marked platform shows "Subida el 03/12/2026" and no button;
- list of themes: name, dates, base, the icon (a 48 px preview inside a circle, as the
  Android launcher masks it, and inside a rounded square, as iOS does) or "Sin ícono";
  per row "Elegir ícono" or "Cambiar" and "Quitar" (Quitar runs at once with
  `Deshacer`, R-ACTION-2);
- an icon `processing` shows "Procesando" and the page asks again every 3 s while one
  is (R-STATE-2); `failed` shows its message under the row;
- locked: a notice above the list "Los íconos no se pueden cambiar: la versión ya se
  subió a una tienda." and no row actions;
- empty list: "No hay temas vigentes ni futuros.";
- not found: "Esa versión no existe." with a link to Versiones.

**Ícono del tema dialog** (title "Ícono de Navidad"):

- "Imagen": the image control of requirement 0021 over the Elegir imagen dialog, with
  the help "Un dibujo con fondo transparente, de 1024 × 1024 px o más. En Android se
  muestra solo el centro."; images not square or below 1024 × 1024 px are disabled with "No es cuadrada" or "Es muy
  chica (mínimo 1024 × 1024)";
- "Color de fondo": a colour field `#RRGGBB`, white by default;
- preview: the icon in the Android circle, the Android rounded square and the iOS
  rounded square, at 96 px, redrawn as the fields change;
- `Usar ícono` and `Cancelar`; the toast says "Ícono de Navidad guardado.".

**Temas edit dialog**: a read-only line "Ícono en las versiones: 1.2.0, 1.3.0" or
"Sin ícono en ninguna versión".

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `releases` | `id` | uuid | primary key |
| | `version` | string | `1.2.0`, unique |
| | `version_order` | integer | `major * 1_000_000 + minor * 1_000 + patch`, for ordering |
| | `android_status` | string | `draft` or `uploaded` |
| | `android_uploaded_at` | timestamptz | null while draft |
| | `ios_status` | string | `draft` or `uploaded` |
| | `ios_uploaded_at` | timestamptz | null while draft |
| | `created_at`, `updated_at` | timestamptz | |
| `release_changes` | `id`, `release_id`, `kind`, `detail` (jsonb), `actor_kind`, `actor_id`, `created_at` | | history: `added`, `icon_set`, `icon_removed`, `android_uploaded`, `ios_uploaded` |
| `app_icons` | `id` | uuid | primary key |
| | `image_id` | uuid | the image of the `images` module (no foreign key across modules) |
| | `background` | string | `#RRGGBB` |
| | `status` | string | `processing`, `ready` or `failed` |
| | `has_monochrome` | boolean | false when the image has no transparent pixel |
| | `created_at`, `updated_at` | timestamptz | unique (`image_id`, `background`) |
| `release_icons` | `release_id`, `theme_id`, `app_icon_id` | uuid | primary key (`release_id`, `theme_id`) |

## API

Admin schema, permission **`RELEASES`** (new; operators hold it, as every permission
but money):

| Kind | Name | Change |
|---|---|---|
| query | `releases(query)` | the list page, as the other admin lists |
| query | `release(version)` | the release, its statuses and the themes of its page, each with its icon: `id`, `background`, `status`, the preview URL (`S` variant of the image), and the file URLs for the script (`androidForeground`, `androidMonochrome` per density, `ios`) |
| mutation | `addRelease(version)` | refused with `VERSION_INVALID` or `VERSION_NOT_HIGHER` |
| mutation | `setReleaseIcon(version, themeId, imageId, background)` | refused with `RELEASE_LOCKED`, `IMAGE_UNAVAILABLE`, `ICON_NOT_SQUARE`, `ICON_TOO_SMALL`, `BACKGROUND_INVALID`, `NOT_FOUND` |
| mutation | `removeReleaseIcon(version, themeId)` | refused with `RELEASE_LOCKED`, `NOT_FOUND` |
| mutation | `markReleaseUploaded(version, platform)` | `ANDROID` or `IOS`; refused with `ALREADY_UPLOADED`, `NOT_FOUND` |
| field | `AdminSeasonalTheme.iconReleases` | permission `THEMES`; the versions whose icon list gives the theme an icon |

The picker uses `images` with `IMAGES`, as in requirement 0021. The client schema does
not change: the apps read the map from their build. All changes are additive (ADR 0003).

## Where the rule lives

- Module `app_config` owns releases, icons and their rules (version order, copy from the
  previous release, lock, history, events).
- Module `images`: one public function in its service, `derive_app_icon_files(image_id,
  background, key_prefix)`, that reads the master and writes the Android and iOS PNGs,
  answering whether the image has transparency. `app_config` calls it from one place:
  its worker consumer of the `app_icon.added` event, which then marks the icon `ready`
  or `failed`.

## Configuration

For `scripts/release.py`, in the developer's shell environment (never in tracked
files):

- `RELEASE_ADMIN_URL`: the admin GraphQL URL of the backend the release is read from
  (`https://<API host>/<BACKOFFICE_PATH>/graphql`);
- `RELEASE_ADMIN_USER`, `RELEASE_ADMIN_PASSWORD`: an operator with `RELEASES`.

The map of a build relates theme ids to icons, and each backend has its own themes, so
the script reads the release from the backend the build talks to: staging while it is
the only environment the apps use, the production backend once it exists.

No backend variable is added.

## Acceptance criteria

- [x] AC-1: `addRelease` adds a release above every existing one and at least `1.1.0`,
  copying the icons of the highest one; an invalid or not higher version is refused
  with its code.
- [x] AC-2: `setReleaseIcon` reuses the icon of the same image and colour or creates
  one `processing`; an image not `ready`, not square, below 1024 px, or a colour not
  `#RRGGBB` is refused with its code.
- [ ] AC-3: the worker derives the five Android foregrounds, the monochromes when the
  image has transparency, and the opaque 1024 px iOS PNG, and marks the icon `ready`;
  a failure marks it `failed`.
- [x] AC-4: after `markReleaseUploaded` for either platform, `setReleaseIcon` and
  `removeReleaseIcon` are refused with `RELEASE_LOCKED`; a platform is marked once.
- [x] AC-5: each change is kept in `release_changes` with its actor and emits its outbox
  event; every admin field requires `RELEASES` (`iconReleases`, `THEMES`).
- [x] AC-6: `release(version)` lists the themes not ended plus the ones with an icon in
  it, and `AdminSeasonalTheme.iconReleases` lists the versions that carry its icon.
- [x] AC-7: the backoffice Versiones list, Agregar versión dialog, Versión page and
  Ícono del tema dialog behave and show their states as in *Screens*, with screenshot
  tests in the backoffice theme.
- [x] AC-8: `release.py` writes the versions and the shared counter in both clients,
  generates the Android aliases, resources and map and the iOS alternate icons, build
  setting and map from a release; with no icons it generates empty maps; it refuses
  with no change when the release is missing, an icon is not `ready` or a download
  fails.
- [x] AC-9: Android enables the alias of the theme in force when it goes to the
  background, goes back to the usual alias when no theme of its map is in force, and
  schedules the return at `endsAt`.
- [x] AC-10: iOS sets the alternate icon of the theme in force when it becomes active,
  and nil when no theme of its map is in force; it does not call the system when the
  icon is already the wanted one.

## Open questions

- One icon per theme per release, for both platforms, from one square image and a
  background colour; no dark or tinted iOS variants (decided 2026-12-03).
- Icons chosen per release, not on the theme; the lock starts when the first platform
  is marked uploaded, since both platforms share the release's icons (decided
  2026-12-03).
- The Android monochrome layer is the foreground's silhouette (decided 2026-12-03).
- One ticket: backend, backoffice, script and both apps (decided 2026-12-03).
- The icon changes when the app is opened during the theme, from the theme in force;
  Android may drop the home-screen shortcut on some launchers when the alias switches,
  accepted; the script reads the release from the backend its build talks to (decided
  2026-12-03).

## Implementation checklist

- [x] Backend: tables, `RELEASES` permission, admin API, history and events, worker
  consumer, `images.derive_app_icon_files`
- [x] Migration generated with autogenerate and applied
- [x] Web: Versiones section, Versión page, dialogs, `iconReleases` in Temas
- [x] Workspace: `scripts/release.py` and the `generated` entries in `workflow.json`
- [x] Android: aliases, switch on background, WorkManager return
- [x] iOS: alternate icons build setting, switch on active
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Backend: tables `releases`, `release_changes`, `app_icons` and `release_icons`
  (migration `3fabc8eda497`, autogenerated); `ReleasesService` and `ReleasesRepository` in
  `app_config`; the `app_config.app_icons` consumer reaches `images` through
  `images.dependencies.build_worker_images_service`; `field_permissions` also reads the
  guarded fields of non-root types as `Type.field`; Caddy serves the icon PNGs under
  `/app-icons/<id>/`.
- Web: `src/backoffice/releases/` (list, page, dialogs, `AppIconPreview`); `ImagePicker`
  takes an `ImageRule` (the favicon's and the app icon's) instead of `favicon`; the
  backoffice toasts are shadcn's `sonner`, mounted once in `BackofficeShell`, and the
  upload confirmation is shadcn's `alert-dialog` (neither exists in iTuc); the themes of
  a release are a plain `Table`, since the page lists them all without paging or
  sorting.
- Android: module `:release-icons` (its `build.gradle.kts` by hand, `src/main/`
  generated); `MainActivity` loses its launcher filter to the `.UsualIcon` alias;
  `AppIconOnBackground` lives in `AppConfigNavigation.kt`, the feature's public entry;
  new dependencies `androidx.work:work-runtime-ktx` 2.12.0 and
  `androidx.lifecycle:lifecycle-process`.
- iOS: `App.xcconfig` includes `ReleaseIcons.xcconfig`; `AppIconSwitcher` runs after the
  theme refresh when the scene becomes active.
- The first generated files come from `release.py 1.1.0` against the local backend
  (release without icons): both build counters are now 9.
