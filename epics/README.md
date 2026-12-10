# Epics

An epic is a large product theme that is **not yet** a buildable requirement: it has open
questions, crosses several modules, and will be split into several requirements (and
sometimes an ADR).

| Kind of document | Says | Lives in |
|---|---|---|
| Epic | what the product needs, why, and what is still open | `epics/` |
| ADR | how something is built, across features | `docs/adr/` |
| Requirement | one buildable piece, with acceptance criteria and tests | `requirements/` |

```mermaid
flowchart LR
    M[Idea or meeting] --> E[Epic: idea, open questions]
    E -->|a part is decided| R[Requirement NNNN]
    E -->|it changes how things are built| A[ADR NNNN]
    R --> D[Done]
```

## Rules

- Before proposing a requirement or an ADR, read the related epics.
- Every requirement born from an epic lists it in its front matter (`epic: E03`) and the
  epic lists the requirement under *Requirements*.
- Epics are written in English; the developer's or users' own words may be quoted in
  Spanish.
- Status: `idea` → `defining` → `in progress` → `done` (or `dropped`).
- Ids are fixed (`E01`, `E02`...); the index rows are kept in delivery order.
- **Delivery and version** (ADR 0004 section 6): when an epic moves to `in progress` it
  gets its `version` `v0.E`, E being its delivery order (the first epic delivered is
  `v0.1`). Its tickets (requirements, bugs, direct changes) are tagged `v0.E.T` in
  order. One epic is in progress at a time.
- **Closing ticket**: when every other ticket is finished, the skill `close-epic` writes
  the last requirement of the epic (`kind: epic-close`). It runs the full suite of every
  project and the `architecture-reviewer` on the epic's whole diff, and fixes what they
  find. The epic is `done` when its closing ticket is tagged.

## File shape

From [`_template.md`](_template.md): front matter (`id`, `title`, `status`, `version`,
`origin`, `adrs`, `requirements`, `depends_on`), then *What is wanted*, *Why*, *What is already
decided*, *Open questions*, *Impact on the architecture*.

## Index

Every epic is delivered on Android, iOS (Simulator until the paid Apple account) and
web, every screen in every dynamic theme (E03) and with configurable texts in Spanish and
English (E04); every epic after E02 adds its backoffice section. The first store
release comes after E08, before notifications.

| Id | Epic | Status | Origin |
|---|---|---|---|
| [E01](E01-skeleton.md) | Skeleton of the four projects | done (`v0.1`) | Bootstrap |
| [E02](E02-backoffice.md) | Backoffice and app configuration | done (`v0.2`) | Bootstrap |
| [E03](E03-dynamic-themes.md) | Dynamic themes | done (`v0.3`) | Bootstrap |
| [E04](E04-configurable-texts-and-languages.md) | Configurable texts and languages | done (`v0.4`) | Developer's plan |
| [E05](E05-base-framework.md) | Base framework | defining (`v0.5`) | Developer's plan |
| [E06](E06-accounts-and-profile.md) | Accounts, social login and profile | defining | Bootstrap |
| [E07](E07-contacts-network.md) | Contacts network | idea | Previous app |
| [E08](E08-player-radar.md) | Player radar | idea | Previous app |
| | **First store release, `1.1.0`** (ADR 0004 section 6) | | |
| [E09](E09-notifications-and-live-updates.md) | Notifications and live updates | idea | Previous app |
| [E10](E10-groups.md) | Groups | idea | Previous app |
| [E11](E11-weekly-match.md) | Weekly match | idea | Previous app |
| [E12](E12-feed.md) | Feed | idea | Previous app |
| [E13](E13-awards.md) | Awards | idea | Previous app |
| [E14](E14-announcements.md) | Announcements | idea | Previous app |
| [E15](E15-pitches-and-tournaments.md) | Pitches and tournaments | idea | Developer's plan |
| [E16](E16-professional-football.md) | Professional football | idea | Previous app, to reinvent |

## Dependencies

```mermaid
flowchart TD
    E01[E01 Skeleton] --> E02[E02 Backoffice]
    E02 --> E03[E03 Dynamic themes]
    E03 --> E04[E04 Configurable texts and languages]
    E04 --> E05[E05 Base framework]
    E05 --> E06[E06 Accounts and profile]
    E06 --> E07[E07 Contacts network]
    E07 --> E08[E08 Player radar]
    E06 --> E08
    E07 --> E09[E09 Notifications and live updates]
    E08 --> E10[E10 Groups]
    E09 --> E10
    E10 --> E11[E11 Weekly match]
    E11 --> E12[E12 Feed]
    E09 --> E12
    E10 --> E13[E13 Awards]
    E03 --> E14[E14 Announcements]
    E11 --> E15[E15 Pitches and tournaments]
    E08 --> E16[E16 Professional football]
    E08 --> R((First store release 1.1.0))
```
