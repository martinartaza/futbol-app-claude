---
id: "0015"
title: "Continuous deployment: a push to main deploys the tested commit through a forced SSH command, with backup and rollback"
status: accepted
date: 2026-12-13
supersedes: null
superseded_by: null
---

# 0015. Continuous deployment: a push to main deploys the tested commit through a forced SSH command, with backup and rollback

## Context

- The backend runs on the developer's Hetzner server as staging (requirement 0008):
  a clone of the backend repository on the server, deployed by hand with
  `tools/deploy.sh <ref>` (checkout, `docker compose up -d --build`, migrations first
  through the one-shot `migrate` service, then `/health` through the server's own
  Traefik).
- Manual deploys fall behind: staging was still on a 0040 branch commit while `v0.6.7`
  was tagged. The Android and iOS builds talk to staging, so a stale staging means
  testing old behaviour.
- The backend repository has two GitHub Actions workflows: `checks.yml` (ruff, mypy,
  import-linter, schema and breaking-change check, on every push) and `tests.yml` (the
  full suite against a PostgreSQL service, run by hand).
- The server hosts other projects of the developer. It already has a user
  `github_user` whose only SSH key is pinned to one command, from an earlier project:
  the shape this ADR keeps.
- Production does not exist yet. It will be a later epic and must reuse these rules.
- Host names are not fixed (CLAUDE.md, ADR 0013): they live in the environment, never
  in tracked files.

## Decision

### 1. A push to `main` deploys; nothing else does

Every push to `main` of the backend repository starts the workflow
`.github/workflows/deploy.yml`; pushes to other branches and tags never deploy. Why:
staging must always show what `main` holds, and the `v0.E.T` tag stays a marker of the
end of a ticket, not a deploy switch.

### 2. The deploy waits for the checks and the full suite

`deploy.yml` calls `checks.yml` and `tests.yml` as reusable workflows
(`on: workflow_call`) and its `deploy` job runs only when both pass (`needs:`).
`checks.yml` keeps running on pushes to other branches and skips `main`, where
`deploy.yml` already runs it. Why: a commit that fails a check or a test never reaches
the server.

```mermaid
flowchart LR
    P[push to main] --> C[checks]
    P --> T[tests, full suite]
    C --> D[deploy job, environment staging]
    T --> D
    D -->|ssh, the commit SHA| S[forced command on the server]
    S --> B[database dump]
    B --> R[tools/deploy.sh SHA]
    R -->|health 200| OK[deployment succeeded]
    R -->|any failure| RB[restore the dump if migrated, redeploy the last healthy SHA, job fails]
```

### 3. The exact commit that was tested is deployed

The deploy job sends `github.sha` and the server deploys that commit, never "whatever
`main` points to now". Why: a later push between the tests and the deploy cannot slip
in untested code.

### 4. GitHub reaches the server through SSH with a forced command

- The workflow connects as `github_user` with a key used for nothing else. In the
  server's `authorized_keys` that key has
  `command="sudo -n /usr/local/bin/deploy-staging \"$SSH_ORIGINAL_COMMAND\""` and
  `restrict` (no terminal, no forwarding). Whatever the client asks, the server runs
  only that command.
- `/usr/local/bin/deploy-staging` is owned by root and not writable by `github_user`.
  It accepts exactly one argument shaped as a full 40-character commit SHA and refuses
  anything else; then it runs the clone's `tools/deploy.sh <sha>`. The clone's
  directory comes from the root-owned file `/etc/deploy-staging.conf`, not from the
  script, so no host or product path is tracked.
- `sudoers` lets `github_user` run that one script as root and nothing else.
  `github_user` is not in the `docker` group.
- The script's versioned source is `tools/server/deploy-staging` in the backend
  repository; the installed copy is changed only by hand, by root, so a merged commit
  cannot change the forced command (what it accepts and which folder it runs). The
  deploy steps themselves are the clone's `tools/deploy.sh`, which a merged commit does
  change from the next deploy on; so the clone and its `.env` stay owned by root and
  writable by no one else, and the sudo rule never keeps the caller's environment
  (`DEPLOY_STAGING_CONF` is ignored under sudo).
- The workflow pins the server's host key (`known_hosts` from a secret); it never turns
  host key checking off.

Why: a stolen deploy key can only redeploy a commit that exists in the repository; it
opens no shell, and the trigger cannot rewrite itself.

### 5. Secrets and host live in the GitHub environment `staging`

The deploy job runs in the environment `staging`, with no required reviewers. Its
secrets hold the SSH private key, the host, the user and the pinned `known_hosts`; its
variable `STAGING_URL` gives the deployment's link. Nothing of them is in the
repository. Why: one place to rotate them, and a later `production` environment takes
the same shape with its own values and its own protection rules.

### 6. Every deploy starts with a database backup

- Before anything is touched, `tools/deploy.sh` takes a `pg_dump -Fc` of the database
  into a root-owned directory outside the clone (`BACKUP_DIR`, from
  `/etc/deploy-staging.conf`), and records the current Alembic revision. If the dump
  fails, the deploy stops there and staging is untouched.
- The last 10 dumps are kept; older ones are deleted after each new dump.
- Only the database is backed up. The uploaded images volume is not: a deploy never
  writes to it (migrations change tables, never stored files).
- `tools/restore.sh <dump>` restores any kept dump by hand: it stops `backend` and
  `worker`, empties the schema (`DROP SCHEMA public CASCADE; CREATE SCHEMA public`),
  runs `pg_restore`, and starts them again. Emptying it first drops what a migration
  created after the dump (tables, types), so the same migration runs again cleanly on
  the next deploy; `pg_restore --clean` would leave them.

Why: a migration that breaks or loses data can be undone, and the dump is taken at the
one moment when the code and the schema still match.

### 7. A failed deploy rolls back the code, and the database when it changed

- `tools/deploy.sh` records the commit in the clone's git-ignored file
  `.deploy/last-healthy` only after `/health` answers 200.
- If anything fails after the checkout (fetch, build, `migrate`, start, or `/health`),
  it compares the Alembic revision with the one recorded before the deploy:
  - **changed**: it stops `backend` and `worker`, restores this deploy's dump into an
    empty schema (as in section 6), checks
    out the recorded commit and runs `docker compose up -d --build`;
  - **unchanged** (including a `migrate` that failed, since PostgreSQL rolls back the
    whole migration transaction): it only checks out the recorded commit and runs
    `docker compose up -d --build`, so nothing written meanwhile is lost.
- It then checks `/health` and exits non-zero in every case, so the workflow fails and
  GitHub sends its failure mail. The log says what was rolled back and whether it
  became healthy.
- A restore loses only what was written on staging during the deploy's minutes.

Why: the apps are tested against staging, so a failed deploy must leave it as it was
before, not down.

### 8. Migrations stay compatible with the previous commit

Because a rollback that keeps the database runs the previous code on the newer schema, every migration must
keep the previous commit working: add tables, columns (nullable or with a default) and
indexes in one ticket; rename or drop only in a later ticket, after no deployed code
reads the old shape (expand and contract). Why: a deploy that fails after migrating is
restored by rule 7, but a migration that breaks the previous commit only shows on the
next rollback, when restoring would lose real work; the backup is the safety net, not
the plan.

### 9. Deploys never overlap

`deploy.yml` sets `concurrency: { group: deploy-staging, cancel-in-progress: false }` on
the whole workflow, not on the deploy job: whole runs (checks, tests, deploy) queue in
push order. A running deploy is never cancelled; a newer push waits, and if several
wait, GitHub keeps only the newest. Why: cancelling in the middle of a migration can
leave the database half way, and a queue per job would let an older push whose tests
end later deploy after a newer one.

### 10. The result is seen in the environment

The job declares `environment: { name: staging, url: <STAGING_URL> }`, so the
repository's Environments page shows which commit is on staging and when. A failure is
the workflow's red run and GitHub's failure mail. Apart from keeping the last 10
dumps, the deploy prunes nothing: images and other disk problems are handled by hand.

### 11. How it is enforced

- A backend test reads `deploy.yml`, `checks.yml` and `tests.yml` and checks: trigger
  only on push to `main`, `needs` on both, `concurrency` without cancel, environment
  `staging`, the SHA sent, host key checking on, no host literal.
- A backend test runs `tools/deploy.sh` and `tools/server/deploy-staging` with stubbed
  `git`, `docker` and `curl`: a failed dump stops the deploy, a healthy deploy records
  the commit, a failure rolls back the code and restores the dump only when the
  revision changed, only 10 dumps are kept, an argument that is not a SHA is refused.
- `scripts/check_identity.py` already keeps host names and product names out of the
  tracked files.
- The `architecture-reviewer` checks rule 8 for every migration of the epic, and the
  skill `migrations` states it.

## Consequences

Good:

- Staging follows `main` within minutes, with no manual step.
- No untested commit reaches the server, and a broken deploy returns by itself, with
  the database as it was before the deploy when a migration ran.
- The deploy key cannot open a shell or run anything but a deploy of an existing
  commit.
- The same workflow, a `production` environment and its protection rules are the base
  of the production epic.

Bad:

- Every push to `main` runs the full suite on GitHub's runners (minutes of CI per
  push).
- A restore discards what was written on staging during the deploy's minutes.
- The dumps live on the same server: they do not survive a lost disk (off-server
  backups are the "Backups" row of `docs/production-readiness.md`).
- Rule 8 has to be kept by hand and by the review.
- Changing `deploy-staging` means a manual install on the server.
- The server pulls from GitHub with its own read key, so GitHub must be reachable from
  the server during a deploy.

## Alternatives considered

- **A tag push as the trigger**: staging would wait for the end of each ticket, while
  the apps are tested against it during the ticket.
- **A self-hosted runner on the server**: another long-running process to update, and
  any workflow of the repository would run code on the server.
- **A full SSH login for the workflow** (a normal key running commands): a stolen key
  would give a shell on a server that hosts other projects.
- **A pushed image from a registry** (build on GitHub, pull on the server): needs a
  registry and its credentials; the server already builds from its clone.
- **Only failing the workflow on a bad deploy**: leaves staging down until someone
  connects.
- **Downgrading migrations on rollback**: downgrades are rarely tested and can lose
  data; the dump taken before the deploy returns the exact previous state.
- **Restoring the dump on every failure**: would discard writes even when the schema
  did not change and the old code runs fine on it.
- **Backing up the uploaded images too**: a deploy never writes to them.
- **Pruning images after each deploy**: the developer prefers to handle disk by hand.

## References

- Jez Humble and David Farley, *Continuous Delivery* (2010): the deployment pipeline
  with gated stages, and deploying the exact artefact that was tested.
- GitHub documentation, "Using environments for deployment", "Reusing workflows" and
  "Control the concurrency of workflows and jobs".
- OpenSSH manual, `sshd(8)`, section AUTHORIZED_KEYS FILE FORMAT: `command=` and
  `restrict`.
- Jez Humble and David Farley, *Continuous Delivery* (2010), chapter 12, "Managing
  Data": backing up and rolling back the database with a deploy.
- PostgreSQL documentation, `pg_dump` (custom format) and `pg_restore`.
- Danilo Sato, "ParallelChange" (martinfowler.com, 2014): expand and contract.
