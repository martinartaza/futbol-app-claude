# E07-T2 - Cierre de la E07: notas

Ticket: [`requirements/0043-close-e07.md`](../../requirements/0043-close-e07.md), tag
`v0.7.2`.

## Suite completa

- Android, iOS, web y workspace pasaron a la primera. Backend dio 401 errores de
  conexión: se había levantado el contenedor `db` en lugar de `db-test` (la base de
  tests, `TEST_DB_PORT`). Con `docker compose up -d db-test` pasaron los 561.
- Sin regresiones.

## Revisión de arquitectura

Once hallazgos (nueve del revisor y dos pendientes del ticket 1), todos refactors:

- **F-1, el importante**: el rollback restauraba con `pg_restore --clean --if-exists`,
  que solo borra lo que está en el dump. Una tabla o un tipo creado por la migración
  fallida quedaba, con `alembic_version` de vuelta en la revisión vieja: el siguiente
  deploy de la versión corregida fallaba con "already exists" y volvía a hacer rollback.
  Ahora se vacía el esquema (`DROP SCHEMA public CASCADE; CREATE SCHEMA public`) y se
  restaura. Se probó en un PostgreSQL 17 real (base descartable en `db-test`): la tabla
  y el tipo nuevos desaparecen; vuelven la extensión, los datos y la revisión.
- **F-2**: la `concurrency` estaba en el job de deploy; si el push B terminaba sus tests
  antes que A, A se desplegaba último y staging quedaba en el commit viejo. Pasó al
  workflow entero.
- **F-3, F-4**: secretos por `env:` (no pegados en el script), clave escrita con
  `umask 077`, `permissions: contents: read`.
- **F-5, F-6**: el script de root corre el `deploy.sh` del clon: el clon tiene que ser de
  root (lo es) y `DEPLOY_STAGING_CONF` se ignora bajo sudo.
- **F-7 a F-9**: redacción del mapa, salida limpia si falla la copia temporal, línea de
  log para levantar backend y worker.
- **F-10**: `actions/checkout@v7` y `astral-sh/setup-uv@v10.4.2` (Node 24). setup-uv ya
  no publica tags de versión mayor (`v10` no existe), por eso la versión completa.
- **F-11**: los chequeos de backend en `workflow.json` corren ruff con `--no-cache` y
  suman `ruff format --check`, como CI.

## Tests

- Nuevo: `backend/tests/test_close_e07.py` (9 tests).
- Cambiado con permiso del usuario: `test_ac2_deploy_sends_the_tested_sha_with_a_pinned_host_key`
  de `test_continuous_deployment.py` busca también en el `env:` de cada paso (F-3).

## Servidor

- El comando forzado instalado (`/usr/local/bin/deploy-staging`) no se actualiza con el
  push, por diseño: se reinstaló a mano después del push (F-6).
