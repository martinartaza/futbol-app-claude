---
id: "0016"
title: "API protection: bounded queries, trusted documents and rate limits"
status: accepted
date: 2026-12-19
supersedes: null
superseded_by: null
---

# 0016. API protection: bounded queries, trusted documents and rate limits

## Context

- Anyone can create an account with social login and obtain a valid access token, so
  the token is not a defence: a signed-in person can copy an operation and its token
  from the browser's network inspector and replay or change it with Postman, a script
  or an agent.
- In GraphQL the client chooses the shape of the response. A short text can ask for a
  huge graph (nested lists, the same field under many aliases), unlike a REST endpoint
  whose cost is fixed.
- ADR 0003 decided persisted operations and depth and cost limits; only the depth limit
  is built (`backend/app/api/depth.py`, finding F-14 of requirement 0007).
- E08 brings the first large lists (contacts) and the first actions that can be abused
  at scale: inviting people and looking users up by alias, which can be used to
  enumerate every user.
- The backend runs on one server behind Traefik, with PostgreSQL and no other store.
- Mutations already act only as the user of the token, and the services check every
  permission (ADR 0002 section 8). This ADR deals with **how much** a user can ask, not
  with **what** they may touch.

Four layers answer four different attacks; no single layer is enough:

| Attack | Layer | Section |
|---|---|---|
| One huge query | Bounded query shape | 1 |
| Operations the apps never send | Trusted documents | 2 |
| Many small valid requests | Rate limits and business quotas | 3, 4 |
| Flooding the server with traffic | The network edge | 5 |

## Decision

### 1. Every operation has a bounded shape

Validation rules of the client schema reject an operation **before it runs**:

- **Depth**: at most `graphql.max_depth` levels (already built).
- **Cost**: each field that selects an object or a list costs 1, a scalar costs 0
  (GitHub's node count); a connection multiplies the cost of its selection by its
  `first` argument; the total must not exceed `graphql.max_cost`. Error code
  `QUERY_TOO_COSTLY`.
- **Page size**: every connection's `first` is at most `graphql.max_page_size` (100 by
  default) and is required. Error code `PAGE_TOO_LARGE`.
- **Aliases**: at most `graphql.max_aliases` aliased fields per operation, so one field
  cannot be asked a thousand times. Error code `TOO_MANY_ALIASES`.
- **Introspection** is off outside `local` (Strawberry's `DisableIntrospection`): the
  clients generate their types from the exported `schema.graphql`, never from the
  running server.

The limits are declared settings in `app_config`, edited in the backoffice (ADR 0007);
`GRAPHQL_MAX_DEPTH` stays as the depth's default until the setting is saved. The admin schema gets the same depth, cost, page size
and alias rules.

*Why*: no single request, valid token or not, can make the server build an unbounded
response.

### 2. Only the apps' own operations run (trusted documents)

This section makes concrete the persisted operations of ADR 0003 section 4, for the
three clients:

- Each client build generates an **operation manifest**: every operation it contains,
  keyed by the SHA-256 of its text (Apollo Kotlin and Apollo iOS persisted query
  manifests; `@apollo/generate-persisted-query-manifest` on the web).
- The client sends only the id (`extensions.persistedQuery.sha256Hash`), never the
  operation's text (Apollo's `PersistedQueryLink` and its native counterparts).
- The manifest of each build is **registered** in the backend through an admin mutation
  `registerOperations(platform, version, manifest)`, before the build can be used:
  `scripts/release.py` for the Android and iOS store builds, the web's build step on
  Vercel, and `scripts/register_operations.py` for a debug build pointed at staging.
  Registration authenticates with a dedicated `OPERATIONS_REGISTRATION_KEY` that can do
  nothing else, kept in the backend `.env`, `.env.release` and Vercel.
- The backend stores each operation once (`persisted_operations`: hash, text) and which
  builds use it (`build_operations`: platform, version, hash), the record ADR 0003
  section 4 needs to retire deprecated fields.
- A request with an unknown id, or with an operation's text instead of an id, is
  rejected with `UNKNOWN_OPERATION` when the setting `graphql.trusted_documents` is on.
  It is always on in `production`; in `staging` it is a backoffice setting; in `local`
  it is off, so development needs no registration.
- The backoffice keeps sending text: its schema sits behind the operator login and the
  secret path (ADR 0007), and sections 1 and 3 still bound it.

```mermaid
flowchart LR
    BUILD[Client build] -->|manifest| REG[registerOperations]
    REG --> DB[(persisted_operations<br/>build_operations)]
    APP[Installed app] -->|hash and variables| GQL["/graphql"]
    GQL -->|lookup| DB
    GQL -->|unknown hash| ERR[UNKNOWN_OPERATION]
```

*Why*: a copied token can only replay what the apps already do, never invent a new
operation.

### 3. General rate limits per account and per IP

- Every request to `/graphql` and to the sign-in routes counts against two **fixed
  window** counters: one per account (when signed in) and one per client IP (as
  forwarded by Traefik, or by the web's server in `X-Web-Client-Address` with its
  secret, since Traefik rewrites the `X-Forwarded-For` of callers it does not trust).
  Limits and window are settings (`rate_limit.*`).
- The counters live in an `UNLOGGED` PostgreSQL table (`rate_limit_counters`: key,
  window start, count), incremented with one upsert per request; old windows are
  deleted by the worker.
- Over the limit, the HTTP request is answered `429 Too Many Requests` with
  `Retry-After` (RFC 6585) and the GraphQL error code `RATE_LIMITED` with `retryAfter`
  in its extensions. The three clients show one message ("Demasiados intentos, probá en
  un rato", a text key) and never retry by themselves before that time.

*Why*: a script that repeats a valid operation thousands of times is slowed per person
and per address, without any new infrastructure.

### 4. Business quotas live in the service that owns the action

- An action that can be abused at scale declares a **quota** in its own service, for
  example invitations per day, alias lookups per hour, alias changes per period:
  `quotas.consume(actor, "network.invite", limit, window)` from `app/core/quotas.py`,
  over the same counters table.
- Each quota's limit and window are settings of the module that owns it, edited in that
  feature's backoffice section.
- An exhausted quota answers `RATE_LIMITED` with `retryAfter`, like section 3, so the
  clients need nothing new.
- Each requirement that adds an action open to abuse names its quota.

*Why*: the general limit cannot know that 50 invitations a day is a lot and 50 reads of
the contact list is not; only the owning module can.

### 5. The network edge absorbs floods

Traffic floods are stopped before the server (a CDN or proxy in front, such as
Cloudflare, and Traefik's rate limit middleware), listed in
`docs/production-readiness.md`. The application layers above do not depend on it.

*Why*: a flood exhausts the network and the proxy before any application code can
refuse it.

### 6. How it is enforced

- Backend tests for each rule: an operation over each limit is refused with its code;
  introspection answers outside `local` are refused; an unknown hash is refused with
  trusted documents on; the rate limit answers 429 after the limit; each quota answers
  `RATE_LIMITED`.
- `scripts/check_operation_costs.py` (workspace `checks`) computes the cost of every
  operation in the three clients' manifests against the default limits, so an app never
  ships an operation its own backend would refuse.
- A connection without a required, bounded `first` fails a schema test.
- The `architecture-reviewer` checks that every new mutation open to abuse declares a
  quota (section 4) and that no route bypasses the rate limit middleware.

## Consequences

Good:

- A copied token can only repeat what the apps do, a bounded number of times, each time
  with a bounded cost.
- One error code (`RATE_LIMITED`) and one message cover every limit in the three
  clients.
- Every limit is tuned from the backoffice without a deploy.
- The build-to-operations record also serves ADR 0003's retirement of deprecated
  fields.

Bad:

- Each client build has one more step (registration), and a debug build against
  staging needs a script run while trusted documents are on there.
- One counter write per request on PostgreSQL; acceptable for this volume, to be moved
  to an in-memory store if it shows in the database load.
- The cost formula is an estimate, not the real work of each resolver.

## Alternatives considered

- **Automatic persisted queries** (the server learns any operation the first time it is
  sent): a cache for bandwidth, not a protection, since any operation gets registered.
- **Manifests committed into the backend repository**: ties every web deploy to a
  backend deploy, and old builds' manifests pile up in the code.
- **An in-memory store for counters** (Redis or similar): one more service to run and
  back up, not needed at this volume.
- **Rate limits only at the proxy**: the proxy knows addresses, not accounts, and cannot
  tell an invitation from a read.
- **Cost computed from measured resolver time**: precise but only after the work is
  done, which is what the limit must prevent.

## References

- OWASP API Security Top 10 (2023), API4:2023 "Unrestricted Resource Consumption".
- OWASP GraphQL Cheat Sheet: depth and cost limits, aliases, batching, introspection.
- GitHub GraphQL API, "Rate limits and node limits"; Shopify GraphQL Admin API,
  "Calculated query cost".
- IBM, GraphQL Cost Directives specification.
- The Guild, "Trusted Documents"; Apollo GraphOS, "Persisted queries" (safelisting).
- RFC 6585, section 4: 429 Too Many Requests.
- Fixed window counter: Stripe Engineering, "Scaling your API with rate limiters".
