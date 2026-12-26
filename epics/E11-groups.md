---
id: E11
title: Groups
status: idea
origin: Previous app (fulbito), bootstrap session 2026-11-03
adrs: ["0002"]
requirements: []
depends_on: [E08, E09, E10]
---

# E11 - Groups

## What is wanted

The weekly football group ("fulbito"): place, day, time, capacity, members with roles
(owner, admin, member) that change over time, external guests, invite links, and
ratings inside the group.

## Why

It is how the product is used every week.

## What is already decided

- Members, roles, statuses, history and one active owner (ADR 0002 sections 2 to 7).
- Group guests are reused week after week and claimed when they create an account,
  keeping the inviter's rating (ADR 0002 section 9).
- A guest is added with a name and the inviting member's perception of their skills.
- Group invite links reuse the sharing pieces of requirement 0047: the share buttons
  (WhatsApp, Instagram, Copiar enlace) with the group's message, and the generated
  preview image (`sharePreviewImage`) with the group's line, name, day and time, and
  picture. The join button says a short fixed label (`Sumarme al grupo`), never the
  group's name, day or place (ADR 0012, R-ACTION-5).

## Open questions

- To be defined when the epic starts.
- Possible requirement (from the E08 close, 0049 F-17): suggestions from shared groups.
  `suggestion_signals.via_id` holds the common contact today; a group source gets its
  own nullable foreign key column (`via_group_id`), and `via_id` becomes `via_user_id`
  with its foreign key, through expand and contract (ADR 0002 section 3, ADR 0015 rule 8).

## Impact on the architecture

Module `groups`; the group scope of `ratings`.
