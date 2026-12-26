# E08-T2 - B003, Android se cae al actualizar con la base local vieja: notas

Ticket: [`bugs/B003-android-crash-on-local-database-upgrade.md`](../../bugs/B003-android-crash-on-local-database-upgrade.md),
tag `v0.8.2`.

## Cómo apareció

Al instalar la build de 0044 en el emulador encima de la anterior para que el usuario
la probara, la app se cerró al abrir: `A migration from 1 to 2 was required but not
found`. 0044 subió `LocalDatabase.VERSION` de 1 a 2 y fue la primera vez que una
instalación real pasaba por una subida de versión.

## Causa

`localDatabase` llamaba a `fallbackToDestructiveMigration(dropAllTables = true)` y
después a `fallbackToDestructiveMigrationOnDowngrade(dropAllTables = true)`. En Room la
segunda vuelve a exigir migraciones al subir y deja lo destructivo sólo para las
bajadas, así que anulaba a la primera. El test del AC-14 de 0039 guardaba una base de
`VERSION + 1` (una bajada) y por eso nunca vio la subida.

## Arreglo y prueba

- Se borró la línea `fallbackToDestructiveMigrationOnDowngrade`: la otra ya cubre subir
  y bajar.
- Test rojo nuevo: `android/app/src/test/java/app/base/B003LocalDatabaseUpgradeTest.kt`,
  una base de `VERSION - 1` con un usuario y un cursor viejos que tiene que abrir vacía.
- Prueba a mano en el emulador (apuntado al backend local): con `adb root` y `sqlite3`
  se puso `PRAGMA user_version=1` en la `local.db` de la app instalada, como la deja la
  build anterior; al abrir la build arreglada la base quedó en versión 2, sin caída, y
  la app mostró Inicio.
