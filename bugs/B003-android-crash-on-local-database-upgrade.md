---
id: B003
title: Android crashes when the local database has an older schema version
status: fixed
projects: [android]
reported: 2026-12-20
fixed: 2026-12-20
defined_by: ["0039"]
gap: false
epic: E08
tag: v0.8.2
---

# B003 - Android crashes when the local database has an older schema version

## What was seen

Found by Claude while opening the 0044 build on the emulator for the developer: the
app, installed over the previous build, closed at once on start. Emulator `API36root`,
debug build of 0044, previous build installed (local database version 1).

## Expected

Requirement 0039, AC-14 (and ADR 0014 section 4): a change of the local schema version
starts with an empty database and runs an initial sync, whether the stored file is
older or newer.

## Cause

Steps: install a build whose `LocalDatabase.VERSION` is 1, sign in, install a build with
`VERSION` 2 over it, open the app. It crashes with `IllegalStateException: A migration
from 1 to 2 was required but not found`.

`localDatabase` in `core/database/LocalDatabase.kt` calls
`fallbackToDestructiveMigration(dropAllTables = true)` and then
`fallbackToDestructiveMigrationOnDowngrade(dropAllTables = true)`. In Room the second
call sets the builder back to requiring migrations for upgrades and allows the
destructive path only on downgrades, so it cancels the first call for the upgrade case.
The AC-14 test of 0039 stored a file of `VERSION + 1` (a downgrade), so the upgrade was
never covered; 0044 raised `VERSION` to 2 and every updated install crashes.

Bug, rule 1 of the README: the behaviour differs from an approved requirement (0039
AC-14).

## Fix

`localDatabase` in `android/app/src/main/java/app/base/core/database/LocalDatabase.kt`
no longer calls `fallbackToDestructiveMigrationOnDowngrade`; `fallbackToDestructiveMigration`
already drops a file of any other version, older or newer. Red test:
`android/app/src/test/java/app/base/B003LocalDatabaseUpgradeTest.kt` (a file of
`VERSION - 1` opens empty). No approved test changed. Checked by hand on the emulator:
the installed app's `local.db` set to `user_version = 1`, then the fixed build opened
without crashing and the database was at version 2.

