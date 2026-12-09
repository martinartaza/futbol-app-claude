---
id: "0029"
title: The Textos part has one tab per language
status: done
kind: feature
projects: [web]
created: 2026-12-08
approved: 2026-12-08
done: 2026-12-08
depends_on: ["0028"]
epic: E04
tag: v0.4.6
---

# 0029 - The Textos part has one tab per language

## Goal

An operator translates a text where it is shown: the Textos part of a catalogue entry
has a tab for every language that is not inactive, marks the tabs still to translate
and shows the fallback's text as the placeholder of an empty one.

## Scope

**In scope**

- `TextsPart` draws one tab per value `catalogueTexts` returns (bundled languages, then
  the created ones that are not inactive), each named by its name in itself.
- A tab of a created language without an override is **to translate**: its name is
  followed by a mark (a dot with the accessible name `Sin traducir`) and its editor is
  empty, with the fallback's text as placeholder.
- `Guardar` on a created language saves its override; `Restablecer` removes it, and the
  tab is to translate again.
- The backoffice's own words stay in Spanish, as every backoffice text (ADR 0007).

**Out of scope**

- The translator view (0031).

## Screens

| Screen | Floorplan | Primary action | Parts and tabs | Saving model | States | Rule exceptions |
|---|---|---|---|---|---|---|
| Backoffice, Catálogo, any entry with texts, part **Textos** | `DetailScreen` (existing entry page) | `Guardar` of the text | One editor per key, one tab per language not inactive | Explicit, one `Guardar` per text | Loading, error, refused, no permission, data, to translate | R-ACTION-1 as in 0024 |

## Data model

No change.

## API

No change (0028 gives the values).

## Acceptance criteria

- [x] AC-1: with `pt-BR` created, the Textos part shows the tabs `Español (Argentina)`,
  `English` and `Português (Brasil)`.
- [x] AC-2: a created language without an override shows the mark `Sin traducir` on
  its tab and an empty editor whose placeholder is the fallback's text.
- [x] AC-3: writing and `Guardar` on that tab calls `saveText` with its tag; the mark
  goes away.
- [x] AC-4: `Restablecer` on a translated created language calls `saveText` with
  `null`; the tab is to translate again.

## Open questions

- None.

## Implementation checklist

- [x] Web: `TextsPart` tabs from the values, mark, placeholder
- [x] Tests for every acceptance criterion
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Web: `TextsPart` asks the admin `languages` (of 0028) to name each tab in itself and
  to tell the created languages; a created language without an override has the mark
  `Sin traducir` (a dot with `role="img"`), an empty editor and its fallback's text as
  placeholder; `Restablecer` empties it again. `RichTextEditor` gained `placeholder`
  (`aria-placeholder` and a text drawn behind the empty editor).

