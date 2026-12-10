---
id: "0011"
title: "Configurable texts and languages: one key contract, Spanish and English in code, more languages edited in the backoffice"
status: accepted
date: 2026-11-21
supersedes: null
superseded_by: null
---

# 0011. Configurable texts and languages: one key contract, Spanish and English in code, more languages edited in the backoffice

## Context

- The developer wants no text fixed in the apps: every text the apps show must be
  editable from the backoffice (epic E04).
- The previous app was built with fixed Spanish texts; changing it later was too much
  work. Texts and languages must be built from the first screens, as themes are
  (ADR 0008).
- The product speaks Rioplatense Spanish ("Inscribite"). English comes with it; the
  next language in view is Brazilian Portuguese; at most other Western languages
  (French, German, Italian) later. All of them use the Latin script and are written
  left to right.
- Texts live in two kinds of places in the backoffice: a feature's text sits with that
  feature's settings (the WhatsApp invitation message in Football → Invitation), and a
  text of the interface belongs to the screen or component that shows it. Operators
  never look for a text in a flat list of keys; a translator does.
- Some texts are rich (bold, italic, link) and contain variables ("Faltan {count}
  jugadores"). Android and iOS cannot draw HTML well (Compose's HTML support is a small
  subset; iOS builds HTML attributed strings through WebKit, slowly and only on the main
  thread).
- Old and new app versions coexist (ADR 0003): a text or a language published today
  must not break an app built before its key existed.
- Some texts are composed by the backend (push, notifications), so it must know each
  user's language.
- Data created in the backoffice and shown in the apps (radar skills, award categories)
  is shown in the user's language too.
- Fonts are bundled in the apps (ADR 0008 section 6).

## Decision

```mermaid
flowchart LR
    C["texts/base.json: keys with es-AR and en"] -->|sync_contracts| GEN[typed text accessors and bundled values in each client and in the backend]
    BO[Backoffice: languages and overrides] --> AC[app_config]
    AC -->|texts query| APP[Client text layer]
    GEN --> APP
    APP -->|user's language| BE[Backend composes push and notifications]
    GEN --> BE
```

### 1. Languages: Western, Latin script, left to right

- A language is a BCP 47 tag. `es-AR` (the product's voice) and `en` are **bundled** in
  the apps and the backend.
- More languages are created in the backoffice from a **closed list** of Latin-script,
  left-to-right tags (`pt-BR`, `es-ES`, `fr`, `de`, `it`...). Each one has a
  **fallback**, `es-AR` or `en`, chosen when it is created: a key it does not translate
  shows the fallback's text. A regional variant is a language whose fallback is its
  base (`es-ES` over `es-AR`). One level: the fallback is always a bundled language.
- A language goes `draft` → `testers` → `active`, and may be made `inactive`; it is
  never deleted (ADR 0002). Users of an inactive language get its fallback. The
  `testers` stage starts when users can be marked testers (E06); until then a language
  goes from `draft` to `active`.
- Created languages are declared settings of `app_config` (`language:<tag>`, its
  fallback and status), so they share the store's cache, history and events.

*Why*: the closed list keeps out scripts and directions the apps are not built for, and
one level of fallback keeps clear where every text comes from.

### 2. One contract of text keys

`texts/base.json`, in the workspace next to `design-tokens/`, declares every key:

- its id, grouped by owner (`coming-soon.body`, `match.invitation.message`);
- its type: **plain** or **rich**;
- its **variables**, each with a type (text or number), and whether it is **plural**
  over one number variable;
- **where it is edited**: a catalogue entry (`catalogue:coming-soon`, ADR 0008 section
  9) or a backoffice section (`section:match.invitation`);
- its value in `es-AR` and in `en` (both forms, one and other, for a plural key).

`scripts/sync_contracts.py` generates, in each client and in the backend, a typed
accessor per key whose parameters are its variables (a missing key or a missing
variable does not compile) and the bundled values in both languages.

*Why*: one tree holds every text of every platform, as the token contract holds every
style (ADR 0008 section 1), and the compiler finds a screen that uses a key that does
not exist.

### 3. Overrides and new languages are data in `app_config`

- `app_config` stores the languages (section 1) and the **overrides**: a value of a key
  for a language. An override may change a bundled `es-AR` or `en` value, or give a
  created language its value.
- A text is one more kind of declared setting of the settings store (ADR 0007 section
  5) whose declaration comes from the contract instead of backend code, so it follows
  the store's cache, history and events.
- Before saving, the backend checks the key exists, the value has the key's type, the
  variables are exactly the key's (none lost, none unknown), a rich value uses only the
  allowed marks (section 5), and a plural key has both forms.

*Why*: texts change without code or releases, and the checks replace the review a data
change does not get.

### 4. The apps apply the user's language and its overrides at run time

- The app's language is the one the user chose for the app, or else the device's
  language matched against the active languages (RFC 4647 lookup: `pt-PT` matches
  `pt-BR` when only that one exists), or else `en`. The user chooses it in Perfil on the
  three clients (a select with "Idioma del sistema" and the active languages), kept on
  the device (`core` preferences on Android and iOS, a cookie on web) and later in the
  profile (E06). The Android per-app language setting and the iOS per-app language in
  Settings change the device language the app follows.
- The clients ask `languages` for the offered languages (the bundled ones and the
  active created ones), each named in itself.
- Clients query `texts(language)`, which returns the overrides of the language and of
  its fallback, with a version. The text layer starts with the cached overrides, or
  none, over the bundled values; applies the server's when they arrive; and re-reads
  them when the app returns to the foreground or a live signal says they changed
  (ADR 0006).
- Resolution of a key: override in the language → bundled value in the language (only
  `es-AR` and `en`) → override in its fallback → bundled value in its fallback.
- An override for a key the client does not know is ignored. *Why*: any app version
  works with any set of texts, as with unknown tokens (ADR 0008 section 5).
- A language in `testers` is offered only to testers, as a seasonal theme is.

### 5. Rich text is a structured document drawn natively

- A rich value is stored as a document of a small fixed schema in TipTap/ProseMirror
  JSON: paragraphs, text, the marks **bold**, *italic* and link (`https` addresses and
  app routes), and **variable nodes**.
- The backoffice editor is iTuc's TipTap `RichTextEditor`, limited to that schema; it
  offers the key's variables as nodes to insert, so a variable cannot be mistyped.
- Each client draws the document with its own text components: an `AnnotatedString` in
  Compose, an `AttributedString` in SwiftUI, React elements on web. A plain value is
  plain text with variable placeholders.

*Why*: the three platforms draw the same document natively, and a renderer that knows
four elements is small to test.

### 6. Variables and plurals

- Variables are filled by the accessor's parameters; numbers and dates are formatted by
  the platform for the app's language (CLDR through `Intl`, ICU and Foundation), never
  by hand.
- A plural key has the forms **one** and **other**; the platform's plural rule for the
  language picks one, and any other category it returns is drawn as other.
- Copy is written **gender-neutral** ("Te damos la bienvenida"); texts have no gender
  forms.

*Why*: Western languages need only one and other, and the platforms already know the
rule of each language.

### 7. Each text is edited where it belongs

- One backoffice part, **Textos** (`TextsPart`, with iTuc's `RichTextEditor` for a rich
  key), edits the keys of a place: one tab per active language, a mark on the tabs still
  to translate, the fallback's text as placeholder of an empty tab, the key's variables
  as chips, `Guardar` and `Restablecer` (back to the bundled value).
- It appears where the key's `where` says: on its catalogue entry (ADR 0008 section 9),
  so interface texts are edited on the screen that shows them; or in the feature's
  backoffice section, next to its other settings (ADR 0007 section 8).
- The **Languages** section lists the languages and, for each one, the **translator
  view**: every key grouped by its `where`, the reference language and the language
  being translated side by side, the share translated, and a link to the key's place.

*Why*: operators find a text where they see it, and translators get the whole language
in one place; both edit the same overrides.

### 8. Translatable data

Data created in the backoffice and shown in the apps (radar skills, award categories)
keeps its displayed name as a map from language tag to text in one JSONB column
(`{"es-AR": "Velocidad", "en": "Speed"}`), resolved with the same fallback of section
1. What users write (posts, group names) is shown as written.

*Why*: adding a language adds a key to the map, never a column or a migration.

### 9. The backend knows each user's language

`users` keeps the user's language. The client sends it at sign-in and whenever it
changes. Texts composed by the backend (push, notifications) use it, with the generated
accessors and the overrides; texts composed on the device (a message shared to other
networks) use the app's language.

*Why*: a push reaches the user in the language they read the app in.

### 10. Fonts cover the Western languages

Every bundled font family covers the Latin-1 Supplement and Latin Extended-A ranges
(ç, ã, õ, ß, é, ñ...). *Why*: a language of the closed list never needs a release.

### 11. Every UI ticket uses keys

- A ticket that adds or changes a screen adds its keys to `texts/base.json` in `es-AR`
  and `en`, with their `where`.
- Its screenshots are taken in `es-AR`, white and dark (ADR 0008 section 7). English is
  not screenshotted per ticket.

*Why*: the lint rules of section 12 find a literal text that is not a key, and the
screenshots in the product's language find the layout problems.

### 12. How it is enforced

- Generated text accessors and values in each client and in the backend with
  `"edit": "deny"` in `workflow.json`.
- A check in `sync_contracts.py`: `texts/base.json` is valid; every key has its `es-AR`
  and `en` values, its `where`, and the same variables in both; plural keys have both
  forms; rich values follow the schema of section 5 (and plain values are one paragraph
  without marks); bundled fonts cover the ranges of section 10.
- Lint rules against literal texts in the interface: Android Lint `HardcodedText` and
  the detekt rule `NoLiteralText`; the SwiftSyntax rule `no-literal-text` in
  `ios/LintRules`; the ESLint rule `local/no-literal-text` on web.
- Backend tests: an override with an unknown key, a wrong type, lost or unknown
  variables, a mark outside the schema or a missing plural form is rejected; a language
  outside the closed list is rejected; resolution follows section 4.
- Screenshot tests per catalogue entry in `es-AR` white and dark.
- `architecture-reviewer`: a literal text in a screen; a key without `es-AR` or `en`; a
  number or date formatted by hand; a translatable data name outside its JSONB map; a
  backend-composed text not using the user's language.

## Consequences

Good:

- Every text is editable and every screen translatable from the first screen, with no
  later rewrite.
- A new Western language goes live from the backoffice, tested first, without releases.
- Operators edit texts where they see them; translators have their own view.
- Old app versions keep working with new keys and languages.

Bad:

- Every UI ticket costs more: keys in two languages and their `where`.
- Copy must be written gender-neutral, which sometimes reads less natural.
- Rich text is limited to bold, italic and link.
- Writing a key is slower than writing a literal, and a typo in a key name is a
  compile error to fix.
- Store listings (descriptions, screenshots) are translated by hand in each store's
  console.

## Alternatives considered

- **Texts fixed in each platform's resource files** (`strings.xml`, String Catalogs,
  JSON on web): the platforms' standard, but every change needs a release, and three
  files drift apart.
- **One flat list of keys as the operator's only editor**: the translator's tool, but
  an operator cannot tell where a key appears.
- **Rich text stored as HTML or Markdown**: easy on web, but drawn badly or with a
  parser per platform on Android and iOS, and variables become free text.
- **Every script and direction**: right-to-left layouts and other alphabets' fonts in
  every ticket, for markets the product does not aim at.
- **Fallback chains of any length**: hard to tell where a text comes from.
- **Gender forms in texts**: needs the user's gender, which the product does not ask.
- **Screenshots per ticket in every bundled language**: twelve checks per ticket.
- **A pseudo-locale pass per ticket** (texts longer and with accents): one more set of
  screenshots per ticket.
- **One column per language for translatable data**: a migration for every new
  language.

## References

- IETF BCP 47, language tags; RFC 4647, matching of language tags (lookup).
- Unicode CLDR: plural rules and number and date formats per language.
- ICU MessageFormat: variables and plurals in messages.
- Android resource and locale fallback; Android per-app language preferences (Android
  13); Apple, per-app language settings and String Catalogs.
- Lokalise and Crowdin over-the-air translations: texts updated without a release.
- Phrase and Lokalise in-context editors; Shopify section settings and "Translate &
  Adapt": texts edited where they appear, and side-by-side translation.
- ProseMirror document model (TipTap); Sanity Portable Text; Contentful Rich Text:
  rich text as a structured document drawn per platform.
- Martin Fowler, "TolerantReader" (bliki, 2011): unknown keys ignored by old apps.
- W3C Internationalization, "Language negotiation" and language names in their own
  language: the web's language selector (requirement 0026).
- Translatable fields in a JSON map: spatie/laravel-translatable;
  django-modeltranslation (one column per language) as the other kind.
