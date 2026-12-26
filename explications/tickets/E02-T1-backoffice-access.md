# E02-T1 - Acceso al backoffice: notas

Ticket: [`requirements/0010-backoffice-access.md`](../../requirements/0010-backoffice-access.md), tag
`v0.2.1`.

## Alternativas y elección

- **Origen de las reglas de pantallas**: se trajeron de iTuc (ADR 0015 `DataList` y ADR
  0019 "una lista sola en su página o pestaña") al ADR 0007 §9 y §10, adaptadas a GraphQL:
  un input `ListQuery` común y paginación por número de página en el schema admin (el
  schema de clientes sigue con cursores).
- **Super admin y operarios**: como iTuc ADR 0022. El super admin vive en el `.env`; los
  operarios en la base (0011). El rol `operator` existe desde este ticket sin permisos.
- **Operarios en el 0011, no en el 0010**: sin un ABM no habría cómo crear un operario para
  probar su login a mano; se prueban juntos.
- **Eventos, consumidores y dead letters**: pasaron a la E10, donde hay consumidores reales.
- **Bloqueo por IP y por nombre de usuario**, con los contadores en la base: así todos los
  procesos ven el mismo bloqueo y cambiar solo la IP no lo saltea.
- **Pantallas del backoffice del lado del cliente**: la sesión se pide desde el navegador a
  `/<path>/api/graphql`, así los tests de navegador reemplazan al backend sin levantarlo.

## Instalación y configuración

- Backend `.env`: `BACKOFFICE_PATH`, `BACKOFFICE_USER`, `BACKOFFICE_PASSWORD`,
  `BACKOFFICE_SESSION_SECRET` (si falta alguna, el backoffice está apagado).
- Web `.env`: `BACKOFFICE_PATH` (el mismo valor) y `BACKEND_ADMIN_URL`. La web lee su
  propio `.env`: sin `BACKOFFICE_PATH` ahí, `/<path>` da 404 aunque el backend lo tenga.
- `BACKEND_ADMIN_URL` usa el host del **backend** (`https://api.local-fulbito/<path>/graphql`
  en local): con el host de la web (`local-fulbito`) el contenedor no conecta
  (`ECONNREFUSED`) y el login muestra "No se pudo conectar". Encontrado al probar a mano.
- Después de cambiar un `.env`, recrear el contenedor (`docker compose up -d --force-recreate`).
- Next 16 llama `proxy.ts` (`src/proxy.ts`, función `proxy`) a lo que antes era
  `middleware.ts`.

## Problemas y soluciones

- **`export const dynamic` no compila con `cacheComponents`**: Next 16 lo rechaza. Las
  páginas del backoffice leen `BACKOFFICE_PATH` en un componente async que llama
  `await connection()` dentro de `<Suspense>`, así se lee en cada pedido y no al
  compilar.
- **Sesión vencida en bucle**: si el 404 no pasaba por el servidor de Next, la cookie
  quedaba y el proxy devolvía del login al inicio. El shell ahora llama a la ruta de
  cerrar sesión (borra la cookie) antes de cargar el login.
- **Dos "Próximamente" en el DOM**: con `cacheComponents`, Next guarda oculta la página
  anterior al navegar (Activity). El test e2e busca el párrafo por rol (solo los
  visibles); el usuario aprobó el cambio de esa línea.
- **Regla de lint de Next contra `location.assign` con rutas relativas**: entrar y salir
  recargan la página entera a propósito (para que el proxy vea la cookie nueva), con una
  URL absoluta en `src/backoffice/auth/navigation.ts`.
- **`1px` literal**: Stylelint no deja unidades sueltas; se agregó el token
  `backoffice.border-width`.

## Otras notas

- Probado a mano por el usuario el 2026-11-18: ingreso del super admin en local.
