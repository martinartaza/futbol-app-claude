---
id: B001
title: Two root fields in one admin query fail on the shared session
status: fixed
projects: [backend]
reported: 2026-12-05
fixed: 2026-12-05
defined_by: ["0013"]
gap: false
epic: E03
tag: v0.3.9
---

# B001 - Two root fields in one admin query fail on the shared session

## What was seen

From the E03 architecture review (0023 F-18): an admin query with two root list fields
fails as super admin with "This session is provisioning a new connection; concurrent
operations are not permitted". Found while testing 0022 on staging.

## Expected

Requirement 0013 serves the backoffice through one admin GraphQL endpoint: a valid query
answers every field it asks.

## Cause

Steps: sign in as the super admin and send
`{ seasonalThemes { total } releases { total } images { total } }`.

GraphQL resolves the root fields of a query concurrently (the spec allows it; graphql-core
gathers async resolvers), and every service of the request shares the request's one
`AsyncSession` (one transaction per request, skill `backend-architecture` rule 8). An
`AsyncSession` refuses a second operation while one is running, so the second field
fails. Rule 1 of the README: it differs from what 0013 defines.

Reproduced by `backend/tests/test_close_e03.py::test_f18_two_root_lists_in_one_admin_query_answer_both`.

## Fix

`SerialAsyncSession` in `backend/app/db/session.py` is the class of the request's
sessions: its operations that reach the database (`execute`, `scalar`, `get`, `get_one`,
`merge`, `flush`, `commit`, `rollback`) wait for each other on one `asyncio.Lock`, so
concurrent root fields share the one transaction of the request. DataLoaders keep
batching: only the database calls run in turn. Fixed inside the E03 closing ticket
(0023 F-18), at the user's request.

Red test: `backend/tests/test_close_e03.py::test_f18_two_root_lists_in_one_admin_query_answer_both`,
which sends the reported query through the admin endpoint end to end. No approved test
changed.
