---
id: E10
title: Notifications
status: idea
version:
origin: Previous app (invitations with notifications), bootstrap session 2026-11-03; 2026-12-14: live updates moved to E08, system notifications stay here
adrs: ["0006"]
requirements: []
depends_on: [E08]
---

# E10 - Notifications

## What is wanted

System notifications on Android and iOS, like WhatsApp's: a notification in the
shade and on the lock screen when the app is closed, and the unread count on the app
icon. Behind them, a notification inbox per user, preferences per kind, and the
backoffice view of the event machinery.

## Why

Invitations, sign-ups and votes are social: people answer each other in real time. E08
builds live updates for the open app (WebSocket); this epic reaches the user when the
app is closed and makes notifications visible to the operator.

## What is already decided

- Built in E08 (ADR 0006): GraphQL subscriptions over WebSocket through `LiveChannel`,
  with the contact invitation as their first use.
- Push through the `PushSender` port with Firebase Cloud Messaging (Android, and iOS
  through APNs), push tokens per session (ADR 0005), and the notification inbox as the
  source of truth (ADR 0006 sections 6 and 8).
- The first notification is the contact invitation of E08: in the system's shade on
  Android (one notification channel per kind, "Invitaciones" first) and iOS; tapping it
  opens the request.
- The permission is asked when it makes sense (entering the network), not at first
  launch; Android 13 and later ask `POST_NOTIFICATIONS` at run time.
- The unread count of the inbox shows on the app icon: iOS `badge` sent by the server
  with each push, Android `setNumber` for the launcher (most launchers show a dot, some
  the number). Reading on any device lowers it.
- The backoffice section of the event machinery (ADR 0007 section 6): outbox events,
  each consumer's position and the dead letters with a retry, as `DataList`s in tabs of
  one page. Moved here from E02 (2026-11-18), where there were no consumers to show yet.
- Settings changes made in the backoffice from E02 on are outbox events too, so the
  events list has data from the start.
- Browser notifications on the web (Web Push) belong here, after the mobile ones.
- Each later epic (groups, weekly match, feed, awards) adds its own notifications
  through new consumers, in its own tickets.
- Prior art: Android Notifications guide (channels, badges); Apple Human Interface
  Guidelines, Notifications; FCM HTTP v1 API.

## Open questions

- To be defined when the epic starts: which events notify, preferences per kind
  (in-app, push, none), quiet hours, and the inbox screen (read, unread, grouping).
- Possible requirement (from the E08 close, 0049 F-18): history and events of invite
  links. Resetting or revoking a link writes no history row or outbox event today, and
  a change of a contact's origin writes no `contact_changes` row (ADR 0002 section 9).

## Impact on the architecture

Module `notifications` (inbox, push tokens, preferences); the worker's push consumer;
the `PushSender` port and its FCM adapter; Firebase projects for staging and
production; the backoffice events section.
