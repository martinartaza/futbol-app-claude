---
id: E11
title: Feed
status: idea
origin: Previous app ("chimentos"), bootstrap session 2026-11-03
adrs: ["0006"]
requirements: []
depends_on: [E08, E10]
---

# E11 - Feed

## What is wanted

The "chimentos" wall: posts with image or video link, replies and reactions, and posts
generated from events ("Juan rates himself" with the radar, "Pedro thinks Juan is...",
"Juan created a group", "Juan made Pedro an admin", "players missing" from E10).

## Why

The fun and the banter keep people coming back between matches.

## What is already decided

- Generated posts are an outbox consumer (ADR 0006).

## Open questions

- To be defined when the epic starts.

## Impact on the architecture

Module `feed`.
