---
id: E18
title: Monitoring
status: idea
version:
origin: Developer, while defining E08 ticket 3 (live updates), 2026-12-21
adrs: ["0006"]
requirements: []
depends_on: [E08]
---

# E18 - Monitoring

## What is wanted

See how the system behaves before users report a problem: errors, uptime, the worker
and the live connections, with charts and alerts, in a section of its own.

> "Ahora solo grabemos y en la épica de monitoreo se amplía, se grafica, se da su
> sección exclusiva."

## Why

- A stuck consumer silently stops notifications and live updates; a deploy that breaks
  the socket is not seen until someone complains.
- The hourly peaks of live connections show the busy hours (match nights), so deploys
  can avoid them, and tell when one server stops being enough.

## What is already decided

- From E08 ticket 3 the backend keeps the hourly peak of open live connections and of
  distinct connected users, with no expiry (ADR 0006 section 7). This epic charts them
  and gives them their own section; E08 only shows the users connected now in the
  backoffice section "Live".
- The rows of `docs/production-readiness.md` about monitoring belong here: error
  tracking for backend and apps, uptime check, alerts on the worker and on dead-letter
  events, and an alert when live connections stay at zero after a deploy.

## Open questions

- Where the metrics live: the backoffice with the backend's own tables, or a time-series
  monitoring system (Prometheus and Grafana, or a hosted one).
- Error tracking provider for the backend and the three clients.
- Who receives alerts and through which channel.
- Whether product analytics (active users per day and per month, DAU/MAU) join this
  epic or get their own.

## Impact on the architecture

The backend's metrics and the hourly live-connection peaks, the worker's health, the
apps' error reporting, a backoffice section, and probably an ADR for the monitoring
stack. Prior art: the USE method (Brendan Gregg); gauges in Prometheus; DAU/MAU in
product analytics.
