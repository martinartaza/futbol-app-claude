---
id: "0042"
title: Deploy the backend to staging on every push to main
status: done
kind: feature
projects: [backend]
created: 2026-12-13
approved: 2026-12-13
done: 2026-12-14
depends_on: ["0008"]
epic: E07
tag: v0.7.1
---

# 0042 - Deploy the backend to staging on every push to main

## Goal

When the developer pushes the backend's `main`, staging runs that commit a few minutes
later with no manual `ssh`, so the Android and iOS builds are always tested against
the latest backend. Every deploy starts with a database backup, and a broken deploy
returns staging by itself to the last working commit, with the database restored when
a migration ran. ADR 0015.

## Scope

**In scope**

- **Workflows** in `backend/.github/workflows/`:
  - `checks.yml` and `tests.yml` become reusable (`on: workflow_call`); `checks.yml`
    keeps its push trigger for every branch except `main`; `tests.yml` keeps
    `workflow_dispatch`.
  - New `deploy.yml`: on push to `main` only; jobs `checks` and `tests` call the two
    workflows; job `deploy` `needs` both, runs in the environment `staging` (url from
    the variable `STAGING_URL`), `concurrency: { group: deploy-staging,
    cancel-in-progress: false }`, writes the private key and the pinned `known_hosts`
    from secrets, and runs `ssh <user>@<host> <github.sha>`. Its log is the server's
    output.
- **`tools/deploy.sh`** (requirement 0008) gains:
  - the backup first: `pg_dump -Fc` of the database from the `db` service into
    `BACKUP_DIR` (read from `/etc/deploy-staging.conf` when it exists, else the
    environment, else the script refuses to run), named with the UTC time and the
    commit being deployed, mode `0600`; the current Alembic revision is read before
    the deploy; a failed dump stops the script with exit `3` before any checkout;
    then every dump beyond the newest 10 is deleted;
  - the record of the healthy commit in `.deploy/last-healthy` (git-ignored) after
    `/health` answers 200;
  - rollback: any failure after the checkout (fetch, build, `migrate`, start or
    health) reads the Alembic revision again; when it differs from the one before
    the deploy, it stops `backend` and `worker` and restores this deploy's dump with
    `pg_restore into an emptied schema (0043)`; then it checks out the recorded commit, runs
    `docker compose up -d --build` again and checks `/health`; the script exits `1`
    when the rollback is healthy and `2` when it is not, printing what was rolled
    back (code, or code and database); with no recorded commit it restores the
    database when it changed, and fails;
  - accepts a commit SHA as the ref (it already accepts tags and branches) and keeps
    working by hand as today.
- **`tools/restore.sh <dump>`**: restores one kept dump by hand: stops `backend` and
  `worker`, `pg_restore into an emptied schema (0043)`, starts them again and checks `/health`.
- **`tools/server/deploy-staging`**: the versioned source of the server's forced
  command. Reads `BACKEND_DIR` and `BACKUP_DIR` from `/etc/deploy-staging.conf`, accepts exactly one
  argument matching a 40-character lowercase hex SHA, refuses anything else with exit
  `64` and a one-line message, then runs `"$BACKEND_DIR/tools/deploy.sh" <sha>` and
  returns its exit code. It prints its own checksum first, so a drift between the
  installed copy and the source shows in the log.
- **`tools/server/README.md`**: how the server is prepared and how the script is
  installed again after a change (commands below, with placeholders, no host).
- **Server preparation** (done by Claude over `ssh` as root, with the user's OK for
  each step):
  1. a new ed25519 key pair for the workflow, generated on the developer's Mac in the
     scratchpad; the public half replaces the old line of
     `/home/github_user/.ssh/authorized_keys` with
     `restrict,command="sudo -n /usr/local/bin/deploy-staging \"$SSH_ORIGINAL_COMMAND\""`;
  2. `tools/server/deploy-staging` installed as `/usr/local/bin/deploy-staging`
     (root, `0755`), replacing the old script of the removed Odoo staging;
  3. `/etc/deploy-staging.conf` (root, `0644`) with the clone's directory and the
     backup directory, and the backup directory itself (root, `0700`);
  4. `/etc/sudoers.d/deploy-staging` (root, `0440`, checked with `visudo -c`):
     `github_user` may run `/usr/local/bin/deploy-staging` as root with no password,
     nothing else;
  5. `github_user` removed from the `docker` group; its unused GitHub read key
     (`github_pull`, `config`) deleted.
- **GitHub environment `staging`** in the backend repository, created by Claude with
  `gh` after the user's OK: no required reviewers, deployment branch `main`; secrets
  `STAGING_SSH_KEY` (private half, then deleted from the scratchpad),
  `STAGING_SSH_HOST`, `STAGING_SSH_USER`, `STAGING_SSH_KNOWN_HOSTS` (from
  `ssh-keyscan`, checked against the server's own host key); variable `STAGING_URL`.
- **Documents**: the "Releases" row of `docs/production-readiness.md` (backend deploy
  to staging done, production pending), `docs/agent/codebase-map.md` (where the deploy
  lives, how to restore a dump), the skill `migrations` (ADR 0015 rule 8: expand and
  contract), the epic E07.

**Out of scope**

- Production and its environment (a later epic).
- Pruning images or volumes after a deploy.
- Downgrading migrations on rollback.
- Backing up the uploaded images volume (a deploy never writes to it).
- Copies of the dumps outside the server (the "Backups" row of
  `docs/production-readiness.md`).
- The web (Vercel keeps deploying it) and the store builds.
- The server's general SSH hardening (password login, other users): a separate task.

## Behaviour

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant GH as GitHub Actions
    participant S as Server, forced command
    participant D as tools/deploy.sh
    Dev->>GH: git push origin main
    par
        GH->>GH: checks.yml
    and
        GH->>GH: tests.yml, full suite
    end
    GH->>S: ssh github_user, the commit SHA
    S->>S: SHA shape checked, sudo the installed script
    S->>D: deploy.sh SHA
    D->>D: pg_dump, revision read, keep newest 10 dumps
    D->>D: fetch, checkout, compose up --build, migrate first
    alt health 200
        D->>D: record SHA in .deploy/last-healthy
        D-->>GH: exit 0, environment staging shows the SHA
    else any failure
        opt revision changed
            D->>D: stop backend and worker, pg_restore the dump
        end
        D->>D: checkout last healthy SHA, compose up --build, health
        D-->>GH: exit 1 rolled back, exit 2 rollback unhealthy
        GH-->>Dev: failed run and GitHub failure mail
    end
```

- A push while a deploy runs waits; if several wait, only the newest runs.
- A failing check or test stops the run before the `deploy` job; staging is untouched.
- A failed dump stops the deploy before the checkout; staging is untouched.
- A `migrate` that fails leaves the revision unchanged (PostgreSQL rolls back the
  migration transaction), so only the code is rolled back.
- The first deploy after this ticket has no recorded commit: if it fails, it restores
  the database when it changed, and fails.

## Configuration

GitHub environment `staging` (never in the repository):

| Name | Kind | Value |
|---|---|---|
| `STAGING_SSH_KEY` | secret | private half of the deploy key |
| `STAGING_SSH_HOST` | secret | the server's address |
| `STAGING_SSH_USER` | secret | `github_user` |
| `STAGING_SSH_KNOWN_HOSTS` | secret | the server's pinned host key line |
| `STAGING_URL` | variable | `https://` and the staging backend host |

Server, root-owned: `/etc/deploy-staging.conf` with `BACKEND_DIR=<clone directory>`
and `BACKUP_DIR=<backup directory>`. No new `.env` variable.

## Acceptance criteria

- [x] AC-1: `deploy.yml` runs only on push to `main`; its `deploy` job `needs` the
  `checks` and `tests` jobs, which call `checks.yml` and `tests.yml`; both of those
  declare `workflow_call`; `checks.yml` ignores `main` on push. (Test, reading the
  YAML.)
- [x] AC-2: the `deploy` job uses environment `staging` with its url from
  `vars.STAGING_URL`, the concurrency group `deploy-staging` with
  `cancel-in-progress: false`, sends `github.sha`, writes `known_hosts` from the
  secret and never sets `StrictHostKeyChecking=no`; no workflow contains a host name
  or IP. (Test, reading the YAML.)
- [x] AC-3: `tools/deploy.sh <sha>` with stubbed `git`, `docker` and `curl` that end
  healthy takes a dump into `BACKUP_DIR` before the checkout, exits `0` and writes the
  SHA to `.deploy/last-healthy`. (Test.)
- [x] AC-4: when the health check fails, a healthy commit is recorded and the
  revision did not change, the script restores nothing, checks out that commit,
  starts it again, exits `1` when the rollback answers 200 and `2` when it does not,
  and leaves `.deploy/last-healthy` unchanged. The same happens when
  `docker compose up` fails. (Test.)
- [x] AC-5: when the deploy fails after the revision changed, the script stops
  `backend` and `worker` and restores this deploy's dump before the code rollback.
  (Test.)
- [x] AC-6: when the dump fails, the script exits `3` with no checkout and no
  `docker compose up`. (Test.)
- [x] AC-7: after a dump, only the newest 10 dumps remain in `BACKUP_DIR`. (Test.)
- [x] AC-8: with no recorded commit, a failure restores the dump when the revision
  changed and exits non-zero with no code rollback. (Test.)
- [x] AC-9: `tools/restore.sh <dump>` stops `backend` and `worker`, runs
  `pg_restore into an emptied schema (0043)` with that file and starts them again; a missing
  file is refused before anything stops. (Test.)
- [x] AC-10: `tools/server/deploy-staging` refuses with exit `64` an empty argument,
  two arguments, a short SHA, a branch name and a value with shell characters, and
  runs `deploy.sh` only for a 40-character lowercase hex SHA, returning its exit code.
  (Test, with a stubbed `deploy.sh` and config file.)
- [x] AC-11: `.deploy/` is git-ignored in the backend. (Test.)
- [x] AC-12: on the server, the deploy key can run nothing but the forced command:
  `ssh github_user@<host> whoami` is refused by the SHA check, and a shell or a port
  forward is denied. (By hand, by Claude.)
- [x] AC-13: a push to `main` deploys that commit to staging: the run is green, the
  environment `staging` shows the SHA, `/health` answers 200 and a new dump is in
  `BACKUP_DIR`. (By hand, the first push of this ticket.)
- [x] AC-14: a deploy whose health fails rolls back: run by hand on the server as
  `github_user`'s forced command with a commit whose backend does not start (a
  throwaway branch, deleted afterwards), the log says it rolled back, `/health`
  answers 200 on the previous SHA, and `.deploy/last-healthy` is unchanged. (By hand,
  by Claude, with the user's OK.)

## Open questions

- None.

## Implementation checklist

- [x] Backend: `deploy.yml`, `checks.yml`, `tests.yml`, `tools/deploy.sh`,
  `tools/restore.sh`, `tools/server/deploy-staging`, `tools/server/README.md`, `.gitignore`
- [x] Server prepared (key, forced command, config, backup directory, sudoers,
  docker group, old key removed)
- [x] GitHub environment `staging` with its secrets and variable
- [x] Tests for every acceptance criterion: `backend/tests/test_continuous_deployment.py`
- [x] Documents (production readiness, codebase map, skill `migrations`, epic E07)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- Backend: `.github/workflows/deploy.yml` (new), `checks.yml` and `tests.yml` (now
  reusable through `workflow_call`; `checks.yml` skips `main`, where `deploy.yml` runs
  it), `tools/lib.sh` (new, shared by the scripts), `tools/deploy.sh` (rewritten),
  `tools/restore.sh` (new), `tools/server/deploy-staging` and `tools/server/README.md`
  (new), `.gitignore`. Tests: `tests/test_continuous_deployment.py` (27 tests).
- `tests.yml` reaches the CI database through `localhost` instead of `127.0.0.1`, as
  AC-2 allows no IP addresses in workflows.
- `deploy.sh` copies itself and `lib.sh` to a temporary folder and runs from there,
  because the checkout rewrites the clone's copy while bash is still reading it. Each
  deploy therefore runs the `deploy.sh` of the commit that was checked out before.
- Health retries read `HEALTH_ATTEMPTS` and `HEALTH_PAUSE_SECONDS` from the
  environment (defaults 30 and 2), so the tests run in seconds.
- Three older test files had imports out of order (ruff I001), hidden locally by a
  stale ruff cache; they were sorted in 0e4643d, with the user's permission, so that
  the checks gate the deploy.
- No migrations.
