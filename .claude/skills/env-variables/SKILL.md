---
name: env-variables
description: Before proposing or adding any variable to a project's .env or .env.example (backend, android, ios, web), or asking the user to set one. Reuse what the project already holds - a value derived from another variable (a host plus a fixed path, the same id under another name) is computed in code, never a new variable. Applies to requirements' Configuration tables too.
---

# Environment variables: one source per value

Decision: ADR 0013 (one `.env` per code project, tracked `.env.example` with this
product's real values). This skill keeps each project's `.env` free of repeated values.

## Before proposing a variable

1. **Read the variable names the project already has**: its `.env.example`, and the
   names (never the values) of its `.env`. Never read `secrets/`.
2. **Derived values are computed in code.** If the value is another variable plus a
   fixed part (`https://` + `WEB_HOST`, the first origin of `WEB_ORIGINS` + `/i/`,
   `BACKEND_HOST` + `/graphql`), or the same value under another name (the Android
   `APP_ID` and the iOS bundle id), read the existing variable and build it in code.
3. **Routes and fixed suffixes live in code** (`/i/`, `/graphql`, `/sign-in/done`):
   they do not change per environment.
4. **A new variable only for an independent value**: a secret (its own per purpose, so
   one leaked key exposes nothing else), another host, or a value this project does not
   hold yet.
5. **Say what was checked.** The proposal names the existing variables looked at and
   why none of them gives the value.

## Across projects

Each code project deploys apart (the server, Vercel, the Android and iOS builds), so a
value needed by two projects is written in both `.env` files with the **same name**
(`APP_ID`, `APP_DISPLAY_NAME`). Inside one project a value is written once.

## Names

- Same value, same name in every project.
- A host is `<WHAT>_HOST` (no scheme); a full URL is `<WHAT>_URL`; a list of origins is
  `<WHAT>_ORIGINS`.
- The `.env.example` comment says what the value is, where it comes from and what uses
  it.
