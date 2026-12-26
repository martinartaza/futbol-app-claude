---
id: "0006"
title: "Events behind a port, live updates over WebSocket, push through FCM"
status: accepted
date: 2026-11-03
supersedes: null
superseded_by: null
---

# 0006. Events behind a port, live updates over WebSocket, push through FCM

## Context

- Every relation change writes an event to a transactional outbox (ADR 0002 section
  10); subscriptions belong to the GraphQL schema (ADR 0003 section 10).
- Users invite each other, sign up for matches and vote; open apps must update by
  themselves, and closed apps must show a notification.
- Mobile operating systems do not keep an app's connection open in the background: the
  only way to reach a closed app is the system's push channel (Firebase Cloud Messaging
  on Android, Apple Push Notification service on iOS).
- The previous version kept invitation state in sync with timers and client state, and
  its notifications were tangled with the invitations.
- The system is a modular monolith on one server (ADR 0001). The developer wants the
  option of moving the event transport to a managed broker (a topic with one queue per
  consumer, such as SNS and SQS, or RabbitMQ) later, without touching the modules.

## Decision

```mermaid
graph LR
    M[Modules] -->|same transaction| O[(Outbox)]
    O --> BUS[EventBus port]
    BUS --> C1[Consumer: notification inbox]
    BUS --> C2[Consumer: feed]
    BUS --> C3[Consumer: live updates]
    BUS --> C4[Consumer: push]
    C3 -->|GraphQL subscriptions over WebSocket| APPS[Open apps and web]
    C4 -->|PushSender port, FCM| PHONES[Android and iOS devices]
```

### 1. Events are a contract

An event is a typed, JSON-serialisable message: `id`, `type`, `version`,
`aggregate_key` (for example the group id), `occurred_at` and a payload of ids and
values, never database objects. Event types are declared in the producing module's
`schemas.py`. A module publishes through `app/events` only; it never calls a consumer.
*Why*: any transport can carry a message that is plain data.

### 2. The outbox stays in the producer's transaction

Publishing writes the event to the outbox table in the same transaction as the change
(ADR 0002). The outbox is in PostgreSQL whatever the transport. *Why*: an event exists
if and only if its change was committed.

### 3. Fan-out with one queue per consumer, behind an `EventBus` port

Each consumer has a name, the event types it handles and its own queue semantics:

- its own queue of deliveries, so a slow or failing consumer never blocks the others,
  and a failing event never blocks the next ones;
- retries with exponential backoff;
- a dead-letter state after a fixed number of attempts, kept for inspection.

The `EventBus` port delivers outbox events to the consumers. Its first adapter runs in
PostgreSQL: a relay takes the outbox rows not yet relayed (`relayed_at` empty) with
`FOR UPDATE SKIP LOCKED`, woken by `NOTIFY` and by a periodic poll, creates one delivery
per consumer of the event type and marks the row relayed; deliveries keep their
attempts and dead letters in tables of `app/events`. Rows are taken by that mark, never
by a position, so an event whose transaction commits late is still relayed, and no
process waits for a row another one holds. *Why*: the topic-and-queues pattern without
new infrastructure, and no event lost to commit order.

### 4. Rules that keep the transport replaceable

A later adapter publishes outbox events to a managed topic (SNS with one SQS queue per
consumer, or a RabbitMQ exchange with one queue per consumer) and feeds each consumer
from its queue. Modules and consumers do not change, because:

- events are plain JSON (section 1);
- consumers are **idempotent**: each one records the event ids it processed, so a
  repeated delivery has no effect;
- consumers **never rely on delivery order**: a consumer that cares compares the
  aggregate's version (or `occurred_at`) and ignores an older event; `aggregate_key`
  identifies the aggregate, it does not order deliveries;
- a consumer never shares a transaction with the producer;
- the same contract tests run against every `EventBus` adapter.

*Why*: these are exactly the guarantees a standard managed queue gives (at-least-once
delivery, no order), so code written for the first adapter is valid for the next.

### 5. The worker process

Consumers run in a worker process (`python -m app.events.worker`), the same code and
image as the backend, in its own container. *Why*: event processing never slows down
API requests, and the API process stays stateless.

### 6. The notification inbox is the source of truth

The `notifications` consumer writes each user's inbox. Live updates and push only
signal that something changed; when an app opens or reconnects, it reads the inbox from
its last cursor. *Why*: a lost signal never loses a notification.

### 7. Live updates: GraphQL subscriptions over WebSocket

The backend serves GraphQL subscriptions over WebSocket (`graphql-transport-ws`
protocol) on the same `/graphql` path. When several API processes run, the live-updates
consumer reaches every process through a `LiveChannel` port whose adapter uses
PostgreSQL `LISTEN/NOTIFY`: each API process holds one dedicated listening connection
and hands each signal to the sockets it serves. *Why*: one schema and one client library
for queries and live updates, and no state that only exists in the socket.

```mermaid
sequenceDiagram
    participant S as Module service
    participant W as Worker, live-updates consumer
    participant L as LiveChannel, LISTEN/NOTIFY
    participant A as API process
    participant C as Client
    S->>S: change and outbox event, one transaction
    W->>W: recipients declared for the event type
    W->>L: signal topic to each recipient
    L->>A: every API process
    A->>C: myUpdates signal over the socket
    C->>A: normal query or sync
```

**One subscription, signals by topic.** Each client opens one subscription,
`myUpdates`, which carries `LiveSignal { topic, id }`: `topic` is an enum (what kind of
data changed) and `id` is optional, given only when a topic needs to point at one thing
(a comment thread). A signal never carries the changed data: the client reads it again
through its normal queries, and the mobile apps through their sync (ADR 0014). Later
features add values to the enum; generated clients receive an unknown value as
`UNKNOWN__` and ignore it. *Why*: one socket per client whatever the number of features,
and a signal that says nothing about anyone.

**Recipients declared per event type.** The module that owns an event type declares who
receives its live signal and with which topic, next to the event's schema; the
live-updates consumer only asks that declaration and knows no business rules. The rule
every declaration follows: a user receives a signal only when something they can read
changed, the acting user's other devices included. So a signal never reveals what the
reader may not see (a declined invitation is never told to its sender). A new event
type brings its own declaration; neither the consumer nor the subscription change.
*Why*: privacy rules stay in the module that owns them.

**Authentication.**

- The mobile apps send the access token in `connection_init` (ADR 0005).
- The web cannot: its tokens live in `HttpOnly` cookies of the Next.js server, and
  Vercel does not hold WebSocket connections. The browser asks its Next.js server for a
  **connection ticket**: the server, with the session, gets from the backend a random
  single-use ticket, stored hashed, valid for a short time (30 seconds, setting); the
  browser opens the socket straight to the backend host and sends the ticket in
  `connection_init`, where it is redeemed for the session it was issued to.
- The socket never outlives the permission that opened it: the server closes it with
  code `4401` when the access token (or the session behind a ticket) expires, and at
  once when the session is revoked or signed out. The client renews and reconnects.

**Bounded connections.**

- At most 2 open connections per user (setting). A new connection over the limit closes
  the oldest one, so a reconnect is never refused while a dead socket is still counted.
- New connections per IP address are limited per minute (setting, ADR 0016).
- The subscription document is a trusted document like every query (ADR 0016 section
  2): only its hash travels over the socket.
- The server pings every 30 seconds and closes a connection that does not answer.

**Client behaviour.**

- The web keeps one socket per browser, shared by its tabs: one tab holds it (Web Locks
  API) and passes the signals to the others (`BroadcastChannel`). Every tab stays usable.
- The mobile apps keep the socket open only in the foreground: it closes when the app
  goes to the background and opens again when it comes back.
- Reconnection waits with exponential backoff and jitter.
- On every connection and reconnection the client reads its data again, so a signal
  lost while disconnected never loses data.

**Counting connections.** Each API process writes the number of sockets it holds and
their distinct users every 30 seconds; the backoffice shows the current sum, and the
peak of each hour is kept with no expiry (a few thousand rows a year) for later
monitoring.

**Moving the transport.** The socket endpoint can leave the backend process without
touching the clients: a small always-on realtime gateway service speaking the same
protocol on the same host, with the rest of the backend anywhere (serverless included).
With many API processes, or a PostgreSQL behind a transaction-mode connection pooler
(where `LISTEN/NOTIFY` does not work), `LiveChannel` gets another adapter (Redis
publish-subscribe or a managed one). Managed WebSocket gateways (AWS API Gateway
WebSocket APIs, Azure Web PubSub, AWS AppSync) and hosted realtime services (Ably,
Pusher, or self-hosted Centrifugo) hold the sockets themselves, at the cost of a client
protocol change.

### 8. Push: a `PushSender` port with Firebase Cloud Messaging

The `notifications` module keeps each device's push token, tied to its session
(ADR 0005): signing out removes it. The push consumer decides who is notified and sends
through `PushSender`; its adapter uses Firebase Cloud Messaging for Android and for iOS
(FCM delivers to Apple's service). The Firebase configuration files stay out of git.
*Why*: the operating systems only wake a closed app through their push channel, and one
adapter covers both platforms.

### 9. How it is enforced

- Contract tests for `EventBus`, `LiveChannel` and `PushSender` against their fakes.
- Tests per consumer: a repeated event has no effect; a failing event retries and
  reaches dead letter without blocking the next ones.
- Import-linter: modules import `app/events` only through its publishing API; consumer
  code lives in the consuming module (`notifications`, `feed`).
- Tests per live recipient declaration: who receives the signal of each event type, and
  who never does.
- `architecture-reviewer`: a module calling another module's consumer directly; an
  event carrying a database object; a consumer that is not idempotent or depends on
  delivery order; a client keeping state that only arrived through a socket; a live
  signal carrying changed data; recipients decided outside the owning module.

## Consequences

Good:

- A new reaction to an event (an e-mail, a statistic) is a new consumer; producers do
  not change.
- Notifications survive lost connections and closed apps.
- Moving to a managed broker is a new `EventBus` adapter plus infrastructure.

Bad:

- A worker container to run and monitor, and dead letters to review.
- Delivery is at least once: every consumer must be idempotent.
- PostgreSQL carries the event load until a managed broker is adopted.

## Alternatives considered

- **A managed topic with queues from day one**: the same pattern, with cloud
  infrastructure and costs before one server is outgrown.
- **Queues split by client platform**: each platform service would repeat who is
  notified and what the inbox holds; the platform is a detail of push delivery.
- **Server-sent events**: one direction only and outside the GraphQL client libraries.
- **A dedicated real-time server or a managed real-time service**: another service to
  run or pay for, with connection state outside our database.

## References

- Chris Richardson, microservices.io: Transactional Outbox, Idempotent Consumer.
- AWS Architecture: fan-out with SNS and SQS.
- GraphQL over WebSocket protocol (`graphql-transport-ws`).
- Martin Fowler, "What do you mean by Event-Driven?" (2017): Event Notification.
- Gregor Hohpe and Bobby Woolf, *Enterprise Integration Patterns* (2003): Recipient List.
- Heroku Dev Center, "WebSocket Security": ticket-based WebSocket authentication.
- AWS Architecture Blog, "Exponential Backoff and Jitter" (2015).
- MDN: Web Locks API, Broadcast Channel API.
