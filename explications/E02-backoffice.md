# E02 - Backoffice: cómo se construyó la puerta de administración

Épica: [`epics/E02-backoffice.md`](../epics/E02-backoffice.md)
(versión `v0.2`, ADR 0007 y ADR 0010). Proyectos: **backend, android, ios y web**. Fecha:
2026-11-20.
Alcance: `git diff v0.1.9 v0.2.5` (160 archivos: 1 de android, 1 de ios, 113 de web, 33 de backend y 12 de tests).

## Qué resuelve

El desarrollador tiene un backoffice en la web, escondido detrás de una ruta secreta,
para operar el sistema y cargar la configuración de la app sin hacer un deploy. Es la
herramienta con la que se va a probar cada épica que viene, como antes se usaba el admin
de Django.

| Caso | Qué pasa |
|---|---|
| Alguien entra a `/<BACKOFFICE_PATH>` sin sesión | Ve el ingreso; cualquier otra ruta del backoffice da 404, igual que una ruta que no existe. |
| El super admin ingresa con el usuario y la contraseña del `.env` | Ve el menú con Operadores y Configuración. |
| Cinco intentos fallidos desde una IP o con un mismo usuario | Queda bloqueado 15 minutos. |
| El super admin agrega un operador | El operador ingresa con su email y su contraseña; hoy no ve secciones (rol `operator` sin permisos). |
| Se quita un operador o se le cambia la contraseña | Sus sesiones abiertas se cortan en el próximo pedido. |
| Se cargan las credenciales de GitHub o Google | El secret se guarda cifrado y nunca se vuelve a mostrar; solo sus últimos caracteres. |
| Se cambia la versión mínima de Android, iOS o web | Las apps viejas ven la pantalla de actualizar en menos de 30 segundos. |
| Cualquier cambio | Queda en un historial con quién lo hizo y publica un evento. |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.2.1` | [`requirements/0010-backoffice-access.md`](../requirements/0010-backoffice-access.md) | Ruta secreta, ingreso del super admin, bloqueo, schema de admin aparte y el shell vacío con menú por permiso. |
| `v0.2.2` | [`requirements/0011-web-components-from-ituc.md`](../requirements/0011-web-components-from-ituc.md) | La web pasa al stack de iTuc: shadcn/ui sobre Base UI y Tailwind 4, con los tokens de diseño. |
| `v0.2.3` | [`requirements/0012-backoffice-operators.md`](../requirements/0012-backoffice-operators.md) | Operadores en la base con Argon2id, su ingreso, y el ABM como primer `DataList`. |
| `v0.2.4` | [`requirements/0013-backoffice-settings.md`](../requirements/0013-backoffice-settings.md) | Configuración: proveedores de login con secrets cifrados y versiones mínimas, con historial y evento. |
| `v0.2.5` | [`requirements/0014-close-e02.md`](../requirements/0014-close-e02.md) | Cierre: suite completa, revisión de arquitectura y los 14 hallazgos resueltos. |

## Cómo se implementó

### La puerta: ruta secreta, sesión firmada y un schema de admin aparte

- **Dos tipos de persona**, como en iTuc (su ADR 0022): un super admin que vive solo
  en el `.env` del backend (la entrada que nunca se pierde) y operadores en la base. Se
  barajó hacer los operadores en el mismo ticket que el acceso; se separaron en el 0012
  porque sin un ABM no había cómo crear uno para probar su ingreso a mano.
- **Configuración del backend** (`backend/.env`): `BACKOFFICE_PATH`, `BACKOFFICE_USER`,
  `BACKOFFICE_PASSWORD` y `BACKOFFICE_SESSION_SECRET`. Si falta alguna, el backoffice
  está apagado y todo da 404. **De la web** (`web/.env`): el mismo `BACKOFFICE_PATH` y
  `BACKEND_ADMIN_URL`, que tiene que usar el host del **backend**
  (`https://<BACKEND_HOST>/<BACKOFFICE_PATH>/graphql`): con el host de la web el
  contenedor no conecta y el ingreso dice "No se pudo conectar". Después de tocar un
  `.env`: `docker compose up -d --force-recreate`.
- **El backend** sirve un schema de GraphQL propio en `/<BACKOFFICE_PATH>/graphql`
  (`app/api/admin_router.py`), que no comparte nada con el de los clientes: sin
  operaciones persistidas ni chequeo de versión. Sin sesión válida responde 404 a todo,
  salvo a un `signIn` solo. La sesión es un token firmado de 8 horas que nombra a quién
  pertenece (`super-admin` u `operator:<id>:<session_version>`).
- **El bloqueo** cuenta los intentos fallidos en la tabla
  `backoffice_sign_in_failures`, por IP y por nombre de usuario, así todos los procesos
  ven el mismo bloqueo y cambiar solo la IP no lo saltea.
- **La web** hace de backend-for-frontend (el mismo patrón que el ADR 0005): el token
  vive en una cookie `HttpOnly`, `Secure`, `SameSite=Strict` que solo maneja el
  servidor de Next. `src/proxy.ts` (el `middleware.ts` de antes, que Next 16 renombró)
  reescribe `/<BACKOFFICE_PATH>/...` a las rutas internas `src/app/backoffice/...` y da
  404 a quien pida la ruta interna directo.
- **Permisos con nombre**: cada campo del schema de admin declara exactamente un
  permiso (`requires(Permission.X)`), y un test recorre el schema y falla si alguno no
  tiene o tiene dos. El backend rechaza con `FORBIDDEN`; la web solo esconde del menú.
- **Problemas**:
  - `export const dynamic` no compila con `cacheComponents` en Next 16. Las páginas
    leen `BACKOFFICE_PATH` en un componente async que llama `await connection()` dentro
    de un `<Suspense>`, y exportan `instant = false` para que Next no avise que no puede
    validar la navegación instantánea.
  - Una sesión vencida entraba en bucle (el proxy veía la cookie vieja y volvía del
    ingreso al inicio). El shell llama a la ruta de cerrar sesión, que borra la cookie,
    antes de ir al ingreso.
  - Con `cacheComponents`, Next deja oculta la página anterior en el DOM; los tests e2e
    buscan por rol, que solo ve lo visible.

### La web pasa a los componentes de iTuc

- **Por qué**: la web tenía componentes propios con CSS modules. Al ir a hacer el
  `DataList` se vio que iTuc ya tenía resueltos y probados `DataList`, diálogos,
  pestañas y la pantalla de proveedores. Se barajaron tres caminos: seguir con CSS
  modules (reescribir todo lo de iTuc), una librería sin estilos con CSS modules (había
  que reestilar cada componente igual) o el mismo stack de iTuc. Se eligió el tercero,
  con el mínimo cambio sobre lo copiado (ADR 0010).
- **Instalación**:
  `pnpm add @base-ui/react class-variance-authority cn lucide-react shadcn tw-animate-css`
  y `pnpm add -D tailwindcss @tailwindcss/postcss`, con las versiones de iTuc.
  `postcss.config.mjs` y `components.json` (estilo `base-nova`) copiados de iTuc.
- **Tokens en Tailwind**: `scripts/sync_contracts.py` genera
  `src/generated/tailwind-theme.css`, donde cada rol y token de componente es una
  utilidad (`bg-nav-background`, `rounded-nav-item-radius`).
  `src/styles/theme-reset.css` borra la paleta, las fuentes, los radios y las sombras
  por defecto de Tailwind, y `src/styles/theme.css` apunta los nombres de shadcn a
  nuestros roles. El orden de los `@import` en `src/app/globals.css` importa.
- **El backoffice** reasigna los nombres de shadcn a sus tokens fijos en
  `src/app/backoffice/layout.module.css`, sobre el `body`, para que los diálogos que se
  dibujan en un portal también los tomen.
- **Lint**: la regla `no-literal-style` de iTuc (`tools/no-literal-style.mjs`) prohíbe
  colores, radios, sombras y fuentes arbitrarios; permite medidas de layout y grillas,
  como las usan los componentes de iTuc.
- **Problemas**:
  - `--radius` quedaba en ciclo con nuestro primitivo `--radius-md`; se agregó el rol
    `corner-radius` y `--radius` apunta ahí.
  - El `dark:` de shadcn cambiaba el fondo de los campos con el modo oscuro del
    sistema; como en iTuc, `dark` queda por clase (`.dark`), que nunca se pone: el modo
    oscuro sale de los tokens.
  - `Cannot find module '@tailwindcss/postcss'` después de `docker compose up -d
    --build`: el volumen con nombre de `node_modules` tapaba el de la imagen. El
    `docker-compose.yml` ahora corre `pnpm install --frozen-lockfile --prefer-offline`
    antes de `pnpm dev`, así alcanza con `up -d --build`. Si Turbopack guardó el error,
    se borran `/app/.next/dev` y `/app/.next/cache` dentro del contenedor.

### Operadores y el `DataList`

- **Contraseñas**: `uv add argon2-cffi`, `PasswordHasher` con sus parámetros por
  defecto; al ingresar se vuelve a hashear si los parámetros cambiaron.
- **Cortar sesiones**: cada operador tiene un `session_version` que va dentro del token.
  En cada pedido se carga el operador y se compara: quitarlo o cambiarle la contraseña
  sube el número y corta todas sus sesiones (versionado de sesión, como iTuc).
- **Quitar no borra**: la fila pasa a `removed`, y volver a agregar el mismo email la
  reactiva. Cada cambio escribe en `backoffice_operator_changes` y publica un evento,
  hecho por un `Actor.backoffice` con el email de quien actuó.
- **El helper de listas** se copió de iTuc (`app/core/listing.py` y
  `app/db/listing.py`) en lugar de escribir uno nuevo. iTuc lee las listas por REST con
  `sort`, `page` y `f.<columna>`; acá `app/core/admin_listing.py` convierte el input
  `ListQuery` del schema de admin a esos parámetros, y en la web
  `src/backoffice/data-list/list-input.ts` hace lo inverso desde la URL. Así el helper y
  el `DataList` quedan iguales a los de iTuc.
- **Problemas**:
  - mypy no tipa `@strawberry.field(extensions=...)`; los resolvers son funciones del
    módulo asignadas con `strawberry.field(resolver=..., extensions=[...])`.
  - El primer evento publicado desde un módulo rompió un contrato del import-linter
    (imports indirectos al outbox); con permiso se le puso `allow_indirect_imports`.

### Configuración con secrets cifrados

- **Configuración declarada** en `app_config`: cada clave tiene tipo, valor por defecto
  y validación en código; los secrets se declaran `secret=True`.
- **Cifrado**: `uv add cryptography`, Fernet con `SETTINGS_ENCRYPTION_KEY` en
  `backend/.env`, una clave por entorno:
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
  Sin clave no se guarda nada que tenga un secret. Si la clave cambia, los secrets
  guardados se muestran como "No se puede leer: cargalo de nuevo". Los secrets son de
  solo escritura: la pantalla muestra que hay uno y sus últimos caracteres.
- **La callback** `https://<BACKEND_HOST>/accounts/oauth/<proveedor>/callback` queda fija
  y el backoffice la muestra para copiarla a la consola del proveedor (en GitHub, la
  "Authorization callback URL" de la app). El backend ahora lee `BACKEND_HOST` para
  armarla.
- **Caché de 30 segundos** por proceso; cada guardado escribe en `app_setting_changes`
  y publica `app_config.settings_changed`.
- **Pantalla**: el `ProviderForm` de iTuc, uno por pestaña.
- **Problemas**:
  - "No se pudo cargar la configuración" al probarlo a mano: la página pide dos campos en
    una operación y GraphQL los resuelve a la vez sobre la misma sesión de SQLAlchemy,
    que no admite dos consultas simultáneas. La carga de la caché se hace bajo un
    `asyncio.Lock`.
  - El historial guardaba `null` de JSON en lugar de `NULL`; se usó
    `JSONB(none_as_null=True)`.
  - `app_config` no podía importar los permisos de `backoffice_auth` (los módulos son
    independientes); los permisos pasaron a `app/core/backoffice_permissions.py`.

### Lo que agregó el cierre

- **IP del navegador en el bloqueo**: la web llega al backend por Traefik, así que el
  backend veía siempre la misma dirección. Se eligió un secreto compartido,
  `BACKOFFICE_PROXY_SECRET`, el mismo valor en `backend/.env` y `web/.env`: la web lo
  manda en `X-Backoffice-Proxy-Secret` junto con `X-Forwarded-For`, y el backend cree la
  dirección solo con ese secreto (proxy de confianza, RFC 7239). Sin él cuenta la
  dirección de quien llama, así nadie elige su propio contador.
- **Cookie solo en el backoffice**: la sesión vive en `Path=/<BACKOFFICE_PATH>`; al
  cerrar sesión también se borra la cookie vieja en `/`.
- **Sin cookie, la ruta GraphQL de la web da 404** y no llama al backend: ningún token
  llega al JavaScript de la página.
- **Actor `system`** para cambios hechos por código, con historial y evento como
  cualquier otro.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Super admin en el `.env` y operadores en la base, ninguno es usuario | ADR 0007 |
| 2 | Ruta secreta y 404 a todo sin sesión, salvo el `signIn` | ADR 0007, Requerimiento 0010 |
| 3 | Schema GraphQL de admin aparte, exportado a `admin_schema.graphql` | ADR 0007 |
| 4 | El backoffice actúa por los mismos servicios con un `Actor` | ADR 0007 |
| 5 | Bloqueo por IP y por usuario, contado en la base | Desarrollador |
| 6 | Roles cerrados en código, cada campo con exactamente un permiso | ADR 0007 |
| 7 | Operadores en el 0012, no en el 0010 | Desarrollador |
| 8 | La web adopta shadcn/ui, Base UI y Tailwind 4 de iTuc | Desarrollador, ADR 0010 |
| 9 | Helper de listas y `DataList` copiados de iTuc, con un adaptador de `ListQuery` | Implementación |
| 10 | Quitar un operador lo deja en `removed`; volver a agregarlo lo reactiva | Desarrollador |
| 11 | Contraseñas de al menos 12 caracteres, Argon2id | Desarrollador |
| 12 | Secrets de proveedores cifrados con Fernet y de solo escritura | ADR 0007 |
| 13 | Cada guardado de configuración escribe historial y un evento | Desarrollador |
| 14 | Permisos en `app/core/backoffice_permissions.py` | Implementación |
| 15 | Secreto compartido para creer la IP que manda la web | Cierre de la épica |
| 16 | Cookie de sesión solo en la ruta del backoffice | Cierre de la épica |
| 17 | Resolver en el cierre también lo que se proponía como requerimientos | Desarrollador |

## Mapa

```mermaid
flowchart LR
    BR[Navegador] -->|"/secret/..."| PX[proxy.ts de Next]
    PX --> PG[Páginas del backoffice]
    PG -->|fetch| BFF["Rutas api: sign-in, graphql, sign-out"]
    BFF -->|cookie como Bearer| AR[admin_router del backend]
    AR --> AS[Schema de admin]
    AS --> BA[backoffice_auth admin_api]
    AS --> AC[app_config admin_api]
    BA --> SVC1[Servicio de operadores]
    AC --> SVC2[Servicio de configuración]
    SVC1 --> DB[(PostgreSQL)]
    SVC2 --> DB
    SVC1 --> OB[(Outbox)]
    SVC2 --> OB
```

## Cómo funciona

### Ingreso

```mermaid
sequenceDiagram
    participant B as Navegador
    participant W as Next sign-in route
    participant A as admin_router
    participant S as BackofficeAuthService
    B->>W: usuario y contraseña
    W->>A: signIn con X-Forwarded-For y X-Backoffice-Proxy-Secret
    A->>S: sign_in con la IP de confianza
    S->>S: chequea bloqueo, compara contraseña
    S-->>A: SignedIn con token y vencimiento
    A-->>W: token
    W-->>B: cookie HttpOnly en la ruta del backoffice
```

### Un pedido con sesión

```mermaid
sequenceDiagram
    participant B as Navegador
    participant W as Next graphql route
    participant A as admin_router
    participant S as Servicio del módulo
    B->>W: operación GraphQL con la cookie
    W->>A: la operación con Authorization Bearer
    A->>A: valida el token y el session_version del operador
    A->>A: chequea el permiso del campo
    A->>S: llama al servicio con Actor.backoffice
    S-->>A: resultado, historial y evento en la misma transacción
    A-->>W: respuesta
    W-->>B: respuesta
```

### Guardar un secret de proveedor

```mermaid
sequenceDiagram
    participant P as Pantalla de proveedor
    participant S as AppConfigService
    participant D as Base
    P->>S: saveLoginProvider con Client ID y secret
    S->>S: valida y cifra el secret con Fernet
    S->>D: lee los valores guardados y escribe los que cambian
    S->>D: historial y evento settings_changed
    S->>S: vacía la caché
    S-->>P: proveedor con los últimos caracteres del secret
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.env.example` | Variables del backoffice, `SETTINGS_ENCRYPTION_KEY` y `BACKOFFICE_PROXY_SECRET`. |
| `admin_schema.graphql` (nuevo, generado) | Schema de admin exportado para la web. |
| `alembic/versions/20261119_0051_2622cd21ca6f_backoffice_sign_in_failures.py` (nuevo, generado) | Migración: intentos fallidos de ingreso. |
| `alembic/versions/20261120_1500_4378207b69ac_add_backoffice_operators.py` (nuevo, generado) | Migración: operadores y su historial. |
| `alembic/versions/20261120_1607_493142d4d3cf_add_app_setting_changes.py` (nuevo, generado) | Migración: historial de configuración y `updated_by_operator`. |
| `app/api/admin_context.py` (nuevo) | Contexto del schema de admin: sesión, actor, servicios. |
| `app/api/admin_router.py` (nuevo) | Endpoint `/<BACKOFFICE_PATH>/graphql`, su regla de 404, `client_ip` con el secreto del proxy. |
| `app/api/admin_schema.py` (nuevo) | Arma el schema de admin con los módulos y lista el permiso de cada campo. |
| `app/api/breaking_changes.py` | También compara `admin_schema.graphql` con el exportado. |
| `app/api/router.py` | Monta el router de admin. |
| `app/core/actor.py` (nuevo) | `Actor`: usuario, backoffice o system. |
| `app/core/admin_listing.py` (nuevo) | Input `ListQuery` de GraphQL convertido a los parámetros del helper. |
| `app/core/backoffice_permissions.py` (nuevo) | `Permission`, `ROLE_PERMISSIONS` y `requires`. |
| `app/core/config.py` | Variables del backoffice, la clave de cifrado, `backend_host`. |
| `app/core/errors.py` | Códigos `FORBIDDEN` y `BAD_LIST_QUERY`. |
| `app/core/listing.py` (nuevo) | Helper de listas de iTuc: columnas, filtros, orden, página. |
| `app/db/listing.py` (nuevo) | El lado SQL del helper: `fetch_page`. |
| `app/models/__init__.py` | Registra los modelos nuevos. |
| `app/modules/app_config/admin_api.py` (nuevo) | Proveedores de login y versiones mínimas en el schema de admin. |
| `app/modules/app_config/dependencies.py` | Arma el servicio con el cifrado. |
| `app/modules/app_config/models.py` | `AppSettingChange` y quién cambió cada valor. |
| `app/modules/app_config/repository.py` | Valores guardados e historial. |
| `app/modules/app_config/schemas.py` | Settings declaradas, secrets, errores de validación. |
| `app/modules/app_config/service.py` | Caché de 30 s con lock, cifrado, guardado con historial y evento. |
| `app/modules/backoffice_auth/__init__.py` (nuevo) | Módulo nuevo. |
| `app/modules/backoffice_auth/admin_api.py` (nuevo) | Ingreso, sesión y ABM de operadores. |
| `app/modules/backoffice_auth/dependencies.py` (nuevo) | Arma el servicio. |
| `app/modules/backoffice_auth/models.py` (nuevo) | Intentos fallidos, operadores, historial. |
| `app/modules/backoffice_auth/repository.py` (nuevo) | Consultas del módulo. |
| `app/modules/backoffice_auth/schemas.py` (nuevo) | Sesión, credenciales, resultados tipados. |
| `app/modules/backoffice_auth/service.py` (nuevo) | Ingreso con bloqueo, sesiones firmadas, ABM de operadores. |
| `pyproject.toml` | `argon2-cffi`, `cryptography` y contratos del import-linter. |
| `uv.lock` (generado) | Lockfile. |

Migraciones: `backoffice_sign_in_failures`, `add_backoffice_operators` y
`add_app_setting_changes`, generadas con `alembic revision --autogenerate`.

## Android

| Archivo | Qué hace |
|---|---|
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/generated/Tokens.kt` (generado) | Tokens nuevos; el grupo `backoffice` ya no llega. |

## iOS

| Archivo | Qué hace |
|---|---|
| `Packages/UI/Theme/Generated/Tokens.swift` (generado) | Tokens nuevos; el grupo `backoffice` ya no llega. |

## Web

| Archivo | Qué hace |
|---|---|
| `.env.example` | `BACKOFFICE_PATH`, `BACKEND_ADMIN_URL`, `BACKOFFICE_PROXY_SECRET`. |
| `codegen.ts` | Segundo destino de tipos para el schema de admin. |
| `components.json` (nuevo) | Configuración de shadcn. |
| `docker-compose.yml` | `pnpm install` al arrancar, así el volumen sigue el lockfile. |
| `e2e/backoffice-access.spec.ts-snapshots/backoffice-home-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-access.spec.ts-snapshots/backoffice-home-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-access.spec.ts-snapshots/backoffice-sign-in-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-access.spec.ts-snapshots/backoffice-sign-in-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-add-error-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-add-error-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-empty-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-empty-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-remove-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-remove-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-operators.spec.ts-snapshots/backoffice-operators-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-settings.spec.ts-snapshots/backoffice-settings-provider-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-settings.spec.ts-snapshots/backoffice-settings-provider-white-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-settings.spec.ts-snapshots/backoffice-settings-versions-dark-darwin.png` (nuevo) | Captura. |
| `e2e/backoffice-settings.spec.ts-snapshots/backoffice-settings-versions-white-darwin.png` (nuevo) | Captura. |
| `e2e/web-skeleton.spec.ts-snapshots/connection-error-dark-darwin.png` | Captura regenerada con los componentes nuevos. |
| `e2e/web-skeleton.spec.ts-snapshots/connection-error-white-darwin.png` | Captura regenerada. |
| `e2e/web-skeleton.spec.ts-snapshots/home-dark-darwin.png` | Captura regenerada. |
| `e2e/web-skeleton.spec.ts-snapshots/home-white-darwin.png` | Captura regenerada. |
| `e2e/web-skeleton.spec.ts-snapshots/update-dark-darwin.png` | Captura regenerada. |
| `e2e/web-skeleton.spec.ts-snapshots/update-white-darwin.png` | Captura regenerada. |
| `eslint.config.mjs` | `no-literal-style`; capas `src/components` y `src/backoffice`. |
| `package.json` | Dependencias del stack de iTuc. |
| `playwright.config.ts` | Variables del backoffice para los e2e. |
| `pnpm-lock.yaml` (generado) | Lockfile. |
| `postcss.config.mjs` (nuevo) | Tailwind 4 por PostCSS. |
| `src/app/(shell)/feed/page.tsx` | Import de `ComingSoon` en su nueva carpeta. |
| `src/app/(shell)/groups/page.tsx` | Ídem. |
| `src/app/(shell)/layout.tsx` | Import de `Navigation` en su nueva carpeta. |
| `src/app/(shell)/network/page.tsx` | Import de `ComingSoon`. |
| `src/app/(shell)/notifications/page.tsx` | Import de `ComingSoon`. |
| `src/app/(shell)/page.tsx` | Import de `ComingSoon`. |
| `src/app/(shell)/profile/page.tsx` | Import de `ComingSoon`. |
| `src/app/(shell)/sections.tsx` | Íconos de `lucide-react`. |
| `src/app/backoffice/(shell)/layout.tsx` (nuevo) | Shell con sesión y menú. |
| `src/app/backoffice/(shell)/operators/page.tsx` (nuevo) | Página de Operadores. |
| `src/app/backoffice/(shell)/page.tsx` (nuevo) | Portada del backoffice. |
| `src/app/backoffice/(shell)/settings/page.tsx` (nuevo) | Página de Configuración. |
| `src/app/backoffice/api/graphql/route.ts` (nuevo) | BFF del schema de admin; 404 sin cookie. |
| `src/app/backoffice/api/sign-in/route.ts` (nuevo) | BFF del ingreso: IP, secreto del proxy, cookie. |
| `src/app/backoffice/api/sign-out/route.ts` (nuevo) | Borra la cookie. |
| `src/app/backoffice/layout.module.css` (nuevo) | Nombres de shadcn sobre los tokens fijos del backoffice. |
| `src/app/backoffice/layout.tsx` (nuevo) | Layout raíz del backoffice. |
| `src/app/backoffice/sign-in/page.tsx` (nuevo) | Página de ingreso. |
| `src/app/globals.css` | Orden de Tailwind, shadcn y los temas. |
| `src/app/sign-in/page.tsx` | Import de `Message` en su nueva carpeta. |
| `src/backoffice/argentina-time.ts` (nuevo) | Fecha y hora en horario de Argentina (de iTuc). |
| `src/backoffice/auth/SignInForm.tsx` (nuevo) | Formulario de ingreso con bloqueo y errores. |
| `src/backoffice/auth/admin-request.ts` (nuevo) | Pedido tipado a la ruta GraphQL de la web. |
| `src/backoffice/auth/navigation.ts` (nuevo) | Entrar y salir recargando la página entera. |
| `src/backoffice/auth/operations.ts` (nuevo) | Operaciones de sesión. |
| `src/backoffice/auth/session.ts` (nuevo) | Cookie de sesión en la ruta del backoffice. |
| `src/backoffice/confirm-remove-dialog.tsx` (nuevo) | Diálogo de confirmación (de iTuc). |
| `src/backoffice/copy-button.tsx` (nuevo) | Botón copiar (de iTuc). |
| `src/backoffice/data-list/data-list.tsx` (nuevo) | `DataList` de iTuc. |
| `src/backoffice/data-list/filter-panel.tsx` (nuevo) | Panel de filtros (de iTuc). |
| `src/backoffice/data-list/list-input.ts` (nuevo) | URL de la lista convertida a `ListQuery`. |
| `src/backoffice/data-list/query.ts` (nuevo) | Orden, filtros y página en la URL (de iTuc). |
| `src/backoffice/list-pager.tsx` (nuevo) | Paginador (de iTuc). |
| `src/backoffice/operators/OperatorDialog.tsx` (nuevo) | Diálogo de agregar y editar operador. |
| `src/backoffice/operators/Operators.tsx` (nuevo) | Lista de operadores con `DataList`. |
| `src/backoffice/operators/operations.ts` (nuevo) | Operaciones de operadores. |
| `src/backoffice/settings/MinimumVersionsForm.tsx` (nuevo) | Versiones mínimas. |
| `src/backoffice/settings/Settings.tsx` (nuevo) | Pestañas de Configuración. |
| `src/backoffice/settings/login-providers-settings.tsx` (nuevo) | `ProviderForm` de iTuc. |
| `src/backoffice/settings/operations.ts` (nuevo) | Operaciones de configuración. |
| `src/backoffice/shell/BackofficeShell.tsx` (nuevo) | Shell: sesión, menú, permisos. |
| `src/backoffice/shell/BackofficeSidebar.tsx` (nuevo) | Menú lateral. |
| `src/backoffice/shell/Home.tsx` (nuevo) | Saludo de la portada. |
| `src/backoffice/shell/sections.ts` (nuevo) | Secciones y su permiso. |
| `src/components/ComingSoon.tsx` (nuevo) | "Próximamente" con Tailwind. |
| `src/components/Message.tsx` (nuevo) | Mensaje con Tailwind. |
| `src/components/Navigation.tsx` (movido desde `src/ui/Navigation.tsx`) | Navegación de la app con Tailwind. |
| `src/components/ui/button.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/checkbox.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/dialog.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/input.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/label.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/native-select.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/switch.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/table.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/tabs.tsx` (nuevo) | Primitivo de iTuc. |
| `src/components/ui/textarea.tsx` (nuevo) | Primitivo de iTuc. |
| `src/features/app_config/UpdateScreen.tsx` | Import de `Message`. |
| `src/features/health/ConnectionGate.module.css` (borrado) | Reemplazado por Tailwind. |
| `src/features/health/ConnectionGate.tsx` | Clases de Tailwind. |
| `src/generated/admin-graphql/fragment-masking.ts` (nuevo, generado) | Tipos del schema de admin. |
| `src/generated/admin-graphql/gql.ts` (nuevo, generado) | Tipos del schema de admin. |
| `src/generated/admin-graphql/graphql.ts` (nuevo, generado) | Tipos del schema de admin. |
| `src/generated/admin-graphql/index.ts` (nuevo, generado) | Tipos del schema de admin. |
| `src/generated/admin_schema.graphql` (nuevo, generado) | Copia del schema de admin. |
| `src/generated/tailwind-theme.css` (nuevo, generado) | Tokens como utilidades de Tailwind. |
| `src/generated/tokens.css` (generado) | Tokens. |
| `src/generated/tokens.ts` (generado) | Tokens. |
| `src/lib/utils.ts` (nuevo) | `cn`, como en iTuc. |
| `src/proxy.ts` (nuevo) | Reescribe la ruta secreta y da 404 a la interna. |
| `src/styles/theme-reset.css` (nuevo) | Borra lo que Tailwind trae por defecto. |
| `src/styles/theme.css` (nuevo) | Nombres de shadcn sobre nuestros roles. |
| `src/ui/BellIcon.tsx` (borrado) | Reemplazado por `lucide-react`. |
| `src/ui/Button.module.css` (borrado) | Reemplazado por el `button` de iTuc. |
| `src/ui/Button.tsx` (borrado) | Ídem. |
| `src/ui/ComingSoon.module.css` (borrado) | Pasó a `src/components/`. |
| `src/ui/ComingSoon.tsx` (borrado) | Ídem. |
| `src/ui/Message.module.css` (borrado) | Pasó a `src/components/`. |
| `src/ui/Message.tsx` (borrado) | Ídem. |
| `src/ui/Navigation.module.css` (borrado) | Reemplazado por Tailwind. |
| `tools/eslint-plugin-local.mjs` | Registra `no-literal-style`. |
| `tools/no-literal-style.mjs` (nuevo) | Regla de iTuc contra valores arbitrarios de estilo. |

## Tests

| Archivo | Qué prueba |
|---|---|
| `backend/tests/test_backoffice_access.py` | 0010: apagado sin variables, 404 sin sesión, ingreso, bloqueo, permisos por campo. |
| `backend/tests/test_backoffice_operators.py` | 0012: ABM, Argon2id, sesiones cortadas, historial, eventos, lista. |
| `backend/tests/test_backoffice_settings.py` | 0013: proveedores, cifrado, versiones mínimas, historial, caché. |
| `backend/tests/test_close_e02.py` | 0014: caché vieja, rol del operador, secreto del proxy, operador quitado, actor system. |
| `web/e2e/backoffice-access.spec.ts` | 0010: ruta secreta, ingreso, salir, capturas. |
| `web/e2e/backoffice-operators.spec.ts` | 0012: lista, agregar, quitar, capturas. |
| `web/e2e/backoffice-settings.spec.ts` | 0013: pestañas de proveedores y versiones, capturas. |
| `web/tests/backoffice-access.test.tsx` | 0010: proxy, rutas BFF, cookie, tokens fijos. |
| `web/tests/backoffice-close-e02.test.tsx` | 0014: secreto del proxy, 404 sin cookie, ruta de la cookie, mínimo del backend. |
| `web/tests/backoffice-operators.test.tsx` | 0012: `DataList`, diálogo, errores. |
| `web/tests/backoffice-settings.test.tsx` | 0013: formularios, secrets, errores por campo. |
| `web/tests/web-components-from-ituc.test.tsx` | 0011: stack instalado, tokens en Tailwind, regla de lint. |

## Cierre de la épica

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1 `sync_contracts` sin el schema de admin | regresión | El fixture escribe el schema de admin y espera los cinco archivos de la web. |
| F-2 el guardado comparaba contra la caché | refactor (bug) | Compara contra la base. |
| F-3 `admin_listing.py` en `app/api` | refactor | Pasó a `app/core`. |
| F-4 el rol del operador no se leía | refactor | La sesión toma el rol guardado. |
| F-5, F-6, F-8 documentos desactualizados | refactor | ADR 0007, ADR 0010, `CLAUDE.md`, skills y el 0013 corregidos. |
| F-7 la web repetía el mínimo de versión | refactor | Lo decide el backend. |
| F-9 el bloqueo veía la IP del proxy | requerimiento resuelto en el cierre | Secreto compartido `BACKOFFICE_PROXY_SECRET`. |
| F-10 un `signIn` por la ruta GraphQL devolvía el token | requerimiento resuelto en el cierre | 404 sin cookie. |
| F-11 la cookie viajaba a toda la web | requerimiento resuelto en el cierre | Cookie en la ruta del backoffice. |
| F-12 se podía editar un operador quitado | requerimiento resuelto en el cierre | `OPERATOR_REMOVED`. |
| F-13 `set` sin historial ni evento | requerimiento resuelto en el cierre | `Actor.system()`. |
| F-14 funciones de iTuc sin uso | refactor | Borradas. |

## Prueba manual

- Ingreso del super admin en local (navegador del desarrollador, 2026-11-18).
- Operadores: agregar, editar, quitar e ingresar como operador.
- Configuración: carga de la app de GitHub con su callback y guardado de versiones
  mínimas; ahí apareció el error de la sesión concurrente.

## Pendiente para lo que viene

- La revisión de épicas acordada: reordenarlas y sumar una épica de emails (recuperar
  contraseña), plantillas, un editor WYSIWYG y textos configurables, sin texto fijo en
  el frontend.
- Cada épica suma su sección al backoffice (ADR 0007 §8); los eventos, consumidores y
  dead letters llegan en la E10.
- El rol `operator` no tiene permisos todavía: cada sección nueva decide si lo tiene.
- Las capturas de Linux de la web se generan en Linux (CI).

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica, salvo las filas de abajo. | — |
| Layout del backoffice (`src/app/backoffice/layout.tsx`) | Ya no existe: el tema fijo lo ponen `src/app/backoffice/(shell)/layout.tsx` y `src/app/backoffice/sign-in/layout.tsx`, y el CSS está en `src/backoffice/theme.module.css`. | E03 (`v0.3.1`) |
| Contexto y permisos del API admin (`admin_context.py`, `backoffice_permissions.py`) | El contexto agrupa las consultas por fila con DataLoaders (overrides, íconos, temas de una versión); hay permisos nuevos `CATALOGUE`, `IMAGES`, `THEMES` y `RELEASES`, que tienen el super admin y los operadores. | E03 (`v0.3.1` a `v0.3.9`) |
| Compose del backend (`docker-compose.yml`) | El nombre del proyecto y de los routers sale de `COMPOSE_PROJECT_NAME` en `backend/.env`. | E05 (`v0.5.1`) |
| Backoffice: secciones y Ajustes (`sections.ts`, `Settings.tsx`, `backoffice_permissions.py`) | Hay sección Usuarios (permiso `USERS`, lista, detalle e interruptor Tester) y Ajustes tiene una cuarta pestaña, Eliminación de cuentas (días de gracia). Ajustes suma Red de contactos, Sugerencias y API; el menú suma Live (Ahora y Ajustes); Usuario suma las pestañas Contactos (con Historial) y Sugerencias, con la pestaña en la URL, y la acción Cambiar alias. | E06 (`v0.6.1`, `v0.6.3`), E08 (`v0.8.1`, `v0.8.3`, `v0.8.4`, `v0.8.6`) |
| Ingreso al backoffice (`src/app/backoffice/api/sign-in/route.ts`) | El secreto del proxy se llama `WEB_PROXY_SECRET` (antes `BACKOFFICE_PROXY_SECRET`), porque lo usa todo el web; la IP del navegador va además en `X-Web-Client-Address`, que el backend cree solo con ese secreto. | E08 (`v0.8.3`) |
| Botón de iTuc (`src/components/ui/button.tsx`) | Una etiqueta que no entra pasa a dos líneas (`whitespace-normal`, `max-w-full`, altura mínima), nunca se corta (regla R-ACTION-5); lo mismo en `Button.kt` y `Button.swift`. | E08 (`v0.8.5`) |
| `Actor` (`app/core/actor.py`) | Lleva también al usuario; los cambios de estado y tester de un usuario dejan fila en `user_changes` con el `Actor`. | E06 (`v0.6.1`, `v0.6.4`) |
