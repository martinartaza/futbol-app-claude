---
id: E09
title: Notifications and live updates
status: idea
origin: Previous app (invitations with notifications), bootstrap session 2026-11-03
adrs: ["0006"]
requirements: []
depends_on: [E07]
---

# E09 - Notifications and live updates

## What is wanted

A notification inbox per user, push notifications when the app is closed, and screens
that update by themselves when something changes.

## Why

Invitations, sign-ups and votes are social: people answer each other in real time.

## What is already decided

- Everything in ADR 0006: outbox consumers, inbox as source of truth, GraphQL
  subscriptions over WebSocket, push through FCM.
- The backoffice section of the event machinery (ADR 0007 section 6): outbox events,
  each consumer's position and the dead letters with a retry, as `DataList`s in tabs of
  one page. Moved here from E02 (2026-11-18), where there were no consumers to show yet.
- Settings changes made in the backoffice from E02 on are outbox events too, so the
  events list has data from the start.

## Open questions

- To be defined when the epic starts (which events notify, preferences per type).

## Impact on the architecture

Module `notifications`; the worker's consumers; the `PushSender` and `LiveChannel`
adapters; Firebase projects.
