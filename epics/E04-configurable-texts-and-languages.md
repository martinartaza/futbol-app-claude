---
id: E04
title: Configurable texts and languages
status: done
version: v0.4
origin: Epics review, 2026-11-21
adrs: ["0007", "0008", "0011"]
requirements: ["0024", "0025", "0026", "0027", "0028", "0029", "0030", "0031", "0032"]
depends_on: [E02, E03]
---

# E04 - Configurable texts and languages

## What is wanted

No text fixed in the apps: every text the apps show is a key with a default value in
Spanish and English, editable from the backoffice on the catalogue entry of the
component that shows it, in the language of the app. The user may choose the app's
language.

"De la misma manera que tenemos theme editable, debemos hacer el cambio de que la
aplicación pueda migrarse a otros idiomas de manera fácil."

"Es simplemente que cada componente que contiene texto se pueda poner el texto
configurable y este dependa del idioma." (2026-12-08)

## Why

The previous app was built with fixed Spanish texts and changing it later was too much
work. Built from the first screens, every text is editable and translatable by
construction, as every component is themable.

## What is already decided

- ADR 0011: one contract of text keys, each with its type (plain or rich), its allowed
  variables and its default value in `es-AR` and `en`, generated into the three
  clients and the backend; overrides stored in `app_config` and applied at run time.
- **Languages**: `es-AR` (Rioplatense, the product's voice) and `en`, bundled. More
  languages from a closed list of Latin-script, left-to-right tags are created in the
  backoffice section Idiomas, each with a fallback (`es-AR` or `en`) for the keys it
  does not translate, `draft` → `active`, and `inactive`, never deleted (ADR 0011
  sections 1 and 4). Testers first arrives with testers (E05).
- The apps follow the device language matched against the offered languages, and the
  user may choose any offered language from Perfil on the three clients, or go back to
  the system language (2026-12-08).
- The Textos part has one tab per language, marks the ones still to translate and
  shows the fallback's text as placeholder; the translator view lists every text of a
  language in one place, next to a reference language.
- The bundled fonts cover Latin-1 Supplement and Latin Extended-A, checked by
  `sync_contracts.py`.
- **Where a text is edited**: a text of the interface is edited on its entry of the
  component catalogue (ADR 0008 section 9), in the Textos part with one tab per
  language. A feature's text is a declared setting of its backoffice section, from the
  epic that brings the feature.
- Rich texts are stored as structured documents (the editor is iTuc's TipTap
  `RichTextEditor`) and drawn natively on each platform with bold, italic and link only;
  variables are nodes of the document, offered by the editor from the key's allowed
  variables.
- Copy is gender-neutral. Plurals (one and other) arrive with the first text that
  counts something.
- **Tickets**:
  1. 0024, the tracer bullet: the "Próximamente" text of `ComingSoon` is the first key,
     rich, with the variables `{screen}` and `{app.version}`.
  2. Every text of the three apps becomes a key, edited on its catalogue entry; a lint
     rule refuses literal texts in the interface.
  3. The user chooses the app's language.
  4. 0027, the first closing ticket.
  5. 0028, languages created from the backoffice (Idiomas).
  6. 0029, the Textos part with one tab per language.
  7. 0030, the apps follow the system language and the user may choose any active
     language from Perfil.
  8. 0031, the translator view.
  9. 0032, the closing ticket.
- Every UI ticket checks Spanish in white and dark.
- Done in a row: the developer tests the whole epic at the end (2026-12-08). The
  former epic "More languages" joined this one on 2026-12-08.

## Open questions

- None.

## Impact on the architecture

ADR 0011; ADR 0007 (texts as declared settings); ADR 0008 section 9 (texts edited on
the catalogue); `texts/base.json` and `scripts/texts.py`; the text layer of the three
clients; module `app_config` stores the overrides.
