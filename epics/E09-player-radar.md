---
id: E09
title: Player radar
status: in progress
version: v0.9
origin: Previous app (the hexagon of the logo), bootstrap session 2026-11-02 and 2026-11-03, design session 2026-12-25
adrs: ["0002"]
requirements: ["0050", "0051", "0052"]
depends_on: [E06, E08]
---

# E09 - Player radar

## What is wanted

The heart of the product: each player rates themselves on a set of skills, their
contacts rate them, and the radar chart shows it everywhere. It extends the profile
screen of E06 with the self-rating, the positions the player plays and the age.

## Why

It is what distinguishes the product from any other match organiser.

## What is already decided

### The radar is everywhere

The hexagon is what sets the product apart from every other match app: it is present
from the moment after signing in, and on the public pages a visitor sees without signing
in (the gossip epic). This epic brings it for the self-rating and the votes; every later
screen that shows players shows it.

### The radar screen (self-rating, first time and in Perfil)

- Shown right after the first sign-in (a step that can be skipped; skipped, every skill
  stays at its default) and later from Perfil.
- From the top, without scrolling: the radar; its legend (a red square with its label,
  a blue square with its label); the player's photo in a small circle with the name at
  its right and the age under the name. Below: the positions and the skill values. While
  scrolling, the radar and its legend stay visible.
- The `RadarChart` component is reused in many screens where red and blue mean
  different things, so the **legend labels are parameters** ("Equipo 1" and "Equipo 2"
  when comparing teams; the previous and the new self-rating; the average with its
  count of votes and the vote being cast), as the values are: each screen decides where
  they come from.
- Existing users: no data to keep; every user starts at the defaults.
- After the first sign-in: the player's radar to edit (dragging the corners), the photo,
  the age to edit (pencil in place under the name) and one **Guardar** below; saving
  with the details untouched is allowed. On saving it asks whether to fine-tune the
  self-rating: **No** closes the screen and goes to Inicio; **Sí** opens the details.
- Under the radar a **Detalle** toggle expands the details: the positions and every
  skill's slider (steps of 1). One Guardar for the whole screen (R-FORM-1).
- The legend shows **one or two** indicators, each with its text (parameters of
  `RadarChart`): the first self-rating has only red.
- Standard phone sizes only; small old screens are not a target.

### Sources (EA Sports FC)

- The six face stats and their total, per card: https://www.fut.gg/players/highest-total-stats/
- The goalkeeper's six: https://www.recharge.com/blog/en-gb?p=51683
- Which attributes make each face stat: https://www.fifplay.com/glossary/attributes/
- EA does not publish the weights (community estimates only):
  https://forums.ea.com/discussions/fc-25-general-discussion-en/face-stats-vs-attributes/12016852

### Two radars, sides and skills (the model of EA Sports FC)

- Two radars: **outfield** and **goalkeeper**, and **every player keeps both** (ADR 0002
  section 9: the goalkeeper has its own skills). The goalkeeper radar of a player who
  does not mark Arquero keeps a low default, so a team without a goalkeeper still has
  the values of whoever goes in goal; only the outfield radar is shown for them.
- A player who marks **Arquero** among their positions sees, at the top of the radar
  screen, a **Campo / Arquero** segmented control that switches the chart and the
  details between the two radars. One Guardar saves both.
- Each radar has **six sides**, as the cards of EA Sports FC:
  - outfield: Pace, Shooting, Passing, Dribbling, Defending, Physical;
  - goalkeeper: Diving, Handling, Kicking, Reflexes, Speed, Positioning.
  Their names are text keys (ADR 0011), so the es-AR wording can differ ("Gambeta").
- The sides are **fixed in code**, written so that following a change (EA FC adding a side, or a decision of ours) is an
  edit of a few files (the list of sides, its texts), never a redesign or a setting:
  the chart draws the sides it is given.
- Each side groups **skills**, each with a **weight**; the weights of one side add up
  to 100. The side's value is the weighted mean of its skills (a hierarchical composite
  indicator, OECD *Handbook on Constructing Composite Indicators*, 2008).
- The epic starts with **two skills per side** (twelve per radar), enough to test the
  weighting. Skills and weights live **in code**, written so that adding a skill or
  changing a weight is an edit of a few files, never a redesign.
- The calculation is the same for every position the player plays.

The starting skills and their weights (each side adds up to 100). Outfield, close to
the community estimates of EA FC:

| Side | Skill | Weight | Skill | Weight |
|---|---|---|---|---|
| Pace | Acceleration | 45 | Sprint speed | 55 |
| Shooting | Finishing | 60 | Shot power | 40 |
| Passing | Short passing | 60 | Long passing | 40 |
| Dribbling | Dribbling | 55 | Ball control | 45 |
| Defending | Standing tackle | 55 | Interceptions | 45 |
| Physical | Strength | 55 | Stamina | 45 |

Goalkeeper: EA FC builds most goalkeeper sides from one attribute, so the second skill
of each side is this product's, chosen for amateur football:

| Side | Skill | Weight | Skill | Weight |
|---|---|---|---|---|
| Diving | Side dive | 55 | Aerial reach | 45 |
| Handling | Catching | 60 | Parrying | 40 |
| Kicking | Kick | 50 | Throw | 50 |
| Reflexes | Reactions | 60 | Recovery | 40 |
| Speed | Acceleration | 45 | Sprint speed | 55 |
| Positioning | Positioning | 60 | Coming out | 40 |

### Values and the chart

- Values from **1 to 100**, integers. Dragging a corner of the chart moves it in steps
  of **5**; the sliders of each skill below the chart move in steps of **1**.
- A corner can be **dragged on the chart** (direct manipulation), and the chart and the
  sliders move together (linked views).
- Dragging a side to a new value scales **every skill of that side in proportion**
  (factor = new value / current value), so the player's profile inside the side keeps
  its shape. Skills are rounded to integers with the **largest remainder method**
  (Hamilton) so that the side, rounded, lands on the chosen value; a skill that would
  pass 100 or fall under 1 stops there and the rest is shared among the others
  (water-filling).

### Self-rating and votes

- The self-rating starts at the radar's **default** in every skill (**50** on the
  outfield radar, a **low value** on the goalkeeper radar) and **is not a vote**.
- Only contacts vote (public figures are the exception, E17). A vote holds a value for
  **every skill** of the radar; voters rate skills, never positions.
- A voter has **one current vote** per player and radar: voting again **replaces** the
  previous vote (the old one leaves the average, the new one enters) and the count does
  not grow.
- The average shown is the **plain mean** of the current votes, per skill, with the
  **count of votes** beside it, from the first vote. Votes are not anonymous: each one
  will be shown in the gossip epic.
- Without votes the player's radar shows the radar's default in every skill; with one
  or more, their average.
- Voting needs a connection (ADR 0014); reading radars works offline on the phones.
- Each player sees their own radar and their contacts' radars.
- Voting declares a quota in the `ratings` service (ADR 0016 section 4).
- The age is asked and is optional.

### Colours

- The second colour is always the **reference**.
- **First self-rating**: one red radar at 50; the player moves it and saves.
- **Editing the self-rating**: red and blue start equal; only blue moves; red shows the
  value saved before. On saving, red takes the new self-rating.
- **Voting**: red is the player's current average, blue the vote being cast (starting
  from the voter's previous vote when there is one). On voting, red becomes the **new
  average** with this vote counted (one vote among all), not the blue values.

## Tickets

1. `RadarChart` and `RadarSliders` in the three clients, in the catalogue only: any
   number of sides from the data, drag in steps of 5, linked sliders in steps of 1,
   proportional scaling with the largest remainder, the legend of one or two series,
   the optional Campo / Arquero switch, the text keys of both radars.
2. My radar: module `ratings` (catalogue in code, self-ratings of both radars,
   positions, birth year), the screen after the first sign-in and from Perfil, Guardar
   and "afinar", offline read, the user's radars in the backoffice; the radar drawn
   over the user's photo, and the account menu on the navigation's photo.
3. Player card (`PlayerCard`): three layers, a frame coloured by level, the photo (or
   the subject's image) with its optional action, and the radar on top; the overall
   rating and the position at the top left, the name below, and the row of the six
   values under it. The same card for the self-rating (Antes / Ahora), voting (the
   average and the vote being cast, the voted player's photo without action) and the
   red and blue teams. Prior art: the Ultimate Team cards of EA Sports FC (levels by
   overall rating), with a design of our own. To define before writing it: the overall
   rating (plain mean or weights per position), the position shown when there are
   several, the levels and their colours, the comparison of two teams (one card or
   two), the corner values once the row exists, and the row with two series.
4. Contacts' radars: a contact's radar (average with its count), voting (one current
   vote, replaced), the quota and the events.
5. Closing ticket (skill `close-epic`): the full suite of every project and the
   architecture review.

## Decided while defining (2026-12-25)

- Ticket 2 (2026-12-26): the birth year lives on `users` (any age from 0 to 120); the
  positions in `player_positions`; the step after the first sign-in in
  `radar_prompts`, shown once per user; every save appends to `self_rating_history`.

- Ticket 3 (2026-12-27), the player card: the overall rating is the plain mean of the
  six sides; the position shows the marked outfield positions in a fixed order
  (DEF · MED · DEL) on the outfield card and ARQ on the goalkeeper card; levels as EA
  FC (bronze under 65, silver 65 to 74, gold 75 and above), frame colours as tokens in
  white and dark; two teams compare on one card with both series overlaid, no photo
  and a neutral frame; on the card the corners show only the side's name and the
  values live in the row below, a dragged corner showing its value while dragging; with
  two series the row shows the moving series' value and its difference with the
  reference (+6, −3), coloured.

- The goalkeeper radar's default value is **20**.
- `RadarChart` takes the switch as **one optional parameter** (its options, the one
  selected and what to do on change): absent, nothing is drawn and no space is kept.
  Each screen decides: the backoffice radar of a user, to see both; team comparison
  never. Mi radar uses a role row instead: one role per player (Jugador by default, or
  Arquero), read from the positions, changed with a confirmation; the other radar's
  values stay stored.

## Possible requirements of later epics

- Compress the radar history into one snapshot per user, radar and month (the
  self-rating, or the average of the current votes with their count, at month end) and
  delete the older rows, so a year of evolution is 12 rows per radar (ADR 0002 section
  9).
- Sharing the player card outside the app; memes with the radar.
- The player card changes when clubs or teams exist (groups E11, tournaments E16,
  professional football E17): the player's club or team is shown on it.

- Average per position (EA FC's overall per position, weights per position).
- A new skill added to a side: a job fills each player's value for it so that the side
  keeps its value.

## Impact on the architecture

Module `ratings` (ADR 0002 section 9 is updated: one rating per voter, player and
radar, plain mean, positions as data of the player); the `RadarChart` component in the
three clients, with drag on the corners.
