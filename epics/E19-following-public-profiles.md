---
id: E19
title: Following public profiles
status: idea
version:
origin: Developer, while defining the suggestions of E08, 2026-12-24
adrs: ["0002"]
requirements: []
depends_on: [E13, E17]
---

# E19 - Following public profiles

## What is wanted

A one-way relation, "seguir", for public profiles. The developer's example: "supongamos
que un jugador retirado se suma, y los usuarios quieren seguir sus publicaciones dentro
de esta plataforma, no se puede, porque para eso necesita ser contacto". Users follow a
public profile and see what it publishes, without asking for or getting a contact.

It comes late, after most of the app is built.

## Why

Contacts are two-way and accepted by both sides, which fits people who play together
but not a known player, coach or pitch that hundreds of people want to hear from. A
public profile with followers brings people into the app around the football figures
they already follow, and gives trends to show.

## What is already decided

- Contacts stay as they are (two-way, ADR 0002); following is a second relation that
  exists only towards public profiles. This is the hybrid model: friends plus "follow"
  for public profiles, as Facebook added in 2011 (Subscribe, later Follow) and as
  Instagram does with public accounts.
- Suggestions of whom to follow are a separate list from "personas que quizás conozcas"
  (E08), ranked by popularity and trends instead of shared contacts; reference: Twitter's
  "Who to Follow" (Gupta et al., WWW 2013).

## Open questions

- Who may have a public profile: any user who turns it on, or only profiles verified in
  the backoffice.
- Whether a registered public figure claims the profile of E17 (where public figures are
  not users today) and keeps its ratings.
- What a follower sees compared with a contact (feed posts, radar, matches), and whether
  a public profile can still have contacts.
- Follower counts, trends and how a profile appears in search.
- Moderation: blocking and reporting followers, and limits against mass following.

## Impact on the architecture

- ADR 0002: "Asymmetric contacts (following)" moves from the discarded options to an
  accepted relation for public profiles only, edited when the epic starts.
- Module `network` (a follows relation, its history and events) or a module of its own;
  the feed of E13 decides who sees a post through the followers as well as the contacts.
- A new suggestion source for whom to follow, separate from the E08 signals.
