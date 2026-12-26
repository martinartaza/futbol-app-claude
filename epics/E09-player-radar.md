---
id: E09
title: Player radar
status: idea
origin: Previous app (the hexagon of the logo), bootstrap session 2026-11-02 and 2026-11-03, design session 2026-12-25
adrs: ["0002"]
requirements: []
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
  stays at 50) and later from Perfil.
- From the top, without scrolling: the radar; its legend (a red square with its label,
  a blue square with its label); the player's photo in a small circle with the name at
  its right and the age under the name. Below: the positions and the skill values. While
  scrolling, the radar and its legend stay visible.
- The `RadarChart` component is reused in many screens where red and blue mean
  different things, so the **legend labels are parameters** ("Equipo 1" and "Equipo 2"
  when comparing teams; the previous and the new self-rating; the average with its
  count of votes and the vote being cast), as the values are: each screen decides where
  they come from.
- Existing users: no data to keep; every skill of every user starts at 50.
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

- Two radars: **outfield** and **goalkeeper**. Every player has the outfield radar; the
  goalkeeper radar is used by players who mark that they play in goal (ADR 0002
  section 9: the goalkeeper has its own skills).
- Each radar has **six sides**, as the cards of EA Sports FC:
  - outfield: Pace, Shooting, Passing, Dribbling, Defending, Physical;
  - goalkeeper: Diving, Handling, Kicking, Reflexes, Speed, Positioning.
  Their names are text keys (ADR 0011), so the es-AR wording can differ ("Gambeta").
- Sides are **fixed in code**, at most ten per radar. Adding a side is a change to a
  few files (the list of sides, its texts, the radar constant of each client), never a
  setting.
- Each side groups **skills**, each with a **weight**; the weights of one side add up
  to 100. The side's value is the weighted mean of its skills (a hierarchical composite
  indicator, OECD *Handbook on Constructing Composite Indicators*, 2008).
- The epic starts with **two skills per side** (twelve per radar), enough to test the
  weighting. Skills and weights live **in code**, written so that adding a skill or
  changing a weight is an edit of a few files, never a redesign.
- The calculation is the same for every position the player plays.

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

- The self-rating starts at **50 in every skill** and **is not a vote**.
- Only contacts vote (public figures are the exception, E17). A vote holds a value for
  **every skill** of the radar; voters rate skills, never positions.
- A voter has **one current vote** per player and radar: voting again **replaces** the
  previous vote (the old one leaves the average, the new one enters) and the count does
  not grow.
- The average shown is the **plain mean** of the current votes, per skill, with the
  **count of votes** beside it, from the first vote. Votes are not anonymous: each one
  will be shown in the gossip epic.
- Without votes the player's radar shows 50 in every skill; with one or more, their
  average.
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

## Open questions

- The two starting skills of each side and their weights (close to the community
  estimates of EA FC).
- Where the Campo / Arquero choice sits on the radar screen for goalkeepers.
- The tickets of the epic (draft: ratings module; `RadarChart`; my radar and
  self-rating; voting a contact; viewing radars; close).

## Possible requirements of later epics

- Average per position (EA FC's overall per position, weights per position).
- A new skill added to a side: a job fills each player's value for it so that the side
  keeps its value.

## Impact on the architecture

Module `ratings` (ADR 0002 section 9 is updated: one rating per voter, player and
radar, plain mean, positions as data of the player); the `RadarChart` component in the
three clients, with drag on the corners.
