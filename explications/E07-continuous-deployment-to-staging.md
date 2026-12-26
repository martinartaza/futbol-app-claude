# E07 - Deploy continuo a staging: cómo se construyó la épica

Épica: [`epics/E07-continuous-deployment-to-staging.md`](../epics/E07-continuous-deployment-to-staging.md)
(versión `v0.7`, ADR 0015). Proyectos: **backend**. Fecha: 2026-12-14.
Alcance: `git diff v0.6.7 v0.7.2` (14 archivos: 0 de android, 0 de ios, 0 de web, 9 de backend y 5 de tests).

## Qué resuelve

Antes de esta épica, para desplegar el backend en staging había que entrar al servidor por
`ssh`, correr `tools/deploy.sh <ref>` y mirar el `/health`. Era fácil olvidarse: staging
quedó en v0.6.2 cuando ya estaba taggeada la v0.6.7, y las apps móviles se prueban contra
staging. Ahora un push a `main` del backend se despliega solo.

| Caso | Qué pasa |
|---|---|
| Push a `main` con checks y tests en verde | GitHub Actions manda el SHA probado al servidor; el servidor hace un dump de la base, despliega y anota el commit sano. Tarda entre 20 s y 1 min. |
| Push a `main` con un check o un test en rojo | El job de deploy no corre; staging sigue como estaba. |
| Push a otra rama o un tag | Corren los checks; nunca se despliega. |
| El backend nuevo no levanta y la base no cambió | Vuelve solo el código al último commit sano; el run queda en rojo y llega el mail de GitHub. |
| Falla después de que la migración cambió la base | Se restaura el dump de ese deploy y después vuelve el código. |
| Dos pushes seguidos | El segundo espera al primero; nunca se pisan. |
| Hay que recuperar a mano | `tools/deploy.sh <ref>` sigue andando a mano, y `tools/restore.sh <dump>` restaura uno de los 10 dumps guardados. |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.7.1` | [`requirements/0042-deploy-staging-on-push-to-main.md`](../requirements/0042-deploy-staging-on-push-to-main.md) | Workflow `deploy.yml`, comando forzado en el servidor, dump antes de cada deploy y rollback. |
| `v0.7.2` | [`requirements/0043-close-e07.md`](../requirements/0043-close-e07.md) | Cierre: suite completa y revisión; once refactors, el más importante en cómo se restaura la base. |

## Cómo se implementó

### El disparador y la compuerta de tests

Se compararon dos disparadores: **cada push a `main`** o **solo los tags `v0.E.T`**. Se
eligió `main`, porque las apps se prueban contra staging mientras se trabaja el ticket, no
recién cuando se taggea.

`checks.yml` y `tests.yml` ya existían. Se volvieron reutilizables con `on: workflow_call`, y
el `deploy.yml` nuevo los llama como dos jobs. El job `deploy` tiene `needs: [checks, tests]`,
así que solo corre si los dos pasan, y despliega exactamente `github.sha`, el commit que se
probó. `checks.yml` ignora `main` en su propio push (`branches-ignore: [main]`) para no correr
dos veces, y `tests.yml` conserva `workflow_dispatch` para correrlo a mano.

El job usa el entorno `staging` de GitHub. Ahí viven los secretos (`STAGING_SSH_KEY`,
`STAGING_SSH_HOST`, `STAGING_SSH_USER`, `STAGING_SSH_KNOWN_HOSTS`) y la variable `STAGING_URL`,
y la pantalla de entornos muestra qué commit está desplegado. No pide aprobación. Lo creó
Claude con `gh`, con el OK del usuario:

```bash
gh api -X PUT repos/<dueño>/<repo>/environments/staging
gh secret set STAGING_SSH_KEY --env staging < <clave privada>
gh variable set STAGING_URL --env staging --body "https://<host del backend de staging>"
```

`STAGING_SSH_KNOWN_HOSTS` sale de `ssh-keyscan` y se comparó con la clave de host que tiene
el propio servidor. El workflow usa `StrictHostKeyChecking=yes`, nunca `no`. Un test
verifica que ningún workflow tenga un host o una IP escritos. Por eso la base de CI de
`tests.yml` pasó de `127.0.0.1` a `localhost`.

### Acceso al servidor: SSH con comando forzado

Se compararon **SSH con comando forzado** y **un runner propio de GitHub en el servidor**.
Se eligió SSH. El patrón ya estaba en el servidor desde septiembre (el usuario
`github_user` con `command=` en su `authorized_keys`, armado para un staging de Odoo que ya
no existe), y además una clave robada solo puede redesplegar un commit que ya existe.

Así quedó el servidor (todo lo hizo Claude como root, con un OK del usuario por paso;
`tools/server/README.md` tiene los comandos):

1. Una clave ed25519 nueva, generada en la Mac. En `/home/github_user/.ssh/authorized_keys`
   la parte pública lleva
   `restrict,command="sudo -n /usr/local/bin/deploy-staging \"$SSH_ORIGINAL_COMMAND\""`.
   `restrict` corta la terminal, el reenvío de puertos y los agentes.
2. `/usr/local/bin/deploy-staging`, copiado de `tools/server/deploy-staging` (root, `0755`).
   Acepta un único argumento de 40 caracteres hexadecimales en minúscula; cualquier otra
   cosa sale con código `64`. Primero imprime su checksum, así se nota en el log si la
   copia instalada no coincide con la fuente.
3. `/etc/deploy-staging.conf` (root, `0644`) con `BACKEND_DIR` y `BACKUP_DIR`, y la carpeta
   de backups (root, `0700`).
4. `/etc/sudoers.d/deploy-staging` (root, `0440`, revisado con `visudo -c`): `github_user`
   puede correr ese script, y nada más, sin contraseña.
5. `github_user` sacado del grupo `docker`, y borrada su vieja clave de lectura de GitHub.

El comando forzado **no se actualiza con el push**, a propósito: si se cambia su fuente, se
reinstala a mano. Lo que sí cambia con cada commit son los pasos de `deploy.sh`, que corre
desde el clon. Por eso el clon y su `.env` tienen que ser de root y nadie más puede
escribirlos (F-5 del cierre).

Probado a mano con la clave de deploy: `whoami`, `main` y `<sha>; id` dan "refused" (exit
`64`), pedir terminal da "PTY allocation request failed" y reenviar puertos da
"administratively prohibited".

### Dump, registro del commit sano y rollback

Para cuando un deploy falla se compararon dos opciones: **volver solo el código** o
**restaurar también la base**. El usuario pidió un backup de la base antes de cada
actualización, y se acordó restaurar el dump **solo si cambió la revisión de Alembic**.
Si la base no se tocó, restaurarla borraría lo escrito entre el dump y la falla.

`tools/deploy.sh` (reescrito, con funciones comunes en `tools/lib.sh`) hace esto:

1. Lee `BACKUP_DIR` de `/etc/deploy-staging.conf`, o del entorno; si no está, no corre.
2. `pg_dump -Fc` del servicio `db`, nombrado con la hora UTC y el commit, modo `0600`. Si
   el dump falla, sale con `3` antes de tocar nada. Después borra los dumps más viejos y
   deja los 10 más nuevos.
3. Lee la revisión de Alembic, hace fetch y checkout del SHA, corre
   `docker compose up -d --build` (las migraciones primero) y espera `/health`.
4. Si responde 200, escribe el SHA en `.deploy/last-healthy` (git-ignorado).
5. Ante cualquier falla, vuelve a leer la revisión. Si cambió, para `backend` y `worker` y
   restaura el dump. Después hace checkout de `last-healthy`, levanta y revisa `/health`.
   Sale con `1` si el rollback quedó sano y con `2` si no.

Las imágenes subidas no se respaldan, porque un deploy nunca las escribe. Las migraciones
tienen que ser compatibles con el commit anterior (*expand and contract*, ADR 0015 regla 8,
ahora en el skill `migrations`), para que volver el código sin volver la base funcione.

Para restaurar a mano: `tools/restore.sh <dump>` para los servicios, restaura, los levanta
y revisa `/health`.

### Problemas y soluciones

- **`deploy.sh` se reescribía mientras corría.** bash lee el script de a pedazos, y el
  `git checkout` lo cambia en el disco. La solución: el script se copia con `lib.sh` a una
  carpeta temporal y corre desde ahí. La consecuencia es que cada deploy usa el `deploy.sh`
  del commit **anterior**. Para el primer deploy automático, el clon se movió a mano al
  commit nuevo (sin levantar nada) y `last-healthy` se escribió a mano.
- **El primer rojo tardaba 4 minutos**: el health check reintentaba 30 veces con 2 s de
  pausa. `HEALTH_ATTEMPTS` y `HEALTH_PAUSE_SECONDS` ahora se leen del entorno, y los tests
  corren en 9 s.
- **El primer push no desplegó**: `checks` falló en ruff (I001, orden de imports) en tres
  tests viejos. El error venía desde v0.6.6, oculto en local por una `.ruff_cache` vieja.
  Se ordenaron los imports con permiso del usuario, y desde el cierre los checks de
  `workflow.json` corren con `--no-cache`, igual que CI.
- **El rollback de la base no era completo** (F-1 del cierre): `pg_restore --clean
  --if-exists` solo borra lo que está en el dump. Una tabla creada por la migración que
  falló quedaba en la base, el siguiente deploy fallaba con "already exists" y volvía a
  hacer rollback. Ahora se vacía el esquema (`DROP SCHEMA public CASCADE; CREATE SCHEMA
  public`) y después se restaura. Se probó en un PostgreSQL 17 real.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Se despliega con cada push a `main`; ni otras ramas ni tags despliegan. | Desarrollador, ADR 0015 |
| 2 | Checks y suite completa antes de desplegar; se despliega el SHA probado. | ADR 0015 |
| 3 | SSH como `github_user` con comando forzado que acepta solo un SHA, vía `sudo`. | Desarrollador, ADR 0015 |
| 4 | Entorno `staging` de GitHub sin aprobación; secretos solo ahí. | ADR 0015 |
| 5 | Un dump antes de cada deploy; quedan los 10 más nuevos en el servidor. | Desarrollador |
| 6 | El rollback restaura la base solo si cambió la revisión de Alembic. | Desarrollador, ADR 0015 |
| 7 | Las migraciones son compatibles con el commit anterior (expand and contract). | ADR 0015 |
| 8 | Ningún deploy borra imágenes de Docker; el disco se maneja a mano. | Desarrollador |
| 9 | `deploy.sh` corre desde una copia temporal. | Implementación |
| 10 | La concurrencia es del workflow entero, así staging termina en la punta de `main`. | Cierre de la épica |
| 11 | La restauración vacía el esquema antes de `pg_restore`. | Cierre de la épica |
| 12 | El comando forzado se reinstala a mano; el clon es de root. | Cierre de la épica |

## Mapa

```mermaid
flowchart LR
    Dev[Push a main] --> D[deploy.yml]
    D --> C[checks.yml]
    D --> T[tests.yml]
    C --> J[job deploy, entorno staging]
    T --> J
    J -->|ssh, solo el SHA| F[comando forzado deploy-staging]
    F -->|sudo| S[tools/deploy.sh]
    S --> L[tools/lib.sh]
    S --> B[(dumps en BACKUP_DIR)]
    S --> K[docker compose up --build]
    S --> H[.deploy/last-healthy]
    R[tools/restore.sh] --> L
```

## Cómo funciona

### Deploy sano

```mermaid
sequenceDiagram
    actor Dev as Desarrollador
    participant GH as GitHub Actions
    participant F as deploy-staging
    participant D as deploy.sh
    Dev->>GH: git push origin main
    GH->>GH: checks.yml y tests.yml
    GH->>F: ssh github_user SHA
    F->>F: forma del SHA, sudo
    F->>D: deploy.sh SHA
    D->>D: pg_dump, revisión, quedan 10 dumps
    D->>D: checkout, compose up --build, migraciones
    D->>D: health 200, SHA en last-healthy
    D-->>GH: exit 0, staging muestra el SHA
```

### Deploy que falla

```mermaid
sequenceDiagram
    participant D as deploy.sh
    participant DB as PostgreSQL
    participant GH as GitHub Actions
    D->>D: falla build, migración, arranque o health
    D->>DB: lee la revisión de Alembic
    alt la revisión cambió
        D->>D: para backend y worker
        D->>DB: vacía el esquema y restaura el dump
    end
    D->>D: checkout de last-healthy, compose up, health
    D-->>GH: exit 1 rollback sano, exit 2 rollback roto
    GH-->>GH: run en rojo y mail de GitHub
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.github/workflows/deploy.yml` (nuevo) | Push a `main`: llama a checks y tests, después manda el SHA por SSH al comando forzado; concurrencia del workflow entero, `permissions: contents: read`, secretos por `env:`. |
| `.github/workflows/checks.yml` | Reutilizable (`workflow_call`), ignora `main` en push; acciones en Node 24. |
| `.github/workflows/tests.yml` | Reutilizable; base de CI por `localhost`; acciones en Node 24. |
| `.gitignore` | Ignora `.deploy/`. |
| `tools/deploy.sh` | Reescrito: copia temporal, dump, revisión, deploy, registro del commit sano y rollback con códigos de salida `0` a `3` y `64`. |
| `tools/lib.sh` (nuevo) | Funciones comunes: configuración, dump, restauración con el esquema vaciado, health. |
| `tools/restore.sh` (nuevo) | Restaura a mano uno de los dumps guardados. |
| `tools/server/deploy-staging` (nuevo) | Fuente del comando forzado: valida el SHA y corre `deploy.sh` como root. |
| `tools/server/README.md` (nuevo) | Cómo se prepara el servidor y cómo se reinstala el comando forzado. |

Sin migración.

## Tests

| Archivo | Qué prueba |
|---|---|
| `backend/tests/test_continuous_deployment.py` (nuevo) | 0042, AC-1 a AC-11: forma de los workflows, deploy, rollback, dumps, `restore.sh` y validación del SHA, con `git`, `docker` y `curl` simulados. |
| `backend/tests/test_close_e07.py` (nuevo) | 0043: los refactors F-1 a F-11 del cierre. |
| `backend/tests/test_backend_events.py` | Solo orden de imports (ruff I001). |
| `backend/tests/fakes/event_bus.py` | Solo orden de imports. |
| `backend/tests/fakes/identity_provider.py` | Solo orden de imports. |

## Cierre de la épica

La suite completa pasó sin regresiones. En backend, la primera corrida falló porque se
levantó `db` en lugar de `db-test`; con la base correcta pasaron los 561 tests.

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1: la restauración dejaba tablas y tipos creados por la migración que falló | Refactor | Se vacía el esquema antes de `pg_restore`; probado en PostgreSQL 17. |
| F-2: si el push B terminaba sus tests antes que A, staging podía quedar en A | Refactor | `concurrency` en todo el workflow. |
| F-3, F-4: secretos pegados en el script, clave sin `umask`, permisos por defecto | Refactor | `env:`, `umask 077`, `permissions: contents: read`. |
| F-5, F-6: el script de root corre el `deploy.sh` del clon y podía elegir su configuración | Refactor | Clon de root documentado; `DEPLOY_STAGING_CONF` se ignora bajo `sudo`. |
| F-7 a F-9: redacción del mapa, salida limpia si falla la copia, log para levantar los servicios | Refactor | Corregidos. |
| F-10: acciones en Node 20 | Refactor | `actions/checkout@v7` y `astral-sh/setup-uv@v10.4.2`. |
| F-11: la caché de ruff ocultaba errores | Refactor | `--no-cache` y `ruff format --check` en `workflow.json`. |

## Prueba manual

- **AC-13**: el push de 0e4643d corrió los tres jobs en verde (deploy en 1 min). Quedó el
  dump, `last-healthy` con 0e4643d, `/health` en 200, y el entorno `staging` mostrando el
  commit.
- **AC-14**: se armó un commit roto (`raise` en `app/main.py`) con `git commit-tree`, en una
  rama descartable, y se corrió el comando forzado a mano. Salió con `1` ("database
  unchanged: only the code is rolled back") y volvió a 0e4643d en 10 s. La rama se borró.
- **Prueba del usuario**: un commit con líneas vacías de más falló en `ruff format` y no se
  desplegó; la corrección se desplegó en 20 s.
- **Fuera del requerimiento**: en el servidor se apagó el login de SSH con contraseña (unos
  6000 intentos por día de bots). Los pasos, con la sesión de respaldo, están en las notas
  del ticket 1.

## Pendiente para lo que viene

- Producción: otra épica, que reusa el ADR 0015 con su propio entorno.
- Copias de los dumps fuera del servidor (fila "Backups" de `docs/production-readiness.md`).
- Limpieza de imágenes de Docker: a mano.
- ufw y fail2ban no se instalaron; MongoDB y el puerto 8000 del portfolio siguen abiertos
  por decisión del usuario.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica. | — |
