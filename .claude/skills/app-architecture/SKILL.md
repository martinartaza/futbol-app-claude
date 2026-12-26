---
name: app-architecture
description: Where client code goes in the three native clients (android/ Kotlin + Compose, ios/ Swift + SwiftUI, web/ Next.js + TypeScript), how they talk to the backend (Apollo, generated types, persisted operations) and who owns which state. Load ALWAYS before creating or moving files in android/, ios/ or web/, adding a screen, a GraphQL operation, a stored value or a dependency.
---

# Client architecture

Decision and reasons: `docs/adr/0004-native-clients-and-repositories.md` (stacks,
repositories) and `docs/adr/0003-client-api-graphql.md` (API). This skill is the
day-to-day rulebook for the three clients; the rules are the same, the folders differ.

## Principles (every platform)

1. **Features mirror backend modules**: `accounts`, `network`, `groups`, `matches`,
   `ratings`, `awards`, `feed`, `comparisons`, `notifications`, `app_config`. A feature
   is never named after a screen.
2. **One public entry per feature** (its navigation entry and the few types other
   features need). Another feature imports only that entry.
3. **Screens and routes are thin**: they compose feature components and call the
   feature's view model or hook. No business logic in a screen.
4. **Generic UI apart from feature UI**: the `ui` layer (buttons, cards, the radar
   chart, the "Próximamente" state) knows no feature and no GraphQL type.
5. **Thin clients**: no business rules (averages, permissions, invitation states,
   limits). The backend decides; the client renders what the API returns.
6. **The backend only through Apollo with generated types**: operations live in the
   feature that uses them, with colocated fragments per component; types and the
   persisted-operations manifest are generated from the synced `schema.graphql`; the
   client sends only the operation's id and each build's manifest is registered in the
   backend (trusted documents, ADR 0016). `RATE_LIMITED` shows one shared message and
   is never retried before `retryAfter`.
   Hand-written copies of backend types are not allowed. One exception on the web: a
   server component that must have the data before the first paint (the theme in force,
   `src/core/theme/active-theme.ts`) reads it with `fetch` from the same generated
   operation and types, with the client headers, since Apollo Client lives in the
   browser.
7. **State ownership**: business data comes from the backend; on Android and iOS it
   lives in the local database (principle 14), on the web in the Apollo cache only;
   other local state only for the UI; device storage only through the `core` preferences module; tokens only
   through `core` secure storage (Android Keystore, iOS Keychain, web per the login
   ADR).
8. **Session (ADR 0005)**: sign in once; the `core` auth module refreshes the access
   token when it expires (one refresh at a time, rotating the refresh token) and only
   shows the sign-in screen when the backend rejects the refresh. On web, tokens live
   in `HttpOnly` cookies handled by the Next.js server, never in browser storage.
9. **Every request sends platform and `versionCode`**; `UPGRADE_REQUIRED` opens the
   update screen (ADR 0003 section 5).
10. **Unfinished screens say "Próximamente"** instead of pretending.
11. **Texts only through the text layer (ADR 0011)**: every text a person reads is a
   key of `texts/base.json` read through its generated accessor, never a literal; the
   app's language is the user's choice, else the device's matched to the active
   languages, else `en`; overrides come from the `texts(language)` query, cached, and
   unknown keys are ignored. Numbers and dates are formatted by the platform for the
   app's language. The client sends the user's language at sign-in and when it changes.
12. **Boundaries are checked by tools**, never by memory (see each platform).
13. **Screens are designed by ADR 0012** (skill `interface-design`): each screen is one
   of the five floorplan components (Android `ui/screen/`, iOS `UI/Screen/`, web
   `src/components/screen/`) and has its screen sheet in the requirement.
14. **Offline reads (ADR 0014)**: on Android and iOS screens observe the local
   database through the feature repository, never the network; only repositories and
   the `core` sync engine call Apollo. Writes are mutations sent at once: without
   connection the action is disabled and the screen shows its offline state; nothing is
   queued or applied locally before the server answers, and the mutation's returned
   objects are upserted. The sync engine runs the initial paged sync after sign-in and
   the delta sync on app start, foreground, reconnection and subscription signals,
   keeping the cursor. Sign-out and deactivation wipe the database and cursor; a schema
   change rebuilds it empty. The local database stores what the API returns, nothing
   computed. The web persists no business data in the browser.

## Platform first (ADR 0012 section 7)

The platform's own components and APIs before a library or a hand-written one; a custom
control keeps role, focus and keyboard. The same concept on each client:

| Concept | Web | Android (Compose) | iOS (SwiftUI) |
|---|---|---|---|
| Screen-to-screen transition with a shared element | View Transitions | `SharedTransitionLayout`, `sharedElement` | `matchedGeometryEffect`, `navigationTransition(.zoom)` |
| Animate appearing and leaving | `@starting-style`, `transition-behavior` | `AnimatedVisibility` | `.transition()` |
| Reduced motion | `prefers-reduced-motion` | the system animation scale | `accessibilityReduceMotion` |
| Adapt to the space available | container queries | window size classes, `BoxWithConstraints` | `ViewThatFits`, size classes |
| Native controls in our colour | `accent-color`, `color-scheme` | Material 3 `ColorScheme` from the tokens | `.tint` from the tokens |
| Text that follows the system size | `rem` | `sp` | Dynamic Type |
| Tabs inside a screen | Base UI `Tabs` | `PrimaryTabRow` | segmented `Picker` |
| Add or edit a record | dialog | full-screen dialog or bottom sheet | `.sheet` |

On the web, new product UI follows the skill `modern-web-guidance` and targets Baseline
"Widely available" (newer features behind `@supports` or a feature check).

## Identity and local values (ADR 0013)

- Each client has a git-ignored `.env` and a tracked `.env.example` (this product's real
  values, no secrets). Identity, display name and backend URLs come only from there.
- Android: code under the fixed namespace `app.base`; `build.gradle.kts` reads
  `APP_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `BACKEND_URL_RELEASE`; code that needs the
  installed package uses `context.packageName`.
- iOS: `tools/env-to-xcconfig.sh` writes `Config/Local.xcconfig` from `.env`;
  `project.yml` uses `$(APP_BUNDLE_ID)` and `$(APP_DISPLAY_NAME)`.
- Web: `COMPOSE_PROJECT_NAME` names the compose project and the Traefik routers;
  `APP_ID` (the apps' shared id) and `APP_DISPLAY_NAME` keep the names of the apps'
  `.env`.
- Before adding a variable, skill `env-variables`: a value derived from an existing one
  is computed in code; the same value keeps the same name in every project.
- Tests use reserved example names (`api.example.test`), never a product name.
- `scripts/check_identity.py` fails on a product name in tracked code.

## Android (`android/`)

```text
android/app/src/main/java/app/base/
  MainActivity.kt         entry: theme, navigation host
  core/                   network (Apollo client, headers), auth (Keystore token store),
                          preferences (DataStore), database (Room), sync engine,
                          connectivity, navigation
  ui/                     generic components, theme (generated tokens)
  features/<feature>/     screens, view models, feature components, operations (.graphql)
                          <Feature>Navigation.kt: the public entry
android/app/src/main/graphql/   schema.graphql (generated, synced)
```

- UI layer and data layer of Google's app architecture guide: a screen observes a
  `ViewModel` exposing `StateFlow` UI state; the view model calls the feature's
  repository, which exposes Room `Flow`s for reads and wraps Apollo for writes; Room
  entities, DAOs and the database live in `core/database`, because Room needs every
  entity in one `@Database` and `core` imports no feature (Now in Android's
  `core:database`); each feature's synced type lives in its `data` package and joins the
  engine's set through Hilt (`@IntoSet`).
- Dependency injection with Hilt.
- Boundaries: Konsist architecture tests (a feature imports another only through its
  navigation entry; `ui` imports no feature; only `core` touches storage).

## iOS (`ios/`)

```text
ios/App/                  the app target: entry, root navigation
ios/Packages/             one local Swift package with one target per layer:
  Core/                   network (Apollo client, headers), auth (Keychain token store),
                          preferences (UserDefaults wrapper), database (SwiftData
                          container), sync engine, connectivity
  UI/                     generic components, theme (generated tokens)
  Features<Feature>/      views, view models (@Observable), operations (.graphql);
                          its public types are the entry, the rest is internal
  API/                    Apollo generated types (generated)
```

- Views observe `@Observable` view models; view models call the feature's repository,
  which reads SwiftData models and wraps Apollo for writes; a feature's `@Model` types
  live in the feature, the container in `Core`.
- Boundaries are compiler-checked: each feature target depends only on `Core`, `UI`,
  `API` and the targets it declares; internals are `internal`.

## Web (`web/`)

```text
web/src/app/              Next.js App Router routes: thin, server components by default
web/src/features/<feature>/   components, hooks, operations; index.ts is the public entry
web/src/components/ui/    shadcn and iTuc primitives, shared by app and backoffice (ADR 0010)
web/src/styles/           theme.css: shadcn names over our token roles
web/src/core/             Apollo client, auth, preferences
web/src/generated/        graphql-codegen types and tokens (generated)
web/src/app/backoffice/   backoffice routes, reached only through the secret path rewrite
web/src/backoffice/       backoffice screens per module and the iTuc admin pieces (data-list, shell)
```

- Backoffice (ADR 0007): middleware rewrites `/<BACKOFFICE_PATH>/...` to
  `src/app/backoffice/`, the internal path answers 404; its types come from
  `admin_schema.graphql`; its session cookie is held by the Next.js server.
- Public pages (invite links) are server-rendered with Open Graph metadata and hand over
  to the app through App Links and universal links.
- Boundaries: ESLint import-boundary rules (features through `index.ts` only; `ui`
  imports no feature; `app/` imports features, not their internals).

## Not without an ADR

A state-management library beyond the platform's own, a local database other than
Room and SwiftData or one on the web, a queue of pending writes, a cross-platform UI
layer, code shared between clients other than generated contracts.
