# Prior art

The established patterns, standards and practices this project follows, so each one can
be recognised by its name and looked up. Each entry says what it is, where we use it and
its main reference. References are given from memory and may be approximate (titles,
years); they point to where to start reading, not to an exact page.

A new entry is added when an ADR, a requirement or a design answer adopts something
beyond the basics.

## Architecture

**Architecture Decision Records (ADR).** Short documents that record one decision, its
context and its consequences, numbered and never rewritten (a new one supersedes).
Used: `docs/adr/`. Reference: Michael Nygard, "Documenting Architecture Decisions"
(blog post, 2011).

**Modular monolith.** One deployable application split into modules with enforced
boundaries, instead of microservices. Used: ADR 0001. Reference: Shopify Engineering,
"Deconstructing the Monolith" (around 2019); Simon Brown's talks on modular monoliths.

**Bounded context.** Each business concept has one owner and its own model; other parts
talk to it through its interface. Used: one backend module per concept, ADR 0001.
Reference: Eric Evans, *Domain-Driven Design* (2003).

**Ports and adapters (hexagonal architecture).** The core defines interfaces (ports);
each external provider is an adapter that implements one. Used: login providers, push,
events, live channel, storage (ADR 0001, 0005, 0006). Reference: Alistair Cockburn,
"Hexagonal Architecture" (around 2005).

**Dependency injection.** Objects receive their collaborators instead of creating them,
so a fake can replace a real adapter in tests. Used: FastAPI `Depends` in
`dependencies.py`, Hilt on Android. Reference: Martin Fowler, "Inversion of Control
Containers and the Dependency Injection pattern" (2004).

**Backend for frontend (BFF).** A server layer owned by one client that talks to the
backend on its behalf. Used: Next.js holds the web session and the backoffice session
(ADR 0005, 0007). Reference: Sam Newman, "Backends For Frontends" (blog post, around
2015); the IETF draft "OAuth 2.0 for Browser-Based Applications".

**Config in the environment (Twelve-Factor, factor III).** Everything that changes
between deploys or products lives in the environment, never in the code. Used: one
`.env` per code project holds the identity and the backend URLs (ADR 0013). Reference:
Adam Wiggins, The Twelve-Factor App (2011), "III. Config".

**DRY, one source per value.** Every piece of knowledge has one authoritative place.
Used: inside one project a `.env` value is written once, and a value derived from it (a
host plus a fixed route, the same id under another name) is computed in code (skill
`env-variables`). Reference: Andrew Hunt and David Thomas, The Pragmatic Programmer
(1999), "The Evils of Duplication".

**Open Graph protocol.** `og:` meta tags (title, description, image) that messaging apps
and social networks read to draw a link's preview card; a 1200 x 630 image is shown
large. Used: the invite link page and its generated preview image (requirement 0047,
`next/og`). Reference: Facebook, The Open Graph protocol (ogp.me, 2010).

**WhatsApp Click to Chat.** A `https://wa.me/?text=<encoded text>` link opens WhatsApp
(app or WhatsApp Web) with the message written, the contact left to choose. Used: the
web's WhatsApp button for an invite link (requirement 0047). Reference: WhatsApp Help
Center, "How to use click to chat".

**dotenv files.** A git-ignored `.env` of `KEY=value` lines loaded at start, with a
tracked `.env.example` as its template. Used: the four code projects (ADR 0013).
Reference: Brandon Keepers, Ruby `dotenv` (2012).

**Android namespace separate from applicationId.** The Kotlin package of the code and
the store identity are two values since the Android Gradle plugin 7. Used: code under
`app.base`, `applicationId` from `.env` (ADR 0013). Reference: Android Developers,
"Configure the app module".

**Xcode build configuration files.** `.xcconfig` files of build settings that targets
read with `$(NAME)`. Used: `Local.xcconfig` generated from `ios/.env` (ADR 0013).
Reference: Apple, Xcode Help, "Adding a build configuration file to your project".

**Reserved example domain names.** Top-level domains and names that never resolve on
the Internet, for tests and documents. Used: `example.test` in tests (ADR 0013).
Reference: RFC 2606 (1999) and RFC 6761 (2013).

## Data and domain

**Normalisation.** Each fact is stored once, in the table that owns it; no duplicated
identities. Used: one `users` table (ADR 0002). Reference: E. F. Codd, the relational
model and normal forms (1970s).

**Party and Party Role.** One entity for a person; the roles they play are separate
relations, not types of person. Used: roles on relations (ADR 0002 sections 1 and 2).
Reference: Martin Fowler, *Analysis Patterns* (1996); Len Silverston, *The Data Model
Resource Book*.

**Polymorphic associations (antipattern).** A "type + id" pair that may point to any
table, so the database cannot enforce the foreign key. Avoided in ADR 0002 section 3.
Reference: Bill Karwin, *SQL Antipatterns* (2010).

**State machine on a relation.** A relation has a status with allowed transitions
(invited, active, left...) instead of separate entities for each stage. Used: members
and invitations (ADR 0002 section 4). Reference: general practice; GitHub's API models
memberships with a `pending` / `active` state.

**Audit log.** Every change appends a row saying who changed what, when, from which value
to which. Used: `<context>_member_changes` (ADR 0002 section 6). Reference: Martin
Fowler's temporal patterns (Audit Log, Temporal Property), early 2000s.

**Multi-criteria and context-aware ratings.** A rating has several dimensions (skills)
and depends on a context (the group). Used: the radar (ADR 0002 section 9). Reference:
G. Adomavicius and A. Tuzhilin, work on context-aware recommender systems (around 2011).

**Hierarchical composite indicator.** An indicator calculated as the weighted mean of
its sub-indicators, the weights of one level adding up to 100. Used: each side of the
radar is the weighted mean of its skills, as the face stats of the EA Sports FC cards
(ADR 0002 section 9). Reference: OECD and JRC, *Handbook on Constructing Composite
Indicators* (2008).

**Placeholder profile claimed later.** Someone is added by name before having an
account and inherits that record when signing up. Used: group guests (ADR 0002 section
9). Reference: no formal name; a product practice of shared-expense and team apps.

**Half-open interval.** A period includes its start and excludes its end, `[start,
end)`, so two periods that follow each other never overlap and a period's length is end
minus start. Used: the start and end of seasonal themes (requirement 0017). Reference:
Edsger W. Dijkstra, "Why numbering should start at zero" (EWD 831, 1982); PostgreSQL
range types, whose default bounds are `[)`.

**Downsampling with retention.** Recent detail is kept row by row; older detail is
replaced by one aggregate per period (a monthly snapshot) and deleted, so storage grows
with time, not with activity. Used: the radar history, ADR 0002 section 9 and
requirement 0051 (the compression in a later epic). Reference: RRDtool's round-robin
archives (Tobias Oetiker, around 1999); TimescaleDB continuous aggregates and
retention policies.

**Data minimisation.** Ask only for the data the purpose needs: the birth year, not the
date. Used: requirement 0051. Reference: GDPR article 5(1)(c) (2016).

**Optimistic Offline Lock.** An edit that spans several requests sends the version it
read, and the save is refused when the record's version moved in between, so two
editors never overwrite each other silently. Used: saving a seasonal theme's overrides
(requirement 0019). Reference: Martin Fowler, *Patterns of Enterprise Application
Architecture* (2002), "Optimistic Offline Lock"; HTTP `If-Match` with ETags (RFC 9110).

**Triadic closure.** Two people with a contact in common tend to become contacts, so
"people you may know" ranks candidates by the contacts they share with the viewer,
from signals kept per path (contact in common, later group or match in common). Used:
suggestions (requirement 0048). Reference: Mark Granovetter, "The Strength of Weak
Ties" (1973); David Easley and Jon Kleinberg, *Networks, Crowds, and Markets* (2010),
chapter 3.

## Authorisation and login

**Role-based access control (RBAC) with scopes.** Permissions come from roles, and a
role is assigned within a scope (a group). Used: ADR 0002 section 2. Reference: the
NIST RBAC model (Sandhu, Ferraiolo and others, around 2000).

**Relationship-based access control (ReBAC).** Permissions derive from relations
("user U is admin of group G"). Used: permission questions in each module's service
(ADR 0002 section 8). Reference: Google, "Zanzibar: Google's Consistent, Global
Authorization System" (2019).

**Refresh token rotation with reuse detection.** Each refresh returns a new token and
invalidates the old one; reusing an old one revokes the session. Used: ADR 0005
section 4. Reference: OAuth 2.0 Security Best Current Practice (IETF, published as
RFC 9700).

**Role-based access control with named permissions.** Roles are sets of named
permissions and every protected operation names one permission. Used: backoffice roles
(`super_admin`, `operator`), ADR 0007 section 1. Reference: NIST RBAC model (Ferraiolo
and Kuhn, 1992; ANSI INCITS 359-2004).

**Argon2id password hashing.** A memory-hard password hash. Used: backoffice operators,
ADR 0007 section 1. Reference: RFC 9106; winner of the Password Hashing Competition
(2015); OWASP Password Storage Cheat Sheet.

**Session versioning (token revocation by version).** A counter stored with the
account and copied into each session; raising it invalidates every open session.
Used: backoffice operators, ADR 0007 section 2. Reference: no formal name; a common
practice for stateless sessions (iTuc ADR 0022).

**Application-level field encryption with an external key.** Sensitive values are
encrypted by the application before they reach the database, with a key kept outside
it. Used: provider secrets in the settings store, ADR 0007 section 5. Reference: Fernet
specification (`cryptography` library); Rails encrypted attributes.

**Write-only secret fields.** A secret can be replaced but never read back; the screen
shows only that one is saved and its last characters. Used: the backoffice settings,
ADR 0007 section 5. Reference: no formal name; how GitHub and cloud consoles show
saved secrets.

**Cache-aside with expiration (TTL).** A process reads through its cache and drops a
value after a fixed time. Used: the settings store, 30 seconds, ADR 0007 section 5.
Reference: Microsoft Azure Architecture Center, "Cache-Aside pattern".

**Trusted proxy for the client address.** `X-Forwarded-For` is believed only when it
comes from a known proxy; here the proxy proves itself with a shared secret header.
Because Traefik rewrites `X-Forwarded-For` for callers it does not trust, the web's
server also sends the address in its own header, `X-Web-Client-Address`, as CDNs do
with `True-Client-IP` (Akamai) and `CF-Connecting-IP` (Cloudflare).
Used: the backoffice sign-in lockout, ADR 0007 section 2; the rate limits per IP,
ADR 0016 section 3. Reference: RFC 7239
(Forwarded HTTP Extension), its security considerations; OWASP Authentication Cheat
Sheet on throttling by IP.

**Cookie scoped by path.** A cookie sent only to the part of the site that needs it.
Used: the backoffice session cookie on `/<BACKOFFICE_PATH>`, ADR 0007 section 2.
Reference: RFC 6265 (HTTP State Management Mechanism), the `Path` attribute.

## Events

**Transactional outbox.** The event is written in the same transaction as the change and
published afterwards, so it exists if and only if the change was committed. Used: ADR
0002 section 10, ADR 0006. Reference: Chris Richardson, microservices.io, "Pattern:
Transactional outbox".

**Idempotent consumer.** A consumer records the messages it processed, so a repeated
delivery has no effect. Used: ADR 0006 section 4. Reference: Chris Richardson,
microservices.io; Gregor Hohpe and Bobby Woolf, *Enterprise Integration Patterns*
(2003).

**Publish-subscribe with fan-out to one queue per consumer.** One topic, a durable queue
for each consumer, retries and dead letters. Used: ADR 0006 section 3. Reference:
*Enterprise Integration Patterns* (publish-subscribe channel, dead letter channel);
AWS's SNS-to-SQS fan-out pattern.

**Event Notification.** An event says only that something changed; whoever cares reads
the current state from its owner. Used: the live signals of `myUpdates` carry a topic,
never the changed data (ADR 0006 section 7). Reference: Martin Fowler, "What do you mean
by Event-Driven?" (2017), as opposed to Event-Carried State Transfer.

**Recipient List.** A router computes the list of recipients of each message and sends
it to each one. Used: each event type declares who receives its live signal, in the
module that owns it (ADR 0006 section 7). Reference: Gregor Hohpe and Bobby Woolf,
*Enterprise Integration Patterns* (2003), "Recipient List".

**Ticket-based WebSocket authentication.** The page gets a short-lived, single-use
ticket through its authenticated HTTP session and presents it when opening the socket,
since browsers cannot add headers to a WebSocket. Used: the web's live connection, whose
tokens stay in `HttpOnly` cookies (ADR 0006 section 7). Reference: Heroku Dev Center,
"WebSocket Security"; Slack's `rtm.connect`. No more formal name.

**Exponential backoff with jitter.** Each retry waits about twice as long as the last,
with a random part, so many clients do not reconnect at the same instant. Used: the
live connection of the three clients (ADR 0006 section 7). Reference: AWS Architecture
Blog, "Exponential Backoff and Jitter" (Marc Brooker, 2015).

**Leader election between browser tabs.** One tab holds a shared resource through a
named lock and passes what it receives to the other tabs over a broadcast channel.
Used: one live socket per browser (ADR 0006 section 7). Reference: MDN, Web Locks API
and Broadcast Channel API.

**Valet Key.** The server hands out a short-lived, limited permission (a signed URL) so
the client talks to storage directly. Used: image uploads (ADR 0009 section 3).
Reference: Microsoft, *Cloud Design Patterns*, "Valet Key" (around 2014); AWS S3
presigned URLs.

**Store keys, build URLs.** Rows keep the storage key; the URL comes from configuration,
so storage can move without touching data. Used: ADR 0009 section 2. Reference: no
formal name; how Rails Active Storage and Django `FileField` work.

**Immutable assets with long caching.** A file that never changes gets a unique name and
is cached for a year. Used: image variants (ADR 0009 section 6). Reference: RFC 8246,
HTTP immutable responses; cache busting by content-addressed names.

## Client API

**Versionless schema evolution.** The API only grows; fields are deprecated, never
removed while in use. Used: ADR 0003 section 2. Reference: graphql.org best practices
("Versioning").

**Persisted queries.** Clients send the id of an operation registered at build time
instead of the query text. Used: ADR 0003 section 4. Reference: Apollo's documentation
on persisted queries; Marc-André Giroux, *Production Ready GraphQL* (2020).

**Trusted documents (persisted query safelisting).** Only the operations registered
from each client build's manifest run; anything else is refused. Used: ADR 0016
section 2. Reference: The Guild, "Trusted Documents"; Apollo GraphOS, "Persisted
queries" (safelisting), not to be confused with Automatic Persisted Queries.

**Query cost analysis.** Each field costs points and lists multiply by their page size;
an operation over the budget is refused before it runs. Used: ADR 0016 section 1.
Reference: GitHub GraphQL API, "Rate limits and node limits"; Shopify, "Calculated
query cost"; IBM, GraphQL Cost Directives specification; OWASP GraphQL Cheat Sheet.

**Fixed window rate limiting.** A counter per key and time window; over the limit the
request gets 429 with `Retry-After`. Used: general limits and business quotas, ADR 0016
sections 3 and 4. Reference: OWASP API Security Top 10 (2023), API4 "Unrestricted
Resource Consumption"; RFC 6585; Stripe Engineering, "Scaling your API with rate
limiters".

**Username quarantine.** A released handle stays held for its previous owner for a
period before anyone else can take it, against impersonation. Used: alias of E08.
Reference: no formal name; practice of Instagram and Twitter/X.

**Invitation withdrawal period.** A declined invitation is not told to its sender, who
may withdraw it but invite again only after a period. Used: contacts of E08. Reference:
no formal name; LinkedIn's invitations.

**DataLoader.** Batches and caches the loads of one request to avoid N+1 queries. Used:
ADR 0003 section 7. Reference: Facebook's `dataloader` library (2015).

**Cursor connections.** Pagination with opaque cursors and page info. Used: ADR 0003
section 6. Reference: Relay Cursor Connections Specification.

**Errors as data.** Expected business failures are part of the mutation's typed result,
not exceptions. Used: ADR 0003 section 8. Reference: Marc-André Giroux, *Production
Ready GraphQL*.

**Offset (page-number) pagination.** Pages addressed by number with a total count.
Used: backoffice lists of the admin schema, ADR 0007 section 9. Reference: SQL
`LIMIT`/`OFFSET`; Django's `Paginator`.

**Server-side sorting and filtering against an allow-list.** The server sorts and
filters only by the columns each query declares; any other key is refused. Used:
`app/core/listing.py`, ADR 0007 section 9. Reference: no formal name; OWASP's advice
to validate sort and filter parameters against an allow-list.

## Clients and design

**Unidirectional data flow with typed UI events.** A screen receives its state and sends
every user action through one callback carrying a typed action, instead of one callback
per action. Used: Android and iOS `InviteSheet`, `PersonScreen`, `RequestsScreen`
(requirement 0044). Reference: Android Developers, "UI events" in the app architecture
guide (around 2021); Model-View-Intent (Hannes Dorfmann, around 2016); Slack Circuit's
`eventSink`.

**Stale-while-revalidate.** A screen shows the copy it already has at once and reads
the fresh one in the background, replacing it when it arrives. Used: the web's network
screens (Solicitudes, Contactos, Bloqueados, Persona) and the bell, with Apollo's
`cache-and-network` (requirement 0046). Reference: RFC 5861, "HTTP Cache-Control
Extensions for Stale Content" (Mark Nottingham, 2010); Vercel SWR.

**Search as you type (typeahead) with debounce.** The list of matches updates while the
user types, from a minimum length, and the request leaves only after typing pauses for
a short interval. Used: Invitar, 300 ms from two characters (requirement 0044).
Reference: Instagram and X user search; Jakob Nielsen on search-as-you-type
(Nielsen Norman Group); the debounce of Lodash and RxJS `debounceTime`.

**Trigram indexes for substring search.** PostgreSQL's `pg_trgm` splits text into
three-character pieces so a GIN index answers `LIKE '%text%'`. Used: users' alias and
name without accents, `searchPeople` (requirement 0044). Reference: PostgreSQL
documentation, "pg_trgm" (contrib module since 8.x, LIKE support since 9.1).

**Floorplans.** A fixed set of screen types (list, object, form, wizard, overview),
each with fixed places for title, back, primary and secondary actions. Used: ADR 0012
section 2. Reference: SAP Fiori design guidelines (2013: list report, object page,
wizard, overview page); IBM Common User Access (1987) window types.

**Professional interaction guidelines.** Written rules for forms, actions, dialogs and
feedback that enterprise software converged on. Used: the numbered rules of ADR 0012
section 4. Reference: IBM CUA (1987); Apple Human Interface Guidelines (1987 on); The
Windows Interface Guidelines for Software Design (1995) and Windows Vista UX
Guidelines (2007, property sheets and commit buttons); Shneiderman's eight golden
rules (1986); Alan Cooper, About Face (1995); Steve Krug, Don't Make Me Think (2000);
Jenifer Tidwell, Designing Interfaces (2005); Material 3 (2021); IBM Carbon (2017).

**Usability heuristics and response times.** Ten general principles for interface
design, and the 0.1 s / 1 s / 10 s limits for feedback. Used: ADR 0012 rules
R-SCREEN-5, R-FORM-6, R-ACTION-2, R-STATE-2. Reference: Jakob Nielsen, "10 Usability
Heuristics" (1994) and "Response Times: The 3 Important Limits" (1993).

**Web form design.** Labels above fields, optional fields marked, one column,
validation after interaction. Used: ADR 0012 rules R-FORM-4 and R-FORM-5. Reference:
Luke Wroblewski, Web Form Design (2008); WCAG 2.2 success criteria 3.3.1 and 3.3.3.

**Accessibility standard.** Contrast, focus, names, target sizes. Used: ADR 0012 rules
R-A11Y-1 to 3. Reference: W3C WCAG 2.2 (2023); WAI-ARIA Authoring Practices Guide.

**Platform first.** Native components and APIs of each platform before libraries or
hand-written controls. Used: ADR 0012 section 7, skill `app-architecture`. Reference:
Material 3 (Android), Apple Human Interface Guidelines (iOS); for the web, the Modern
Web Guidance corpus (Google Chrome, Microsoft Edge, Mozilla, MDN, 2026).

**Baseline.** A browser-support target defined by when a feature works in every major
browser ("Newly available", then "Widely available" about 30 months later). Used: ADR
0012 section 8. Reference: W3C WebDX Community Group, the `web-features` project.

**CRUD list with master-detail.** A grid of records with a toolbar to add, a row to
open the detail and actions per row. Used: the backoffice `DataList`, ADR 0007
sections 9 and 10. Reference: the data-entry screens of Delphi and Access; Django
admin's change list.

**Declarative column configuration.** A list is built by declaring its columns (key,
label, type, sortable, filterable) instead of writing each screen. Used: `DataList`,
ADR 0007 section 9. Reference: Django admin's `list_display` and `list_filter`;
react-admin's `<Datagrid>`.

**Design tokens.** Named design values (colours, sizes, fonts) defined once and
generated for every platform. Used: ADR 0004 section 5, ADR 0008. Reference: Salesforce
Lightning Design System (origin of the term, around 2014); the W3C Design Tokens
Community Group format; Style Dictionary (Amazon).

**Component tokens organised in tiers.** Primitive values, semantic roles (surface,
on-surface) and per-component tokens (tab label colour), grouped in a tree. Used: ADR
0008. Reference: Material Design 3 tokens; the W3C Design Tokens Community Group
format (groups).

**Screenshot (snapshot) testing.** A test renders a component and compares it with an
approved image. Used: ADR 0008 section 7. Reference: Facebook's iOS snapshot testing
(around 2013), Point-Free's swift-snapshot-testing, Roborazzi, Playwright visual
comparisons.

**Theme as overrides over a base (cascade).** A theme stores only the values it changes;
everything else falls back to the base, so a token added later never breaks an existing
theme. Used: seasonal themes over white and dark (ADR 0008 sections 4 and 5).
Reference: the CSS cascade and custom properties (W3C); Material Design 3 theme
overrides.

**Tolerant reader.** A client ignores data it does not understand and keeps its own
default for data that is missing. Used: unknown theme tokens ignored by old app
versions (ADR 0008 section 5). Reference: Martin Fowler, "TolerantReader" (bliki,
2011); Postel's robustness principle (RFC 761, 1980).

**Decoration slots.** A component declares named places where optional content may be
drawn, empty by default. Used: `avatar.corner-badge`, `home.background-image` (ADR 0008
section 3). Reference: no formal name for themes; akin to slots in UI component models
(Web Components `<slot>`, Vue slots).

**Theme inheritance and duplication.** A theme names a parent and declares only what
it changes; a new theme may also start as a copy of another. Used: a seasonal theme's
base (white, dark or follow the device) and "duplicate" (ADR 0008 section 4).
Reference: Android themes and styles (`parent`); WordPress child themes; Shopify
themes, "Duplicate".

**Component-Driven Development (component catalogue).** Every UI component has an
entry that renders the real component in its states; the entries are the catalogue,
the visual tests and the documentation. Used: the component catalogue of each client,
also the theme preview (ADR 0008 section 9); on web each entry is drawn in its own
iframe, as Storybook separates its manager from the preview. Reference: Tom Coleman,
"Component-Driven Development" (Chromatic, around 2017); Storybook ("Manager and
Preview"); ComposablePreviewScanner (Sergio Sastre) for screenshots of Compose previews.

**Alternate app icons.** An app switches its home-screen icon among icons bundled in
the build. Used: seasonal app icons (ADR 0008 section 10). Reference: Apple,
`setAlternateIconName` (iOS 10.3); Android `activity-alias` with
`PackageManager.setComponentEnabledSetting`. Choosing them per store release in a
backoffice has no formal name.

**Immutable releases (release manifest).** A record per store version says what the
build carries, and it cannot change once uploaded. Used: releases and their app icons,
locked per platform (ADR 0008 section 10). Reference: Semantic Versioning 2.0.0
(semver.org), "the contents of that version MUST NOT be modified"; npm, which refuses
to republish a version.

**Release toggles and staged rollout.** A change is switched on by configuration, first
for a small audience, then for everyone, within dates. Used: seasonal themes for testers
first (ADR 0008 section 4). Reference: Pete Hodgson, "Feature Toggles (aka Feature
Flags)" (martinfowler.com, 2017).

**Contrast requirements.** Minimum contrast between text and its background. Used: the
theme editor's check (ADR 0008). Reference: W3C Web Content Accessibility Guidelines
(WCAG 2.x), level AA.

**Guide to app architecture (UI layer, data layer).** Screens observe a view model's
state; view models call repositories. Used: skill `app-architecture` (Android, and the
same shape on iOS). Reference: Google, "Guide to app architecture" for Android.

**Project file generated from a specification.** The Xcode project is described in a
short YAML file and generated, so it is never edited by hand nor merged in git. Used:
`ios/project.yml` (requirement 0006). Reference: XcodeGen (Yonas Kolb,
github.com/yonaskolb/XcodeGen); Tuist.

**Lint rules on the syntax tree.** A rule walks the parsed source instead of matching
text, so it knows whether a comment sits inside a function body. Used: `ios/LintRules`
(requirement 0006), detekt rules on Android. Reference: SwiftSyntax (Apple,
github.com/swiftlang/swift-syntax); ESLint's rule model on ESTree.

**Launch-time test configuration.** UI tests start the app with an environment variable
that selects a fixed answer instead of the network. Used: `BACKEND_STUB` in the iOS UI
tests (requirement 0006). Reference: Apple, XCTest `XCUIApplication.launchEnvironment`.

**Open-code components (shadcn/ui).** UI components copied into the project and
edited as our own code instead of installed as a package. Used: web
`src/components/ui/`, ADR 0010. Reference: shadcn/ui documentation (ui.shadcn.com).

**Headless UI components.** Unstyled components that bring behaviour and
accessibility (focus, keyboard, ARIA) and leave the look to the project. Used: Base UI
under shadcn, ADR 0010. Reference: Base UI (base-ui.com); WAI-ARIA Authoring
Practices Guide (W3C).

**Utility-first CSS.** Small single-purpose classes composed in the markup, with a
theme of variables. Used: Tailwind 4 over the design tokens, ADR 0010. Reference:
Adam Wathan, "CSS Utility Classes and Separation of Concerns" (2017).

**Internationalisation with message catalogues.** Every text is a key with a value per
language; variables and plurals follow a message format, and numbers and dates are
formatted per language. Used: `texts/base.json`, ADR 0011. Reference: Unicode CLDR
(plural rules, formats); ICU MessageFormat; IETF BCP 47 (language tags).

**Component explorer with controls.** Each component is drawn alone in its states, and
its properties are edited in a panel under it with the change drawn at once. Used: the
backoffice catalogue as theme editor, the theme and its base side by side, a control per
token type (requirement 0019, ADR 0008 sections 4 and 9). Reference: Storybook,
"Controls" addon (storybook.js.org).

**Date format skeletons.** A screen asks for the fields it wants (`ddMMyyyy`, `HHmm`)
and the platform turns them into the language's pattern (`dd/MM/yyyy`, `HH:mm` in
es-AR). Used: `DateTimePicker` in the three clients (requirement 0018). Reference:
Unicode UTS #35 (LDML), part 4 "Dates", date-time skeletons.

**Locale fallback and matching.** A language without a text falls back to another; the
device's language is matched against the available ones. Used: one fallback per created
language, `es-ES` over `es-AR` (ADR 0011 sections 1 and 4). Reference: RFC 4647
(lookup); Android resource fallback.

**Over-the-air texts.** Texts and translations updated from a server over the bundled
ones, without a release. Used: overrides in `app_config` (ADR 0011 section 3).
Reference: Lokalise and Crowdin OTA SDKs.

**In-context editing and side-by-side translation.** An operator edits a text where it
appears; a translator works one language at a time next to a reference language. Used:
`TranslatableText` and the translator view (ADR 0011 section 7). Reference: Phrase and
Lokalise in-context editors; Shopify section settings and "Translate & Adapt".

**Structured rich text.** Rich text stored as a document tree of a fixed schema and
drawn by each platform, not as HTML. Used: rich text keys (ADR 0011 section 5).
Reference: ProseMirror document model (TipTap); Sanity Portable Text; Contentful Rich
Text.

**Language selector with names in their own language.** The user picks the language
from a list where each language is named in itself (`Español (Argentina)`, `English`),
so anyone finds their own whatever the current one; the choice is kept and wins over
the browser's `Accept-Language`. Used: the web's `LanguagePicker`, kept in a cookie
(requirement 0026); Android and iOS use the system's per-app language. Reference: W3C
Internationalization, "Language negotiation" and "Using language names in their own
language" (Richard Ishida); Android per-app language preferences; Apple per-app
language settings.

**Translatable fields in a JSON map.** A displayed name stored as a map from language
to text in one column. Used: award categories (ADR 0011 section 8).
Reference: spatie/laravel-translatable.

**Cross-document messaging.** A page and a frame of the same origin talk through
`window.postMessage`, each checking the sender's origin, instead of sharing state.
Used: the catalogue page sends the theme editor's draft to the theme's frame
(requirement 0019). Reference: HTML Living Standard, "Cross-document messaging"
(WHATWG); Storybook's manager and preview channel.

**Adaptive icons.** An Android launcher icon made of a foreground layer, a background
layer and a monochrome layer; the launcher masks it to its own shape and shows only the
central 66 dp of 108 dp. Used: ADR 0008 section 10, requirement 0022. Reference: Android
Developers, "Adaptive icons" (Android 8.0, 2017; monochrome layer, Android 13, 2022).

**One source image for every platform icon.** One foreground image and a background
colour, from which every store icon is derived (adaptive layers for Android, an opaque
square for iOS). Used: ADR 0008 section 10, requirement 0022. Reference: the generators
`flutter_launcher_icons` (Flutter) and `@capacitor/assets` (Ionic Capacitor).

**Alternate launcher icons.** Switching among icons bundled in the build: Android
enables one `activity-alias` of the main activity and disables the others
(`PackageManager.setComponentEnabledSetting`); iOS calls
`UIApplication.setAlternateIconName`, and the system tells the user. Used: ADR 0008
section 10, requirement 0022. Reference: Android `<activity-alias>` manifest element;
Apple, "Alternate app icons" (iOS 10.3, 2017).

**Offline-first with online-only writes.** The app reads from a local database that is
the single source of truth for its screens, and the network only refreshes it; writes
go to the server at once and are disabled without connection. Used: ADR 0014 sections 1
and 2. Reference: Android Developers, "Build an offline-first app" (data layer guide,
write strategies).

**Incremental sync with a cursor.** A full download first, then only the changes since
a token the server returned. Used: ADR 0014 section 3. Reference: Google Calendar API
incremental sync (`syncToken`); Microsoft Graph delta queries; Martin Kleppmann,
Designing Data-Intensive Applications (2017), chapter 11.

**Snapshot xmin as sync cursor.** Rows stamped with their transaction id, and the
cursor set to the oldest running transaction, so rows committed out of order are never
skipped. Used: ADR 0014 section 3. Reference: PostgreSQL documentation, "Transaction ID
and Snapshot Information Functions". It has no formal pattern name.

## Process

**Prototype first (build, measure, learn).** The design is tried and corrected on the
quickest medium before the costly builds start. Used: every UI ticket is built and
approved on the web before Android and iOS (ADR 0004 section 6). Reference: Jeff
Gothelf, *Lean UX* (2013); Eric Ries, *The Lean Startup* (2011).

**Test-driven development.** A failing test first, then the code that makes it pass.
Used: `scripts/tdd.py`, skill `testing`. Reference: Kent Beck, *Test-Driven
Development: By Example* (2002).

**Advisory file lock (flock).** Cooperating processes take an exclusive lock on a file
before a shared action; the OS releases it when the holder exits or dies, so no stale
flag remains. Used: `scripts/run_locked.py`, the test lock taken by the Stop hook,
`tdd.py` and every test or database command. Reference: BSD `flock(2)` and POSIX
`fcntl(2)` man pages; util-linux `flock(1)`.

**Exit code 75 (EX_TEMPFAIL).** A temporary failure that may succeed if retried. Used:
`scripts/run_locked.py` when the lock stays busy past its timeout. Reference: BSD
`sysexits.h` (1980s).

**Semantic Versioning, initial development.** `MAJOR.MINOR.PATCH`; with major `0`
anything may change. Used: tags `v0.E.T`, epic in delivery order and ticket inside it
(ADR 0004 section 6). Reference: Tom Preston-Werner, Semantic Versioning 2.0.0
(semver.org).

**Staged test pipeline.** A fast stage on every change and a full stage less often.
Used: per ticket only its new tests; the full suite at each epic's closing ticket (ADR
0004 section 6). Reference: Jez Humble and David Farley, *Continuous Delivery* (2010).

**Hardening (stabilisation) iteration.** A last iteration that fixes what the full
checks find before a release. Used: the closing ticket of each epic, with regressions
fixed as bugs and review findings as refactors. Reference: Scaled Agile Framework,
Innovation and Planning iteration.

**Compose file per environment (base plus overrides).** One base Compose file with
what every environment runs, and one small file per environment with only its
differences. Used: `backend/docker-compose.yml`, `compose.override.yml` (local),
`compose.staging.yml` (server), ADR 0004 section 7. Reference: Docker documentation,
"Use multiple Compose files".

**The Twelve-Factor App (config in the environment, dev/prod parity).** Configuration
that changes between deploys lives in the environment, and the environments stay as
alike as possible. Used: host names only in each `.env`, the same images and migrations
locally and on staging (ADR 0004 section 7). Reference: Adam Wiggins, The Twelve-Factor
App (12factor.net, 2011).

**Deployment pipeline with gated stages.** Every change goes through automated stages
(checks, tests) and only a change that passed them is deployed, the very commit that
was tested. Used: `backend/.github/workflows/deploy.yml` on push to `main` (ADR 0015).
Reference: Jez Humble and David Farley, *Continuous Delivery* (2010).

**Deployment environments with protection rules.** Secrets, the deployed version and
the approval rules of a target live in a named environment. Used: the GitHub
environment `staging` (ADR 0015). Reference: GitHub documentation, "Using environments
for deployment".

**OpenSSH forced command.** A key in `authorized_keys` pinned to one command with
`command=` and `restrict`, whatever the client asks. Used: `github_user` runs only
`/usr/local/bin/deploy-staging <sha>` (ADR 0015). Reference: OpenSSH, `sshd(8)`,
AUTHORIZED_KEYS FILE FORMAT.

**Backup before migration, restore on failed deploy.** A database dump taken right
before a deploy, restored when the deploy fails after changing the schema. Used:
`tools/deploy.sh` and `tools/restore.sh` (ADR 0015). Reference: Jez Humble and David
Farley, *Continuous Delivery* (2010), chapter 12, "Managing Data".

**Expand and contract (parallel change).** A schema change split in an additive step
and a later removal, so the previous code keeps working in between. Used: every
migration (ADR 0015 rule 8, skill `migrations`). Reference: Danilo Sato,
"ParallelChange" (martinfowler.com, 2014).

**Design patterns as named, discovered solutions.** Patterns name solutions that
practitioners kept finding independently. Reference: Gamma, Helm, Johnson and
Vlissides, *Design Patterns* (1994); Christopher Alexander, *A Pattern Language*
(1977).
