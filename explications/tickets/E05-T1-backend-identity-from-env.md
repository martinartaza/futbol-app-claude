# E05-T1 - El backend y las herramientas sin nombre del producto: notas

Ticket: [`requirements/0033-backend-identity-from-env.md`](../../requirements/0033-backend-identity-from-env.md), tag
`v0.5.1`.

## Alternativas y elección

- **Nombre del proyecto de Compose**: se barajó sacar la línea `name:` y dejar que
  Compose tome `COMPOSE_PROJECT_NAME` del `.env` solo, o dejar la línea con la variable
  obligatoria. Se eligió `name: ${COMPOSE_PROJECT_NAME:?copy .env.example to .env}`:
  sin la línea, un `.env` sin la variable hace que el proyecto se llame como la carpeta
  (`backend`) sin avisar, y eso arranca con volúmenes nuevos (base de datos vacía). El
  ADR 0013 sección 4 se ajustó en ese sentido.
- **Los scripts que escriben en Android** (`sync_contracts.py`, `texts.py`,
  `catalogue.py`, `release.py`) se pasaron al ticket de Android: si cambiaban de ruta
  antes de mudar el paquete, escribirían en una carpeta que no existe todavía.
- **Valores de ejemplo en tests**: un test que verifica el valor del `.env.example`
  necesita nombrar el producto. Se agregó la marca de fin de línea `identity-ok` (como
  `spanish-ok` del chequeo de idioma) y se sumó a los pragmas de `check_comments.py`.

## Instalación y configuración

- `COMPOSE_PROJECT_NAME=fulbito` en `backend/.env` (local) y en el `.env` del servidor
  de staging, antes del próximo deploy. Tiene que seguir siendo `fulbito`: Compose
  nombra los volúmenes `fulbito_db-data` y `fulbito_images` con ese valor.
- `COMPOSE_PROJECT_NAME=fulbito-web` en `web/.env`: distinto del backend, porque dos
  proyectos con el mismo nombre se ven como uno y `--remove-orphans` (lo usa
  `tools/deploy.sh`) bajaría los contenedores del otro.
- Verificado a mano: `docker compose config` en `backend/` resuelve el proyecto
  `fulbito` y los routers `fulbito-backend` y `fulbito-images`, como antes.

## Otras notas

- `glossary.json` en la raíz del workspace guarda las palabras del producto;
  `scripts/glossary.py` guarda las genéricas y falla si una palabra está en los dos.
- `scripts/check_identity.py` lee `APP_ID`, `APP_BUNDLE_ID`, `APP_DISPLAY_NAME` y
  `COMPOSE_PROJECT_NAME` de los `.env.example` de los cuatro proyectos, más la ruta de
  paquete de los ids y la ruta vieja de Android. Es un check del backend en
  `workflow.json`; cada ticket de la épica lo suma a su proyecto.
- Tests aprobados que cambiaron sus literales (autorizados por el requirement):
  `test_backoffice_settings.py`, `test_staging_compose.py`, `test_first_text_key.py`,
  `test_images_module.py`.
