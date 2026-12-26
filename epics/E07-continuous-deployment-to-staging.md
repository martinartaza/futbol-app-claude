---
id: E07
title: Continuous deployment to staging
status: done
version: v0.7
origin: Developer, 2026-12-13, after closing E06
adrs: ["0015"]
requirements: ["0042", "0043"]
depends_on: [E06]
---

# E07 - Continuous deployment to staging

## What is wanted

> "Quisiera que lo próximo sea que al commitear y pushear en backend se deploye solo en
> staging, hacer los GitHub Actions necesarios y workflows."

A push of the backend repository deploys it to the staging server by itself, with no
manual `ssh` and `tools/deploy.sh`.

## Why

- Today each deploy is manual: connect to the server, run `tools/deploy.sh <ref>`, check
  the health. It is easy to forget, and staging fell behind (v0.6.2 while v0.6.7 was
  tagged).
- The mobile apps are tested against staging, so a stale staging means testing old
  behaviour.
- Closing E06 showed CI had not run since E03: wiring the deploy to CI keeps both alive.

## What is already decided

- The backend is deployed by its existing `tools/deploy.sh` on the server: checkout of
  the ref, `docker compose up -d --build` (migrations first), health check through the
  server's Traefik. The workflow only triggers it.
- GitHub Actions in the backend repository, which already has `tests.yml` and
  `checks.yml`.
- The web keeps deploying through Vercel's Git integration; Android and iOS are not
  deployed by this epic.
- Secrets (SSH key, host) live in GitHub Actions secrets or an environment, never in
  the repository.

## Decided on 2026-12-13

Recorded in ADR 0015 and built by requirement 0042.

- **Trigger**: every push to `main`; other branches and tags never deploy.
- **Tests first**: `deploy.yml` calls `checks.yml` and `tests.yml` and deploys only
  when both pass; the exact tested commit SHA is deployed.
- **Access to the server**: SSH as `github_user`, a key pinned to a forced command
  that only accepts a commit SHA and runs `tools/deploy.sh` through `sudo`.
- **Environment `staging`**: no required approval; it shows which commit is deployed.
- **Disk**: the deploy prunes no images; apart from keeping 10 dumps, disk is handled
  by hand.
- **Backup**: a dump of the database before every deploy, the newest 10 kept on the
  server; the uploaded images are not backed up (a deploy never writes them).
- **Failure**: rollback to the last healthy commit, with the dump restored when the
  migration had changed the database; the run fails. Migrations stay compatible with
  the previous commit (expand and contract).
- **Concurrency**: a new push waits for the running deploy, never cancels it.
- **Visibility**: the GitHub environment and the failed run with GitHub's mail.
- **Production**: a later epic, reusing ADR 0015 with its own environment.

## Impact on the architecture

- New workflow `deploy.yml` in `backend/.github/workflows/`, `checks.yml` and
  `tests.yml` reusable, and `tools/deploy.sh` with the healthy-commit record and
  rollback.
- Server: `github_user` with a forced-command key and `sudo` for one script only.
- ADR 0015 "Continuous deployment" (trigger, gate, access to the server, rollback,
  migrations compatible with the previous commit), so the same rules apply when
  production arrives; `docs/production-readiness.md` is updated.
- Prior art: Continuous Delivery and Continuous Deployment (Jez Humble and David Farley,
  *Continuous Delivery*, 2010); deployment pipeline with gated stages; GitHub Actions
  environments and deployment protection rules; OpenSSH forced commands
  (`sshd(8)`, `authorized_keys` `command=`).
