---
id: "0051"
title: My radar - self-rating of both radars, positions and birth year
status: done
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-12-26
approved: 2026-12-26
done: 2026-12-27
depends_on: ["0039", "0040", "0050"]
epic: E09
tag: v0.9.2
---

# 0051 - My radar

## Goal

A player rates themselves on both radars, says which positions they play and their
birth year, right after their first sign-in and later from Perfil, so their radar
exists from the start and every later screen can show it.

## Scope

**In scope**

- Backend module `ratings` (ADR 0002 section 9): the radar catalogue in code, the
  positions, whether the first-sign-in step was shown, the self-ratings of both radars
  with their history (one row per save), and events.
- The birth year on `users` (module `accounts`), with its history in `user_changes`.
- The client API to read the catalogue and the player's own radar, save it, skip the
  first-sign-in step, and sync it to the phones (ADR 0014).
- The **Mi radar** screen in the three clients: as a step right after the first
  sign-in, and from Perfil.
- The backoffice: a **Radar** tab in the Usuario detail, read-only.
- Text keys (ADR 0011) and screenshot tests in white and dark (ADR 0008 section 7).

**Out of scope**

- Contacts' radars, votes, averages and the voting quota (E09 ticket 3).
- Comparing teams by their radars (match epics).
- Changing a user's radar from the backoffice.
- Compressing the history into one snapshot per month (a later epic; the history of
  this ticket is shaped for it, ADR 0002 section 9).

## Behaviour

### The radar catalogue (in code)

- Module `ratings` declares the two radars of the epic, `outfield` and `goalkeeper`,
  each with its six sides and two skills per side, with the weights of the epic's
  tables (each side adds up to 100), and each radar's default: **50** outfield, **20**
  goalkeeper.
- Each side and skill has a stable key (`pace`, `sprint-speed`) and a text key
  (`radar.side.pace`, `radar.skill.sprint-speed`, the keys of requirement 0050).
- The clients read the catalogue from the API (`radarCatalogue`), never from their own
  code: the weights are business data (app-architecture principle 5). The phones keep
  it in their local database and read it offline.

### The player's data

- **Positions**: any of `goalkeeper`, `defender`, `midfielder`, `forward` (Arquero,
  Defensor, Mediocampista, Delantero), none or several; `goalkeeper` is never combined
  with the others.
- **Role**: each player has one role, read from the positions: **Arquero** when the
  only position is `goalkeeper`, **Jugador** otherwise (the default). The role decides
  the radar shown and voted; the values of the other radar stay stored, hidden, for a
  player who switches back. No new column: the positions already say it.
- **Birth year**: optional, on `users` (module `accounts`), as the name: personal data
  of the person, cleared with the rest when the account is deleted and synced with
  `syncUsers`. Any age from 0 to 120 is allowed, so the year goes from the current year
  minus 120 to the current year. Mi radar shows the year itself; the backoffice shows
  it with the age (current year minus birth year). The year is the only date asked (data minimisation, GDPR
  article 5.1.c).
- **Prompted**: when the first-sign-in step was closed (saved or skipped), in
  `radar_prompts`. It is stored on the server, so the step appears once per user, not
  per device.

### Self-ratings

- One self-rating per `(user, radar)`, with a value from 1 to 100 for **every skill**
  of that radar. The self-rating is not a vote (ADR 0002 section 9).
- A user without a self-rating on a radar reads that radar's default in every skill.
- **Every player keeps both radars.** The goalkeeper radar is shown only to players
  who mark Arquero, but its values stay when Arquero is unmarked.
- Saving sends the positions, the birth year and the radars that changed. Each radar
  sent is saved whole, and a radar not sent keeps its values. Everything is saved in
  one transaction with the events of ADR 0002 section 10.
- **History**: each saved radar appends one row to `self_rating_history` with every
  skill's value in one JSON column (`{"sprint-speed": 60, ...}`) and the time. A skill
  added to the catalogue later does not change its shape. A later epic compresses it
  into one snapshot per user, radar and month (downsampling with retention, ADR 0002
  section 9). A changed birth year writes its `user_changes` row (ADR 0002 section 6).
- **Events** (ADR 0002 section 10): `accounts.user_birth_year_changed` (old and new
  year), `ratings.positions_changed` (old and new positions), `ratings.self_rating_saved`
  (user and radar, one per saved radar) and `ratings.radar_prompted` (outcome).

### First sign-in

```mermaid
sequenceDiagram
    actor Player
    participant App
    participant Backend
    Player->>App: signs in for the first time
    App->>Backend: myPlayer
    Backend-->>App: promptedAt is null
    App->>Player: Mi radar as a step (Omitir)
    alt Omitir
        Player->>App: Omitir
        App->>Backend: skipRadarPrompt
        App->>Player: Inicio
    else Guardar
        Player->>App: Guardar
        App->>Backend: saveMyRadar
        Backend-->>App: player and self-ratings, promptedAt set
        App->>Player: dialog Afinar or Ir a Inicio
    end
```

- After any sign-in, a user whose `promptedAt` is null sees **Mi radar** as a step
  before Inicio (on the web, the signed-in shell sends them to `/profile/radar?step=1`). The phones read it from the local database after the initial sync.
- **Omitir** (in the top bar, in place of back) records the step as shown and opens
  Inicio. Every skill stays at its default.
- **Guardar** saves (with the details untouched if the player never opened them) and
  asks "¿Querés afinar tu autoevaluación?". **Afinar** keeps the screen open with
  Detalles expanded, now editing against what was saved. **Ir a Inicio** opens Inicio.
- The step never appears again for that user, on any device. Mi radar stays reachable
  from Perfil in the account menu.

### Sync to the phones (ADR 0014)

- `syncPlayers` and `syncSelfRatings` send the viewer's own rows changed since the
  cursor. E09 ticket 3 widens them to the viewer's contacts.
- Offline, the phones show Mi radar from the local database, with Guardar disabled and
  its reason. The web is always online.

### Account deletion

Deleting an account clears the birth year with the rest of the personal data of
`users` (ADR 0002 section 11), and the positions in the `ratings` consumer of
`accounts.user_deleted`.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Mi radar (step after the first sign-in) | `FormScreen` | `Guardar` | One form: the switcher, the radar over the photo, its legend and the player header pinned at the top; below them the Detalles section (positions and sliders) | Explicit | Loading, error, data, saving | R-FORM-1: **Omitir** in place of Cancelar, since there is nothing to go back to. R-SCREEN-4: the title is not drawn (only for screen readers and the browser tab), so the radar starts at the top |
| Mi radar (from Perfil) | `FormScreen` | `Guardar` | The same form | Explicit | Loading, error, offline, data, saving | R-SCREEN-4: the title is not drawn, as on the step |
| Afinar question | Dialog | `Afinar` | Question and two buttons | None | Data | None |
| Account menu | Menu on the navigation's photo | None | **Perfil** (Mi radar), **Cuenta** (the account page), **Mis sesiones**, **Cerrar sesión** (confirmed) | None | Data | None |
| Cuenta (the former Perfil page) | the existing section | None | Loses Mis sesiones and Cerrar sesión, which move to the account menu | Immediate | existing | None |
| Usuario (backoffice) | existing `DetailScreen` | None | Tabs: Datos, Sesiones, Contactos, **Radar** (one part: the read-only radar) | None | Loading, error, no permission | None |

**Mi radar** (web `/profile/radar`):

- **Pinned at the top, always visible while the rest scrolls** (a sticky header):
  - the role row, above the chart: **Jugador** at the left and **Arquero** at the
    right, always in those places. The role in force is a filled button with a check
    ("✓ Jugador"); the other is a text button, muted but legible (AA contrast), with a
    question mark ("¿Arquero?"). Tapping it opens a confirmation (it changes how the
    others see and vote the player): "¿Cambiar a arquero?" with "Solo podés tener un
    rol. Te van a ver y votar como arquero. Tus valores de jugador quedan guardados por
    si volvés." and **Cancelar** / **Cambiar a arquero** (and the same towards jugador:
    "¿Cambiar a jugador?", "Solo podés tener un rol. Te van a ver y votar como jugador.
    Tus valores de arquero quedan guardados por si volvés.", **Cambiar a jugador**).
    Confirming shows that role's radar at once; the role is saved with Guardar
    (R-FORM-2);
  - `RadarChart`, with the editable series drawn over the player's photo: the photo is
    a circle a little larger than the radar, behind it, under a veil of the surface
    colour so the grid, the series and the labels stay clear; without a photo, the
    generic silhouette. A camera button on the circle's lower edge, between
    Gambeta and Pase, outside the hexagon (labelled **Cambiar foto**), opens the same photo menu as Perfil (gallery,
    camera on touch devices, crop, Quitar foto); the radar itself never opens it;
  - its legend;
  - the player header: the name, and under it "Año de nacimiento" with its pencil,
    followed by the year when there is one ("Año de nacimiento 1990").
- **Series**:
  - Without a saved self-rating on the shown radar: one red series labelled
    "Autoevaluación", at the radar's default, editable.
  - With one: red labelled "Antes", the saved values, and blue labelled "Ahora", the
    values being edited, starting equal. Only blue moves. After Guardar, red takes
    the new values.
- **Birth year**:
  - The pencil (labelled **Cambiar año de nacimiento**) turns the line into the field
    "Año de nacimiento (opcional)".
  - The value is saved with the screen's Guardar (one saving model, R-FORM-2).
  - Without a year, the line shows only "Año de nacimiento" with the pencil.
  - Error under the field: "Escribí un año entre {from} y {to}."
- **Detalles**, under the pinned part: a toggle **Detalles** that expands two things.
  - **Posiciones**, only with the role Jugador: three checkboxes (Defensor,
    Mediocampista, Delantero). With the role Arquero there are no positions to choose.
  - `RadarSliders` of the role's radar, linked to the chart.
- **Guardar**:
  - It shows progress and cannot be pressed twice (R-FORM-6).
  - Success: "Guardamos tu radar." (snackbar or toast), and the Afinar question on the
    first-sign-in step.
  - Error: "No pudimos guardar tu radar. Probá de nuevo." with the values kept.
- **Leaving with unsaved changes** asks: "¿Salir sin guardar los cambios de tu radar?"
  with **Salir** and **Seguir editando** (R-FORM-1).
- **Offline** (phones): the offline banner, the values from the local database, and
  Guardar disabled with "Necesitás conexión para guardar."
- **Loading and error**: the web reads online, with loading and error with
  **Reintentar**; the phones read the local database.

**Afinar question**: "¿Querés afinar tu autoevaluación?" with body "Podés ajustar cada
habilidad y elegir tus posiciones.", and the buttons **Afinar** (primary) and **Ir a
Inicio** (R-FORM-3: verbs, never Sí or No).

**Account menu** (the "account menu" pattern: a menu anchored to the user's photo in
the top bar): the photo in the navigation opens a menu with **Perfil** (opens Mi
radar), **Cuenta** (the account page: photo, name, alias, Aparecer en sugerencias,
Eliminar cuenta), **Mis sesiones** and **Cerrar sesión**, which asks "¿Cerrar sesión en
este dispositivo?" before leaving (R-ACTION-2). The photo is marked current on every
page under `/profile`. On the phones the Perfil tab opens Mi radar, whose top bar holds
Guardar and the **Menú de la cuenta** button (the platform's overflow menu: three dots on
Android, `ellipsis.circle` on iOS) with **Cuenta**, **Mis sesiones** and **Cerrar
sesión**; Cuenta and Mis sesiones open as pages over Mi radar, closed with the back.

**Usuario › Radar** (backoffice, permission `USERS`):

- the Jugador / Arquero switcher, always shown;
- `RadarChart` read-only, with one series: the user's self-rating, or the default with
  "Sin autoevaluación";
- the positions, the birth year with the age, the date of the first-sign-in step
  ("Paso inicial: guardado / omitido el {date}", or "Todavía no lo vio"), and the date
  of the last saved self-rating of each radar.

New components with catalogue entries in the three clients: `PlayerHeader` (name,
birth year with its pencil) and `PositionPicker` (the four checkboxes). Mi radar gets
catalogue states for the first self-rating, editing against the saved one, goalkeeper
shown, Detalles open, saving, offline and error.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `users` | `birth_year` | integer, nullable | module `accounts`; check from 1900 to 2200; the service checks ages 0 to 120 |
| `player_positions` | `user_id` | uuid, FK `users` | primary key with `position` |
| `player_positions` | `position` | string | `goalkeeper`, `defender`, `midfielder`, `forward` (check) |
| `player_positions` | `created_at` | timestamptz, not null | |
| `radar_prompts` | `user_id` | uuid, primary key, FK `users` | |
| `radar_prompts` | `outcome` | string, not null | `saved` or `skipped` (check) |
| `radar_prompts` | `prompted_at` | timestamptz, not null | |
| `radar_prompts` | `sync_xid` | `xid8` | sync trigger (ADR 0014) |
| `self_ratings` | `id` | uuid, primary key | |
| `self_ratings` | `user_id` | uuid, FK `users`, not null | unique with `radar` |
| `self_ratings` | `radar` | string, not null | `outfield`, `goalkeeper` (check) |
| `self_ratings` | `created_at`, `updated_at` | timestamptz, not null | |
| `self_ratings` | `sync_xid` | `xid8` | sync trigger (ADR 0014); also moved by a change of positions |
| `self_rating_scores` | `self_rating_id` | uuid, FK `self_ratings` | primary key with `skill` |
| `self_rating_scores` | `skill` | string, not null | a skill key of the radar (checked by the service) |
| `self_rating_scores` | `value` | integer, not null | check 1 to 100 |
| `self_rating_history` | `id` | bigint, primary key | identity |
| `self_rating_history` | `user_id` | uuid, FK `users`, not null | |
| `self_rating_history` | `radar` | string, not null | check as `self_ratings` |
| `self_rating_history` | `scores` | jsonb, not null | every skill's value, by skill key |
| `self_rating_history` | `saved_at` | timestamptz, not null | |

Indexes: `radar_prompts (sync_xid)`, `self_ratings (sync_xid)`,
`self_rating_history (user_id, radar, saved_at)`. ADR 0002 section 9 is edited in place
with these tables and the shape of the history.

## API

Client schema:

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL query | `radarCatalogue` | user | | `[Radar!]!`: `key` (`OUTFIELD`, `GOALKEEPER`), `default: Int!`, `sides: [RadarSide!]!` (`key`, `labelKey`, `skills: [RadarSkill!]!` with `key`, `labelKey`, `weight`) |
| GraphQL field | `User.birthYear` | user | | `Int` (also in `syncUsers`) |
| GraphQL query | `myPlayer` | user | | `Player!`: `userId`, `positions: [Position!]!`, `promptedAt: DateTime`, `selfRatings: [SelfRating!]!` (`radar`, `scores: [Score!]!` with `skill`, `value`, `updatedAt`) |
| GraphQL mutation | `saveMyRadar` | user | `birthYear: Int` (null clears), `positions: [Position!]!`, `selfRatings: [SelfRatingInput!]!` (`radar`, `scores`; each radar at most once) | `Player` or `INVALID_BIRTH_YEAR { from, to }`, `INVALID_SCORES` (a skill missing, unknown or out of 1-100), `INVALID_POSITIONS` (`GOALKEEPER` with other positions) |
| GraphQL mutation | `skipRadarPrompt` | user | | `Player` (idempotent: an already set `promptedAt` stays) |
| GraphQL query | `syncPlayers` | user | `after`, `first` (as `syncUsers`) | connection of `PlayerRecord`: `userId`, `positions`, `promptedAt`, `changedAt` |
| GraphQL query | `syncSelfRatings` | user | `after`, `first` | connection of `SelfRatingRecord`: `id`, `userId`, `radar`, `scores`, `changedAt` |

Admin schema (`USERS`): `AdminUser.birthYear`, `AdminUser.player` (`positions`,
`promptedAt`, `promptOutcome`, `selfRatings` with `updatedAt`) and `radarCatalogue`.

Every operation is registered for each client build (trusted documents, ADR 0016).
The general rate limits apply; there is no business quota.

## Where the rule lives

- The catalogue: `app/modules/ratings/catalogue.py`, the one declared list, read by
  `RatingsService.catalogue()`.
- Saving: `RatingsService.save_own(user_id, birth_year, positions, self_ratings)`
  validates against the catalogue, writes the history and the events, and records the
  prompt (`saved`) when there was none. It is called only by `saveMyRadar`, and sets
  the birth year through `AccountsService.set_birth_year(user_id, birth_year, actor)`
  (range, `user_changes` row, event) in the same transaction. `ratings` imports the
  service of `accounts`, never the other way round.
- Skipping: `RatingsService.skip_prompt(user_id)`, called only by `skipRadarPrompt`.
- Reading with defaults: `RatingsService.player_of(user_id)`, the only place a missing
  self-rating becomes the radar's default.
- Account deletion: the anonymisation of `accounts` clears `birth_year`;
  `RatingsService.forget_player(user_id)` clears the positions, called only by the
  `ratings` consumer of `accounts.user_deleted`.
- `ratings` imports nothing from `network`. The scope of `syncPlayers` and
  `syncSelfRatings` is the viewer in this ticket.

## Configuration

No new variables or settings.

## Acceptance criteria

- [x] AC-1: `radarCatalogue` returns the two radars with the six sides and two skills
  per side of the epic, the weights of its tables (each side adds up to 100), the
  defaults 50 and 20, and the text keys of requirement 0050.
- [x] AC-2: `myPlayer` for a user without data returns no birth year, no positions, no
  `promptedAt`, and both radars at their defaults in every skill.
- [x] AC-3: `saveMyRadar` saves the birth year, the positions and each radar sent,
  whole, in one transaction. A radar not sent keeps its values. Each saved radar
  appends one `self_rating_history` row with every skill's value; a changed birth year
  writes its `user_changes` row; the events are published.
- [x] AC-4: `saveMyRadar` rejects a missing, unknown or out-of-range skill
  (`INVALID_SCORES`), a birth year outside ages 0 to 120 (`INVALID_BIRTH_YEAR`),
  a radar sent twice, and `GOALKEEPER` combined with other positions
  (`INVALID_POSITIONS`), saving nothing.
- [x] AC-5: the first save sets `promptedAt` with `saved`. `skipRadarPrompt` sets it
  with `skipped` and is idempotent. A later save does not change it.
- [x] AC-6: every operation of this ticket answers `UNAUTHENTICATED` without a session.
  The admin `AdminUser.player` needs the permission `USERS`.
- [x] AC-7: `syncPlayers` and `syncSelfRatings` return the viewer's rows changed since
  the cursor, and nothing of other users.
- [x] AC-8: deleting an account clears the birth year and the positions.
- [x] AC-9: after a sign-in with `promptedAt` null, the clients open Mi radar as a step
  with Omitir. Omitir opens Inicio, and the step does not appear again on any device.
- [x] AC-10: on the step, Guardar saves, shows "Guardamos tu radar." and asks the
  Afinar question. Afinar keeps the screen with Detalles open. Ir a Inicio opens
  Inicio.
- [x] AC-11: without a saved self-rating, the chart shows one red editable series
  labelled "Autoevaluación" at the default. With one, red "Antes" shows the saved
  values and blue "Ahora" the edited ones; after Guardar, red takes the new values.
- [x] AC-12: Detalles shows the three outfield positions (only with the role Jugador) and
  the sliders of the role's radar, linked
  to the chart. The radar, its legend and the player header stay visible while the
  details scroll.
- [x] AC-13: the role row shows the role in force ("✓ Jugador" by default, "Arquero"
  for a player whose only position is Arquero) and the other with a question mark;
  tapping it asks, and confirming shows that role's radar, kept at the same size and
  place; Cancelar changes nothing. Guardar saves the role as the positions and only the
  role's radar. The chart is drawn over the player's photo (or the
  silhouette), and the camera button **Cambiar foto** opens the photo menu.
- [x] AC-14: the pencil edits the birth year in place, saved with Guardar. The header
  shows "Año de nacimiento" followed by the year, or alone without one. An invalid year shows
  its error under the field.
- [x] AC-15: leaving with unsaved changes asks. Guardar shows progress and cannot be
  pressed twice. On the phones, offline shows the local values with Guardar disabled
  and its reason.
- [x] AC-16: the navigation's photo opens the account menu: Perfil opens Mi radar,
  Cuenta the account page, Mis sesiones the sessions, and Cerrar sesión asks before
  leaving. The account page no longer holds Mi radar, Mis sesiones or Cerrar sesión.
- [x] AC-17: the backoffice Usuario detail has the Radar tab, read-only, with both
  radars through the switcher, the positions, the birth year, the step's outcome and
  date, and the last save of each radar.
- [x] AC-18: every new text key exists in `es-AR` and `en`. `PlayerHeader`,
  `PositionPicker` and the states of Mi radar have catalogue entries with screenshot
  tests in white and dark in the three clients.

## Open questions

- None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend: module `ratings` (catalogue, models, service, API, admin API, consumer,
  sync queries)
- [x] Migration generated with autogenerate and applied
- [x] Text keys in `texts/base.json` and generated
- [x] Web: Mi radar (step and from Perfil), `PlayerHeader`, `PositionPicker`, the Perfil
  row, the backoffice Radar tab, catalogue entries and screenshots
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web

Mobile phase:

- [x] Android: local database entities and sync, Mi radar, `PlayerHeader`,
  `PositionPicker`, the account menu, catalogue previews and screenshots
- [x] iOS: SwiftData models and sync, Mi radar, `PlayerHeader`, `PositionPicker`, the
  account menu, catalogue entries and snapshots
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

Web phase:

- Backend: module `ratings` (`catalogue.py`, `models.py`, `schemas.py`, `repository.py`,
  `service.py`, `api.py`, `admin_api.py`, `dependencies.py`, `consumers.py`), registered in
  both schemas, the contexts, the worker and `app/models`; `accounts` gains
  `users.birth_year`, `AccountsService.set_birth_year`, `User.birthYear` and
  `AdminUser.birthYear`/`AdminUser.player`.
- Migrations (autogenerate, in two steps because `alembic_utils` cannot compare a
  trigger on a table that does not exist yet): `ratings_and_birth_year` (tables, column)
  and `ratings_sync_triggers`.
  `ck_users_birth_year` was added by hand to `ratings_and_birth_year` with the
  developer's permission (autogenerate does not detect a new check on an existing table).
- The text variables of "Escribí un año entre…" are `first` and `last` (`from` is a
  Python keyword in the generated backend accessors).
- On the step, the Afinar question opens 0.5 s after the success snackbar: the modal
  dialog makes the rest of the page inert, so the confirmation is announced first.
- Web round 1 (developer, 2026-12-26): no visible title, switcher always above the chart,
  the photo behind the radar with the Cambiar foto button (the photo menu of Perfil,
  moved to `useProfilePhoto` in `accounts`), the header shows the birth year instead of
  the age, Detalle renamed Detalles.
- Web round 2 (developer, 2026-12-26): the switcher reads Jugador / Arquero
  (`radar.outfield`), and the navigation's photo opens the account menu (Perfil, Cuenta,
  Mis sesiones, Cerrar sesión); the sign-out moved from the account page to the menu
  (`useLeave` in `accounts`).
- Web round 3 (developer, 2026-12-26): the form's footer puts Cancelar (or Omitir) at
  the left edge and Guardar at the right edge; ADR 0012 section 3 edited in place.
- Web round 4 (developer, 2026-12-26): switching Jugador and Arquero kept resizing the
  chart and the photo, because the drawing fitted the shown radar's labels
  ("Ubicación" is wider than "Físico"). `RadarChart` gains `fitTo`, the other radars'
  sides, whose labels reserve room hidden, so both radars share one size; Mi radar
  and the backoffice Radar tab pass it.
- Web round 5 (developer, 2026-12-26): one role per player (Jugador by default, or
  Arquero), read from the positions; the role row with the confirmation replaces the
  switcher; Guardar sends only the role's radar; the backend refuses `GOALKEEPER` with
  other positions (`INVALID_POSITIONS`). No schema change. ADR 0002 section 9 and E09
  edited in place.
- The web uses `Checkbox` for the first time in the app; it gets its catalogue entry.

Mobile phase:

- Android: Room entities `players`, `self_ratings` and `radar_catalogue` and
  `users.birth_year` (database version 3); synced types `players` and `self-ratings`
  joined through `RatingsModule`; the catalogue is kept for offline. The mutation's
  `Player` carries no self-rating id, so the local rows are keyed by user and radar.
  `MyRadarScreen`, `MyRadarViewModel`, `RatingsNavigation` (`MyRadarDestination`,
  `RadarPromptDestination`), `PlayerHeader`, `PositionPicker`, `AccountMenu`;
  `FormScreen` gains a hidden title, the saving progress, a leading action and more
  actions; `RadarChart` gains the photo backdrop and `fitTo`.
- iOS: target `FeaturesRatings` (SwiftData `PlayerRecord`, `SelfRatingRecord`,
  `CatalogueRecord`, store version 3), the same screen and components; `FormScreen`
  gains `FormScreenOptions`; `MyRadarAPI` is main-actor isolated.
- Both phones: the step gate asks once the `players` type completed a download without
  a closed step (a user who never saved or skipped has no player row). The Perfil tab
  opens Mi radar with the account menu in its top bar; sign-out and Mis sesiones left
  the account page (developer, 2026-12-26).
- Mobile round 2: the Perfil tab draws only the user's photo, without the word Perfil
  under it, as on iOS; its name stays as the tab's accessible name (TalkBack). The old
  0039 test "the Perfil tab shows the user's photo above its name" now checks the photo
  inside the tab, with no name under it. When the shell gets no profile, its Profile
  section draws the language field (as before this ticket).
