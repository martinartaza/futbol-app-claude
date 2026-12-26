# Handoff: E07 (continuous deployment to staging) to the base project

Status: ready. Written 2026-12-14, after E07 closed here (`v0.7.2`).

The base project (`~/trabajo/base-framework`) is never edited from this workspace. A
session opened in the base reads this document and decides when to build it there, as
its own epic with its own requirement. Nothing of E07 was developed in the base from
here.

## What to carry

The documents are the source; the base adapts their numbers (ADR, requirement, epic,
version) to its own sequence.

| Nº | Document here | What it holds |
|---|---|---|
| 1 | `epics/E07-continuous-deployment-to-staging.md` | The epic: what is wanted, why, the nine decisions of 2026-12-13, impact |
| 2 | `docs/adr/0015-continuous-deployment.md` | The decision, rules 1 to 11: trigger, gate, forced SSH command, environment, dump, rollback, expand and contract, concurrency, visibility, enforcement |
| 3 | `requirements/0042-deploy-staging-on-push-to-main.md` | The ticket: behaviour, configuration, AC-1 to AC-14 |
| 4 | `requirements/0043-close-e07.md` | The close: eleven review findings and how each was fixed |
| 5 | `docs/prior-art.md`, five entries | Deployment pipeline (Humble and Farley), deployment environments, OpenSSH forced command, backup before migration, expand and contract (Sato) |
| 6 | `.claude/skills/migrations/SKILL.md`, section "Compatible with the previous commit" | ADR 0015 rule 8 for whoever writes a migration |
| 7 | `.claude/skills/backend-architecture/SKILL.md`, section "Deploy to staging" | Where the workflow and the scripts live |
| 8 | `.claude/agents/architecture-reviewer.md`, item 7 | The review checks rule 8 |
| 9 | `explications/tickets/E07-T1-deploy-staging-on-push.md`, `E07-T2-close.md` | Notes in Spanish: alternatives, problems, server checks, the SSH review |

Prerequisite in the base: a backend already deployed to a staging server by hand with
`tools/deploy.sh` (here requirement 0008, E01).

## How to carry the code

Only the backend changed. In the base's backend apply `git diff v0.6.7..v0.7.2` of this
backend (the user's two commits that add and remove blank lines in `app/main.py` cancel
out). Files: `.github/workflows/deploy.yml` (new), `checks.yml`, `tests.yml`,
`.gitignore`, `tools/lib.sh` (new), `tools/deploy.sh`, `tools/restore.sh` (new),
`tools/server/deploy-staging` and `tools/server/README.md` (new),
`tests/test_continuous_deployment.py` and `tests/test_close_e07.py`. Then check nothing
of this product leaked (`scripts/check_identity.py`, and the README and documents by
hand: no host, IP or path of this server).

## Final design (build this, not the intermediate steps)

The design of ADR 0015 as it stands after the close, in particular:

- The restore empties the schema (`DROP SCHEMA public CASCADE; CREATE SCHEMA public`)
  before `pg_restore`, never `pg_restore --clean`.
- `concurrency` on the whole workflow, not on the deploy job.
- Secrets through each step's `env:`, the key written under `umask 077`,
  `permissions: { contents: read }`.
- The forced command ignores `DEPLOY_STAGING_CONF` under sudo.
- `actions/checkout@v7` and `astral-sh/setup-uv` with a full version (it publishes no
  major tags), both on Node 24.

## Known traps

Each: symptom, cause, what to do.

- **A rollback after a migration loops**: the next deploy fails with "already exists".
  `pg_restore --clean` drops only what the dump holds; tables or types the migration
  created stay while `alembic_version` goes back. Empty the schema first (F-1 of 0043).
- **Staging ends on an older commit** after two quick pushes: with `concurrency` on the
  job, the push whose tests end last deploys last. Put it on the workflow (F-2).
- **`deploy.sh` misbehaves half way**: `git checkout` rewrites the script while bash is
  still reading it. It copies itself and `lib.sh` to a temporary folder and runs from
  there; so each deploy runs the `deploy.sh` of the commit checked out before.
- **The first automatic deploy needs the server prepared**: before the first push, check
  out the commit with the new `deploy.sh` in the clone (no `compose up`) and write the
  running commit to `.deploy/last-healthy`, or the first failure has nothing to roll
  back to.
- **The forced command does not change with a push** (by design): after changing
  `tools/server/deploy-staging`, reinstall it by hand as root. Its checksum is printed
  at the top of every deploy log, so drift shows.
- **CI fails on ruff while it passes locally**: a stale `.ruff_cache`. The local checks
  run `ruff check --no-cache` and `ruff format --check --no-cache` (`workflow.json`).
- **An AC test refuses `127.0.0.1` in workflows**: no IP in workflows; the CI database
  is reached through `localhost`.
- **The first red run took 4 minutes**: the health check retried 30 × 2 s. The retries
  read `HEALTH_ATTEMPTS` and `HEALTH_PAUSE_SECONDS` from the environment.
- **Local backend tests fail with connection refused**: the test database is the
  `db-test` service (`TEST_DB_PORT`), not `db`.
- **A commit that does not pass the checks** never reaches staging: tested on purpose by
  the user with trailing blank lines (`ruff format` stopped it).

## Server preparation

`tools/server/README.md` is the checklist (placeholders only). Done here on 2026-12-14
beyond it, worth repeating in the base's server:

- The deploy user is out of the `docker` group; its old keys and config removed.
- SSH password login off (`/etc/ssh/sshd_config.d/00-no-passwords.conf`), with a backup
  session open, `sshd -t` before the reload, and a test from a new session. Steps in
  `explications/tickets/E07-T1-deploy-staging-on-push.md`.
- Docker-published ports skip ufw: close them in the compose (`127.0.0.1:` or no
  `ports:`), not in ufw.

## Manual checks to repeat (AC-12 to AC-14)

1. The deploy key runs nothing else: `whoami`, `main` and `<sha>; id` are refused (exit
   64), no terminal, no port forwarding.
2. A push to `main` deploys: green run, a new dump, `last-healthy` updated, `/health`
   200, the environment shows the commit.
3. Rollback: a throwaway branch with a commit whose backend does not start (built with
   `git commit-tree`, no working tree touched), the forced command run by hand with its
   SHA: exit 1, previous commit healthy, `last-healthy` unchanged; delete the branch.
