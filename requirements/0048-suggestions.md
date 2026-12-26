---
id: "0048"
title: Suggestions (people you may know)
status: done
kind: feature
projects: [backend, android, ios, web]
created: 2026-12-24
approved: 2026-12-24
done: 2026-12-25
depends_on: ["0044", "0045"]
epic: E08
tag: v0.8.6
---

# 0048 - Suggestions (people you may know)

## Goal

A player finds the people they probably know without typing aliases: the app suggests
them, each with the reason ("contacto de Juan y Pedro"), and one tap sends the
invitation. Every later epic (groups, matches, tournaments, pitches) adds its own reason
to the same list.

## Scope

**In scope**

- A suggestion signals table in `network` with one source in this ticket: contacts in
  common (triadic closure), kept by a consumer of the contact events.
- The score (weighted sum of the signals, minimum score), the daily batch (at most 5
  visible, at most 15 new per day), dismissals (hidden for a period, never again after a
  number of dismissals) and the rotation of ignored suggestions.
- The exclusions: contacts, pending invitations either way, blocked users either way,
  dismissed users inside their period, users who switched off "Aparecer en
  sugerencias", deleted accounts.
- Client API: `suggestions`, `dismissSuggestion`, `appearInSuggestions` and
  `setAppearInSuggestions`; Invitar from a suggestion uses `inviteContact` of 0044.
- Screens in the three apps: the Sugerencias row heading Contactos, the Sugerencias
  screen, the suggestions in Invitar while its field is empty, and the switch "Aparecer
  en sugerencias" in Perfil.
- Backoffice: the settings in a tab of their own, "Sugerencias", in Configuración, and
  the tab Sugerencias in Usuario (read only, with the reasons and the score).

**Out of scope**

- The other sources of the epic: played together (E11, E12), same tournament and same
  pitch (E16). Each is one more consumer writing signals of its own kind.
- Suggestions of public profiles to follow (E19).
- Push or inbox notifications about suggestions (E10).
- Suggestions in the local database of the phones: they are read online (ADR 0014 keeps
  the user's data offline; suggestions change daily and acting on them needs a
  connection).

## Behaviour

### Signals

A signal says that one user may know another, of which kind, through what and since
when. Rows are directed: the consumer writes both directions.

```mermaid
sequenceDiagram
    participant S as NetworkService
    participant O as Outbox
    participant C as Suggestions consumer
    participant T as suggestion_signals
    S->>O: network.contact_accepted (A, B)
    O->>C: deliver
    C->>T: for each contact X of B (X not A) add A to X and X to A, via B
    C->>T: for each contact Y of A (Y not B) add B to Y and Y to B, via A
    S->>O: network.contact_removed or contact_blocked (A, B)
    O->>C: deliver
    C->>T: delete the signals via A that involve B and via B that involve A
```

- Kind `common_contact`, `via_id` the contact in common. A second contact in common
  adds a second row, so the score grows with each one.
- Ending the contact (removed, blocked) deletes the signals it produced; accepting it
  again writes them again. Signals are derived data and are deleted, unlike relations
  (ADR 0002 keeps relations).
- A deleted account deletes every signal where it is the user, the candidate or the
  via (the existing `network.account_deleted` consumer).
- The consumer is idempotent: the unique key `(user_id, candidate_id, kind, via_id)`
  makes a repeated delivery a no-op.

### Score and the daily batch

```mermaid
flowchart TD
    R[suggestions asked] --> D{batch of today exists?}
    D -- yes --> V[visible: shown suggestions of today and earlier, not acted]
    D -- no --> X[expire shown suggestions older than dismiss_days]
    X --> V
    V --> F{fewer than visible_max and new today below new_per_day?}
    F -- yes --> P[take the best candidates by score, above min_score, not excluded]
    P --> V2[store them as shown with today's date]
    F -- no --> A[answer the visible ones]
    V2 --> A
```

- Score = sum over the candidate's signals of the weight of its kind
  (`common_contact_weight`, default 10). A candidate needs `min_score` (default 10, so
  one contact in common is enough).
- The batch is filled when the user asks for suggestions: up to `visible_max` (default
  5) shown at once, at most `new_per_day` (default 15) new rows per UTC day. Invitar or
  Descartar frees a slot, filled at the next read while the daily count allows it.
- Shown suggestions keep their order (score, then the oldest signal) until acted on,
  so the list is stable during the day.
- An ignored suggestion (shown, not acted on) expires after `dismiss_days` (default
  60): it leaves the list and the candidate stays out for another `dismiss_days`, like
  a dismissal that does not count towards `max_dismissals`.
- Excluded when filling and when answering: contacts (`active`), invitations either way
  (`pending`), blocks either way, the user themself, candidates with a dismissal or an
  expiry inside its period, candidates dismissed `max_dismissals` (default 3) times,
  candidates who switched off "Aparecer en sugerencias", deleted accounts. A shown row
  that became excluded is answered as nothing and closed as `stale`.

### Actions

- **Invitar** calls `inviteContact` (0044, with its quota and rules); the suggestion
  closes as `invited` when the invitation is created.
- **Descartar** closes it as `dismissed`; the candidate is hidden for `dismiss_days`
  and, after `max_dismissals` dismissals, never suggested again (still found by
  search).
- **Aparecer en sugerencias** (Perfil, on by default) off: the user is never a
  candidate for anyone; their own suggestions still show. Its text says that contacts
  see whom one knows.

### Reasons

Each suggestion carries its reasons grouped by kind, read when answering: for
`common_contact` the number and the names of up to two contacts in common, ordered by
name: "Contacto de Juan", "Contacto de Juan y Pedro", "Contacto de Juan, Pedro y 3
más". Only contacts of the viewer are named (they are, by construction).

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Contactos (existing) | `ListScreen` | `Invitar` (existing) | One list: the Sugerencias row first, then the contacts | Immediate | existing; the row is hidden while there are no suggestions, loading, offline or when the read fails | R-SCREEN-2: the Sugerencias row heads the list, as the Solicitudes row of 0044 |
| Sugerencias | `ListScreen` | None (one action per row) | One list: suggestions | Immediate (Descartar with `Deshacer`) | Loading, empty, error, offline, data | None |
| Invitar (existing) | Dialog (web), sheet (phones) | None | With the field empty, the suggestions list under the hint | Immediate | existing, plus the suggestions loading (no spinner), none or a failed read (only the hint), offline | None |
| Perfil (existing) | the existing section | None | Gains the switch "Aparecer en sugerencias" | Immediate | Saving, error (switch back), offline (disabled) | None |
| Usuario (backoffice, existing) | `DetailScreen` | None | Gains the tab Sugerencias (one list) | None | Loading, empty, error, no permission | None |
| Sugerencias (backoffice settings, new tab of Configuración) | `FormScreen` | `Guardar` | One form: the suggestion settings | Explicit | Loading, error, field errors, no permission | None |

- **Sugerencias row** in Contactos: "Sugerencias" with the number shown and the avatars
  of the first two; opens Sugerencias (`/network/suggestions` on the web).
- **Sugerencias**: rows with avatar, name, `@alias` and the reasons line; **Invitar** on
  each row and **Descartar** (an icon button with its accessible name); a row opens
  Persona. Invitar shows the snackbar of 0044 "Le enviamos la solicitud a @{alias}.";
  Descartar removes the row with **Deshacer** for 5 seconds (R-ACTION-2, the dismissal
  is sent when the snackbar closes). Empty: "No tenemos sugerencias por ahora. Cuando
  sumes contactos vamos a sugerirte gente que quizás conozcas." Error: "No pudimos
  cargar las sugerencias." with **Reintentar**. Offline (phones): the offline banner
  and "Conectate para ver sugerencias."
- **Invitar** with the field empty: the hint, then the heading "Sugerencias" and the
  same rows (avatar, name, alias, reasons, **Invitar**), without Descartar; typing
  replaces them with the search results.
- **Perfil**: the switch "Aparecer en sugerencias" with the help text "Si lo apagás, no
  te sugerimos a otras personas. Tus contactos ven a quién conocés." Saved on change;
  an error shows "No pudimos guardar el cambio." and the switch returns.
- **Usuario → Sugerencias** (backoffice, permission `USERS`): the suggestions of the
  last 30 days: candidate (name, alias), date, score, reasons, state (`Visible`,
  `Invitado`, `Descartado`, `Vencido`, `Sin efecto`).
- **Configuración → Sugerencias**: the six settings of Configuration with their help
  texts, after the tab Red de contactos (one form per tab, R-SCREEN-1).

New text keys in `texts/base.json` (ADR 0011), `es-AR` and `en`, gender-neutral, for
every label, message and error above. Every new state in white and dark with screenshot
tests (ADR 0008 section 7); the suggestion row and the Sugerencias row have catalogue
entries.

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `suggestion_signals` | `id` | uuid | primary key |
| | `user_id` | uuid | FK `users`, who gets the suggestion |
| | `candidate_id` | uuid | FK `users`, who is suggested |
| | `kind` | enum `suggestion_signal_kind` | `common_contact` (later kinds added by their epics) |
| | `via_id` | uuid | what produced it: for `common_contact` the contact in common (a user) |
| | `occurred_at` | timestamptz | when the signal started |
| | | | unique `(user_id, candidate_id, kind, via_id)`; index `(user_id)`, `(via_id)` |
| `suggestions` | `id` | uuid | primary key |
| | `user_id` | uuid | FK `users` |
| | `candidate_id` | uuid | FK `users` |
| | `day` | date | the UTC day it was shown |
| | `score` | integer | the score when shown |
| | `status` | enum `suggestion_status` | `shown`, `invited`, `dismissed`, `expired`, `stale` |
| | `created_at` | timestamptz | |
| | `closed_at` | timestamptz | null while `shown` |
| | | | partial unique `(user_id, candidate_id)` where `status = 'shown'`; index `(user_id, day)` |
| `suggestion_preferences` | `user_id` | uuid | primary key, FK `users` |
| | `appear` | boolean | default true; no row means true |
| | `updated_at` | timestamptz | |

## API

| Kind | Name | Auth | Input | Output |
|---|---|---|---|---|
| Query | `suggestions` | user | `first: Int!` (at least 1, else `PAGE_TOO_SMALL`; bounded above by the page size limit of ADR 0016; the answer holds at most `visible_max`) | `[Suggestion!]!`: `id`, `person: Person!` (0044), `reasons: [SuggestionReason!]!` (`kind`, `count`, `names: [String!]!`) |
| Mutation | `dismissSuggestion` | user | `id: ID!` | `DismissSuggestionResult`: `SuggestionDismissed` or `SuggestionNotFound` |
| Query | `appearInSuggestions` | user | none | `Boolean!` |
| Mutation | `setAppearInSuggestions` | user | `appear: Boolean!` | `Boolean!` |
| Admin field | `AdminUser.suggestions` | operator, `USERS` | `query: ListQuery` | `AdminSuggestionPage` (`items`, `page`, `pages`, `total`): candidate, day, score, reasons, status, as `AdminUser.contacts` |
| Admin query | `suggestionSettings` | operator, `SETTINGS` | none | `SuggestionSettings` |
| Admin mutation | `saveSuggestionSettings` | operator, `SETTINGS` | `SuggestionSettingsInput` | `SuggestionSettings` or `SettingsInvalid` |

- `inviteContact` (0044) closes the shown suggestion of that candidate as `invited`.
- The operations are registered for the three clients (trusted documents, ADR 0016)
  and stay within the shape limits.

## Where the rule lives

- Module `network` owns signals, suggestions and preferences. The signals of contacts
  in common are kept by one consumer `network.suggestion_signals` in
  `modules/network/consumers.py`, calling `SuggestionsService.contact_started(a, b)` and
  `SuggestionsService.contact_ended(a, b)`; each later epic adds a consumer for its own
  events calling `SuggestionsService.add_signal(...)` and `remove_signals(...)`.
- `NetworkService.invite` closes the shown suggestion through
  `SuggestionsService.invited(user, candidate)`, called from that one place.
- The deletion of an account removes signals, suggestions and preferences from the
  existing `network.account_deleted` consumer.

## Configuration

Backoffice settings in `app_config` (ADR 0007), shown in the tab "Sugerencias" of
Configuración, no `.env` variables:

| Setting | Default | Meaning |
|---|---|---|
| `network.suggestion_common_contact_weight` | 10 | Weight of one contact in common |
| `network.suggestion_min_score` | 10 | Minimum score to be suggested |
| `network.suggestion_visible_max` | 5 | Suggestions shown at once |
| `network.suggestion_new_per_day` | 15 | New suggestions per UTC day |
| `network.suggestion_dismiss_days` | 60 | Days a dismissed or expired candidate stays out, and days a suggestion stays shown |
| `network.suggestion_max_dismissals` | 3 | Dismissals after which a candidate is never suggested again |

## Acceptance criteria

- [ ] AC-1: when A and B become contacts, the consumer writes a `common_contact` signal
  via B between A and each other contact of B, and via A between B and each other
  contact of A, both directions; a repeated delivery writes nothing new.
- [ ] AC-2: when the contact ends (removed or blocked), the signals via A involving B
  and via B involving A are deleted; a deleted account deletes every signal it appears
  in.
- [ ] AC-3: the score is the sum of the signal weights; a candidate under `min_score` is
  not suggested; with two contacts in common the score is twice the weight.
- [ ] AC-4: `suggestions` never answers contacts, pending invitations either way,
  blocks either way, the user themself, deleted accounts, or users with "Aparecer en
  sugerencias" off; a shown row that became excluded is closed as `stale`.
- [ ] AC-5: the batch shows at most `visible_max`, stores at most `new_per_day` new rows
  per UTC day, keeps its order between reads, and refills a freed slot while the daily
  count allows it.
- [ ] AC-6: `dismissSuggestion` hides the candidate for `dismiss_days`; after that the
  candidate may return if the score still reaches `min_score`; after `max_dismissals`
  dismissals the candidate never returns but is still found by `searchPeople`.
- [ ] AC-7: a suggestion shown for `dismiss_days` without action expires and its
  candidate stays out for another `dismiss_days`, not counted as a dismissal.
- [ ] AC-8: inviting a suggested candidate through `inviteContact` closes the
  suggestion as `invited`.
- [ ] AC-9: each suggestion carries its reasons: count and up to two names of the
  contacts in common, ordered by name.
- [ ] AC-10: `setAppearInSuggestions(false)` removes the user from everyone's
  suggestions and keeps their own; `appearInSuggestions` answers true for a user
  without a row.
- [ ] AC-11: the admin `AdminUser.suggestions` lists a user's suggestions with score,
  reasons and status, only with the permission `USERS`; the six settings are read and
  saved through `suggestionSettings` and `saveSuggestionSettings` with their validation
  (positive integers, `OUT_OF_RANGE` otherwise), and change the suggestions.
- [ ] AC-12: the web shows the Sugerencias row heading Contactos only when there are
  suggestions, the Sugerencias page with each state, Invitar and Descartar with
  Deshacer, the suggestions in Invitar with the field empty, and the Perfil switch.
- [ ] AC-13: Android and iOS show the same screens and states, read online, with the
  offline states of Screens, and their screenshot tests in white and dark.

## Open questions

- None left from the agreement of 2026-12-24.

## Implementation checklist

Web phase (ADR 0004 section 6):

- [x] Backend: models, `SuggestionsService`, consumer, client and admin API, settings
- [x] Migration generated with autogenerate and applied
- [x] Web: Sugerencias row and page, Invitar suggestions, Perfil switch, backoffice tabs
  (Usuario → Sugerencias, Configuración → Sugerencias)
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green
- [x] Approved by the developer on the web (2026-12-25)

Mobile phase:

- [x] Android
- [x] iOS
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint and the requirement's tests green

## Implementation notes

- The `suggestions` query writes (it closes stale rows and stores the day's batch in the
  request's transaction): an approved exception of the backend's transaction rule,
  written in the skill `backend-architecture` (closing ticket 0049, F-20).

Web phase:

- Backend: `network` gains `SuggestionSignal`, `Suggestion` and `SuggestionPreference`
  (models), `SuggestionsRepository`, `SuggestionsService` (built inside
  `NetworkService`, which calls `invited` when an invitation is sent), the consumer
  `network.suggestion_signals` (`contact.accepted`, `contact.removed`,
  `contact.blocked`) and the client and admin API; `app_config` declares the six
  `network.suggestion_*` settings with `suggestionSettings` and
  `saveSuggestionSettings`. The backoffice list of a user's suggestions covers the
  last 30 days.
- `suggestions(first)`: below 1 answers `PAGE_TOO_SMALL` (new error code); above, the
  page size limit of ADR 0016; the answer holds at most `visible_max` (the approved
  tests ask `first: 5` with `visibleMax: 2`).
- Web: `SuggestionsScreen` (`/network/suggestions`), `SuggestionRow` (with Descartar on
  the screen, without it in Invitar), `SuggestionsRow` heading Contactos,
  `SuggestionsSwitch` in Perfil; the backoffice settings forms share
  `NumberSettingsForm` (Actualizaciones en vivo moved onto it); `Avatar` never shrinks
  in a row, and Invitar draws one shrinking column.
- Texts: 15 keys `suggestions.*`, `invite.suggestions` and
  `profile.appear-in-suggestions*`.
- Catalogue: `SuggestionsScreen` and `SuggestionRow` entries; sample suggestions in
  `WithNetwork`.

Mobile phase:

- Android (`app.base.features.network`): `Suggestions.graphql`, `SuggestionsRepository`
  (`SUGGESTIONS_FIRST = 5`, read online only), `ApolloSuggestionsApi`,
  `SuggestionsViewModel` (one read shared by Contactos, Invitar and Sugerencias;
  Descartar sends after `UNDO_MS` unless Deshacer), `AppearViewModel`,
  `SuggestionRow`, `SuggestionsRow`, `SuggestionsScreen`, `SuggestionsSwitch`;
  `ContactsScreen` and `InviteSheet` take the suggestions; `ProfileScreen` takes an
  `extra` slot under the account for the switch. `NetworkRepository.invite` gains an
  `answered` callback called before the local write (the `InviteLinkRepository.join`
  pattern), so the row leaves at once; the offline state of Sugerencias is a failed
  read with no connection, combined in the navigation (`withConnection`).
- iOS (`FeaturesNetwork`): `Suggestions.graphql`, `SuggestionsRepository` and
  `SuggestionsAPI` (`@MainActor`, as `InviteLinkAPI`), `ApolloSuggestionsAPI`,
  `SuggestionsViewModel`, `AppearViewModel`, `SuggestionRow`, `SuggestionsScreen`,
  `SuggestionsSwitch`, `SuggestionsRowView`; `NetworkDestination` takes the
  suggestions view model (page `.suggestions`, `SuggestionNoticeBar`);
  `ProfileDestination` and `ProfileScreen` take an `extra` view for
  `SuggestionsSwitchDestination`; `NetworkNotice` gains a public initializer.
- Tests changed with the developer's permission: the Android fake renamed to
  `FakeInviteOnlyNetworkApi`, the Android invite test waits for the local write, and
  the iOS catalogue test lists `SuggestionRow` and `SuggestionsScreen`.
