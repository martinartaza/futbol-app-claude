# E08 - Red de contactos: cómo se construyó la épica

Épica: [`epics/E08-contacts-network.md`](../epics/E08-contacts-network.md)
(versión `v0.8`, ADR 0002, 0003, 0006, 0014 y 0016). Proyectos: **backend, android, ios y
web**. Fecha: 2026-12-25.
Alcance: `git diff v0.7.2 v0.8.7` (972 archivos: 163 de android, 342 de ios, 328 de web, 87 de backend y 52 de tests).

## Qué resuelve

Cada usuario tiene un `@alias` y una red de contactos. Invita a otro por alias o con un
link que comparte en WhatsApp. El otro acepta o rechaza, y la invitación le llega al
instante si tiene la app abierta. La app le sugiere personas que quizás conozca. Es la
base del radar (E09: solo un contacto vota) y de los grupos (E11).

| Caso | Qué pasa |
|---|---|
| Invito a alguien por alias | Lo busco mientras escribo (desde 2 letras), toco Invitar; le sube el contador de la campana en vivo. |
| Me invitan | La fila Solicitudes en Notificaciones: Aceptar o Rechazar. Si rechazo, quien invitó sigue viendo "Enviada" (rechazo silencioso). |
| Invitaciones cruzadas | Si A invita a B mientras B ya invitó a A, la segunda acepta la primera. |
| Bloqueo | Solo de un lado; el bloqueado no me encuentra ni me ve sugerido. Solo quien bloqueó desbloquea. |
| Comparto mi link | WhatsApp con texto, enlace y una tarjeta de vista previa con mi foto; quien lo abre toca "Sumarme a su red". |
| Cambio mi alias | El viejo queda reservado para mí 14 días; 2 cambios cada 14 días. |
| Sugerencias | Contactos en común y otras señales, un lote fijo por día; puedo descartar o dejar de aparecer. |
| Abuso de la API | Cada operación tiene forma acotada, solo corren las registradas, y hay límites por cuenta e IP. |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.8.1` | [`requirements/0044-contacts.md`](../requirements/0044-contacts.md) | Contactos, alias, solicitudes, bloqueo, búsqueda mientras se escribe, en los tres clientes y el backoffice. |
| `v0.8.2` | [`bugs/B003-android-crash-on-local-database-upgrade.md`](../bugs/B003-android-crash-on-local-database-upgrade.md) | Android se cerraba al subir la versión de la base local. |
| `v0.8.3` | [`requirements/0045-api-protection.md`](../requirements/0045-api-protection.md) | Forma acotada, trusted documents por build y límites por cuenta e IP. |
| `v0.8.4` | [`requirements/0046-live-updates.md`](../requirements/0046-live-updates.md) | WebSocket con señales chicas: la invitación llega sola. |
| `v0.8.5` | [`requirements/0047-invite-links.md`](../requirements/0047-invite-links.md) | Link personal firmado, página pública con vista previa, App Links en Android. |
| `v0.8.6` | [`requirements/0048-suggestions.md`](../requirements/0048-suggestions.md) | Personas que quizás conozcas. |
| `v0.8.7` | [`requirements/0049-close-e08.md`](../requirements/0049-close-e08.md) | Cierre: suite completa, revisión de arquitectura y 24 hallazgos resueltos. |

## Cómo se implementó

### Contactos y alias

- **Una fila por par** en `contacts` (`user_low_id < user_high_id`) con estado,
  `requested_by_id`, `blocked_by_id` y su historial en `contact_changes` (ADR 0002). La
  máquina de estados (`pending`, `active`, `declined`, `removed`, `blocked`) vive solo en
  `NetworkService`. Lo que ve cada lado (Contacto, Recibida, Enviada, Bloqueado, nada) lo
  calcula una sola función, `viewer_state`, y las listas se filtran con ella.
- **Alias**: se pesó dejar libre el alias anterior apenas se cambia. Se eligió la
  cuarentena de Instagram y Twitter: queda reservado 14 días para su dueño y buscarlo
  responde como si no existiera. A quien no tiene alias se le genera uno al entrar, y el
  trabajo `accounts.assign_missing_aliases` lo hace para quien no vuelve. Ese trabajo
  reusa la misma función, así que no hizo falta copiar la regla en una migración de datos.
- **Solicitudes como Instagram**: una fila arriba de Notificaciones, bajo la campana, en
  vez de una pestaña propia.
- **Búsqueda mientras se escribe**: el usuario la pidió al probar. Va desde 2 letras y
  300 ms después de la última tecla. El backend usa `searchPeople` con la extensión
  `pg_trgm` e índices GIN sobre el alias y el nombre sin acentos. La expresión es la
  misma en el índice y en la consulta, y `EXPLAIN` confirmó que el índice se usa.
- **El alias se edita en el lugar**, igual que el nombre. Primero se abría en un modal,
  y el usuario notó que la pantalla tenía dos formas de editar. Quedó como regla
  **R-FORM-7** del ADR 0012.
- **Android con un solo `onAction` tipado**. detekt marcó demasiados parámetros, y se
  pesaron tres salidas: aflojar la regla para todos los `@Composable`, `@Suppress` en
  cada función, o un callback con la acción tipada. El usuario eligió la tercera, que es
  flujo de datos unidireccional y deja a Android igual que iOS.
- **Problemas**:
  - `alembic_utils` compara un trigger creándolo, y la tabla todavía no existía. Por eso
    hay dos migraciones: primero las tablas, después el trigger.
  - La extensión `pg_trgm` se declaró como entidad (`PGExtension`), así la migración sale
    entera por autogenerate.
  - `syncUsers` ahora suma las personas que cambiaron de vínculo aunque su propio
    `sync_xid` sea viejo. Para eso nació el cursor `d:<floor>:<since>:<xid>:<id>`, y los
    cursores viejos siguen valiendo.

```bash
docker compose exec backend alembic revision --autogenerate -m "contacts_and_alias"
python3 ../scripts/run_locked.py -- docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "contacts_sync_trigger"
python3 ../scripts/run_locked.py -- docker compose exec backend alembic check
```

### Protección de la API (ADR 0016)

- **Forma acotada** (`app/api/shape.py`): profundidad, costo, `first` obligatorio y con
  techo, y alias. La primera fórmula de costo ("cada campo cuesta 1") dejaba afuera el
  sync real de 100 contactos. Se pasó al conteo de nodos de la API GraphQL de GitHub:
  cuestan solo los campos de objeto o lista, y `first` multiplica.
- **Trusted documents**: cada build registra los hashes de sus operaciones, y fuera de
  local solo corre un hash registrado.
  - En la web se pesó que el navegador mandara el hash (APQ de Apollo). Se eligió que lo
    haga el servidor de Next.js (*backend for frontend*): normaliza el texto con
    `@graphql-tools/documents`, busca el hash en su manifiesto y al backend le manda solo
    el hash.
  - Android usa `operationManifestConnection` y una tarea `Copy`; iOS usa
    `operationDocumentFormat: ["operationId"]`.
  - El registro abre una sesión del rol `build` con la clave `OPERATIONS_REGISTRATION_KEY`.
- **La IP del navegador**. El web la reenvía con un secreto compartido
  (`WEB_PROXY_SECRET`). En staging, Traefik reescribe `X-Forwarded-For` y Vercel no tiene
  IPs fijas para declararlo de confianza. Por eso el web manda además
  `X-Web-Client-Address`, el patrón `True-Client-IP` de los CDN.
- **Límites** por cuenta y por IP en la tabla UNLOGGED `rate_limit_counters`. Responden
  `429` y `RATE_LIMITED`. Los cupos de negocio (invitar, buscar) se declaran en el
  servicio dueño, con `app/core/quotas.py`.
- **Problemas**:
  - El preset `client` del codegen ponía el prefijo `sha256:` y rompía los tipos. Se
    resolvió con el plugin propio `tools/codegen-persisted-documents.mjs`.
  - El web arrancó antes que el backend y no se registró. `instrumentation.ts` ahora
    reintenta cada 5 s durante 5 minutos.
  - En staging, Vercel había desplegado sin la clave de registro y todo daba
    `UNKNOWN_OPERATION`.

```bash
python3 scripts/register_operations.py local
(set -a; . ./.env.release; set +a; python3 scripts/register_operations.py staging)
```

### Actualizaciones en vivo (ADR 0006)

- **Cómo se autentica el socket web**. El navegador no tiene el token (está en cookies
  `HttpOnly`) y Vercel no sostiene WebSockets. Se pesó una cookie compartida con el
  backend, que no sirve porque los dominios no son fijos. Se eligió un ticket de un solo
  uso que pide el servidor de Next.js (`/api/live-ticket`).
- **Varias pestañas**. El usuario propuso el modelo de WhatsApp ("abierto en otra
  pestaña"). Se eligió un solo socket por navegador, compartido con Web Locks y
  `BroadcastChannel`: cuesta lo mismo y todas las pestañas siguen andando.
- **Límite de 2 conexiones** por usuario (teléfono y notebook). La conexión nueva cierra
  la más vieja con `4409`, para que una reconexión no quede rechazada.
- **El protocolo a mano**. El manejador de Strawberry no deja decidir credenciales,
  límites ni códigos de cierre, así que `live_router.py` habla `graphql-transport-ws`.
  La suscripción corre igual por `Schema.subscribe`, con las mismas extensiones de
  versión mínima, trusted documents y forma.
- **Las piezas**:
  - el `LiveHub` de cada proceso escucha `LISTEN/NOTIFY` (puerto `LiveChannel`);
  - el consumidor `live.updates` convierte cada evento en señales por usuario;
  - los clientes, al recibir una señal, vuelven a consultar.
- **Instalación**: `uv add --dev httpx-ws asgi-lifespan`. La variable `WEB_ORIGINS`
  reemplazó a `IMAGES_UPLOAD_ORIGINS`, que repetía el mismo valor.
- **Problemas**:
  - Solicitudes mostraba la lista vieja: se leía de la caché al abrirse. Pasó a
    `cache-and-network` (*stale-while-revalidate*, RFC 5861).
  - En Android, `advanceUntilIdle()` no corre `backgroundScope` y se cambió a
    `runCurrent()`.
  - En iOS 17, el iterador a mano de `AsyncStream` no compila, así que se lee con
    `for await`.

```bash
docker compose restart backend worker   # desde backend/
docker compose restart web              # desde web/: registra su manifiesto
```

### Links de invitación

- **Un link personal reutilizable**, como los de grupos de WhatsApp: el caso real es
  tirarlo en el grupo de la semana. Lo acotan el vencimiento (7 días), "Restablecer
  enlace" y un tope de 20 altas por día.
- **Abrir el link no suma: suma tocar "Sumarme a su red"**. Así la vista previa de
  WhatsApp y el prefetch del navegador, que hacen GET, no dan altas (RFC 9110, métodos
  seguros).
- **Hash o token firmado**. La épica decía "hasheado", pero un hash no permite volver a
  mostrar el mismo link. Se eligió un token HMAC `<id>.<firma>` (`network/links.py`): la
  base guarda solo la fila, y una copia de la base no alcanza para fabricar links.
- **iOS sin cuenta paga de Apple**, así que sin Universal Links. El link abre Safari, la
  web hace todo el flujo y ofrece "Abrir en la app" con el esquema propio. Android
  verifica sus App Links con `/.well-known/assetlinks.json`, que se sirve desde
  `ANDROID_CERT_SHA256`.
- **Variables sin duplicados**. `INVITE_LINK_BASE_URL` repetía `WEB_ORIGINS` más `/i/`
  y se calcula en código. En la web, `ANDROID_APP_ID` e `IOS_APP_SCHEME` se unieron en
  `APP_ID`. De ahí nació la skill `env-variables` (DRY).
- **Problemas**:
  - Autogenerate no detecta un `CheckConstraint` nuevo en una tabla que ya existe; las dos
    CHECK se agregaron a mano, con permiso.
  - `invitationPlatform` estaba en un archivo `"use client"` y la página de servidor no
    podía llamarlo.
  - En Android el estado quedaba en Loading con `WhileSubscribed`, y se cambió a
    `Eagerly`.

### Compartir y la vista previa

- **Compartir en la web**. La Web Share API abre el menú de macOS sin WhatsApp. Se
  pusieron tres botones: WhatsApp (`wa.me/?text=`), Instagram (copia y abre el inbox,
  porque no acepta texto) y Copiar. Los logos vienen de Simple Icons (CC0) y se dibujan en
  `currentColor` para respetar los tokens. Android e iOS usan la hoja del sistema.
- **La imagen de 1200×630** sale de `next/og` (`ImageResponse`), con el protocolo Open
  Graph. Problemas que hubo que resolver:
  - el generador no lee `woff2` ni fuentes variables, así que van Inter 400 y 700 en `woff`;
  - no resuelve variables CSS, así que `sync_contracts.py` genera `TOKEN_VALUES`;
  - no decodifica WebP, que es el formato de las fotos (ADR 0009). `sharp` las convierte a
    PNG.
- **Reutilizable desde el primer uso**. Se habló de la regla de tres (Fowler). El usuario
  decidió generalizar ya, porque invitar a un partido o a una cancha es seguro. Quedaron
  `ShareLinkButtons`, `SharePreview` y `core/share/`.
- **El botón cortado** en el celular ("Sumarme a la red de @alias-largo") se resolvió con
  la etiqueta corta "Sumarme a su red", y el `Button` común pasa a dos líneas cuando no
  entra. Quedó como regla **R-ACTION-5**.

### Sugerencias

- **Dónde se ven**. Una sección arriba de la lista rompía R-SCREEN-1 (una lista por
  pantalla). Se usó una fila "Sugerencias" que encabeza Contactos y abre su pantalla, el
  mismo patrón de Solicitudes.
- **El lote del día** se arma cuando se pide, no con un proceso nocturno para todos. Así
  no se calcula para quien no entra. El día es UTC.
- **Contactos en común** es el cierre triádico de Granovetter, la base de "Personas que
  quizás conozcas" de Facebook y LinkedIn. El índice de Adamic-Adar se dejó afuera: con
  grupos chicos alcanza la cuenta simple.
- **Ajustes en su propia pestaña** del backoffice, con `NumberSettingsForm` compartido
  con Live.
- **Seguir perfiles públicos** salió de esta charla y quedó como épica nueva, E19.
- La consulta `suggestions` escribe el lote. Es una excepción de transacción aprobada en
  la skill `backend-architecture`.

### B003: la base local de Android al subir de versión

`fallbackToDestructiveMigrationOnDowngrade` anulaba a `fallbackToDestructiveMigration`,
y la app se cerraba al pasar de la versión 1 a la 2. Se borró esa línea. La prueba a mano
fue `PRAGMA user_version=1` con `adb root` y `sqlite3` en el emulador.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Contacto simétrico, una fila por par, sin borrar, con historial y eventos | ADR 0002 |
| 2 | Alias reservado 14 días, 2 cambios cada 14 días | Desarrollador (Instagram, Twitter) |
| 3 | Rechazo silencioso, reinvitar a los 21 días de cancelar | Desarrollador (LinkedIn) |
| 4 | Solicitudes como fila de Notificaciones | Desarrollador (Instagram) |
| 5 | Búsqueda mientras se escribe con trigramas | Desarrollador, al probar 0044 |
| 6 | El alias se edita en el lugar (R-FORM-7) | Desarrollador, al probar 0044 |
| 7 | Hash por el servidor del web, solo hashes registrados | Requerimiento 0045, ADR 0016 |
| 8 | Costo por nodos, como GitHub | Implementación |
| 9 | `X-Web-Client-Address` con secreto | Desarrollador, en staging |
| 10 | Ticket de un solo uso para el socket web | Requerimiento 0046 |
| 11 | Un socket por navegador | Desarrollador (WhatsApp) |
| 12 | 2 conexiones por usuario, la nueva cierra la vieja | Desarrollador |
| 13 | Link personal reutilizable, firmado con HMAC | Requerimiento 0047 |
| 14 | Sumar con un toque, nunca al abrir | Requerimiento 0047 (RFC 9110) |
| 15 | iOS por la web y el esquema propio | Desarrollador (sin cuenta paga) |
| 16 | WhatsApp, Instagram y Copiar en la web | Desarrollador |
| 17 | Compartir reutilizable ya | Desarrollador |
| 18 | Etiquetas cortas y fijas (R-ACTION-5) | Desarrollador, en staging |
| 19 | Sugerencias en una fila, lote del día al pedirlo | Requerimiento 0048 |
| 20 | Sin variables derivadas (skill `env-variables`) | Desarrollador |
| 21 | `LiveService`, contratos de `app.live`, excepciones de transacción | Cierre de la épica |

## Mapa

```mermaid
flowchart LR
    U[Usuario] --> W[Web Next.js]
    U --> A[Android]
    U --> I[iOS]
    W --> BFF[api graphql del web]
    BFF --> G[GraphQL backend]
    A --> G
    I --> G
    G --> SH[Forma, trusted documents y límites]
    SH --> N[network: contactos, links, sugerencias]
    SH --> AC[accounts: alias]
    N --> O[(outbox)]
    O --> WK[worker: live.updates]
    WK --> CH[LISTEN NOTIFY]
    CH --> HUB[LiveHub]
    HUB --> WS[socket graphql]
    WS --> W
    WS --> A
    WS --> I
```

## Cómo funciona

### Una invitación llega en vivo

```mermaid
sequenceDiagram
    participant A as Quien invita
    participant API as GraphQL
    participant N as NetworkService
    participant WK as Worker
    participant HUB as LiveHub
    participant B as Invitado
    A->>API: inviteContact
    API->>N: invite
    N->>N: estado y historial
    N->>N: evento network.contact_invited
    WK->>WK: live.updates calcula destinatarios
    WK->>HUB: NOTIFY con la señal CONTACTS
    HUB->>B: myUpdates CONTACTS
    B->>API: vuelve a pedir el contador y las listas
```

### Alguien abre mi link

```mermaid
sequenceDiagram
    participant WA as WhatsApp
    participant WEB as Página i token
    participant B as Invitado
    participant API as GraphQL
    WA->>WEB: GET de la vista previa
    WEB-->>WA: metadatos e imagen Open Graph
    B->>WEB: abre el enlace
    WEB-->>B: tarjeta y Sumarme a su red
    B->>WEB: inicia sesión si hace falta
    B->>API: joinByInviteLink
    API-->>B: Ahora es tu contacto
```

### Una operación pasa la protección

```mermaid
sequenceDiagram
    participant NAV as Navegador
    participant BFF as Servidor del web
    participant API as Backend
    NAV->>BFF: texto de la operación
    BFF->>BFF: impresión canónica y hash
    BFF->>API: solo el hash, IP con secreto
    API->>API: hash registrado
    API->>API: forma, costo y límites
    API-->>BFF: datos o RATE_LIMITED
    BFF-->>NAV: respuesta
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.env.example` | Variables nuevas: `WEB_PROXY_SECRET`, `OPERATIONS_REGISTRATION_KEY`, `TRUSTED_PROXIES`, `WEB_ORIGINS` (reemplaza a `IMAGES_UPLOAD_ORIGINS`), `INVITE_LINK_SIGNING_KEY`. |
| `admin_schema.graphql` | Esquema del backoffice, generado con `strawberry export-schema`. |
| `alembic/versions/20261220_0302_b249bfa0a4ab_contacts_and_alias.py` (nuevo) | Migración autogenerada: `rate_limit_counters`, `alias_holds`, `contacts`, `contact_changes`, `users.alias`. |
| `alembic/versions/20261220_0303_e03b4113c944_contacts_sync_trigger.py` (nuevo) | Migración autogenerada: Trigger `contacts_sync_xid`. |
| `alembic/versions/20261220_1217_b957b4820eae_users_search_trigram_indexes.py` (nuevo) | Migración autogenerada: `pg_trgm` e índices GIN del alias y del nombre sin acentos. |
| `alembic/versions/20261220_1600_3a92a0027d9c_add_registered_operations.py` (nuevo) | Migración autogenerada: Operaciones registradas por build. |
| `alembic/versions/20261222_0347_7cff3db092ea_live_updates.py` (nuevo) | Migración autogenerada: `live_connections` y `live_connection_peaks`. |
| `alembic/versions/20261222_1817_3a52ea5a4cf3_invite_links.py` (nuevo) | Migración autogenerada: `invite_links`, origen del contacto, dos CHECK agregadas con permiso. |
| `alembic/versions/20261225_1252_aaba68f3ba70_add_suggestions.py` (nuevo) | Migración autogenerada: Las tres tablas de sugerencias. |
| `app/api/admin_context.py` | Contexto del backoffice: páginas de contactos y sugerencias, y `LiveService`. |
| `app/api/admin_router.py` | Endpoint del backoffice: dirección del cliente y servicio en vivo. |
| `app/api/admin_schema.py` | Arma el esquema admin con red, en vivo, operaciones y ajustes de API. |
| `app/api/client_address.py` (nuevo) | IP del navegador: `X-Web-Client-Address` o `X-Forwarded-For`, creídos solo con el secreto del web o desde un proxy de confianza. |
| `app/api/context.py` | Contexto cliente: DataLoader `people`, plataforma, versión y dirección. |
| `app/api/depth.py` (borrado) | Borrado: el límite de profundidad pasó a `shape.py`. |
| `app/api/live_router.py` (nuevo) | El socket `/graphql`: `graphql-transport-ws` a mano, ticket, límites y códigos de cierre `4401`, `4403`, `4409`, `4429`. |
| `app/api/rate_limits.py` (nuevo) | Límite general por cuenta y por IP: responde `429` y `RATE_LIMITED`. |
| `app/api/router.py` | Monta el socket y el middleware de límites. |
| `app/api/schema.py` | Suma red y en vivo, y las extensiones de forma y trusted documents. |
| `app/api/shape.py` (nuevo) | Forma acotada de cada operación: profundidad, costo, `first` obligatorio y acotado, alias. |
| `app/consumers.py` | Raíz de composición de los consumidores: suma red, alias faltantes y `live.updates`. |
| `app/core/backoffice_permissions.py` | Permisos nuevos de red, en vivo y API. |
| `app/core/config.py` | Ajustes nuevos del entorno (proxy, registro, orígenes web, firma de links). |
| `app/core/errors.py` | Códigos nuevos: `RATE_LIMITED`, `PAGE_TOO_LARGE`, `PAGE_TOO_SMALL`, `UNKNOWN_OPERATION`. |
| `app/core/quotas.py` (nuevo) | Cupos de negocio por clave con ventana fija (`consume`). |
| `app/db/rate_limits.py` (nuevo) | Tabla `rate_limit_counters` (UNLOGGED) y el contador con un upsert. |
| `app/db/session.py` | Alias `DatabaseSession` y `sessionmaker_of`, para el socket sin SQLAlchemy en `app.api`. |
| `app/db/sync.py` | `sync_page` con filas forzadas y el cursor de delta `d:<floor>:<since>:<xid>:<id>`. |
| `app/live/__init__.py` (nuevo) | Paquete de actualizaciones en vivo. |
| `app/live/adapters/__init__.py` (nuevo) | Adaptadores en vivo. |
| `app/live/adapters/postgres.py` (nuevo) | `LiveChannel` sobre `LISTEN/NOTIFY` de PostgreSQL. |
| `app/live/admin_api.py` (nuevo) | `liveNow` y los ajustes en vivo del backoffice. |
| `app/live/api.py` (nuevo) | Suscripción `myUpdates`: señales chicas, los clientes vuelven a consultar. |
| `app/live/consumers.py` (nuevo) | Consumidor `live.updates`: de cada evento a las señales de cada usuario. |
| `app/live/dependencies.py` (nuevo) | Arma `LiveService` (cierre 0049). |
| `app/live/hub.py` (nuevo) | `LiveHub` por proceso de la API: escucha el canal y reparte a los sockets abiertos; latido. |
| `app/live/jobs.py` (nuevo) | Trabajos: conexiones muertas y pico de conexiones por hora. |
| `app/live/models.py` (nuevo) | Tablas `live_connections` (UNLOGGED) y `live_connection_peaks`. |
| `app/live/ports.py` (nuevo) | Puerto `LiveChannel`. |
| `app/live/repository.py` (nuevo) | Consultas de conexiones abiertas y picos. |
| `app/live/schemas.py` (nuevo) | Temas, señales y `LiveSettings`. |
| `app/live/service.py` (nuevo) | `LiveService`: cupo por IP, límite por usuario (cierra la más vieja), abrir, cerrar, contar (cierre 0049). |
| `app/main.py` | Arranca y frena el hub en el lifespan. |
| `app/models/__init__.py` | Registra los modelos nuevos para Alembic. |
| `app/modules/accounts/admin_api.py` | Columna y búsqueda por alias, Cambiar alias desde el backoffice. |
| `app/modules/accounts/api.py` | `alias` en `User` y la mutación `updateMyAlias`. |
| `app/modules/accounts/consumers.py` | Registra el trabajo de alias faltantes. |
| `app/modules/accounts/dependencies.py` | `access_token_user`: el límite por cuenta lee solo la firma del token. |
| `app/modules/accounts/jobs.py` | `accounts.assign_missing_aliases`: alias para quien no volvió a entrar. |
| `app/modules/accounts/models.py` | Columna `users.alias` (`uq_users_alias`) y tabla `alias_holds`. |
| `app/modules/accounts/repository.py` | Consultas del alias, su reserva y la búsqueda con trigramas. |
| `app/modules/accounts/schemas.py` | Resultados de `updateMyAlias` y evento `accounts.user_alias_changed`. |
| `app/modules/accounts/service.py` | `ensure_alias`, `change_alias` (reglas, reserva, límite, historial), `find_by_alias`, `MissingAliasesService`. |
| `app/modules/accounts/tokens.py` | `expires_at` del token de acceso, para el ticket del socket. |
| `app/modules/app_config/admin_api.py` | Formularios de ajustes: Red de contactos, Sugerencias, API, Live. |
| `app/modules/app_config/dependencies.py` | Profundidad por defecto desde `GRAPHQL_MAX_DEPTH`. |
| `app/modules/app_config/generated_texts.py` | Textos generados por `sync_contracts.py`. |
| `app/modules/app_config/schemas.py` | Ajustes declarados nuevos (`network.*`, `api.*`, `live.*`, sugerencias). |
| `app/modules/app_config/service.py` | Guarda cada grupo de ajustes junto. |
| `app/modules/app_config/text_contract.json` | Contrato de textos, generado. |
| `app/modules/app_config/token_contract.json` | Contrato de tokens, generado. |
| `app/modules/backoffice_auth/schemas.py` | Rol `build` de la sesión de registro. |
| `app/modules/backoffice_auth/service.py` | `build_session`: la clave de registro abre una sesión con permiso `RELEASES`. |
| `app/modules/images/router.py` | Las subidas leen `WEB_ORIGINS`. |
| `app/modules/network/__init__.py` (nuevo) | Módulo nuevo `network`. |
| `app/modules/network/admin_api.py` (nuevo) | Backoffice: contactos de un usuario con su historial, links, sugerencias. |
| `app/modules/network/api.py` (nuevo) | API cliente: `contacts`, `searchPeople`, `person`, acciones, links, `suggestions`. |
| `app/modules/network/consumers.py` (nuevo) | Consumidor de `accounts.user_deleted`. |
| `app/modules/network/dependencies.py` (nuevo) | Arma `NetworkService` con sus cupos. |
| `app/modules/network/links.py` (nuevo) | Token firmado `<id>.<firma>` (HMAC-SHA256, RFC 2104). |
| `app/modules/network/live.py` (nuevo) | Destinatarios de las señales de contactos: solo quien vio cambiar algo. |
| `app/modules/network/models.py` (nuevo) | Tablas `contacts`, `contact_changes`, `invite_links`, `suggestion_signals`, `suggestion_batches`, `suggestion_dismissals`. |
| `app/modules/network/repository.py` (nuevo) | Consultas de contactos, links y señales de sugerencia. |
| `app/modules/network/schemas.py` (nuevo) | Estados, vistas, resultados tipados y eventos `network.*`. |
| `app/modules/network/service.py` (nuevo) | `NetworkService`: máquina de estados, `viewer_state`, permisos, cupos, links, sugerencias. |
| `app/modules/operations/__init__.py` (nuevo) | Módulo nuevo `operations` (trusted documents). |
| `app/modules/operations/admin_api.py` (nuevo) | Registro de operaciones por build y su lista en el backoffice. |
| `app/modules/operations/costs.py` (nuevo) | Costo de una operación: nodos de objeto y lista, `first` multiplica (como GitHub). |
| `app/modules/operations/dependencies.py` (nuevo) | Arma `OperationsService`. |
| `app/modules/operations/models.py` (nuevo) | Tablas de operaciones registradas y builds. |
| `app/modules/operations/repository.py` (nuevo) | Consultas de hashes registrados. |
| `app/modules/operations/schemas.py` (nuevo) | Manifiesto y resultados del registro. |
| `app/modules/operations/service.py` (nuevo) | `OperationsService`: registra un manifiesto, resuelve un hash. |
| `compose.override.yml` | Local: login de desarrollo encendido. |
| `pyproject.toml` | Dependencias de desarrollo y los contratos de import-linter de `app.live` (cierre 0049). |
| `schema.graphql` | Esquema cliente, generado: red, alias, sugerencias, links, `myUpdates`. |
| `uv.lock` | Lock de `uv`: `httpx-ws` y `asgi-lifespan` para los tests del socket. |

Migraciones, todas con `alembic revision --autogenerate`: `contacts_and_alias`,
`contacts_sync_trigger`, `users_search_trigram_indexes`, `add_registered_operations`,
`live_updates`, `invite_links` (las dos CHECK agregadas a mano, con permiso) y
`add_suggestions`.

## Android

| Archivo | Qué hace |
|---|---|
| `.env.example` | `WEB_HOST` y `WEB_HOST_RELEASE` para los App Links. |
| `app/build.gradle.kts` | `WEB_HOST` al `BuildConfig` y al manifiesto, manifiesto de operaciones (`:app:operationsManifest`). |
| `app/src/main/AndroidManifest.xml` | Filtro verificado de App Links para `https://<WEB_HOST>/i/` y el esquema propio. |
| `app/src/main/graphql/core/live/Live.graphql` (nuevo) | Operaciones del socket: ticket y `MyUpdates`. |
| `app/src/main/graphql/features/accounts/Accounts.graphql` | Alias en las operaciones de cuenta. |
| `app/src/main/graphql/features/accounts/Profile.graphql` | Alias en Perfil y `UpdateMyAlias`. |
| `app/src/main/graphql/features/network/InviteLinks.graphql` (nuevo) | Operaciones del link de invitación. |
| `app/src/main/graphql/features/network/Network.graphql` (nuevo) | Operaciones de contactos. |
| `app/src/main/graphql/features/network/Suggestions.graphql` (nuevo) | Operaciones de sugerencias. |
| `app/src/main/graphql/schema.graphql` | Copia generada del esquema. |
| `app/src/main/java/app/base/AppShell.kt` | Recibe las secciones de red y dibuja la campana arriba. |
| `app/src/main/java/app/base/MainActivity.kt` | Pasa las secciones y el link pendiente. |
| `app/src/main/java/app/base/MainApplication.kt` | `startLive()`. |
| `app/src/main/java/app/base/core/database/LocalDatabase.kt` | Versión 2 (`users.alias`, `contacts`) y el arreglo de B003. |
| `app/src/main/java/app/base/core/live/LiveConnection.kt` (nuevo) | Socket OkHttp con `graphql-transport-ws` y reconexión. |
| `app/src/main/java/app/base/core/live/LiveModule.kt` (nuevo) | Hilt del socket. |
| `app/src/main/java/app/base/core/live/LiveSignals.kt` (nuevo) | Señales por tema, y `contactsChanges()` para que las features no vean `LiveTopic` (cierre 0049). |
| `app/src/main/java/app/base/core/live/LiveTriggers.kt` (nuevo) | Abre el socket solo en primer plano, con sesión y con conexión. |
| `app/src/main/java/app/base/core/network/ApolloClient.kt` | Manda solo el hash de la operación. |
| `app/src/main/java/app/base/features/accounts/AccountsNavigation.kt` | Expone el alias de Perfil. |
| `app/src/main/java/app/base/features/accounts/AliasEditState.kt` (nuevo) | Estado de la edición del alias. |
| `app/src/main/java/app/base/features/accounts/AliasEditor.kt` (nuevo) | Reglas de entrada del alias. |
| `app/src/main/java/app/base/features/accounts/AliasViewModel.kt` (nuevo) | View model del alias. |
| `app/src/main/java/app/base/features/accounts/ProfileAccount.kt` | Fila `@alias` en Perfil. |
| `app/src/main/java/app/base/features/accounts/ProfileAlias.kt` (nuevo) | El alias editado en el lugar (R-FORM-7). |
| `app/src/main/java/app/base/features/accounts/ProfileScreen.kt` | Slot `extra` (el interruptor de sugerencias). |
| `app/src/main/java/app/base/features/accounts/data/AccountsModule.kt` | Hilt de la API del alias. |
| `app/src/main/java/app/base/features/accounts/data/ApolloAliasApi.kt` (nuevo) | `UpdateMyAlias` por Apollo. |
| `app/src/main/java/app/base/features/accounts/data/ApolloProfileApi.kt` | Perfil con alias. |
| `app/src/main/java/app/base/features/accounts/data/ApolloUsersType.kt` | Sync de usuarios con alias. |
| `app/src/main/java/app/base/features/network/BlockedScreen.kt` (nuevo) | Bloqueados. |
| `app/src/main/java/app/base/features/network/ContactsScreen.kt` (nuevo) | Contactos, con las filas Solicitudes y Sugerencias. |
| `app/src/main/java/app/base/features/network/ContactsSyncType.kt` (nuevo) | Contactos en el sync de la base local. |
| `app/src/main/java/app/base/features/network/ContactsUiState.kt` (nuevo) | Estados de la pantalla de contactos. |
| `app/src/main/java/app/base/features/network/ContactsViewModel.kt` (nuevo) | View model de Contactos, con `onAction` tipado. |
| `app/src/main/java/app/base/features/network/InvitationScreen.kt` (nuevo) | Pantalla del link abierto: Sumarme a su red. |
| `app/src/main/java/app/base/features/network/InvitationScreenPreviews.kt` (nuevo) | Vistas previas de la invitación. |
| `app/src/main/java/app/base/features/network/InvitationViewModel.kt` (nuevo) | View model de la invitación. |
| `app/src/main/java/app/base/features/network/InviteLinkActions.kt` (nuevo) | Compartir y restablecer el enlace propio. |
| `app/src/main/java/app/base/features/network/InviteLinkRepository.kt` (nuevo) | Repositorio del link. |
| `app/src/main/java/app/base/features/network/InviteLinks.kt` (nuevo) | `shareIntent` (hoja del sistema). |
| `app/src/main/java/app/base/features/network/InviteLinksNavigation.kt` (nuevo) | Entrada pública: `inviteToken`, `PendingInvite`, `PendingInviteHost` (cierre 0049). |
| `app/src/main/java/app/base/features/network/InviteSheet.kt` (nuevo) | Invitar: búsqueda mientras se escribe y el enlace. |
| `app/src/main/java/app/base/features/network/InviteSheetPreviews.kt` (nuevo) | Vistas previas de Invitar. |
| `app/src/main/java/app/base/features/network/NetworkDialogs.kt` (nuevo) | `MoreMenu`, `ConfirmDialog` y el snackbar con Deshacer. |
| `app/src/main/java/app/base/features/network/NetworkNavigation.kt` (nuevo) | Entrada pública: destinos de red, notificaciones y la campana. |
| `app/src/main/java/app/base/features/network/NetworkRepository.kt` (nuevo) | Cada acción escribe su respuesta en la base local. |
| `app/src/main/java/app/base/features/network/NotificationsScreen.kt` (nuevo) | Notificaciones con la campana y su contador. |
| `app/src/main/java/app/base/features/network/PersonRow.kt` (nuevo) | `PersonRow` y `PersonCard`. |
| `app/src/main/java/app/base/features/network/PersonScreen.kt` (nuevo) | Persona. |
| `app/src/main/java/app/base/features/network/PersonViewModel.kt` (nuevo) | View model de Persona. |
| `app/src/main/java/app/base/features/network/RequestsScreen.kt` (nuevo) | Solicitudes recibidas y enviadas. |
| `app/src/main/java/app/base/features/network/RequestsViewModel.kt` (nuevo) | View model de Solicitudes y el contador. |
| `app/src/main/java/app/base/features/network/SuggestionRow.kt` (nuevo) | `SuggestionRow` y la fila `SuggestionsRow`. |
| `app/src/main/java/app/base/features/network/SuggestionsRepository.kt` (nuevo) | Repositorio de sugerencias (`SUGGESTIONS_FIRST = 50`). |
| `app/src/main/java/app/base/features/network/SuggestionsScreen.kt` (nuevo) | Sugerencias. |
| `app/src/main/java/app/base/features/network/SuggestionsSwitch.kt` (nuevo) | Aparecer en sugerencias, en Perfil. |
| `app/src/main/java/app/base/features/network/SuggestionsViewModel.kt` (nuevo) | View models de sugerencias y del interruptor. |
| `app/src/main/java/app/base/features/network/data/ApolloInviteLinkApi.kt` (nuevo) | Link por Apollo. |
| `app/src/main/java/app/base/features/network/data/ApolloNetworkApi.kt` (nuevo) | Red por Apollo. |
| `app/src/main/java/app/base/features/network/data/ApolloSuggestionsApi.kt` (nuevo) | Sugerencias por Apollo. |
| `app/src/main/java/app/base/features/network/data/NetworkModule.kt` (nuevo) | Hilt de la red. |
| `app/src/main/java/app/base/ui/Button.kt` | Etiqueta que pasa a dos líneas (R-ACTION-5). |
| `app/src/main/java/app/base/ui/text/generated/Texts.kt` | Textos, generados. |
| `app/src/main/java/app/base/ui/theme/generated/Tokens.kt` | Tokens, generados. |
| `app/src/main/res/drawable/ic_close.xml` (nuevo) | Ícono cerrar. |
| `app/src/main/res/drawable/ic_more.xml` (nuevo) | Ícono tres puntos. |

Capturas de `app/src/test/screenshots/`:

| Archivo | Qué muestra |
|---|---|
| `app/src/test/screenshots/BlockedScreenEmptyPreview-white.png` `app/src/test/screenshots/BlockedScreenEmptyPreview-dark.png` (nuevas) | `BlockedScreenEmptyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/BlockedScreenReadyPreview-white.png` `app/src/test/screenshots/BlockedScreenReadyPreview-dark.png` (nuevas) | `BlockedScreenReadyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenEmptyPreview-white.png` `app/src/test/screenshots/ContactsScreenEmptyPreview-dark.png` (nuevas) | `ContactsScreenEmptyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenFailedPreview-white.png` `app/src/test/screenshots/ContactsScreenFailedPreview-dark.png` (nuevas) | `ContactsScreenFailedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenLoadingPreview-white.png` `app/src/test/screenshots/ContactsScreenLoadingPreview-dark.png` (nuevas) | `ContactsScreenLoadingPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenOfflinePreview-white.png` `app/src/test/screenshots/ContactsScreenOfflinePreview-dark.png` (nuevas) | `ContactsScreenOfflinePreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenReadyPreview-white.png` `app/src/test/screenshots/ContactsScreenReadyPreview-dark.png` (nuevas) | `ContactsScreenReadyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ContactsScreenSuggestionsPreview-white.png` `app/src/test/screenshots/ContactsScreenSuggestionsPreview-dark.png` (nuevas) | `ContactsScreenSuggestionsPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenFailedPreview-white.png` `app/src/test/screenshots/InvitationScreenFailedPreview-dark.png` (nuevas) | `InvitationScreenFailedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenInvalidPreview-white.png` `app/src/test/screenshots/InvitationScreenInvalidPreview-dark.png` (nuevas) | `InvitationScreenInvalidPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenJoiningPreview-white.png` `app/src/test/screenshots/InvitationScreenJoiningPreview-dark.png` (nuevas) | `InvitationScreenJoiningPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenLoadingPreview-white.png` `app/src/test/screenshots/InvitationScreenLoadingPreview-dark.png` (nuevas) | `InvitationScreenLoadingPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenLongAliasPreview-white.png` `app/src/test/screenshots/InvitationScreenLongAliasPreview-dark.png` (nuevas) | `InvitationScreenLongAliasPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenOfflinePreview-white.png` `app/src/test/screenshots/InvitationScreenOfflinePreview-dark.png` (nuevas) | `InvitationScreenOfflinePreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenOwnPreview-white.png` `app/src/test/screenshots/InvitationScreenOwnPreview-dark.png` (nuevas) | `InvitationScreenOwnPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InvitationScreenValidPreview-white.png` `app/src/test/screenshots/InvitationScreenValidPreview-dark.png` (nuevas) | `InvitationScreenValidPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InviteSheetFoundPreview-white.png` `app/src/test/screenshots/InviteSheetFoundPreview-dark.png` (nuevas) | `InviteSheetFoundPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InviteSheetLinkOfflinePreview-white.png` `app/src/test/screenshots/InviteSheetLinkOfflinePreview-dark.png` (nuevas) | `InviteSheetLinkOfflinePreview`, blanco y oscuro. |
| `app/src/test/screenshots/InviteSheetLinkPreview-white.png` `app/src/test/screenshots/InviteSheetLinkPreview-dark.png` (nuevas) | `InviteSheetLinkPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InviteSheetNotFoundPreview-white.png` `app/src/test/screenshots/InviteSheetNotFoundPreview-dark.png` (nuevas) | `InviteSheetNotFoundPreview`, blanco y oscuro. |
| `app/src/test/screenshots/InviteSheetSuggestionsPreview-white.png` `app/src/test/screenshots/InviteSheetSuggestionsPreview-dark.png` (nuevas) | `InviteSheetSuggestionsPreview`, blanco y oscuro. |
| `app/src/test/screenshots/NotificationsBellCountPreview-white.png` `app/src/test/screenshots/NotificationsBellCountPreview-dark.png` (nuevas) | `NotificationsBellCountPreview`, blanco y oscuro. |
| `app/src/test/screenshots/NotificationsBellManyPreview-white.png` `app/src/test/screenshots/NotificationsBellManyPreview-dark.png` (nuevas) | `NotificationsBellManyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/NotificationsScreenNonePreview-white.png` `app/src/test/screenshots/NotificationsScreenNonePreview-dark.png` (nuevas) | `NotificationsScreenNonePreview`, blanco y oscuro. |
| `app/src/test/screenshots/NotificationsScreenRequestsPreview-white.png` `app/src/test/screenshots/NotificationsScreenRequestsPreview-dark.png` (nuevas) | `NotificationsScreenRequestsPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonCardContactPreview-white.png` `app/src/test/screenshots/PersonCardContactPreview-dark.png` (nuevas) | `PersonCardContactPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonRowDefaultPreview-white.png` `app/src/test/screenshots/PersonRowDefaultPreview-dark.png` (nuevas) | `PersonRowDefaultPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenBlockedPreview-white.png` `app/src/test/screenshots/PersonScreenBlockedPreview-dark.png` (nuevas) | `PersonScreenBlockedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenContactPreview-white.png` `app/src/test/screenshots/PersonScreenContactPreview-dark.png` (nuevas) | `PersonScreenContactPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenNonePreview-white.png` `app/src/test/screenshots/PersonScreenNonePreview-dark.png` (nuevas) | `PersonScreenNonePreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenNotFoundPreview-white.png` `app/src/test/screenshots/PersonScreenNotFoundPreview-dark.png` (nuevas) | `PersonScreenNotFoundPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenReceivedPreview-white.png` `app/src/test/screenshots/PersonScreenReceivedPreview-dark.png` (nuevas) | `PersonScreenReceivedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/PersonScreenSentPreview-white.png` `app/src/test/screenshots/PersonScreenSentPreview-dark.png` (nuevas) | `PersonScreenSentPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ProfileAliasDefaultPreview-white.png` `app/src/test/screenshots/ProfileAliasDefaultPreview-dark.png` (nuevas) | `ProfileAliasDefaultPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ProfileAliasEditingPreview-white.png` `app/src/test/screenshots/ProfileAliasEditingPreview-dark.png` (nuevas) | `ProfileAliasEditingPreview`, blanco y oscuro. |
| `app/src/test/screenshots/ProfileAliasTakenPreview-white.png` `app/src/test/screenshots/ProfileAliasTakenPreview-dark.png` (nuevas) | `ProfileAliasTakenPreview`, blanco y oscuro. |
| `app/src/test/screenshots/RequestsScreenReceivedPreview-white.png` `app/src/test/screenshots/RequestsScreenReceivedPreview-dark.png` (nuevas) | `RequestsScreenReceivedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/RequestsScreenSentEmptyPreview-white.png` `app/src/test/screenshots/RequestsScreenSentEmptyPreview-dark.png` (nuevas) | `RequestsScreenSentEmptyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionRowDismissPreview-white.png` `app/src/test/screenshots/SuggestionRowDismissPreview-dark.png` (nuevas) | `SuggestionRowDismissPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionRowInvitePreview-white.png` `app/src/test/screenshots/SuggestionRowInvitePreview-dark.png` (nuevas) | `SuggestionRowInvitePreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsRowShownPreview-white.png` `app/src/test/screenshots/SuggestionsRowShownPreview-dark.png` (nuevas) | `SuggestionsRowShownPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsScreenEmptyPreview-white.png` `app/src/test/screenshots/SuggestionsScreenEmptyPreview-dark.png` (nuevas) | `SuggestionsScreenEmptyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsScreenFailedPreview-white.png` `app/src/test/screenshots/SuggestionsScreenFailedPreview-dark.png` (nuevas) | `SuggestionsScreenFailedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsScreenLoadingPreview-white.png` `app/src/test/screenshots/SuggestionsScreenLoadingPreview-dark.png` (nuevas) | `SuggestionsScreenLoadingPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsScreenOfflinePreview-white.png` `app/src/test/screenshots/SuggestionsScreenOfflinePreview-dark.png` (nuevas) | `SuggestionsScreenOfflinePreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsScreenReadyPreview-white.png` `app/src/test/screenshots/SuggestionsScreenReadyPreview-dark.png` (nuevas) | `SuggestionsScreenReadyPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsSwitchFailedPreview-white.png` `app/src/test/screenshots/SuggestionsSwitchFailedPreview-dark.png` (nuevas) | `SuggestionsSwitchFailedPreview`, blanco y oscuro. |
| `app/src/test/screenshots/SuggestionsSwitchOnPreview-white.png` `app/src/test/screenshots/SuggestionsSwitchOnPreview-dark.png` (nuevas) | `SuggestionsSwitchOnPreview`, blanco y oscuro. |

## iOS

| Archivo | Qué hace |
|---|---|
| `App/MainApp+Factories.swift` (nuevo) | Fábricas del socket y del sign-in (límite de 400 líneas). |
| `App/MainApp.swift` | `updateLive()` y los view models de red. |
| `App/RootView.swift` | Secciones de red y el link pendiente. |
| `Packages/API/Generated/Fragments/ContactAnswer.graphql.swift` (nuevo) | Generado por Apollo: `ContactAnswer`. |
| `Packages/API/Generated/Fragments/InviterFields.graphql.swift` (nuevo) | Generado por Apollo: `InviterFields`. |
| `Packages/API/Generated/Fragments/PersonFields.graphql.swift` (nuevo) | Generado por Apollo: `PersonFields`. |
| `Packages/API/Generated/Fragments/ProfileUser.graphql.swift` | Generado por Apollo: `ProfileUser`. |
| `Packages/API/Generated/Operations/Mutations/AcceptContactMutation.graphql.swift` (nuevo) | Generado por Apollo: `AcceptContactMutation`. |
| `Packages/API/Generated/Operations/Mutations/BlockUserMutation.graphql.swift` (nuevo) | Generado por Apollo: `BlockUserMutation`. |
| `Packages/API/Generated/Operations/Mutations/CancelContactRequestMutation.graphql.swift` (nuevo) | Generado por Apollo: `CancelContactRequestMutation`. |
| `Packages/API/Generated/Operations/Mutations/CompleteSignInMutation.graphql.swift` | Generado por Apollo: `CompleteSignInMutation`. |
| `Packages/API/Generated/Operations/Mutations/DeclineContactMutation.graphql.swift` (nuevo) | Generado por Apollo: `DeclineContactMutation`. |
| `Packages/API/Generated/Operations/Mutations/DeleteMyAccountMutation.graphql.swift` | Generado por Apollo: `DeleteMyAccountMutation`. |
| `Packages/API/Generated/Operations/Mutations/DismissSuggestionMutation.graphql.swift` (nuevo) | Generado por Apollo: `DismissSuggestionMutation`. |
| `Packages/API/Generated/Operations/Mutations/InviteContactMutation.graphql.swift` (nuevo) | Generado por Apollo: `InviteContactMutation`. |
| `Packages/API/Generated/Operations/Mutations/JoinByInviteLinkMutation.graphql.swift` (nuevo) | Generado por Apollo: `JoinByInviteLinkMutation`. |
| `Packages/API/Generated/Operations/Mutations/MyInviteLinkMutation.graphql.swift` (nuevo) | Generado por Apollo: `MyInviteLinkMutation`. |
| `Packages/API/Generated/Operations/Mutations/RefreshSessionMutation.graphql.swift` | Generado por Apollo: `RefreshSessionMutation`. |
| `Packages/API/Generated/Operations/Mutations/RemoveContactMutation.graphql.swift` (nuevo) | Generado por Apollo: `RemoveContactMutation`. |
| `Packages/API/Generated/Operations/Mutations/RemoveProfilePhotoMutation.graphql.swift` | Generado por Apollo: `RemoveProfilePhotoMutation`. |
| `Packages/API/Generated/Operations/Mutations/RequestProfilePhotoUploadMutation.graphql.swift` | Generado por Apollo: `RequestProfilePhotoUploadMutation`. |
| `Packages/API/Generated/Operations/Mutations/ResetInviteLinkMutation.graphql.swift` (nuevo) | Generado por Apollo: `ResetInviteLinkMutation`. |
| `Packages/API/Generated/Operations/Mutations/RevokeOtherSessionsMutation.graphql.swift` | Generado por Apollo: `RevokeOtherSessionsMutation`. |
| `Packages/API/Generated/Operations/Mutations/RevokeSessionMutation.graphql.swift` | Generado por Apollo: `RevokeSessionMutation`. |
| `Packages/API/Generated/Operations/Mutations/SetAppearInSuggestionsMutation.graphql.swift` (nuevo) | Generado por Apollo: `SetAppearInSuggestionsMutation`. |
| `Packages/API/Generated/Operations/Mutations/SetProfilePhotoMutation.graphql.swift` | Generado por Apollo: `SetProfilePhotoMutation`. |
| `Packages/API/Generated/Operations/Mutations/SignInAsTestUserMutation.graphql.swift` | Generado por Apollo: `SignInAsTestUserMutation`. |
| `Packages/API/Generated/Operations/Mutations/SignOutMutation.graphql.swift` | Generado por Apollo: `SignOutMutation`. |
| `Packages/API/Generated/Operations/Mutations/UnblockUserMutation.graphql.swift` (nuevo) | Generado por Apollo: `UnblockUserMutation`. |
| `Packages/API/Generated/Operations/Mutations/UpdateMyAliasMutation.graphql.swift` (nuevo) | Generado por Apollo: `UpdateMyAliasMutation`. |
| `Packages/API/Generated/Operations/Mutations/UpdateMyProfileMutation.graphql.swift` | Generado por Apollo: `UpdateMyProfileMutation`. |
| `Packages/API/Generated/Operations/Queries/AccountDeletionGraceDaysQuery.graphql.swift` | Generado por Apollo: `AccountDeletionGraceDaysQuery`. |
| `Packages/API/Generated/Operations/Queries/ActiveThemeQuery.graphql.swift` | Generado por Apollo: `ActiveThemeQuery`. |
| `Packages/API/Generated/Operations/Queries/AliasRulesQuery.graphql.swift` (nuevo) | Generado por Apollo: `AliasRulesQuery`. |
| `Packages/API/Generated/Operations/Queries/AppearInSuggestionsQuery.graphql.swift` (nuevo) | Generado por Apollo: `AppearInSuggestionsQuery`. |
| `Packages/API/Generated/Operations/Queries/HealthQuery.graphql.swift` | Generado por Apollo: `HealthQuery`. |
| `Packages/API/Generated/Operations/Queries/InviteLinkQuery.graphql.swift` (nuevo) | Generado por Apollo: `InviteLinkQuery`. |
| `Packages/API/Generated/Operations/Queries/LanguagesQuery.graphql.swift` | Generado por Apollo: `LanguagesQuery`. |
| `Packages/API/Generated/Operations/Queries/MySessionsQuery.graphql.swift` | Generado por Apollo: `MySessionsQuery`. |
| `Packages/API/Generated/Operations/Queries/PersonByIdQuery.graphql.swift` (nuevo) | Generado por Apollo: `PersonByIdQuery`. |
| `Packages/API/Generated/Operations/Queries/ReceivedRequestsCountQuery.graphql.swift` (nuevo) | Generado por Apollo: `ReceivedRequestsCountQuery`. |
| `Packages/API/Generated/Operations/Queries/ReinviteWaitDaysQuery.graphql.swift` (nuevo) | Generado por Apollo: `ReinviteWaitDaysQuery`. |
| `Packages/API/Generated/Operations/Queries/SearchPeopleQuery.graphql.swift` (nuevo) | Generado por Apollo: `SearchPeopleQuery`. |
| `Packages/API/Generated/Operations/Queries/SignInProvidersQuery.graphql.swift` | Generado por Apollo: `SignInProvidersQuery`. |
| `Packages/API/Generated/Operations/Queries/SuggestionsQuery.graphql.swift` (nuevo) | Generado por Apollo: `SuggestionsQuery`. |
| `Packages/API/Generated/Operations/Queries/SyncContactsQuery.graphql.swift` (nuevo) | Generado por Apollo: `SyncContactsQuery`. |
| `Packages/API/Generated/Operations/Queries/SyncUsersQuery.graphql.swift` | Generado por Apollo: `SyncUsersQuery`. |
| `Packages/API/Generated/Operations/Queries/TestUsersQuery.graphql.swift` | Generado por Apollo: `TestUsersQuery`. |
| `Packages/API/Generated/Operations/Queries/TextsQuery.graphql.swift` | Generado por Apollo: `TextsQuery`. |
| `Packages/API/Generated/Operations/Subscriptions/MyUpdatesSubscription.graphql.swift` (nuevo) | Generado por Apollo: `MyUpdatesSubscription`. |
| `Packages/API/Generated/Schema/Enums/AliasRefusedCode.graphql.swift` (nuevo) | Generado por Apollo: `AliasRefusedCode`. |
| `Packages/API/Generated/Schema/Enums/ContactRefusedCode.graphql.swift` (nuevo) | Generado por Apollo: `ContactRefusedCode`. |
| `Packages/API/Generated/Schema/Enums/ContactState.graphql.swift` (nuevo) | Generado por Apollo: `ContactState`. |
| `Packages/API/Generated/Schema/Enums/InviteLinkRefusedCode.graphql.swift` (nuevo) | Generado por Apollo: `InviteLinkRefusedCode`. |
| `Packages/API/Generated/Schema/Enums/InviteLinkViewState.graphql.swift` (nuevo) | Generado por Apollo: `InviteLinkViewState`. |
| `Packages/API/Generated/Schema/Enums/LiveTopic.graphql.swift` (nuevo) | Generado por Apollo: `LiveTopic`. |
| `Packages/API/Generated/Schema/Enums/SuggestionReasonKind.graphql.swift` (nuevo) | Generado por Apollo: `SuggestionReasonKind`. |
| `Packages/API/Generated/Schema/Objects/AliasRefused.graphql.swift` (nuevo) | Generado por Apollo: `AliasRefused`. |
| `Packages/API/Generated/Schema/Objects/ContactRecord.graphql.swift` (nuevo) | Generado por Apollo: `ContactRecord`. |
| `Packages/API/Generated/Schema/Objects/ContactRecordConnection.graphql.swift` (nuevo) | Generado por Apollo: `ContactRecordConnection`. |
| `Packages/API/Generated/Schema/Objects/ContactRecordEdge.graphql.swift` (nuevo) | Generado por Apollo: `ContactRecordEdge`. |
| `Packages/API/Generated/Schema/Objects/ContactRefused.graphql.swift` (nuevo) | Generado por Apollo: `ContactRefused`. |
| `Packages/API/Generated/Schema/Objects/ContactSyncPageInfo.graphql.swift` (nuevo) | Generado por Apollo: `ContactSyncPageInfo`. |
| `Packages/API/Generated/Schema/Objects/InviteLink.graphql.swift` (nuevo) | Generado por Apollo: `InviteLink`. |
| `Packages/API/Generated/Schema/Objects/InviteLinkRefused.graphql.swift` (nuevo) | Generado por Apollo: `InviteLinkRefused`. |
| `Packages/API/Generated/Schema/Objects/InviteLinkView.graphql.swift` (nuevo) | Generado por Apollo: `InviteLinkView`. |
| `Packages/API/Generated/Schema/Objects/LiveSignal.graphql.swift` (nuevo) | Generado por Apollo: `LiveSignal`. |
| `Packages/API/Generated/Schema/Objects/Person.graphql.swift` (nuevo) | Generado por Apollo: `Person`. |
| `Packages/API/Generated/Schema/Objects/Subscription.graphql.swift` (nuevo) | Generado por Apollo: `Subscription`. |
| `Packages/API/Generated/Schema/Objects/Suggestion.graphql.swift` (nuevo) | Generado por Apollo: `Suggestion`. |
| `Packages/API/Generated/Schema/Objects/SuggestionDismissed.graphql.swift` (nuevo) | Generado por Apollo: `SuggestionDismissed`. |
| `Packages/API/Generated/Schema/Objects/SuggestionNotFound.graphql.swift` (nuevo) | Generado por Apollo: `SuggestionNotFound`. |
| `Packages/API/Generated/Schema/Objects/SuggestionReason.graphql.swift` (nuevo) | Generado por Apollo: `SuggestionReason`. |
| `Packages/API/Generated/Schema/SchemaMetadata.graphql.swift` | Generado por Apollo: `SchemaMetadata`. |
| `Packages/API/Generated/Schema/Unions/ContactResult.graphql.swift` (nuevo) | Generado por Apollo: `ContactResult`. |
| `Packages/API/Generated/Schema/Unions/DismissSuggestionResult.graphql.swift` (nuevo) | Generado por Apollo: `DismissSuggestionResult`. |
| `Packages/API/Generated/Schema/Unions/JoinResult.graphql.swift` (nuevo) | Generado por Apollo: `JoinResult`. |
| `Packages/API/Generated/Schema/Unions/UpdateAliasResult.graphql.swift` (nuevo) | Generado por Apollo: `UpdateAliasResult`. |
| `Packages/API/operations.json` (nuevo) | Manifiesto de operaciones, generado. |
| `Packages/Catalogue/Catalogue.swift` | Registra las entradas nuevas del catálogo. |
| `Packages/Core/Configuration/AppConfiguration.swift` | Esquema propio para los links. |
| `Packages/Core/Live/LiveConnection.swift` (nuevo) | Conexión `graphql-transport-ws` y reconexión. |
| `Packages/Core/Live/LiveSignals.swift` (nuevo) | Señales por tema. |
| `Packages/Core/Live/LiveSocket.swift` (nuevo) | Protocolo del socket y `URLSessionWebSocketTask`. |
| `Packages/Core/Live/LiveTriggers.swift` (nuevo) | Abre el socket en primer plano, con sesión y con conexión. |
| `Packages/Core/Network/ApolloClient.swift` | Solo el id de la operación (`operationDocumentFormat`). |
| `Packages/Core/Operations/Live.graphql` (nuevo) | Operaciones del socket. |
| `Packages/FeaturesAccounts/AccountsDestinations.swift` | Expone el alias de Perfil. |
| `Packages/FeaturesAccounts/AliasEditor.swift` (nuevo) | Reglas de entrada del alias. |
| `Packages/FeaturesAccounts/AliasViewModel.swift` (nuevo) | View model del alias. |
| `Packages/FeaturesAccounts/Data/ApolloAliasAPI.swift` (nuevo) | `UpdateMyAlias` por Apollo. |
| `Packages/FeaturesAccounts/Data/ApolloProfileAPI.swift` | Perfil con alias. |
| `Packages/FeaturesAccounts/Data/ApolloUsersType.swift` | Sync de usuarios con alias. |
| `Packages/FeaturesAccounts/Data/UserRecord.swift` | `UserRecord.alias` (SwiftData versión 2). |
| `Packages/FeaturesAccounts/Operations/Accounts.graphql` | Alias en las operaciones de cuenta. |
| `Packages/FeaturesAccounts/Operations/Profile.graphql` | Alias en Perfil y `UpdateMyAlias`. |
| `Packages/FeaturesAccounts/ProfileAccount.swift` | Fila `@alias` en Perfil. |
| `Packages/FeaturesAccounts/ProfileAlias.swift` (nuevo) | El alias editado en el lugar (R-FORM-7). |
| `Packages/FeaturesAccounts/ProfileScreen.swift` | Lugar para el interruptor de sugerencias. |
| `Packages/FeaturesNetwork/BlockedScreen.swift` (nuevo) | Bloqueados. |
| `Packages/FeaturesNetwork/ContactsScreen.swift` (nuevo) | Contactos, con las filas Solicitudes y Sugerencias. |
| `Packages/FeaturesNetwork/Data/ApolloInviteLinkAPI.swift` (nuevo) | Link por Apollo. |
| `Packages/FeaturesNetwork/Data/ApolloNetworkAPI.swift` (nuevo) | Red por Apollo. |
| `Packages/FeaturesNetwork/Data/ApolloSuggestionsAPI.swift` (nuevo) | Sugerencias por Apollo. |
| `Packages/FeaturesNetwork/Data/ContactRecord.swift` (nuevo) | `ContactRecord` (único por `personId`). |
| `Packages/FeaturesNetwork/InvitationScreen.swift` (nuevo) | Pantalla del link abierto. |
| `Packages/FeaturesNetwork/InvitationViewModel.swift` (nuevo) | View model de la invitación. |
| `Packages/FeaturesNetwork/InviteLinkActions.swift` (nuevo) | Compartir y restablecer el enlace propio. |
| `Packages/FeaturesNetwork/InviteLinkRepository.swift` (nuevo) | Repositorio del link. |
| `Packages/FeaturesNetwork/InviteLinkSharing.swift` (nuevo) | Pide el enlace al abrir Invitar (`ShareLink` lo necesita antes del toque). |
| `Packages/FeaturesNetwork/InviteLinks.swift` (nuevo) | Token del esquema `<bundle id>:/i/<token>` y el link pendiente. |
| `Packages/FeaturesNetwork/InviteSheet.swift` (nuevo) | Invitar: búsqueda con `.task(id:)` y el enlace. |
| `Packages/FeaturesNetwork/NetworkDestinations.swift` (nuevo) | Entrada pública: destinos de red y la campana. |
| `Packages/FeaturesNetwork/NetworkRepository.swift` (nuevo) | Cada acción escribe su respuesta en SwiftData. |
| `Packages/FeaturesNetwork/NetworkViewModel.swift` (nuevo) | View model de Contactos, Bloqueados y Persona. |
| `Packages/FeaturesNetwork/NotificationsScreen.swift` (nuevo) | Notificaciones y la campana (rasgo seleccionado, cierre 0049). |
| `Packages/FeaturesNetwork/Operations/InviteLinks.graphql` (nuevo) | Operaciones del link. |
| `Packages/FeaturesNetwork/Operations/Network.graphql` (nuevo) | Operaciones de contactos. |
| `Packages/FeaturesNetwork/Operations/Suggestions.graphql` (nuevo) | Operaciones de sugerencias. |
| `Packages/FeaturesNetwork/PersonRow.swift` (nuevo) | `PersonRow` y `PersonCard`. |
| `Packages/FeaturesNetwork/PersonScreen.swift` (nuevo) | Persona. |
| `Packages/FeaturesNetwork/RequestsScreen.swift` (nuevo) | Solicitudes con `Picker` segmentado. |
| `Packages/FeaturesNetwork/RequestsViewModel.swift` (nuevo) | View model de Solicitudes y el contador. |
| `Packages/FeaturesNetwork/SuggestionsRepository.swift` (nuevo) | Repositorio de sugerencias (`first = 50`). |
| `Packages/FeaturesNetwork/SuggestionsScreen.swift` (nuevo) | Sugerencias, su fila y el interruptor. |
| `Packages/FeaturesNetwork/SuggestionsViewModel.swift` (nuevo) | View models de sugerencias. |
| `Packages/Package.resolved` | Versiones resueltas de los paquetes. |
| `Packages/Package.swift` | Target nuevo `FeaturesNetwork`, que depende de `FeaturesAccounts`. |
| `Packages/Shell/AppShell.swift` | `ShellSections`: vistas por ruta y la campana. |
| `Packages/UI/Button.swift` | Etiqueta que pasa a dos líneas (R-ACTION-5). |
| `Packages/UI/DateTimeValue.swift` | `dayText`. |
| `Packages/UI/Message.swift` | `RateLimitedMessage`. |
| `Packages/UI/Snackbar.swift` (nuevo) | Snackbar con Deshacer. |
| `Packages/UI/Text/Generated/Texts.swift` | Textos, generados. |
| `Packages/UI/Theme/Generated/Tokens.swift` | Tokens, generados. |
| `Packages/apollo-codegen-config.json` | Manifiesto de operaciones y `operationDocumentFormat: ["operationId"]`. |
| `graphql/schema.graphql` | Copia generada del esquema. |
| `project.yml` | `CFBundleURLTypes` con el esquema propio (XcodeGen). |

Capturas de `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/`:

| Archivo | Qué muestra |
|---|---|
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.BlockedScreen-empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.BlockedScreen-empty-white.png` (nuevas) | `BlockedScreen-empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.BlockedScreen-ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.BlockedScreen-ready-white.png` (nuevas) | `BlockedScreen-ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-empty-white.png` (nuevas) | `ContactsScreen-empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-loading-white.png` (nuevas) | `ContactsScreen-loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-offline-white.png` (nuevas) | `ContactsScreen-offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-ready-white.png` (nuevas) | `ContactsScreen-ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-unreachable-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ContactsScreen-unreachable-white.png` (nuevas) | `ContactsScreen-unreachable`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-failed-white.png` (nuevas) | `InvitationScreen-failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-invalid-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-invalid-white.png` (nuevas) | `InvitationScreen-invalid`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-joining-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-joining-white.png` (nuevas) | `InvitationScreen-joining`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-loading-white.png` (nuevas) | `InvitationScreen-loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-offline-white.png` (nuevas) | `InvitationScreen-offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-own-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-own-white.png` (nuevas) | `InvitationScreen-own`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-valid-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InvitationScreen-valid-white.png` (nuevas) | `InvitationScreen-valid`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-found-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-found-white.png` (nuevas) | `InviteSheet-found`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-idle-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-idle-white.png` (nuevas) | `InviteSheet-idle`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-notfound-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-notfound-white.png` (nuevas) | `InviteSheet-notfound`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-ratelimited-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.InviteSheet-ratelimited-white.png` (nuevas) | `InviteSheet-ratelimited`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsBell-count-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsBell-count-white.png` (nuevas) | `NotificationsBell-count`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsBell-many-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsBell-many-white.png` (nuevas) | `NotificationsBell-many`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsScreen-none-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsScreen-none-white.png` (nuevas) | `NotificationsScreen-none`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsScreen-requests-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.NotificationsScreen-requests-white.png` (nuevas) | `NotificationsScreen-requests`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonCard-default-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonCard-default-white.png` (nuevas) | `PersonCard-default`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonRow-default-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonRow-default-white.png` (nuevas) | `PersonRow-default`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-blocked-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-blocked-white.png` (nuevas) | `PersonScreen-blocked`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-contact-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-contact-white.png` (nuevas) | `PersonScreen-contact`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-none-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-none-white.png` (nuevas) | `PersonScreen-none`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-notfound-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-notfound-white.png` (nuevas) | `PersonScreen-notfound`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-received-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-received-white.png` (nuevas) | `PersonScreen-received`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-sent-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PersonScreen-sent-white.png` (nuevas) | `PersonScreen-sent`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-default-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-default-white.png` (nuevas) | `ProfileAlias-default`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-editing-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-editing-white.png` (nuevas) | `ProfileAlias-editing`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-error-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-error-white.png` (nuevas) | `ProfileAlias-error`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAlias-offline-white.png` (nuevas) | `ProfileAlias-offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsRow-none-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsRow-none-white.png` (nuevas) | `RequestsRow-none`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsRow-requests-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsRow-requests-white.png` (nuevas) | `RequestsRow-requests`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-empty-white.png` (nuevas) | `RequestsScreen-empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-received-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-received-white.png` (nuevas) | `RequestsScreen-received`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-sent-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.RequestsScreen-sent-white.png` (nuevas) | `RequestsScreen-sent`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Snackbar-action-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Snackbar-action-white.png` (nuevas) | `Snackbar-action`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Snackbar-default-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Snackbar-default-white.png` (nuevas) | `Snackbar-default`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionRow-dismiss-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionRow-dismiss-white.png` (nuevas) | `SuggestionRow-dismiss`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionRow-invite-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionRow-invite-white.png` (nuevas) | `SuggestionRow-invite`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-empty-white.png` (nuevas) | `SuggestionsScreen-empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-failed-white.png` (nuevas) | `SuggestionsScreen-failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-loading-white.png` (nuevas) | `SuggestionsScreen-loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-offline-white.png` (nuevas) | `SuggestionsScreen-offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsScreen-ready-white.png` (nuevas) | `SuggestionsScreen-ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-failed-white.png` (nuevas) | `SuggestionsSwitch-failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-off-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-off-white.png` (nuevas) | `SuggestionsSwitch-off`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-offline-white.png` (nuevas) | `SuggestionsSwitch-offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-on-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SuggestionsSwitch-on-white.png` (nuevas) | `SuggestionsSwitch-on`, blanco y oscuro. |

Capturas de `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/`:

| Archivo | Qué muestra |
|---|---|
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.BlockedScreen-Empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.BlockedScreen-Empty-white.png` (nuevas) | `BlockedScreen-Empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.BlockedScreen-Ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.BlockedScreen-Ready-white.png` (nuevas) | `BlockedScreen-Ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Empty-white.png` (nuevas) | `ContactsScreen-Empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Loading-white.png` (nuevas) | `ContactsScreen-Loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Offline-white.png` (nuevas) | `ContactsScreen-Offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Ready-white.png` (nuevas) | `ContactsScreen-Ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Unreachable-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ContactsScreen-Unreachable-white.png` (nuevas) | `ContactsScreen-Unreachable`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-Found-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-Found-white.png` (nuevas) | `InviteSheet-Found`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-Idle-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-Idle-white.png` (nuevas) | `InviteSheet-Idle`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-NotFound-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-NotFound-white.png` (nuevas) | `InviteSheet-NotFound`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-RateLimited-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.InviteSheet-RateLimited-white.png` (nuevas) | `InviteSheet-RateLimited`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsBell-Count-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsBell-Count-white.png` (nuevas) | `NotificationsBell-Count`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsBell-Many-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsBell-Many-white.png` (nuevas) | `NotificationsBell-Many`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsScreen-None-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsScreen-None-white.png` (nuevas) | `NotificationsScreen-None`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsScreen-Requests-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.NotificationsScreen-Requests-white.png` (nuevas) | `NotificationsScreen-Requests`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonCard-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonCard-white.png` (nuevas) | `PersonCard`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonRow-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonRow-white.png` (nuevas) | `PersonRow`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Blocked-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Blocked-white.png` (nuevas) | `PersonScreen-Blocked`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Contact-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Contact-white.png` (nuevas) | `PersonScreen-Contact`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-None-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-None-white.png` (nuevas) | `PersonScreen-None`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-NotFound-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-NotFound-white.png` (nuevas) | `PersonScreen-NotFound`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Received-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Received-white.png` (nuevas) | `PersonScreen-Received`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Sent-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.PersonScreen-Sent-white.png` (nuevas) | `PersonScreen-Sent`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-Editing-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-Editing-white.png` (nuevas) | `ProfileAlias-Editing`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-Error-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-Error-white.png` (nuevas) | `ProfileAlias-Error`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.ProfileAlias-white.png` (nuevas) | `ProfileAlias`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Empty-white.png` (nuevas) | `RequestsScreen-Empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Received-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Received-white.png` (nuevas) | `RequestsScreen-Received`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Sent-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/ContactsScreenTests/snapshots-dark.RequestsScreen-Sent-white.png` (nuevas) | `RequestsScreen-Sent`, blanco y oscuro. |

Capturas de `Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/`:

| Archivo | Qué muestra |
|---|---|
| `Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.connection-error-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.connection-error-white.png` | `connection-error`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-white.png` | `update`, blanco y oscuro. |

Capturas de `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/`:

| Archivo | Qué muestra |
|---|---|
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Failed-white.png` (nuevas) | `InvitationScreen-Failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Invalid-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Invalid-white.png` (nuevas) | `InvitationScreen-Invalid`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Joining-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Joining-white.png` (nuevas) | `InvitationScreen-Joining`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Loading-white.png` (nuevas) | `InvitationScreen-Loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-LongAlias-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-LongAlias-white.png` (nuevas) | `InvitationScreen-LongAlias`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Offline-white.png` (nuevas) | `InvitationScreen-Offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Own-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Own-white.png` (nuevas) | `InvitationScreen-Own`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Valid-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InvitationScreen-Valid-white.png` (nuevas) | `InvitationScreen-Valid`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InviteSheet-Link-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InviteSheet-Link-white.png` (nuevas) | `InviteSheet-Link`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InviteSheet-LinkOffline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/InviteLinksTests/snapshots-dark.InviteSheet-LinkOffline-white.png` (nuevas) | `InviteSheet-LinkOffline`, blanco y oscuro. |

Capturas de `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/`:

| Archivo | Qué muestra |
|---|---|
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.ContactsScreen-Suggestions-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.ContactsScreen-Suggestions-white.png` (nuevas) | `ContactsScreen-Suggestions`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.InviteSheet-Suggestions-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.InviteSheet-Suggestions-white.png` (nuevas) | `InviteSheet-Suggestions`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Empty-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Empty-white.png` (nuevas) | `SuggestionsScreen-Empty`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Failed-white.png` (nuevas) | `SuggestionsScreen-Failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Loading-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Loading-white.png` (nuevas) | `SuggestionsScreen-Loading`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Offline-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Offline-white.png` (nuevas) | `SuggestionsScreen-Offline`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Ready-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsScreen-Ready-white.png` (nuevas) | `SuggestionsScreen-Ready`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsSwitch-Failed-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsSwitch-Failed-white.png` (nuevas) | `SuggestionsSwitch-Failed`, blanco y oscuro. |
| `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsSwitch-On-dark.png` `Packages/Tests/SkeletonTests/__Snapshots__/SuggestionsTests/snapshots-dark.SuggestionsSwitch-On-white.png` (nuevas) | `SuggestionsSwitch-On`, blanco y oscuro. |

## Web

| Archivo | Qué hace |
|---|---|
| `.env.example` | `WEB_PROXY_SECRET`, `OPERATIONS_REGISTRATION_KEY`, `APP_ID`, `ANDROID_CERT_SHA256`, `APP_DISPLAY_NAME`. |
| `assets/fonts/Inter-LICENSE.txt` (nuevo) | Licencia OFL de Inter. |
| `assets/fonts/inter-latin-400-normal.woff` (nuevo) | Inter 400 estática para `next/og`. |
| `assets/fonts/inter-latin-700-normal.woff` (nuevo) | Inter 700 estática para `next/og`. |
| `codegen.ts` | Plugin propio del manifiesto de operaciones. |
| `package.json` | `@graphql-tools/documents` y `sharp`. |
| `pnpm-lock.yaml` | Lock de pnpm. |
| `src/app/(shell)/layout.tsx` | Monta `LiveUpdates` y la campana en el shell. |
| `src/app/(shell)/network/blocked/page.tsx` (nuevo) | Ruta `/network/blocked`. |
| `src/app/(shell)/network/page.tsx` | Ruta `/network` (Contactos). |
| `src/app/(shell)/network/suggestions/page.tsx` (nuevo) | Ruta `/network/suggestions`. |
| `src/app/(shell)/notifications/page.tsx` | Ruta `/notifications`. |
| `src/app/(shell)/notifications/requests/page.tsx` (nuevo) | Ruta de Solicitudes (`?tab=sent`). |
| `src/app/(shell)/people/[id]/page.tsx` (nuevo) | Ruta `/people/[id]` (Persona). |
| `src/app/.well-known/assetlinks.json/route.ts` (nuevo) | `assetlinks.json` de los App Links de Android. |
| `src/app/api/auth/callback/route.ts` | Login por hash y con la IP del cliente. |
| `src/app/api/auth/renew/route.ts` | Renovación por hash. |
| `src/app/api/auth/start/[provider]/route.ts` | Inicio de login por hash. |
| `src/app/api/graphql/route.ts` | Backend for frontend: normaliza, busca el hash, manda solo el hash y la IP. |
| `src/app/api/live-ticket/route.ts` (nuevo) | Pide el ticket de un solo uso del socket. |
| `src/app/backoffice/(shell)/invite-links/page.tsx` (nuevo) | Ruta de links del backoffice. |
| `src/app/backoffice/(shell)/live/page.tsx` (nuevo) | Ruta Live del backoffice. |
| `src/app/backoffice/api/sign-in/route.ts` | Login del backoffice con la IP del cliente. |
| `src/app/i/[token]/image/route.tsx` (nuevo) | Imagen Open Graph 1200×630 del link. |
| `src/app/i/[token]/page.tsx` (nuevo) | Página pública del link, con sus metadatos y `invitationLinks` (cierre 0049). |
| `src/app/layout.tsx` | `APP_DISPLAY_NAME` a `TextLayer`. |
| `src/app/sign-in/done/page.tsx` | Vuelve a `?next=` después del login. |
| `src/backoffice/invite-links/InviteLinks.tsx` (nuevo) | Links de invitación de un usuario. |
| `src/backoffice/invite-links/operations.ts` (nuevo) | Operaciones de links del backoffice. |
| `src/backoffice/live/Live.tsx` (nuevo) | Live: Ahora y Ajustes. |
| `src/backoffice/live/LiveSettingsForm.tsx` (nuevo) | Ajustes en vivo. |
| `src/backoffice/live/operations.ts` (nuevo) | Operaciones Live del backoffice. |
| `src/backoffice/settings/ApiLimitsForm.tsx` (nuevo) | Pestaña API: forma y límites. |
| `src/backoffice/settings/ContactsNetworkForm.tsx` (nuevo) | Pestaña Red de contactos. |
| `src/backoffice/settings/NumberSettingsForm.tsx` (nuevo) | Formulario de números compartido. |
| `src/backoffice/settings/Settings.tsx` | Pestañas nuevas de Configuración. |
| `src/backoffice/settings/SuggestionSettingsForm.tsx` (nuevo) | Pestaña Sugerencias. |
| `src/backoffice/settings/operations.ts` | Operaciones de los ajustes nuevos. |
| `src/backoffice/shell/sections.ts` | Menú: Live. |
| `src/backoffice/users/UserContacts.tsx` (nuevo) | Pestaña Contactos del usuario, con Historial. |
| `src/backoffice/users/UserPage.tsx` | Pestañas en la URL y Cambiar alias. |
| `src/backoffice/users/UserSuggestions.tsx` (nuevo) | Pestaña Sugerencias del usuario (30 días). |
| `src/backoffice/users/Users.tsx` | Columna y búsqueda por alias. |
| `src/backoffice/users/operations.ts` | Operaciones de usuarios con alias. |
| `src/catalogue/entries/BlockedScreen.tsx` (nuevo) | Entrada del catálogo de `BlockedScreen`. |
| `src/catalogue/entries/BrandIcon.tsx` (nuevo) | Entrada del catálogo de `BrandIcon`. |
| `src/catalogue/entries/ConfirmDialog.tsx` (nuevo) | Entrada del catálogo de `ConfirmDialog`. |
| `src/catalogue/entries/ContactsScreen.tsx` (nuevo) | Entrada del catálogo de `ContactsScreen`. |
| `src/catalogue/entries/DialogClose.tsx` (nuevo) | Entrada del catálogo de `DialogClose`. |
| `src/catalogue/entries/InvitationScreen.tsx` (nuevo) | Entrada del catálogo de `InvitationScreen`. |
| `src/catalogue/entries/InviteLinkActions.tsx` (nuevo) | Entrada del catálogo de `InviteLinkActions`. |
| `src/catalogue/entries/InviteSheet.tsx` (nuevo) | Entrada del catálogo de `InviteSheet`. |
| `src/catalogue/entries/MoreMenu.tsx` (nuevo) | Entrada del catálogo de `MoreMenu`. |
| `src/catalogue/entries/NotificationsBell.tsx` (nuevo) | Entrada del catálogo de `NotificationsBell`. |
| `src/catalogue/entries/NotificationsScreen.tsx` (nuevo) | Entrada del catálogo de `NotificationsScreen`. |
| `src/catalogue/entries/PeopleList.tsx` (nuevo) | Entrada del catálogo de `PeopleList`. |
| `src/catalogue/entries/PersonRow.tsx` (nuevo) | Entrada del catálogo de `PersonRow`. |
| `src/catalogue/entries/PersonScreen.tsx` (nuevo) | Entrada del catálogo de `PersonScreen`. |
| `src/catalogue/entries/ProfileAccount.tsx` | Entrada del catálogo de `ProfileAccount`. |
| `src/catalogue/entries/ProfileAlias.tsx` (nuevo) | Entrada del catálogo de `ProfileAlias`. |
| `src/catalogue/entries/RequestsScreen.tsx` (nuevo) | Entrada del catálogo de `RequestsScreen`. |
| `src/catalogue/entries/ShareLinkButtons.tsx` (nuevo) | Entrada del catálogo de `ShareLinkButtons`. |
| `src/catalogue/entries/SharePreview.tsx` (nuevo) | Entrada del catálogo de `SharePreview`. |
| `src/catalogue/entries/SignInButtons.tsx` (nuevo) | Entrada del catálogo de `SignInButtons`. |
| `src/catalogue/entries/Snackbar.tsx` (nuevo) | Entrada del catálogo de `Snackbar`. |
| `src/catalogue/entries/SuggestionRow.tsx` (nuevo) | Entrada del catálogo de `SuggestionRow`. |
| `src/catalogue/entries/SuggestionsRow.tsx` (nuevo) | Entrada del catálogo de `SuggestionsRow`. |
| `src/catalogue/entries/SuggestionsScreen.tsx` (nuevo) | Entrada del catálogo de `SuggestionsScreen`. |
| `src/catalogue/entries/SuggestionsSwitch.tsx` (nuevo) | Entrada del catálogo de `SuggestionsSwitch`. |
| `src/catalogue/entries/Switch.tsx` (nuevo) | Entrada del catálogo de `Switch`. |
| `src/catalogue/entries/Tabs.tsx` (nuevo) | Entrada del catálogo de `Tabs`. |
| `src/catalogue/entries/TabsList.tsx` (nuevo) | Entrada del catálogo de `TabsList`. |
| `src/catalogue/entries/TabsTrigger.tsx` (nuevo) | Entrada del catálogo de `TabsTrigger`. |
| `src/catalogue/index.ts` | Registra las entradas nuevas. |
| `src/catalogue/network-samples.tsx` (nuevo) | Datos de ejemplo de red para el catálogo. |
| `src/catalogue/samples.tsx` | Ejemplos con alias. |
| `src/components/AppShell.tsx` | Recibe la campana por prop (`bell`). |
| `src/components/Avatar.tsx` | `shrink-0`. |
| `src/components/BrandIcon.tsx` (nuevo) | Logos de WhatsApp e Instagram (Simple Icons, CC0), en `currentColor`. |
| `src/components/Navigation.tsx` | Ítems con `element`. |
| `src/components/ShareLinkButtons.tsx` (nuevo) | WhatsApp, Instagram y Copiar enlace, reutilizable. |
| `src/components/SharePreview.tsx` (nuevo) | Tarjeta de vista previa reutilizable. |
| `src/components/Snackbar.tsx` (nuevo) | Aviso con Deshacer de la app. |
| `src/components/ui/button.tsx` | Etiqueta que pasa a dos líneas (R-ACTION-5). |
| `src/core/auth/backend.ts` | Encabezados del proxy y la IP del cliente. |
| `src/core/auth/session.ts` | Operaciones de sesión por hash. |
| `src/core/live/LiveUpdates.tsx` (nuevo) | Provider y `useLiveSignal(topic, onChange)`. |
| `src/core/live/connection.ts` (nuevo) | Un socket por navegador (Web Locks y `BroadcastChannel`). |
| `src/core/live/index.ts` (nuevo) | Entrada de `core/live`. |
| `src/core/live/operations.ts` (nuevo) | `MyUpdates` y su hash con Web Crypto. |
| `src/core/operations/register.ts` (nuevo) | Registra el manifiesto del web al arrancar, con reintentos. |
| `src/core/operations/trusted-documents.ts` (nuevo) | Normaliza y busca el hash en el manifiesto. |
| `src/core/share/preview-image.tsx` (nuevo) | `sharePreviewImage`: fuentes, foto en PNG con `sharp`, tamaño y caché. |
| `src/core/share/preview-text.ts` (nuevo) | Textos de la vista previa en su idioma y dirección absoluta. |
| `src/core/share/share-link.ts` (nuevo) | Abrir WhatsApp, Instagram y copiar. |
| `src/core/texts/TextLayer.tsx` | `appName`. |
| `src/core/texts/get-texts.ts` | Textos por hash. |
| `src/core/theme/active-theme.ts` | Tema por hash. |
| `src/features/accounts/ProfileAccount.tsx` | Fila `@alias`. |
| `src/features/accounts/ProfileAlias.tsx` (nuevo) | El alias editado en el lugar (R-FORM-7). |
| `src/features/accounts/SignInButtons.tsx` (nuevo) | Botones de proveedores, reusados en la invitación. |
| `src/features/accounts/SignInDoneDestination.tsx` | Destino `?next=`. |
| `src/features/accounts/SignInScreen.tsx` | Usa `SignInButtons`. |
| `src/features/accounts/index.ts` | Entrada de la feature. |
| `src/features/accounts/operations.ts` | Alias en las operaciones. |
| `src/features/network/BlockedScreen.tsx` (nuevo) | Bloqueados. |
| `src/features/network/ConfirmDialog.tsx` (nuevo) | Confirmación con verbo y objeto. |
| `src/features/network/ContactsScreen.tsx` (nuevo) | Contactos, con las filas Solicitudes y Sugerencias. |
| `src/features/network/InvitationScreen.tsx` (nuevo) | Pantalla del link abierto. |
| `src/features/network/InviteLinkActions.tsx` (nuevo) | Compartir y restablecer el enlace propio. |
| `src/features/network/InviteSheet.tsx` (nuevo) | Invitar: búsqueda con `useSettled` y el enlace. |
| `src/features/network/MoreMenu.tsx` (nuevo) | Menú de tres puntos. |
| `src/features/network/NotificationsBell.tsx` (nuevo) | Campana con su contador. |
| `src/features/network/NotificationsScreen.tsx` (nuevo) | Notificaciones. |
| `src/features/network/PeopleList.tsx` (nuevo) | Lista de personas por páginas. |
| `src/features/network/PersonRow.tsx` (nuevo) | Fila de persona. |
| `src/features/network/PersonScreen.tsx` (nuevo) | Persona (`cache-and-network`). |
| `src/features/network/RequestsScreen.tsx` (nuevo) | Solicitudes recibidas y enviadas. |
| `src/features/network/SuggestionRow.tsx` (nuevo) | Fila de sugerencia con su motivo. |
| `src/features/network/SuggestionsRow.tsx` (nuevo) | Fila Sugerencias arriba de Contactos. |
| `src/features/network/SuggestionsScreen.tsx` (nuevo) | Sugerencias. |
| `src/features/network/SuggestionsSwitch.tsx` (nuevo) | Aparecer en sugerencias, en Perfil. |
| `src/features/network/index.ts` (nuevo) | Entrada de la feature. |
| `src/features/network/invitation-platform.ts` (nuevo) | Plataforma del visitante e `invitationLinks` (cierre 0049). |
| `src/features/network/invite-share-text.ts` (nuevo) | `useInviteShareText`. |
| `src/features/network/operations.ts` (nuevo) | Operaciones de red. |
| `src/features/network/people.ts` (nuevo) | `PersonView` derivado del tipo generado (cierre 0049) y `normalisedAlias`. |
| `src/features/network/suggestions.ts` (nuevo) | `SuggestionView` derivado y `SUGGESTIONS_FIRST` (cierre 0049). |
| `src/features/network/use-contact-actions.ts` (nuevo) | Cada acción refresca las listas y la campana. |
| `src/features/network/use-people.ts` (nuevo) | Una lista por estado, por páginas (`cache-and-network`). |
| `src/generated/admin-graphql/gql.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/admin-graphql/graphql.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/admin_schema.graphql` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/catalogue-docs.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/graphql/gql.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/graphql/graphql.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/graphql/persisted-documents.json` (nuevo) | Manifiesto de operaciones, generado. |
| `src/generated/schema.graphql` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/tailwind-theme.css` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/texts.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/tokens.css` | Generado (codegen o `sync_contracts.py`). |
| `src/generated/tokens.ts` | Generado (codegen o `sync_contracts.py`). |
| `src/instrumentation.ts` (nuevo) | Arranque del servidor: registra las operaciones. |
| `tools/codegen-persisted-documents.mjs` (nuevo) | Plugin de codegen: manifiesto con `addTypenameToDocument` e impresión canónica. |

Capturas de `e2e/api-protection.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/api-protection.spec.ts-snapshots/backoffice-settings-api-white-darwin.png` `e2e/api-protection.spec.ts-snapshots/backoffice-settings-api-dark-darwin.png` (nuevas) | `backoffice-settings-api`, blanco y oscuro. |

Capturas de `e2e/component-catalogue.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/component-catalogue.spec.ts-snapshots/BlockedScreen-con-bloqueados-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/BlockedScreen-con-bloqueados-dark-darwin.png` (nuevas) | `BlockedScreen-con-bloqueados`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/BlockedScreen-vacia-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/BlockedScreen-vacia-dark-darwin.png` (nuevas) | `BlockedScreen-vacia`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/BrandIcon-instagram-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/BrandIcon-instagram-dark-darwin.png` (nuevas) | `BrandIcon-instagram`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/BrandIcon-whatsapp-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/BrandIcon-whatsapp-dark-darwin.png` (nuevas) | `BrandIcon-whatsapp`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ConfirmDialog-bloquear-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ConfirmDialog-bloquear-dark-darwin.png` (nuevas) | `ConfirmDialog-bloquear`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ContactsScreen-con-contactos-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ContactsScreen-con-contactos-dark-darwin.png` (nuevas) | `ContactsScreen-con-contactos`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ContactsScreen-vacia-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ContactsScreen-vacia-dark-darwin.png` (nuevas) | `ContactsScreen-vacia`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/DialogClose-en-el-dialogo-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/DialogClose-en-el-dialogo-dark-darwin.png` (nuevas) | `DialogClose-en-el-dialogo`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-con-sesion-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-con-sesion-dark-darwin.png` (nuevas) | `InvitationScreen-con-sesion`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-en-un-telefono-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-en-un-telefono-dark-darwin.png` (nuevas) | `InvitationScreen-en-un-telefono`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-enlace-invalido-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-enlace-invalido-dark-darwin.png` (nuevas) | `InvitationScreen-enlace-invalido`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-enlace-propio-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-enlace-propio-dark-darwin.png` (nuevas) | `InvitationScreen-enlace-propio`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-sin-sesion-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InvitationScreen-sin-sesion-dark-darwin.png` (nuevas) | `InvitationScreen-sin-sesion`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InviteLinkActions-normal-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InviteLinkActions-normal-dark-darwin.png` (nuevas) | `InviteLinkActions-normal`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/InviteSheet-abierta-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/InviteSheet-abierta-dark-darwin.png` (nuevas) | `InviteSheet-abierta`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/MoreMenu-abierto-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/MoreMenu-abierto-dark-darwin.png` (nuevas) | `MoreMenu-abierto`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-con-3-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-con-3-dark-darwin.png` (nuevas) | `NotificationsBell-con-3`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-mas-de-9-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-mas-de-9-dark-darwin.png` (nuevas) | `NotificationsBell-mas-de-9`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-sin-solicitudes-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/NotificationsBell-sin-solicitudes-dark-darwin.png` (nuevas) | `NotificationsBell-sin-solicitudes`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/NotificationsScreen-con-solicitudes-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/NotificationsScreen-con-solicitudes-dark-darwin.png` (nuevas) | `NotificationsScreen-con-solicitudes`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/NotificationsScreen-sin-solicitudes-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/NotificationsScreen-sin-solicitudes-dark-darwin.png` (nuevas) | `NotificationsScreen-sin-solicitudes`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PeopleList-con-mas-paginas-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PeopleList-con-mas-paginas-dark-darwin.png` (nuevas) | `PeopleList-con-mas-paginas`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonRow-con-acciones-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonRow-con-acciones-dark-darwin.png` (nuevas) | `PersonRow-con-acciones`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonRow-contacto-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonRow-contacto-dark-darwin.png` (nuevas) | `PersonRow-contacto`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-bloqueada-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-bloqueada-dark-darwin.png` (nuevas) | `PersonScreen-bloqueada`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-contacto-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-contacto-dark-darwin.png` (nuevas) | `PersonScreen-contacto`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-enviada-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-enviada-dark-darwin.png` (nuevas) | `PersonScreen-enviada`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-recibida-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-recibida-dark-darwin.png` (nuevas) | `PersonScreen-recibida`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-sin-relacion-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/PersonScreen-sin-relacion-dark-darwin.png` (nuevas) | `PersonScreen-sin-relacion`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ProfileAccount-normal-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ProfileAccount-normal-dark-darwin.png` | `ProfileAccount-normal`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-editando-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-editando-dark-darwin.png` (nuevas) | `ProfileAlias-editando`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-normal-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-normal-dark-darwin.png` (nuevas) | `ProfileAlias-normal`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-sin-conexion-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ProfileAlias-sin-conexion-dark-darwin.png` (nuevas) | `ProfileAlias-sin-conexion`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/RequestsScreen-recibidas-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/RequestsScreen-recibidas-dark-darwin.png` (nuevas) | `RequestsScreen-recibidas`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/RequestsScreen-vacia-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/RequestsScreen-vacia-dark-darwin.png` (nuevas) | `RequestsScreen-vacia`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/ShareLinkButtons-normal-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/ShareLinkButtons-normal-dark-darwin.png` (nuevas) | `ShareLinkButtons-normal`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SharePreview-con-persona-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SharePreview-con-persona-dark-darwin.png` (nuevas) | `SharePreview-con-persona`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SharePreview-sin-persona-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SharePreview-sin-persona-dark-darwin.png` (nuevas) | `SharePreview-sin-persona`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SignInButtons-fallo-el-ingreso-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SignInButtons-fallo-el-ingreso-dark-darwin.png` (nuevas) | `SignInButtons-fallo-el-ingreso`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SignInButtons-normal-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SignInButtons-normal-dark-darwin.png` (nuevas) | `SignInButtons-normal`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Snackbar-con-deshacer-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Snackbar-con-deshacer-dark-darwin.png` (nuevas) | `Snackbar-con-deshacer`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Snackbar-confirmacion-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Snackbar-confirmacion-dark-darwin.png` (nuevas) | `Snackbar-confirmacion`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionRow-con-descartar-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionRow-con-descartar-dark-darwin.png` (nuevas) | `SuggestionRow-con-descartar`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionRow-en-invitar-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionRow-en-invitar-dark-darwin.png` (nuevas) | `SuggestionRow-en-invitar`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsRow-con-sugerencias-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsRow-con-sugerencias-dark-darwin.png` (nuevas) | `SuggestionsRow-con-sugerencias`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsRow-una-sugerencia-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsRow-una-sugerencia-dark-darwin.png` (nuevas) | `SuggestionsRow-una-sugerencia`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsScreen-con-sugerencias-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsScreen-con-sugerencias-dark-darwin.png` (nuevas) | `SuggestionsScreen-con-sugerencias`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsScreen-vacia-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsScreen-vacia-dark-darwin.png` (nuevas) | `SuggestionsScreen-vacia`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsSwitch-activado-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsSwitch-activado-dark-darwin.png` (nuevas) | `SuggestionsSwitch-activado`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/SuggestionsSwitch-desactivado-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/SuggestionsSwitch-desactivado-dark-darwin.png` (nuevas) | `SuggestionsSwitch-desactivado`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Switch-activado-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Switch-activado-dark-darwin.png` (nuevas) | `Switch-activado`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Switch-desactivado-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Switch-desactivado-dark-darwin.png` (nuevas) | `Switch-desactivado`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Switch-deshabilitado-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Switch-deshabilitado-dark-darwin.png` (nuevas) | `Switch-deshabilitado`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/Tabs-primera-elegida-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/Tabs-primera-elegida-dark-darwin.png` (nuevas) | `Tabs-primera-elegida`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/TabsList-en-las-pestanas-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/TabsList-en-las-pestanas-dark-darwin.png` (nuevas) | `TabsList-en-las-pestanas`, blanco y oscuro. |
| `e2e/component-catalogue.spec.ts-snapshots/TabsTrigger-en-las-pestanas-white-darwin.png` `e2e/component-catalogue.spec.ts-snapshots/TabsTrigger-en-las-pestanas-dark-darwin.png` (nuevas) | `TabsTrigger-en-las-pestanas`, blanco y oscuro. |

Capturas de `e2e/contacts.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/contacts.spec.ts-snapshots/alias-in-place-white-darwin.png` `e2e/contacts.spec.ts-snapshots/alias-in-place-dark-darwin.png` (nuevas) | `alias-in-place`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/blocked-white-darwin.png` `e2e/contacts.spec.ts-snapshots/blocked-dark-darwin.png` (nuevas) | `blocked`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/contacts-white-darwin.png` `e2e/contacts.spec.ts-snapshots/contacts-dark-darwin.png` (nuevas) | `contacts`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/contacts-empty-white-darwin.png` `e2e/contacts.spec.ts-snapshots/contacts-empty-dark-darwin.png` (nuevas) | `contacts-empty`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/invite-found-white-darwin.png` `e2e/contacts.spec.ts-snapshots/invite-found-dark-darwin.png` (nuevas) | `invite-found`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/notifications-white-darwin.png` `e2e/contacts.spec.ts-snapshots/notifications-dark-darwin.png` (nuevas) | `notifications`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/person-blocked-white-darwin.png` `e2e/contacts.spec.ts-snapshots/person-blocked-dark-darwin.png` (nuevas) | `person-blocked`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/person-contact-white-darwin.png` `e2e/contacts.spec.ts-snapshots/person-contact-dark-darwin.png` (nuevas) | `person-contact`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/person-none-white-darwin.png` `e2e/contacts.spec.ts-snapshots/person-none-dark-darwin.png` (nuevas) | `person-none`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/person-received-white-darwin.png` `e2e/contacts.spec.ts-snapshots/person-received-dark-darwin.png` (nuevas) | `person-received`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/person-sent-white-darwin.png` `e2e/contacts.spec.ts-snapshots/person-sent-dark-darwin.png` (nuevas) | `person-sent`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/requests-received-white-darwin.png` `e2e/contacts.spec.ts-snapshots/requests-received-dark-darwin.png` (nuevas) | `requests-received`, blanco y oscuro. |
| `e2e/contacts.spec.ts-snapshots/requests-sent-white-darwin.png` `e2e/contacts.spec.ts-snapshots/requests-sent-dark-darwin.png` (nuevas) | `requests-sent`, blanco y oscuro. |

Capturas de `e2e/invite-links.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/invite-links.spec.ts-snapshots/backoffice-invite-links-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/backoffice-invite-links-dark-darwin.png` (nuevas) | `backoffice-invite-links`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-invalid-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-invalid-dark-darwin.png` (nuevas) | `invitation-invalid`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-joined-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-joined-dark-darwin.png` (nuevas) | `invitation-joined`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-long-alias-phone-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-long-alias-phone-dark-darwin.png` (nuevas) | `invitation-long-alias-phone`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-own-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-own-dark-darwin.png` (nuevas) | `invitation-own`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-preview-image-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-preview-image-dark-darwin.png` (nuevas) | `invitation-preview-image`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-signed-out-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-signed-out-dark-darwin.png` (nuevas) | `invitation-signed-out`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invitation-valid-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invitation-valid-dark-darwin.png` (nuevas) | `invitation-valid`, blanco y oscuro. |
| `e2e/invite-links.spec.ts-snapshots/invite-sheet-link-white-darwin.png` `e2e/invite-links.spec.ts-snapshots/invite-sheet-link-dark-darwin.png` (nuevas) | `invite-sheet-link`, blanco y oscuro. |

Capturas de `e2e/live-updates.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/live-updates.spec.ts-snapshots/backoffice-live-now-white-darwin.png` `e2e/live-updates.spec.ts-snapshots/backoffice-live-now-dark-darwin.png` (nuevas) | `backoffice-live-now`, blanco y oscuro. |
| `e2e/live-updates.spec.ts-snapshots/backoffice-live-settings-white-darwin.png` `e2e/live-updates.spec.ts-snapshots/backoffice-live-settings-dark-darwin.png` (nuevas) | `backoffice-live-settings`, blanco y oscuro. |

Capturas de `e2e/seasonal-themes.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-white-darwin.png` `e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-dark-darwin.png` | `backoffice-themes-add-error`, blanco y oscuro. |

Capturas de `e2e/suggestions.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/suggestions.spec.ts-snapshots/backoffice-suggestion-settings-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/backoffice-suggestion-settings-dark-darwin.png` (nuevas) | `backoffice-suggestion-settings`, blanco y oscuro. |
| `e2e/suggestions.spec.ts-snapshots/contacts-suggestions-row-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/contacts-suggestions-row-dark-darwin.png` (nuevas) | `contacts-suggestions-row`, blanco y oscuro. |
| `e2e/suggestions.spec.ts-snapshots/invite-sheet-suggestions-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/invite-sheet-suggestions-dark-darwin.png` (nuevas) | `invite-sheet-suggestions`, blanco y oscuro. |
| `e2e/suggestions.spec.ts-snapshots/profile-appear-in-suggestions-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/profile-appear-in-suggestions-dark-darwin.png` (nuevas) | `profile-appear-in-suggestions`, blanco y oscuro. |
| `e2e/suggestions.spec.ts-snapshots/suggestions-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/suggestions-dark-darwin.png` (nuevas) | `suggestions`, blanco y oscuro. |
| `e2e/suggestions.spec.ts-snapshots/suggestions-empty-white-darwin.png` `e2e/suggestions.spec.ts-snapshots/suggestions-empty-dark-darwin.png` (nuevas) | `suggestions-empty`, blanco y oscuro. |

Capturas de `e2e/theme-decorations.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-white-darwin.png` `e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-dark-darwin.png` | `catalogue-theme-image-control`, blanco y oscuro. |
| `e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-picker-white-darwin.png` `e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-picker-dark-darwin.png` | `catalogue-theme-image-picker`, blanco y oscuro. |

Capturas de `e2e/theme-editor.spec.ts-snapshots/`:

| Archivo | Qué muestra |
|---|---|
| `e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-white-darwin.png` `e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-dark-darwin.png` | `catalogue-theme-contrast`, blanco y oscuro. |
| `e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-white-darwin.png` `e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-dark-darwin.png` | `catalogue-theme-navigation`, blanco y oscuro. |

## Tests

| Archivo | Qué prueba |
|---|---|
| `android/app/src/test/java/app/base/ApiProtectionTest.kt` (nuevo) | 0045 AC-12: solo hashes. |
| `android/app/src/test/java/app/base/B003LocalDatabaseUpgradeTest.kt` (nuevo) | B003: base de `VERSION - 1` que abre vacía. |
| `android/app/src/test/java/app/base/ContactsTest.kt` (nuevo) | 0044: pantallas, view models, base local. |
| `android/app/src/test/java/app/base/InviteLinksTest.kt` (nuevo) | 0047: App Links, Sumarme, compartir (AC-16 con permiso en el cierre). |
| `android/app/src/test/java/app/base/LiveUpdatesTest.kt` (nuevo) | 0046: socket con `MockWebServer` y disparadores. |
| `android/app/src/test/java/app/base/SuggestionsTest.kt` (nuevo) | 0048: pantallas y capturas. |
| `backend/tests/fakes/live_channel.py` (nuevo) | Canal en vivo falso en memoria. |
| `backend/tests/test_api_protection.py` (nuevo) | 0045, AC-1 a AC-13: forma, costo, trusted documents, límites, IP. |
| `backend/tests/test_backoffice_access.py` | E02, con los permisos nuevos. |
| `backend/tests/test_close_e02.py` | E02, con la sesión de registro. |
| `backend/tests/test_contacts.py` (nuevo) | 0044, AC-1 a AC-30: estados, alias, búsqueda, cupos, sync, backoffice. |
| `backend/tests/test_invite_links.py` (nuevo) | 0047: firma, vencimiento, tope diario, Sumarme, backoffice. |
| `backend/tests/test_live_updates.py` (nuevo) | 0046: ticket, socket, límites, códigos de cierre, señales. |
| `backend/tests/test_profile_account_and_testers.py` | E06, con el alias. |
| `backend/tests/test_profile_sync.py` | E06, con el cursor de delta. |
| `backend/tests/test_suggestions.py` (nuevo) | 0048: fuentes, lote del día, descartes, ajustes. |
| `ios/LintRules/Tests/LintRulesTests/LintRulesTests.swift` | AC-7: features sin ciclos (permiso en el cierre). |
| `ios/Packages/Tests/SkeletonTests/ApiProtectionTests.swift` (nuevo) | 0045 AC-12: solo ids de operación. |
| `ios/Packages/Tests/SkeletonTests/ComponentCatalogueTests.swift` | 0015, con las entradas nuevas (permiso). |
| `ios/Packages/Tests/SkeletonTests/ContactsScreenTests.swift` (nuevo) | 0044: pantallas y capturas. |
| `ios/Packages/Tests/SkeletonTests/ContactsTests.swift` (nuevo) | 0044: repositorio, view models, SwiftData. |
| `ios/Packages/Tests/SkeletonTests/InviteLinksTests.swift` (nuevo) | 0047: esquema, Sumarme, compartir. |
| `ios/Packages/Tests/SkeletonTests/LiveUpdatesTests.swift` (nuevo) | 0046: socket falso y disparadores. |
| `ios/Packages/Tests/SkeletonTests/SuggestionsTests.swift` (nuevo) | 0048: pantallas y capturas. |
| `ios/UITests/NavigationUITests.swift` | AC-5: Próximamente solo en Inicio, Grupos y Novedades (permiso en el cierre). |
| `web/e2e/api-protection.spec.ts` (nuevo) | 0045: pestaña API en blanco y oscuro. |
| `web/e2e/backoffice-access.spec.ts` | E02 AC-10: cuatro entradas del menú, con Live (cierre). |
| `web/e2e/contacts.spec.ts` (nuevo) | 0044: pantallas de red en blanco y oscuro. |
| `web/e2e/invite-links.spec.ts` (nuevo) | 0047: invitación, imagen y botón a 360 px. |
| `web/e2e/live-updates.spec.ts` (nuevo) | 0046: Live del backoffice. |
| `web/e2e/suggestions.spec.ts` (nuevo) | 0048: sugerencias. |
| `web/e2e/web-skeleton.spec.ts` | AC-3: Contactos y Notificaciones ya construidas (cierre). |
| `web/tests/api-protection.test.tsx` (nuevo) | 0045: hash por el servidor, IP, `UNKNOWN_OPERATION`. |
| `web/tests/app-texts-as-keys.test.tsx` | AC-3, dentro de un provider de Apollo (cierre). |
| `web/tests/apps-choose-any-language.test.tsx` | Con `operationText(body)` (cierre). |
| `web/tests/backoffice-close-e02.test.tsx` | E02, operaciones por hash. |
| `web/tests/backoffice-settings.test.tsx` | AC-8: pestañas nuevas (cierre). |
| `web/tests/choose-app-language.test.tsx` | Operaciones por hash. |
| `web/tests/close-e06.test.tsx` | Operaciones por hash. |
| `web/tests/component-catalogue.test.tsx` | AC-1 y AC-7: listas completas (cierre). |
| `web/tests/contacts.test.tsx` (nuevo) | 0044: pantallas, acciones, backoffice. |
| `web/tests/first-text-key.test.tsx` | Operaciones por hash. |
| `web/tests/invite-links.test.tsx` (nuevo) | 0047: página, imagen, compartir, `assetlinks.json`. |
| `web/tests/live-updates.test.tsx` (nuevo) | 0046: ticket, un socket por navegador, refrescos. |
| `web/tests/profile-account.test.tsx` | `Me` con alias. |
| `web/tests/seasonal-themes.test.tsx` | Operaciones por hash. |
| `web/tests/social-sign-in.test.tsx` | AC-22: columna Alias y pestañas del usuario. |
| `web/tests/suggestions.test.tsx` (nuevo) | 0048 (`first: 50` en el cierre). |
| `web/tests/support/operation-text.ts` (nuevo) | Texto de la operación desde el hash, para los backends falsos. |
| `web/tests/theme-decorations.test.tsx` | Operaciones por hash. |
| `web/tests/theme-editor.test.tsx` | AC-6: grupos de las entradas nuevas. |
| `web/tests/web-skeleton.test.tsx` | Navegación con la campana. |

## Cierre de la épica

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1 componentes de 0048 sin entrada de catálogo | Regresión | Cinco entradas nuevas con capturas. |
| F-2 `InviteLinksTest` AC-16 según el tiempo | Regresión | El test espera el contacto guardado (permiso). |
| F-3 `RequestsViewModel` importaba el `LiveTopic` de Apollo | Refactor | `LiveSignals.contactsChanges()`: la feature no depende del tipo generado. |
| F-4 y F-23 `MainActivity` usaba declaraciones no públicas | Refactor | `InviteLinksNavigation.kt`, una entrada pública (y detekt contento). |
| F-5 `FeaturesNetwork` depende de `FeaturesAccounts` | Regresión | El lint permite dependencias entre features sin ciclos (permiso). |
| F-6, F-7, F-8 tests viejos de la web | Regresión | Listas fijas al día, provider de Apollo, `operationText(body)` (permiso). |
| F-9 capturas viejas y del catálogo | Regresión | `Snackbar` dentro de `OverlayFrame` (bug real de 0044), capturas nuevas grabadas. |
| F-10 backend con timeouts | Entorno | OrbStack colgado; reiniciado, 799 pasan. |
| F-11 a F-13 el socket aplicaba límites y usaba el repositorio | Refactor | `LiveService`, `AdminContext.live` y dos contratos de import-linter. |
| F-14 `SUGGESTIONS_FIRST = 5` en los clientes | Refactor | Piden 50; decide `visible_max` del servidor. |
| F-15 la ruta `/i/[token]` armaba los enlaces | Refactor | `invitationLinks` en la feature; los metadatos quedan en la ruta. |
| F-16 `PersonView` y `SuggestionView` copiados a mano | Refactor | Derivados de los tipos generados. |
| F-17 `via_id` como referencia "tipo + id" | Requerimiento | Posible requerimiento en E11. |
| F-18 links sin historial ni eventos | Requerimiento | Posible requerimiento en E10. |
| F-19 el consumidor en vivo llama al adaptador | Sin cambio | `app/consumers.py` es la raíz de composición. |
| F-20 la consulta `suggestions` escribe | Excepción | Aprobada y escrita en la skill. |
| F-21 limpieza del alias copiada en los clientes | Refactor | Documentada como limpieza de entrada; decide el backend. |
| F-22 `test_android_identity` AC-7 | Regresión | Espera `WEB_HOST` y `WEB_HOST_RELEASE` (permiso). |
| F-24 `NavigationUITests` AC-5 | Regresión | Sin Próximamente en Contactos y Notificaciones (permiso); la campana recuperó el rasgo seleccionado. |

## Prueba manual

- Web en local y en staging (Brave, en la Mac y el celular): contactos, solicitudes en vivo entre dos
  sesiones, link compartido por WhatsApp con su tarjeta, botón a 360 px.
- Android en el emulador apuntado a local (10.0.2.2) y en el celular del desarrollador
  por depuración inalámbrica: App Link, Sumarme y compartir.
- iOS en el Simulador apuntado a local: contactos y sugerencias. Los links se dieron por
  buenos sin probarlos a mano.
- B003 en el emulador con `PRAGMA user_version=1`.

## Pendiente para lo que viene

- Universal Links, banner de Apple y botón del App Store cuando haya cuenta paga
  (`docs/production-readiness.md`).
- `assetlinks.json` de staging sin huellas hasta que se cargue `ANDROID_CERT_SHA256` en
  Vercel.
- Registrar el web en el build de Vercel, para que un error de configuración rompa el
  build.
- Historial y eventos de los links (E10) y `via_user_id` de las sugerencias (E11).
- Gráficos y alertas del pico de conexiones (E18), seguir perfiles públicos (E19).
- E09: el radar, que pregunta a `network` si dos usuarios son contactos.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica. | — |
