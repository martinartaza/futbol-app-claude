---
id: "0052"
title: Player card - the radar on a card with overall rating, level and the row of values
status: approved
kind: feature
projects: [backend, android, ios, web, workspace]
created: 2026-12-27
approved: 2026-12-27
done:
depends_on: ["0050", "0051"]
epic: E09
tag: v0.9.3
---

# 0052 - Player card

## Goal

A player sees their radar as a card, like the Ultimate Team cards of EA Sports FC but
with a design of our own: the overall rating and the level at a glance, the photo, the
radar and the six values in one piece. The same `PlayerCard` then serves every screen
that shows a player or compares two series (the self-rating, a vote, two teams).

## Scope

**In scope**

- `PlayerCard` in the generic UI layer of the three clients (Android `ui/`, iOS `UI`,
  web `src/components/`): three layers (the frame coloured by level, the photo, the
  radar on top), the overall rating and the position at the top left, the name, the
  row of the six values, and the legend.
- The overall rating (`overallOf`) and the level (`levelOf`), one pure function each
  per client, with the same cases in the three.
- The levels and their thresholds in the radar catalogue of module `ratings`, read by
  the clients from `radarCatalogue` (business data, app-architecture principle 5).
- A new `RadarChart` option, `cornerValues`, to draw the corners with the side's name
  only.
- **Mi radar** (requirement 0051) uses `PlayerCard` in its pinned part, in the three
  clients.
- Design tokens `player-card.*` and the level colours, white and dark; text keys
  (ADR 0011); catalogue entries with screenshot tests in white and dark
  (ADR 0008 section 7).

**Out of scope**

- The screens of voting and of a contact's radar (E09 ticket 4) and team comparison
  (match epics): this ticket gives them the card's states in the catalogue.
- The backoffice Radar tab, which keeps `RadarChart` (fixed theme, ADR 0007).
- The overall per position (a possible requirement of a later epic, in E09).
- The club or team on the card (when clubs or teams exist, E09 "Possible requirements
  of later epics").
- Sharing the card outside the app.

## Behaviour

### Overall rating and level

- **Overall** (`overallOf`): the plain mean of the radar's side values, each side the
  weighted mean of its skills (requirement 0050), taken without rounding; the mean is
  shown rounded half up to an integer. With six sides of 54.55, 50, 50, 50, 50, 50 the
  overall is 50.76 and shows **51**. Averages of votes with decimals are treated the
  same.
- **Levels** (`levelOf`), as EA Sports FC: **bronze** under 65, **silver** from 65 to
  74, **gold** from 75. The level is read from the overall as shown (an overall of
  64.6 shows 65 and is silver). The same thresholds for both radars.
- The catalogue of module `ratings` declares the levels in order, each with its key
  and the lowest overall it starts at (`bronze` 1, `silver` 65, `gold` 75), and
  `radarCatalogue` returns them on each radar. The clients never hold the thresholds in code: the
  functions take the levels they receive.
- Every player starts at the default (50, or 20 on the goalkeeper radar), so every new
  card is bronze.

| Sides | Overall shown | Level |
|---|---|---|
| all 50 | 50 | bronze |
| 64, 65, 65, 65, 65, 64 (mean 64.67) | 65 | silver |
| all 74.4 | 74 | silver |
| 75, 75, 75, 75, 75, 74 (mean 74.83) | 75 | gold |
| all 100 | 100 | gold |
| all 1 | 1 | bronze |

### The card

```mermaid
flowchart TB
    frame["Frame, coloured by level"] --> photo["Photo, or the silhouette"]
    photo --> radar["RadarChart, corners with names only"]
    radar --> head["Overall and position, top left"]
    head --> name["Name"]
    name --> row["Row of the six values"]
    row --> legend["Legend"]
```

- **Frame**: the card has the outline of a collectible card, not a rectangle: the top
  corners cut straight at an angle (chamfer) and the bottom closing in a shield point
  with curved sides (a shape of our own). It is drawn in code, the same in the three
  clients, from the colours of the level of the **headline series** (below): a bevelled
  border (a light edge, the metal and a dark edge, with a thin dark line inside), and
  inside brushed metal with a diagonal sheen. Above, behind the radar, a faint
  honeycomb of small hexagons fading downwards; a thin light line divides it from the
  lower part, smooth and lighter, which holds the name, the row and the legend. Its
  tokens are `player-card.frame.bronze`, `.silver` and `.gold` (`color`, `edge-light`,
  `edge-dark`, `tint` and `tint-end`), with the text drawn on the metal paired for AA
  contrast (WCAG 2.2, 1.4.3). The overall is drawn straight on the metal and the
  position in a pill of the level's colour.
- **Fixed size**: the card keeps its size while it is edited: every cell of the row
  keeps the room of the difference line, drawn or not, so a difference appearing or
  disappearing moves nothing (decided by the developer on the web, 2026-12-27).
- **Photo**: the player's photo (or the generic silhouette) behind the radar, under the
  surface veil of requirement 0051. It has an **optional action**: a screen that gives
  one shows the camera button on the photo's lower edge with its label (Mi radar:
  **Cambiar foto**); without it nothing is drawn.
- **Radar**: `RadarChart` with `cornerValues` off, its sides, series, editable series,
  switcher and `fitTo` as the screen gives them.
- **Top left**: the overall of the headline series, large, and under it the
  **position**: on the outfield card the outfield positions the player marked, in the
  order DEF · MED · DEL, nothing when none is marked; on the goalkeeper card **ARQ**.
- **Name**: the player's name, under the radar, centred.
- **Row of values**: six cells in the order of the sides, each with the side's short
  name (Ritmo is RIT) over its value. With one series, the value. With two, the value
  of the headline series and, beside it in smaller type, its **difference** with the
  other series, signed (`+6`, `−3`), in the colour of the other series; no difference
  is drawn when they are equal. The values follow the drag and the sliders at once.
- **Legend**: under the row, the one or two items of `RadarChart`'s legend, moved out
  of the chart.
- **Headline series**: the editable one; with none editable, the first. The overall,
  the level and the row's main values are those of the headline series.

### The card with two teams

- Option `comparison`: the card shows two teams, so it has **no photo**, **no
  position**, a **neutral frame** (`player-card.frame.neutral`) and no level.
- Its gradient is the neutral one (`player-card.frame.neutral`). The top left shows
  both overalls, red and blue, one beside the other; the name line
  shows the screen's title (for instance "Equipo 1 vs Equipo 2").
- The row shows both values in each cell, red over blue, with no difference; the blue
  value takes the room of the difference line, so the card has the same size.

### `RadarChart`: corner values

- New option `cornerValues`, default **on** (the drawing of requirement 0050).
- **Off**: each corner shows only its side's name. While a corner is being dragged
  (the pointer holds its handle, or the handle has the keyboard focus), that corner
  shows its value under the name, in the colour of the editable series, and hides it
  on release (or when the focus leaves). The chart's text alternative and the
  handles' accessible values do not change.

### Mi radar

- The pinned part of Mi radar (requirement 0051) becomes: the role row, then
  `PlayerCard` (photo with the **Cambiar foto** action, the editable series, the
  overall, the position, the name, the row and the legend), then the line "Año de
  nacimiento" with its pencil. `PlayerHeader` keeps only the birth year line; the name
  moves into the card.
- The series stay as in 0051: one red "Autoevaluación" for the first self-rating, red
  "Antes" and blue "Ahora" (editable, the headline) when editing.
- Switching the role keeps the card at the same size and place, as the chart did
  (`fitTo`).
- Everything else of Mi radar stays as approved in 0051.

### Options

The same options in the three clients, in each platform's style, data only (skill
`reuse-components`):

| Option | Values | Default |
|---|---|---|
| `sides`, `series`, `editable`, `onChange`, `switcher`, `fitTo`, `disabled` | as `RadarChart` | as `RadarChart` |
| `levels` | the catalogue's levels | required |
| `name` | the player's name, or the comparison's title | required |
| `photo` | the image, or none for the silhouette | none |
| `photoAction` | the action placed on the photo (Mi radar: the camera button Cambiar foto with its menu) | absent |
| `positions` | the positions to show (already filtered by the screen for the shown radar) | none |
| `comparison` | the two-teams card | false |

The card builds its accessible name itself (below), so it takes no `label`.

### Accessibility

- The card is one group whose accessible name reads the name, the overall, the level
  and the position ("Ana Pérez, media 51, bronce, DEF · MED"); the row is read as the
  list of sides with each value and difference.
- The level is never told by colour alone: its name is in the accessible name, and the
  overall is always shown as a number (WCAG 2.2, 1.4.1).
- The photo action keeps its target of 48 dp, 44 pt or 44 CSS px (R-A11Y-2).

### Text keys

Plain keys, `where` the catalogue entry `PlayerCard`:

| Key | es-AR | en |
|---|---|---|
| `player-card.overall` | Media | Overall |
| `player-card.level.bronze` | Bronce | Bronze |
| `player-card.level.silver` | Plata | Silver |
| `player-card.level.gold` | Oro | Gold |
| `player-card.label` | {name}, media {overall}, {level}, {positions} | {name}, overall {overall}, {level}, {positions} |
| `position.defender.short` | DEF | DEF |
| `position.midfielder.short` | MED | MID |
| `position.forward.short` | DEL | FWD |
| `position.goalkeeper.short` | ARQ | GK |
| `radar.side.pace.short` | RIT | PAC |
| `radar.side.shooting.short` | TIR | SHO |
| `radar.side.passing.short` | PAS | PAS |
| `radar.side.dribbling.short` | GAM | DRI |
| `radar.side.defending.short` | DEF | DEF |
| `radar.side.physical.short` | FÍS | PHY |
| `radar.side.diving.short` | EST | DIV |
| `radar.side.handling.short` | MAN | HAN |
| `radar.side.kicking.short` | SAQ | KIC |
| `radar.side.reflexes.short` | REF | REF |
| `radar.side.speed.short` | VEL | SPE |
| `radar.side.positioning.short` | UBI | POS |

The catalogue returns a `shortLabelKey` for each side next to its `labelKey`.

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Mi radar (step and from Perfil) | `FormScreen` (0051) | `Guardar` | As 0051, with `PlayerCard` in the pinned part | Explicit | As 0051 | As 0051 |

Catalogue entries `PlayerCard` in the three clients, white and dark:

| State | What it shows |
|---|---|
| First self-rating | Outfield, one red editable series at 50, bronze, photo with Cambiar foto, DEF · MED |
| Editing against the saved one | Red "Antes" and blue "Ahora" editable with other values, the row with differences, silver |
| Gold | A read-only series with an overall of 75 or more |
| Goalkeeper | The goalkeeper radar at 20, ARQ, bronze |
| Voting | Red "Promedio (3 votos)" and blue "Tu voto" editable, the voted player's photo without action |
| Two teams | `comparison`: "Equipo 1" and "Equipo 2", neutral frame, both overalls, the row red over blue |
| Without photo or position | The silhouette, no position line |
| Dragging | `cornerValues` off with one corner showing its value |

The corners with names only are seen in the `PlayerCard` states, so `RadarChart`'s
catalogue entry keeps its states of 0050. Mi radar's catalogue states of 0051 are
taken again with the card.

## Data model

No table changes. The levels are part of the catalogue in code
(`app/modules/ratings/catalogue.py`).

## API

Client and admin schemas (additive, ADR 0003):

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GraphQL field | `Radar.levels` (each radar of `radarCatalogue`, the same levels on both) | user | | `[RadarLevel!]!`: `key` (`BRONZE`, `SILVER`, `GOLD`), `from: Int!`, `labelKey` |
| GraphQL field | `RadarSide.shortLabelKey` | user | | `String!` |

The new fields are registered with each client build's operations (ADR 0016). The
phones keep the levels with the catalogue in their local database for offline reads
(ADR 0014).

## Where the rule lives

- The thresholds: `app/modules/ratings/catalogue.py`, the one declared list of levels,
  read by `RatingsService.catalogue()`.
- The overall and the level shown: `overallOf` and `levelOf` in each client's generic
  UI layer, next to `scaleSide`, taking the levels from the catalogue.

## Configuration

No new variables or settings.

## Acceptance criteria

- [ ] AC-1: `radarCatalogue` returns the levels bronze from 1, silver from 65 and gold
  from 75 with their text keys, and each side's `shortLabelKey`.
- [ ] AC-2: `overallOf` gives the plain mean of the side values without rounding them
  first, shown rounded half up, and `levelOf` the level of the shown overall, with the
  cases of the table in the three clients.
- [ ] AC-3: `PlayerCard` draws the frame in the colour of the headline series' level,
  the photo (or the silhouette), the radar with names only at the corners, the overall
  and the position at the top left, the name, the row of the six values with their
  short names, and the legend under the row.
- [ ] AC-4: with two series the row shows the headline series' values with the signed
  difference to the other in the other's colour, none when equal; the overall, level
  and row follow a drag and a slider at once.
- [ ] AC-5: the position shows the marked outfield positions in the order
  DEF · MED · DEL on the outfield card, ARQ on the goalkeeper card, and nothing when
  none is marked.
- [ ] AC-6: the photo action draws the camera button with its label only when given,
  and pressing it calls it.
- [ ] AC-7: with `comparison` the card has no photo, no position, the neutral frame,
  both overalls in red and blue, and the row with both values per cell.
- [ ] AC-8: `RadarChart` with `cornerValues` off shows only the names, and the dragged
  corner shows its value while dragging (pointer and keyboard) and hides it on
  release; with the default the drawing of 0050 does not change.
- [ ] AC-9: Mi radar shows `PlayerCard` in its pinned part with the role row above it
  and the birth year line under it; switching the role keeps the card's size and place;
  the behaviour of 0051 stays.
- [ ] AC-10: the card's accessible name reads the name, the overall, the level and the
  position.
- [ ] AC-11: every new text key exists in `es-AR` and `en`; `PlayerCard`'s states have
  catalogue entries with screenshot tests in white and dark in the three clients, and
  the frame tokens pass the contrast check.

## Open questions

- None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend: levels and short label keys in the catalogue and `radarCatalogue`, both
  schemas exported
- [x] Design tokens `player-card.*` and level colours, generated
- [x] Text keys in `texts/base.json` and generated
- [x] Web: `PlayerCard`, `overallOf`, `levelOf`, `RadarChart` `cornerValues`, Mi radar
  with the card, catalogue entries and screenshots
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web

Mobile phase:

- [ ] Android: levels in the local catalogue, `PlayerCard`, `overallOf`, `levelOf`,
  `RadarChart` `cornerValues`, Mi radar with the card, catalogue previews and screenshots
- [ ] iOS: the same, catalogue entries and snapshots
- [ ] Tests for every acceptance criterion (one new test file per project)
- [ ] Lint and the requirement's tests green

## Implementation notes

Web phase:

- Backend: `LevelKey` and `LevelDefinition` in `ratings/schemas.py`, `LEVELS` in
  `catalogue.py` (each `RadarDefinition` carries them), `RadarLevel`, `Radar.levels` and
  `RadarSide.shortLabelKey` in `ratings/api.py`; both schemas exported. No migration.
- Workspace: 22 text keys (the 20 of the table, `player-card.label` and
  `player-card.label-without-position`, used when no position is shown so the
  accessible name has no trailing comma); palettes `color.bronze`, `color.silver`,
  `color.gold` and the `player-card.*` tokens; contracts generated.
- Web: `src/components/player-card/` (`PlayerCard`, `overallOf`, `levelOf`);
  `RadarChart` gains `cornerValues` and `legend` and exports `RadarLegend`; `RadarSide`
  gains `shortLabel`, `catalogueLevels` reads the levels; `PlayerHeader`'s name is
  optional; Mi radar uses the card; catalogue entry `PlayerCard` and the Mi radar sample
  with levels and short names.
- The frame is the level colour with the tint inside; the dark tints are opaque (the
  level colour at 20 % over the dark surface), since a translucent tint showed the
  frame colour through it.
- Web round 1 (developer, 2026-12-27): the card's outline (top corners cut, bottom in a
  shallow point) instead of a rectangle, the inside a vertical gradient per level
  (`tint` to `tint-end`), the overall without its box, and every cell keeps the room of
  the difference line so the card does not change size while editing.
- `RadarLegend`, now exported for the card, has its own catalogue entry (one and two
  series). `scripts/texts.py` wraps a long `return TextCall(...)` of the backend
  accessors as `ruff format` does (`player-card.label` is the first key with four
  variables).
- Web round 2 (developer, 2026-12-27): the frame drawn in code as a metal card, from
  a design the developer made with an image generator (chamfered top corners, shield
  point, bevelled border, brushed metal, a faint honeycomb above the dividing line and
  the smooth lower part for the text), so the three levels come from the tokens and
  work in white and dark.
- Web round 3 (developer, 2026-12-27, branch `0052-player-card-web`): on the card the
  photo is drawn sharp, without the surface veil (`RadarBackdrop.veil`), and the series
  as outlines only, without their translucent fill (`RadarChart` `filled`), so the
  photo shows through the hexagon. Mi radar outside the card is unchanged by default.
- Web round 4 (developer, 2026-12-27, branch `0052-player-card-web`): on the card the
  sides' names at the corners are larger (body size), bold, and each on a pill of its
  own (`RadarChart` `chips`, tokens `radar-chart.chip.*`), on both radars.
- With the developer's permission: seven assertions of `tests/my-radar.test.tsx` read
  the card's row instead of the corners, its fake catalogue carries `levels` and
  `shortLabelKey`, and the six `MyRadarScreen` screenshots were recorded again in both
  themes.

