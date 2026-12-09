---
id: "0021"
title: Theme decorations, a home background image and the web favicon
status: done
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-11-29
approved: 2026-11-29
done: 2026-12-03
depends_on: ["0016", "0019", "0020"]
epic: E03
tag: v0.3.7
---

# 0021 - Theme decorations, a home background image and the web favicon

## Goal

A seasonal theme dresses the app with pictures, not only colours: a Christmas
illustration behind the home screen and a Christmas favicon in the browser tab, chosen
in the backoffice and shown without a store release. Everyday use (white and dark) stays
as it is.

## Scope

**In scope**

- Token type **image** in the contract (`design-tokens/base.json`), published to the
  backend and generated into the three clients by `scripts/sync_contracts.py`.
- Three new tokens, editable in the catalogue entry `AppShell`:
  - `home.background-image` (image): the decoration slot behind the home screen, empty
    in white and dark (ADR 0008 section 3);
  - `home.background-scrim` (colour with alpha): the layer over the image so the text
    can be read; drawn only when the image is;
  - `app.favicon` (image): the web favicon, empty in white and dark, so the build's
    favicon is shown (ADR 0008 section 6).
- The **image control** of the theme editor (requirement 0019): the current image, a
  picker over the images of the **Imágenes** section (requirement 0016) and **Subir**,
  which uploads through the same dialog as Imágenes.
- The **worst-case contrast** of the home text over the scrim.
- The backend resolves an image override to the URL of its variant, for `activeTheme`,
  `resolvedOverrides` (requirement 0020) and the editor's preview.
- Android, iOS and web draw the home background; web sets the favicon.

**Out of scope**

- Other decoration slots (`avatar.corner-badge` and the like): each comes with the
  ticket that builds its component.
- App icons and the store releases that carry them: ticket T8.
- Telling in Imágenes which themes use an image, or blocking a reject because a theme
  uses it.
- The favicon on Android and iOS: they have none; their icon is ticket T8.

## Behaviour

### Tokens

- An image token holds, as written by the operator, the **id of an image** of the
  `images` module (`{"token": "home.background-image", "value": "6f1c…"}`); it never
  holds a URL (ADR 0009).
- In white and dark both image tokens are empty, and an empty image draws nothing.
- Each image token declares in the contract the variant the clients receive:
  `home.background-image` the `XL` (1920 px longest side), `app.favicon` the `XS`
  (128 px).
- `home.background-scrim` is a colour `#RRGGBBAA`: in white the page background at 80 %
  (`#FFFFFFCC`), in dark the same at 80 % (`#121614CC`). It is drawn only over an image.
- A reference is accepted between tokens of the same type, as in requirement 0019; an
  image token can reference another image token.

### Resolution

```mermaid
sequenceDiagram
    participant App
    participant Config as app_config
    participant Images as images
    App->>Config: activeTheme
    Config->>Config: resolve_overrides, image tokens hold ids
    Config->>Images: ready_variant_urls(ids and their variants)
    Images-->>Config: URL of each ready image
    Config-->>App: overrides with home.background-image as a URL
```

- `resolve_overrides` answers an image token with the public URL of its variant.
- An image that is not `ready` (rejected, or never processed) resolves to nothing: the
  token is left out of the answer, so the clients draw the slot empty.
- The same resolution answers `activeTheme.overrides`, `resolvedOverrides` of the
  themes list (so the miniature draws the background) and `previewSeasonalTheme` (so the
  editor's frame draws the draft).
- Duplicar (requirement 0020) copies the image ids with the other overrides.

### Saving

Guardar of the editor refuses, under the token, with a code of its own:

- `IMAGE_UNAVAILABLE`, an image id that does not exist or is not `ready`: "La imagen no
  está disponible. Elegí otra.";
- `FAVICON_NOT_SQUARE`, for `app.favicon`, an image that is not square, or smaller than
  32 × 32 px: "El favicon tiene que ser cuadrado, de 32 × 32 px o más."

The draft's preview reports the same codes in `invalid` while editing.

### Contrast

- The contract declares the pair `home.background-scrim` → `page.text`.
- When the theme sets `home.background-image`, the pair is measured twice: the scrim
  laid over pure black and over pure white, and `page.text` must reach 4.5:1 against
  both results. Whatever the picture, the text then passes (WCAG 2.2, 1.4.3).
- Below the minimum the editor shows it as any other pair: "Contraste 3.1:1 sobre una
  imagen oscura, mínimo 4.5:1. Subí la opacidad de la capa." Guardar is refused.
- Without an image the pair is not measured: the scrim is not drawn.

### Home background in the apps

- The home screen ("Inicio" in `AppShell`) draws, from back to front: `page.background`,
  the image covering the whole content area, cropped and never stretched (web
  `background-size: cover`, Compose `ContentScale.Crop`, SwiftUI `scaledToFill`), then
  the scrim, then the content. The navigation bar keeps its own background.
- Until the image has loaded, or if it fails to load, the home draws as with no image
  and no scrim.
- Images are loaded with Coil on Android (a new dependency, the usual image loader for
  Compose), with `RemoteImages` on iOS (a `URLSession` with a memory cache, given by the
  environment, so a home drawn again shows its loaded image at once) and with CSS on the
  web. Their HTTP cache keeps them, since the image server serves them as immutable
  (ADR 0009).
- The image is decorative: it has no accessible name and screen readers skip it.

### Web favicon

- With a theme in force that sets `app.favicon`, the page's `<link rel="icon">` points
  to its URL: in the server render, and at once when `ThemeRefresher` receives a new
  theme. When the theme ends, or sets no favicon, the link is removed and the browser
  shows the build's favicon (today the build has none of its own).

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Catálogo, entry `AppShell` with a theme (requirement 0019) | `DetailScreen` with the editing panel, as today | `Guardar` | One panel | Explicit (the draft) | As 0019, plus image unavailable | None |
| Backoffice, Elegir imagen dialog | Dialog with a list | `Usar imagen` | One list | Explicit | Loading, empty, error, processing | None |
| Apps, Inicio | As today | None | One part | None | Image loading, image failed | None |

**Image control** (one per image token in the panel):

- empty: "Sin imagen" and "Elegir imagen";
- set: a thumbnail (the `S` variant; the favicon also at 32 × 32 px, as the tab shows
  it), "Cambiar" and the reset "⟲" of 0019;
- image unavailable (rejected meanwhile): "La imagen no está disponible. Elegí otra."
  under the control; the frame draws the slot empty.

**Elegir imagen dialog**:

- loading: "Cargando…";
- data: the `ready` images, newest first, as a grid of thumbnails with their size
  (`1920 × 1080`), one chosen at a time; "Usar imagen" puts it in the draft and closes;
  "Cancelar" closes with no change; paged like the Imágenes list;
- for `app.favicon`, images that are not square or are below 32 × 32 px are shown
  disabled with "No es cuadrada" or "Es muy chica" (R-ACTION-4: disabled with the
  reason);
- "Subir" opens the upload dialog of Imágenes; a new image appears as "Procesando",
  not selectable, and the list is asked again every 3 s while one is processing
  (R-STATE-2);
- empty: "Todavía no hay imágenes" and "Subir";
- error: "No se pudo cargar la lista. Probá de nuevo." with "Reintentar";

**Apps, Inicio**: with an image, the screen as described; image loading or failed: the
home as without image.

## Data model

No change. Image overrides are stored in `seasonal_themes.overrides` (requirement 0017)
as the other overrides, with the image id as their value.

## API

Admin schema:

| Kind | Name | Permission | Change |
|---|---|---|---|
| query | `images` | `IMAGES` | as today; the picker lists the images with it |
| query | `themeTokens` | `THEMES` | `TokenType` adds `IMAGE`; for an image token, `image` answers the image of its override (`id`, `url` of the `S` variant, `width`, `height`, `ready`) |
| query | `previewSeasonalTheme` | `THEMES` | image tokens resolved to their URL; `ThemePairContrast` adds `backdrop` (`BLACK`, `WHITE`, or null for an ordinary pair): the scrim pair appears once per backdrop |
| mutation | `saveSeasonalThemeOverrides` | `THEMES` | `ThemeOverridesRefusedCode` adds `IMAGE_UNAVAILABLE` and `FAVICON_NOT_SQUARE` |
| field | `AdminSeasonalTheme.resolvedOverrides` | `THEMES` | image tokens resolved to their URL |

Client schema: `activeTheme.overrides` keeps its shape; an image token's value is a
URL.

All changes are additive (ADR 0003).

## Where the rule lives

- Module `app_config`: `resolve_overrides` and `contrast_problems` (requirement 0019)
  handle image tokens and the worst-case pair; the save checks of image values.
- Module `images`: one public function in its service, `image_facts(ids)`, that
  answers for each image found whether it is `ready`, its width, its height and the URL
  of each variant.
  `app_config` calls it from its service; no other module calls it for themes.

## Configuration

No new variables.

## Acceptance criteria

- [x] AC-1: `base.json` has the type image and the tokens `home.background-image` and
  `app.favicon` empty in white and dark, and `home.background-scrim` with its values;
  `sync_contracts.py` publishes them to the backend with their variant and generates
  them into the three clients.
- [x] AC-2: `activeTheme.overrides`, `resolvedOverrides` and `previewSeasonalTheme`
  answer an image override as the URL of its variant (`XL` for the background, `XS` for
  the favicon), and leave it out when the image is not `ready`.
- [x] AC-3: Guardar refuses an unknown or not `ready` image, and a favicon not square or
  below 32 × 32 px, with its message under the token; a valid one saves.
- [x] AC-4: with `home.background-image` set, the pair scrim → `page.text` is measured
  over black and over white; below 4.5:1 on either it is shown and Guardar is refused;
  without an image it is not measured.
- [x] AC-5: the image control shows "Sin imagen", a thumbnail with "Cambiar" and "⟲",
  or the unavailable message; choosing an image in the dialog puts it in the draft and
  the theme's frame draws it at once.
- [x] AC-6: the Elegir imagen dialog lists the `ready` images, disables the ones that do
  not fit the favicon with their reason, and shows "Procesando" for a new upload, asking
  again until it is ready.
- [x] AC-7: Android, iOS and web draw the home with the image covering the content area
  and the scrim over it; with no image, or while it loads, or when it fails, the home is
  as today; white and dark keep drawing no image.
- [x] AC-8: web sets the favicon of the theme in force in the server render and when the
  theme changes, and goes back to the build's favicon when it ends.
- [x] AC-9: the themes list miniature draws the background of a theme that sets one.
- [x] AC-10: screenshot tests of the home with a background image, base white and base
  dark, on the three clients; of the image control and the Elegir imagen dialog in the
  backoffice.

## Open questions

- Background covering the home with a scrim token, contrast measured over black and
  white, favicon from a square image's `XS` variant, images chosen from the Imágenes
  library with Subir, the override holding the image id (decided 2026-11-29).
- The image tokens' contract type is `image`, a project extension of the W3C format,
  which has no image type; scrim at 80 % of the page background in white and dark;
  Coil on Android for loading the image (decided 2026-11-29).
- The picker and Subir need `IMAGES`, as the Imágenes section; operators hold every
  permission but those about money, so whoever edits themes can choose (decided
  2026-11-29).
- Safari is checked by hand with a WebP favicon in the six checks; the e2e tests run in
  Chromium.

## Implementation checklist

- [x] Workspace: type image and the three tokens in `base.json`; `sync_contracts.py`
  publishes and generates them
- [x] Backend: image resolution, save checks, worst-case contrast, `image_facts` in
  `images`, schema exported
- [x] Web: image control, Elegir imagen dialog, home background, favicon
- [x] Android and iOS: home background (Coil, `RemoteImages`)
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Backend: `images` gains `ImagesRepository.many`, `ImageFacts` and
  `ImagesService.image_facts`; `app_config` gains `TokenType.IMAGE`, `Backdrop`
  (`ThemeBackdrop` in the admin schema), `ThemeImage`, the codes `IMAGE_UNAVAILABLE` and
  `FAVICON_NOT_SQUARE`, and an `ImageLookup` port its service receives from
  `get_images_service`. `applied_overrides` is now async, so `ActiveTheme.overrides` and
  `AdminSeasonalTheme.resolvedOverrides` are resolver fields over the theme kept private.
  No migration.
- Web: `overrideStyle` writes an image as `url("…")` and only takes http URLs with no
  quote, space or parenthesis; `faviconOf` and `applyFavicon` place the favicon in the
  server render and in `ThemeRefresher`; `HomeBackground` reads the custom property from
  `<html>` and fills the height the shell leaves (`AppShell`'s `main` is a flex column,
  the shell layout at least the window's height); `ImagePicker` is the Elegir imagen
  dialog; a `bg-home-background-image` utility in `styles/theme.css`.
- Android: Coil 3.6.3 (`coil-compose`, `coil-network-okhttp`); `HomeBackground` draws
  the image and its scrim in the same frame from the painter's state.
- iOS: `RemoteImages` (URLSession and `NSCache`) in the environment; `HomeBackground`
  makes `page.background` transparent for its content while it draws the image, so
  `ComingSoon` keeps its own background elsewhere.
- Changes to approved tests, each with the user's permission: the 0019 web test of the
  `AppShell` groups; `uploaded_by_kind` `'backoffice'` in the backend helper of this
  ticket; a wait for "Próximamente" before the visibility event in two e2e tests of this
  ticket.
- `HomeBackground` has a catalogue entry in the three clients; with the user's
  permission it was added to the expected lists of the 0015 tests (web and iOS) and of the
  0019 test of the groups by entry.
- The two screenshots of the image control were re-recorded with the user's permission:
  the catalogue page shows `AppShell`'s doc block, which grew by one line.
- Checked by hand on staging (backend with `img.` host, web on Vercel, Android and iOS):
  background, scrim, colours and favicon.
