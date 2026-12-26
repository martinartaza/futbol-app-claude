# E05-T4 - El web sin nombre del producto: notas

Ticket: [`requirements/0036-web-identity-from-env.md`](../../requirements/0036-web-identity-from-env.md), tag
`v0.5.4`.

## Alternativas y elección

- **Nombre del router de Traefik**: el ADR decía `${COMPOSE_PROJECT_NAME}-web`, pero con
  el proyecto `fulbito-web` quedaba `fulbito-web-web`. Se usa el nombre del proyecto
  solo: es único en el Traefik compartido porque el web y el backend tienen proyectos
  distintos, y mantiene el router de hoy (`fulbito-web`).

## Instalación y configuración

- `COMPOSE_PROJECT_NAME=fulbito-web` en `web/.env`. Tiene que ser distinto del backend:
  dos proyectos con el mismo nombre comparten contenedores y un `--remove-orphans` en uno
  baja los del otro.
- Vercel no usa compose: no cambia nada allá.

## Otras notas

- Verificado a mano: `docker compose config` con el `.env` real resuelve el proyecto
  `fulbito-web` y el router `fulbito-web`, y los volúmenes conservan su nombre.
- Pasan los 207 tests de los seis archivos unitarios que cambiaron sus literales.
