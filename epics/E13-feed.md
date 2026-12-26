---
id: E13
title: Feed
status: idea
origin: Previous app ("chimentos"), bootstrap session 2026-11-03
adrs: ["0006"]
requirements: []
depends_on: [E10, E12]
---

# E13 - Feed

## What is wanted

The "chimentos" wall: posts with image or video link, replies and reactions, and posts
generated from events ("Juan rates himself" with the radar, "Pedro thinks Juan is...",
"Juan created a group", "Juan made Pedro an admin", "players missing" from E12).

## Why

The fun and the banter keep people coming back between matches.

## What is already decided

- Generated posts are an outbox consumer (ADR 0006).

## Open questions

- To be defined when the epic starts.
- Developer's idea (2026-12-25): each player in "chimentos" shown as a card like the
  EA FC lists of fut.gg (https://www.fut.gg/players/highest-total-stats/), with the
  radar over the photo and the player's average. Every vote cast is shown here (E09).

## Impact on the architecture

Module `feed`.
