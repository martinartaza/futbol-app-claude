---
id: "0050"
title: RadarChart and RadarSliders components in the three clients
status: done
kind: feature
projects: [android, ios, web, workspace]
created: 2026-12-26
approved: 2026-12-26
done: 2026-12-26
depends_on: ["0015", "0025"]
epic: E09
tag: v0.9.1
---

# 0050 - RadarChart and RadarSliders components in the three clients

## Goal

The player radar is the heart of the product and appears in many screens: a player's
self-rating, a contact's average, a vote being cast, two teams compared. One
`RadarChart` and one `RadarSliders`, with the same name and the same options in Android,
iOS and web, draw it and let the player shape it by dragging its corners or moving the
slider of each skill, so every later screen of the epic only says where the values
come from.

## Scope

**In scope**

- `RadarChart` in the generic UI layer of each client (Android `ui/`, iOS `UI`, web
  `src/components/`): the chart of the **six sides** of each radar, as the cards of EA
  Sports FC, one or two series, the legend, the side names and values at the corners, the drag of the
  corners of one editable series, and the optional switch above it.
- `RadarSliders` in the same layer: the skills of one radar grouped by side, one
  slider per skill, linked with the chart through the values the screen holds.
- The scaling of a side (proportional, with the largest remainder and clamping), one
  pure function per client, `scaleSide`, with the same cases in the three.
- Component tokens `radar-chart.*` and `radar-sliders.*` in `design-tokens/base.json`,
  white and dark, over the existing `radar` and `team` roles.
- The text keys of both radars (the two radar names, the twelve sides, the skills) and
  the component's accessible texts, `es-AR` and `en`, edited in the catalogue entry
  `RadarChart` (ADR 0011).
- The web controls of ADR 0010 that iTuc does not have: shadcn `slider` and
  `toggle-group` (Base UI), copied into `src/components/ui/`.
- One catalogue entry `RadarChart` and one `RadarSliders` per client (requirement
  0015), with the states of "Screens", in white and dark, and their screenshot tests.

**Out of scope**

- Where the values come from, saving them and the screens that use the components:
  my radar (ticket 2), a contact's radar and voting (ticket 3), team comparison (E12).
- The backend: the catalogue of sides, skills and weights in code, the self-ratings and
  the votes arrive with module `ratings` (ticket 2). Here the catalogue samples carry
  the sides and skills of the epic as data.
- The player's photo, name and age above the details, the positions and the Detalle
  toggle: parts of the radar screen (ticket 2).

## Behaviour

### Options

The same options in the three clients; each platform writes them in its own style
(Kotlin parameters, Swift initializer arguments, React props). Both components take
only data, never GraphQL types (skill `reuse-components`).

**`RadarChart`**

| Option | Values | Default |
|---|---|---|
| `sides` | the radar's sides (six today), in drawing order (the first at the top, clockwise); each with its `key`, `label` and `skills`, each skill with its `key`, `label` and `weight` (a side's weights add up to 100) | required |
| `series` | one or two, each with its `values` (skill key to a number from 1 to 100; averages may have decimals), its `colour` (`red` or `blue`) and its `label` (the legend text) | required |
| `editable` | which series the person shapes by dragging, or none | none |
| `onChange` | called with the editable series' new skill values | required when `editable` |
| `switcher` | the segmented control above the chart: its `options` (two or more labels), the `selected` one and `onSelect` | absent |
| `disabled` | the editable series cannot be dragged (no connection, saving) | false |
| `label` | the chart's accessible name | required |

**`RadarSliders`**

| Option | Values | Default |
|---|---|---|
| `sides` | the same shape as in `RadarChart` | required |
| `values` | skill key to an integer from 1 to 100 | required |
| `onChange` | called with the new skill values | required |
| `disabled` | the sliders cannot be moved | false |

The screen holds the values and gives the same ones to both components; a change in
either reaches the other at once (linked views).

### Drawing

- The side's value is the **weighted mean** of its skills, `Σ weightᵢ × valueᵢ / 100`,
  shown rounded half up to an integer (`54.5` shows `55`).
- The chart is square and takes the width it is given. The grid has the spokes and
  rings at 20, 40, 60, 80 and 100, in `radar.grid`; each series is a polygon with its
  colour's fill and stroke (`radar.red`, `radar.blue`); the editable series is drawn on
  top, otherwise the first series is drawn on top.
- Each corner shows its side's name and, under it, the value of each series in its
  colour (one or two numbers).
  The labels sit close to their corner, so the hexagon takes most of the width
  (decided by the developer on the web, 2026-12-26): above the corners of the upper
  half and below those of the lower half, centred on the top and bottom corners and
  leaning outwards on the others so the text clears the hexagon's edges.
  The chart's width hugs its labels: the hexagon grows until the widest label
  reaches the edge, the same on both sides so the chart stays centred; a radar with
  longer names (Ubicación, Velocidad) draws a slightly smaller hexagon.
- The **legend** under the chart has one or two items, each a square of the series'
  colour and its `label`.
- With **`switcher`**, a segmented control with its options sits above the chart and
  the screen changes `sides` and `series` on `onSelect`. **Without it nothing is drawn
  and no space is kept**: the chart starts at the top of the component.

### Dragging a corner

- The editable series shows a **handle** on each corner, with a target of at least
  48 dp, 44 pt or 44 CSS px (R-A11Y-2). Dragging it along its spoke sets the side to
  the **multiple of 5** nearest to the pointer, from **5 to 100**; the handle follows
  the value, never leaves the spoke, and the side's other values do not move.
- Each new side value calls `scaleSide` and then `onChange` with the side's new skill
  values; the skills of the other sides do not change.
- A drag scales from the skill values it **started** with, not from the values of its
  previous step, so a drag in many steps gives the same result as one jump and keeps
  the profile it started with (Pace 40/60 dragged to the centre gives 4/5).
- Without `editable`, or with `disabled`, there are no handles and the chart does not
  react to the pointer.

### Scaling a side (`scaleSide`)

Given the side's skills (values vᵢ, integers from 1 to 100, weights wᵢ) and a target
side value T:

1. The factor is `T / current side value` and each skill becomes `vᵢ × factor`, so the
   player's profile inside the side keeps its shape (proportional scaling).
2. **Clamping** (water-filling): a skill that would pass 100 stays at 100 and one that
   would fall under 1 stays at 1; the factor is calculated again for the other skills
   so the side still reaches T, until no new skill is clamped.
3. **Rounding** (largest remainder, Hamilton): every skill is rounded down, then the
   skills get one more point each, in order of the largest decimal part (ties: the
   larger weight, then the order of the side), while the side's rounded value is below
   T and the skill is below 100. The side's value then shows exactly T.

| Weights | Values | Target | Result |
|---|---|---|---|
| 45, 55 | 50, 50 | 75 | 75, 75 |
| 45, 55 | 40, 60 | 55 | 43, 64 (side 54.55, shows 55) |
| 50, 50 | 100, 80 | 95 | 100, 90 |
| 45, 55 | 7, 13 | 15 | 10, 19 (side 14.95, shows 15; 13 got the extra point) |
| 50, 50 | 5, 1 | 5 | 8, 1 (side 4.5, shows 5) |
| 60, 40 | 1, 1 | 100 | 100, 100 |

### Sliders

- `RadarSliders` lists the sides in their order: each side is a heading with its name
  and its value (rounded as above), and under it one slider per skill with its label
  and its value as text, from 1 to 100 in steps of 1.
- Moving a slider calls `onChange` with that skill's new value; only that skill
  changes, and the side's value (in the heading and in the chart) follows.
- `RadarSliders` keeps its own inline margin, `radar-sliders.padding-inline` (16 px),
  as `RadarChart` keeps the room of its corner labels: under the same screen margin
  the two line up, and a thumb at 1 or 100 stays inside (decided by the developer on
  the web, 2026-12-26).

### Keyboard and screen readers

- **Web**: each handle is a slider of the WAI-ARIA *Slider* pattern, reached with Tab:
  arrows move the side to the next multiple of 5 up or down (51 goes to 55 or 50), Home sets 5 and End sets 100; its accessible name is the
  side's name and its value is read as a number. The chart without handles has a text
  alternative: the list of sides with each series' value (WCAG 2.2, 1.1.1). The
  segmented control and the sliders are the Base UI controls with their labels.
- **Android**: each handle has the semantics of a range with the action to set its
  value (TalkBack swipes up and down by 5); Material 3 `Slider` and
  `SingleChoiceSegmentedButtonRow`.
- **iOS**: each handle is an adjustable element (VoiceOver swipes up and down by 5);
  SwiftUI `Slider` and `Picker` with the segmented style.
- With reduced motion the chart does not animate value changes (R-A11Y-3).

```mermaid
sequenceDiagram
    actor Player
    participant Chart as RadarChart
    participant Scale as scaleSide
    participant Screen
    participant Sliders as RadarSliders
    Player->>Chart: drag the Pace corner to 55
    Chart->>Scale: skills 40 and 60, weights 45 and 55, target 55
    Scale-->>Chart: 43 and 64
    Chart->>Screen: onChange(values)
    Screen->>Sliders: values
    Screen->>Chart: values
    Player->>Sliders: move Sprint speed to 70
    Sliders->>Screen: onChange(values)
    Screen->>Chart: values (Pace shows 58)
```

### Text keys

Plain keys, `where` the catalogue entry `RadarChart`:

| Key | es-AR | en |
|---|---|---|
| `radar.outfield` | Campo | Outfield |
| `radar.goalkeeper` | Arquero | Goalkeeper |
| `radar.side.pace` | Ritmo | Pace |
| `radar.side.shooting` | Tiro | Shooting |
| `radar.side.passing` | Pase | Passing |
| `radar.side.dribbling` | Gambeta | Dribbling |
| `radar.side.defending` | Defensa | Defending |
| `radar.side.physical` | Físico | Physical |
| `radar.side.diving` | Estirada | Diving |
| `radar.side.handling` | Manos | Handling |
| `radar.side.kicking` | Saque | Kicking |
| `radar.side.reflexes` | Reflejos | Reflexes |
| `radar.side.speed` | Velocidad | Speed |
| `radar.side.positioning` | Ubicación | Positioning |
| `radar.skill.acceleration` | Aceleración | Acceleration |
| `radar.skill.sprint-speed` | Velocidad final | Sprint speed |
| `radar.skill.finishing` | Definición | Finishing |
| `radar.skill.shot-power` | Potencia | Shot power |
| `radar.skill.short-passing` | Pase corto | Short passing |
| `radar.skill.long-passing` | Pase largo | Long passing |
| `radar.skill.dribbling` | Regate | Dribbling |
| `radar.skill.ball-control` | Control | Ball control |
| `radar.skill.standing-tackle` | Quite | Standing tackle |
| `radar.skill.interceptions` | Intercepción | Interceptions |
| `radar.skill.strength` | Fuerza | Strength |
| `radar.skill.stamina` | Resistencia | Stamina |
| `radar.skill.side-dive` | Estirada lateral | Side dive |
| `radar.skill.aerial-reach` | Juego aéreo | Aerial reach |
| `radar.skill.catching` | Atajada | Catching |
| `radar.skill.parrying` | Despeje | Parrying |
| `radar.skill.kick` | Saque con el pie | Kick |
| `radar.skill.throw` | Saque con la mano | Throw |
| `radar.skill.reactions` | Reacción | Reactions |
| `radar.skill.recovery` | Recuperación | Recovery |
| `radar.skill.positioning` | Ubicación | Positioning |
| `radar.skill.coming-out` | Salida | Coming out |

Acceleration and sprint speed of the goalkeeper's Speed use the same keys as the
outfield ones. The components own no text: their accessible names and the chart's
text alternative are built from the labels and values they receive.

## Screens

No screen of the app. Two catalogue entries per client, white and dark:

| Entry | State | What it shows |
|---|---|---|
| `RadarChart` | First self-rating | Outfield, one red editable series at 50, legend with one item |
| `RadarChart` | Editing against a reference | Red at the saved values, blue editable with other values, legend with two items |
| `RadarChart` | Comparison | Two read-only series, "Equipo 1" and "Equipo 2", no switch and no space for it |
| `RadarChart` | With switch, Campo | The Campo / Arquero control, Campo selected, the outfield sides |
| `RadarChart` | With switch, Arquero | Arquero selected, the goalkeeper sides at 20 |
| `RadarChart` | Disabled | The editable series without handles |
| `RadarChart` | Extremes | All 1 and all 100 |
| `RadarSliders` | Outfield | The six sides, two sliders each |
| `RadarSliders` | Disabled | The sliders disabled |
| `RadarSliders` | Linked | `RadarChart` and `RadarSliders` sharing the values (interactive on the web catalogue; a still image in the screenshot tests) |

The samples carry the sides, skills and weights of the epic as data, with the labels of
the text keys above.

## Data model

No change.

## API

No change.

## Where the rule lives

No cross-module rule. The scaling of a side lives in `scaleSide` of each client's UI
layer, called only by `RadarChart`.

## Configuration

No new variables.

## Acceptance criteria

- [x] AC-1: `scaleSide` gives the results of the table in "Scaling a side" in the three
  clients, and its result always shows the target as the side's value, with every
  skill between 1 and 100.
- [x] AC-2: `RadarChart` draws the six sides of the outfield and of the goalkeeper
  radar; the number of sides comes from `sides`, never from a constant of the
  component (a test draws a seventh side, as EA FC could add one); each side's value as the weighted mean of its skills rounded half up, and one or two series in
  their colours with the editable one on top.
- [x] AC-3: each corner shows the side's name and each series' value; the legend shows
  one item per series with its colour and `label`.
- [x] AC-4: dragging a corner of the editable series sets the side to the nearest
  multiple of 5 from 5 to 100 and calls `onChange` with the skills of that side scaled
  by `scaleSide`; the other sides do not change.
- [x] AC-5: without `editable`, or with `disabled`, there are no handles and nothing
  changes on drag.
- [x] AC-6: with `switcher` the segmented control shows its options with the selected
  one and calls `onSelect`; without it nothing is drawn above the chart and the chart
  starts at the top of the component.
- [x] AC-7: `RadarSliders` shows each side with its value and one slider per skill from
  1 to 100 in steps of 1; moving one calls `onChange` with only that skill changed;
  with `disabled` the sliders cannot be moved.
- [x] AC-8: sharing the values, a drag on `RadarChart` moves the sliders of that side
  and a slider moves the corner of its side.
- [x] AC-9: on the web each handle works with the keyboard (arrows by 5, Home, End) and
  has its accessible name and value; the read-only chart has its text alternative.
  On Android and iOS each handle can be adjusted by TalkBack and VoiceOver.
- [x] AC-10: the text keys of "Text keys" exist in `es-AR` and `en`, generated into the
  three clients, edited in the catalogue entry `RadarChart`.
- [x] AC-11: the catalogue entries `RadarChart` and `RadarSliders` exist in the three
  clients with the states of "Screens", and their screenshot tests pass in white and
  dark.

## Open questions

- None.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Tokens `radar-chart.*` and `radar-sliders.*` in `design-tokens/base.json` and
  generated
- [x] Text keys in `texts/base.json` and generated
- [x] Web: shadcn `slider` and `toggle-group`, `scaleSide`, `RadarChart`,
  `RadarSliders`, catalogue entries and screenshots
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web

Mobile phase:

- [x] Android: `scaleSide`, `RadarChart` (Compose `Canvas`), `RadarSliders`, catalogue
  previews and Roborazzi screenshots
- [x] iOS: `scaleSide`, `RadarChart` (SwiftUI), `RadarSliders`, catalogue entries and
  snapshots
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

Web phase:

- **Web**: `src/components/radar/` holds `scale-side.ts` (`sideValue`, `shownValue`,
  `scaleSide`, `snapToStep`, `stepFrom`), `types.ts`, `RadarChart.tsx` (SVG, handles
  as `role="slider"` circles with a 44 px target, pointer capture for the drag, a
  read-only chart as `role="img"` with its description) and `RadarSliders.tsx`; the
  index exports them. Each side carries a `key` besides its label and skills.
- **shadcn** (ADR 0010, iTuc has neither): `src/components/ui/slider.tsx`,
  `toggle.tsx` and `toggle-group.tsx` from the CLI, with `cn` from `@/lib/utils`,
  `bg-background` for the thumb, `rounded-md` for the literal radii and a doc block
  per function. `RadarSliders` passes `thumbAlignment="center"` (the shadcn `edge`
  hides the thumb until it measures the layout) and labels each slider through
  `aria-labelledby`.
- **Catalogue**: entries `RadarChart` (7 states), `RadarSliders` (3), and, because the
  app now imports those primitives, `Slider`, `ToggleGroup` and `ToggleGroupItem`;
  samples in `src/catalogue/radar-samples.tsx` (both radars with the text keys, the
  epic's weights, editable samples that keep their values so they can be tried by
  hand).
- **Contracts**: 36 keys `radar.*` in `texts/base.json`; tokens `radar-chart.*` and
  `radar-sliders.*` (fills with alpha as literal colours, like `home.background-scrim`).
- Old tests changed with the user's permission: `web/tests/component-catalogue.test.tsx`
  (the five new components in its list). The approved `e2e/radar-chart.spec.ts` gained
  a scroll before measuring in its three drag tests, with the user's permission.

Mobile phase:

- **Android**: `ui/radar/` holds `RadarTypes.kt`, `ScaleSide.kt` (with
  `accessibleTarget` for TalkBack), `RadarChart.kt` (switcher as Material 3
  `SingleChoiceSegmentedButtonRow`, legend), `RadarGeometry.kt` (directions, the width
  fitted to the labels, the drawing), `RadarPlot.kt` (a `Layout` of corners and handles
  over `drawBehind`, the drag scaled from its start values, each handle with
  `ProgressBarRangeInfo` and `setProgress`), `RadarSliders.kt` (Material 3 `Slider`
  with a track without ticks or end dot) and `RadarChartPreviews.kt` (the 10 catalogue
  previews).
- **iOS**: `UI/Radar/` holds the same pieces: `RadarTypes`, `ScaleSide`, `RadarChart`
  (segmented `Picker`), `RadarPlot` (a SwiftUI `Layout` that fits the width to the
  labels, each handle adjustable by VoiceOver), `RadarSliders` (SwiftUI `Slider`) and
  `RadarCatalogue` (entries `RadarChartEntry` and `RadarSlidersEntry`, registered in
  `Catalogue.entries`).
- **Tokens**: `radar-sliders.padding-inline`, `radar-chart.stroke` and the weights
  `radar-chart.label.weight`, `radar-chart.value.weight` and
  `radar-sliders.heading.weight` (the iOS lint refuses literal font weights).
- **Android token generator**: the radar tokens took the generated `Tokens` constructor
  past the JVM limit of 255 argument slots. `scripts/sync_contracts.py` now generates a
  regular `class Tokens` holding a map by token name, with one typed property per
  token read from it, `equals` by value, `replacing(name, value)` for
  `withOverrides`, and each theme's values in a function of its own. Call sites do not
  change.
- Old tests changed with the user's permission: `tests/test_sync_contracts_android.py`
  (the assertions on the generated format) and
  `ios/Packages/Tests/SkeletonTests/ComponentCatalogueTests.swift` (the two new
  components in its list). The approved AC-10 test of
  `android/app/src/test/java/app/base/RadarChartTest.kt` renders both languages in one
  composition, with the user's permission (Compose allows one `setContent` per test).
  The approved iOS `RadarChartTests.swift` names the switcher states "Con selector,
  Campo" and "Con selector, Arquero", as on the web, with the user's permission.
  The approved `tests/test_theme_decorations.py` (0021) checks the image token in the new
  Android format, with the user's permission.
