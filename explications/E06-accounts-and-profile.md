# E06 - Cuentas, login social y perfil: cómo se construyó la épica

Épica: [`epics/E06-accounts-and-profile.md`](../epics/E06-accounts-and-profile.md)
(versión `v0.6`, ADR 0002, 0005, 0009 y 0014). Proyectos: **backend, android, ios y
web**. Fecha: 2026-12-13.
Alcance: `git diff v0.5.5 v0.6.4` (767 archivos: 190 de android, 268 de ios, 213 de web, 56 de backend y 40 de tests).

## Qué resuelve

La app pasa a tener usuarios de verdad. Se entra con Google o GitHub, la sesión dura
90 días por dispositivo, y Perfil muestra la foto y el nombre de la persona, también
sin conexión en Android e iOS. Desde Perfil se edita el nombre, se cambia o quita la
foto, se ven y cierran las sesiones de otros dispositivos y se elimina la cuenta, con
días de gracia para arrepentirse. El backoffice ve los usuarios y marca testers, que
reciben temas e idiomas antes que el resto.

| Caso | Qué pasa |
|---|---|
| Primer ingreso con Google o GitHub | Se crea el usuario, se copia la foto del proveedor y se entra a la app |
| Mismo email verificado con otro proveedor | Se vincula al mismo usuario |
| Pasan 15 minutos | El access token se renueva solo con el refresh token rotativo |
| Perfil sin conexión (Android, iOS) | Se lee de la base local; las acciones que escriben se deshabilitan |
| Cambiar la foto | Se recorta en cuadrado, se sube firmada y se ve el recorte hasta que el worker la procesa |
| Eliminar la cuenta | Se cierra todo y, si se vuelve a entrar dentro de la gracia, la cuenta se reactiva |
| Pasada la gracia | Un job anonimiza la cuenta |
| Tester | Ve los temas y los idiomas marcados "solo testers" |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.6.1` | [`requirements/0038-social-sign-in-and-auth-gate.md`](../requirements/0038-social-sign-in-and-auth-gate.md) | Login social con el navegador del sistema, sesiones y auth gate en los tres clientes, Usuarios en el backoffice |
| `v0.6.2` | [`requirements/0039-local-database-and-profile-sync.md`](../requirements/0039-local-database-and-profile-sync.md) | Base local (Room, SwiftData), sync por cursor `sync_xid`, foto del proveedor |
| `v0.6.3` | [`requirements/0040-profile-edit-account-deletion-sessions-testers.md`](../requirements/0040-profile-edit-account-deletion-sessions-testers.md) | Nombre, foto con recorte, baja con gracia, Mis sesiones, testers |
| `v0.6.4` | [`requirements/0041-close-e06.md`](../requirements/0041-close-e06.md) | Suite completa, revisión de arquitectura y sus 19 hallazgos |

## Cómo se implementó

### Login social con el navegador del sistema

- **Alternativas**: el SDK nativo de cada proveedor (Credential Manager en Android) o
  el navegador del sistema con el backend como intermediario (RFC 8252, OAuth 2.0 for
  Native Apps, y PKCE de RFC 7636 entre la app y el backend). Se eligió el navegador
  para todos: un solo flujo, sin SDK de proveedores en las apps, y GitHub no tiene SDK
  nativo. Un iframe o un WebView quedaron descartados porque Google los bloquea
  (`disallowed_useragent`) y ambos proveedores prohíben mostrarse en iframes.
- **Cómo se ve**: en Android, Custom Tabs (`androidx.browser`); en iOS,
  `ASWebAuthenticationSession`; en la web, un popup de unos 500 por 600 que avisa a la
  página con `postMessage` (solo del mismo origen) y, si el navegador lo bloquea, sigue
  en la misma pestaña.
- **Backend**: módulo `accounts` con el puerto `IdentityProvider` y los adaptadores de
  Google (OpenID Connect) y GitHub (GitHub App, con el permiso de cuenta "Email
  addresses: Read-only"). Las credenciales se guardan en el backoffice desde el 0013;
  la callback es `https://<host del backend>/accounts/oauth/<proveedor>/callback`.
- **Configuración**: `ACCESS_TOKEN_SIGNING_KEY` (32 caracteres o más fuera de local),
  `SIGN_IN_REDIRECT_URIS` (coincidencia exacta: `<APP_ID>:/oauth`,
  `<APP_BUNDLE_ID>:/oauth` y `https://<WEB_HOST>/api/auth/callback`) y
  `DEVELOPMENT_LOGIN`, que solo vale en local y se pone en `compose.override.yml`.
  Dependencias: `uv add pyjwt httpx`, `androidx.browser` en Android.
- **Login de desarrollo**: `docker compose exec backend python -m
  app.modules.accounts.seed_test_users` siembra Jugador 1 a 10.
- **Problemas**: el Keychain de iOS respondía `-34018` en los tests del paquete; los
  tests pasaron a un bundle alojado en la app (`SkeletonTests` en `project.yml`). Un
  refresh compartido 30 segundos en la web se filtraba entre pedidos; quedó "un refresh
  en vuelo por token".

### Sesiones y tokens

Access token JWT de 15 minutos; refresh token rotativo guardado como hash, 90 días
deslizantes, uno por dispositivo; el reuso de un refresh ya usado cierra esa sesión
(RFC 9700). En el cierre se agregó el bloqueo de fila (`with_for_update()` con
`populate_existing`) para el código de un solo uso y el refresh token, porque dos
pedidos paralelos pasaban los dos. Android guarda los tokens cifrados con Keystore,
iOS en el Keychain y la web en cookies `HttpOnly` que solo maneja el servidor de
Next.js.

En la web, la ruta `/api/graphql` hace de backend for frontend: agrega el token y, ante
`UNAUTHENTICATED`, renueva una vez. Un render del servidor no puede escribir cookies:
el proxy manda una página con `app_refresh` y sin `app_access` a `/api/auth/renew`, que
renueva, guarda las cookies y vuelve con un `Location` relativo (detrás del proxy, la
ruta ve `localhost` y una URL absoluta cambiaba de origen).

### Base local y sincronización por cursor

- **Alternativas**: una consulta `sync` única con un cursor para todos los tipos, o una
  por tipo. Se eligió una por tipo (`syncUsers`), cada una con su cursor, así cada
  épica suma la suya sin tocar las otras.
- **Cursor**: cada tabla sincronizada tiene `sync_xid` (`xid8`) que un trigger pone en
  `pg_current_xact_id()`; el cursor nuevo es `pg_snapshot_xmin(pg_current_snapshot())`.
  La función y el trigger se declaran con `alembic-utils` (`uv add alembic-utils`,
  `app/db/sync.py`) para que `alembic revision --autogenerate` los genere; `env.py`
  escribe el tipo `Xid8` con su import.
- **Android**: Room 2.8.5 por KSP; entidades y DAOs en `core/database`, como en Now in
  Android, porque `core` no puede importar features. Un ciclo de Hilt
  (sesión, cliente, tipo sincronizado, motor) se cortó con `dagger.Lazy<SyncEngine>`.
- **iOS**: SwiftData con un archivo por versión de esquema (`local-v<N>.store`), los
  `@Model` en la feature.
- **Quién soy**: `User.isMe` en el API, en lugar de leer el `sub` del token, que es
  opaco para el cliente (RFC 9068).
- **Problemas**: la primera migración se tocó a mano y se rehízo solo con
  herramientas. asyncpg espera `int` para `xid8`, por eso los cursores comparan con
  `CAST(<int> AS xid8)`.

### Foto de perfil

La foto del proveedor la copia un consumidor del worker (`ImagesService.import_remote`).
Para cambiarla se eligió una librería de recorte por cliente: CanHub
Android-Image-Cropper, TOCropViewController en iOS y react-easy-crop en web. Se guarda
un cuadrado de hasta 1024 px y el círculo es solo una máscara. La subida es un `PUT`
firmado (ADR 0009) y, como el worker procesa la imagen después, los clientes muestran
el recorte local y vuelven a pedir el usuario cada 2 segundos hasta un minuto. Sin
foto se ve una silueta genérica. La actividad de CanHub exige un tema AppCompat: se le
dio `Theme.App.Crop` en el manifest con `tools:node="merge"`.

### Baja de cuenta, sesiones y testers

La baja desactiva la cuenta y cierra todas las sesiones; volver a entrar dentro de los
días de gracia (ajuste del backoffice) la reactiva, y pasada la gracia un job la
anonimiza. Mis sesiones lista los dispositivos y cierra uno u otros; `revokeSession`
devuelve `Session | SessionNotFound`. El backoffice tiene la sección Usuarios (lista,
detalle e interruptor Tester), y los temas se pueden activar solo para testers
(`testers_only`). Cada cambio de estado o de tester escribe una fila en `user_changes`
con el `Actor`.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Navegador del sistema y backend intermediario para todos los proveedores | Desarrollador, ADR 0005 |
| 2 | Popup con `postMessage` en la web | Desarrollador |
| 3 | Sección Usuarios del backoffice en el primer ticket, de solo lectura | Desarrollador, ADR 0007 |
| 4 | Una consulta de sync por tipo con su cursor `sync_xid` | Implementación, ADR 0014 |
| 5 | `User.isMe` en lugar de leer el token en el cliente | Implementación |
| 6 | La foto del proveedor entra en el ticket 2 para tener algo visible sin señal | Desarrollador |
| 7 | Librerías de recorte, cuadrado guardado y círculo como máscara | Desarrollador |
| 8 | Silueta genérica en lugar de iniciales | Desarrollador |
| 9 | Foto de Perfil en la navegación | Desarrollador |
| 10 | Menos tickets y más grandes | Desarrollador |
| 11 | Bloqueo de fila en valores de un solo uso; claves de firma de 32 o más | Cierre de la épica |
| 12 | Historial `user_changes` con el `Actor` | Cierre de la épica |
| 13 | La regla del nombre solo en el backend | Cierre de la épica |
| 14 | Renovación del token por el proxy y una ruta; caché por audiencia para más adelante | Cierre de la épica, Desarrollador |

## Mapa

```mermaid
flowchart LR
    App[Android, iOS, web] --> Browser[Navegador del sistema]
    Browser --> OAuth[accounts router OAuth]
    OAuth --> Provider[Google o GitHub]
    App --> GQL[GraphQL accounts]
    Web[Web BFF y proxy] --> GQL
    GQL --> Service[AccountsService]
    Service --> DB[(users, sessions, user_changes)]
    Service --> Outbox[Outbox]
    Outbox --> Worker[Worker foto y anonimizar]
    Worker --> Images[images]
    App --> Local[(Room o SwiftData)]
    Local --> Sync[SyncEngine syncUsers]
    Sync --> GQL
```

## Cómo funciona

### Ingreso

```mermaid
sequenceDiagram
    participant A as App
    participant N as Navegador
    participant B as Backend
    participant P as Proveedor
    A->>N: abre start con PKCE y redirect
    N->>B: /accounts/oauth/start
    B->>P: autorización
    P->>B: callback con código
    B->>N: redirect a la app con código de un solo uso
    N->>A: código
    A->>B: completeSignIn con el verificador
    B->>A: access y refresh token
```

### Renovación en la web

```mermaid
sequenceDiagram
    participant N as Navegador
    participant X as Proxy
    participant R as /api/auth/renew
    participant B as Backend
    N->>X: GET página sin app_access
    X->>N: redirect a renew con next
    N->>R: GET renew
    R->>B: refreshSession
    B->>R: tokens nuevos
    R->>N: cookies y Location relativo
    N->>X: GET página con app_access
```

### Sincronización

```mermaid
sequenceDiagram
    participant E as SyncEngine
    participant B as Backend
    participant L as Base local
    E->>B: syncUsers con el cursor guardado
    B->>E: usuarios con sync_xid mayor o igual y cursor nuevo
    E->>L: upsert y cursor
    L->>E: Perfil observa la base
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.env.example` | variables nuevas: clave de firma, destinos del login, login de desarrollo |
| `admin_schema.graphql` | esquema admin exportado |
| `alembic/env.py` | registra trigger y función de `sync_xid` y el tipo `Xid8` |
| `alembic/versions/20261211_1429_fea7a0372247_accounts_users_identities_sessions.py` (nuevo) | migración: usuarios, identidades, códigos e intentos, sesiones |
| `alembic/versions/20261212_0036_307efb6530f2_users_photo_and_sync_xid.py` (nuevo) | migración: foto del usuario, `sync_xid` y su trigger |
| `alembic/versions/20261212_1454_f44acb822484_accounts_deletion_testers_photo.py` (nuevo) | migración: baja con gracia, testers, temas solo testers |
| `alembic/versions/20261213_1550_5908804ded3c_user_changes_and_image_uploader_fk.py` (nuevo) | migración: `user_changes` y FK de `images.uploaded_by_id` |
| `app/api/admin_context.py` | contexto admin con el `Actor` y el DataLoader de fotos |
| `app/api/admin_router.py` | monta el esquema admin |
| `app/api/admin_schema.py` | suma tipos de Usuarios al esquema admin |
| `app/api/context.py` | contexto con el usuario y la sesión del access token |
| `app/api/router.py` | monta las rutas OAuth de `accounts` |
| `app/api/schema.py` | suma consultas y mutaciones de `accounts` |
| `app/consumers.py` | registra el consumidor de la foto del proveedor |
| `app/core/actor.py` | `Actor` con el usuario y el operador |
| `app/core/backoffice_permissions.py` | permiso `USERS` |
| `app/core/config.py` | claves de firma (mínimo 32), destinos, login de desarrollo |
| `app/core/errors.py` | código `UNAUTHENTICATED` |
| `app/db/sync.py` (nuevo) | función y trigger de `sync_xid` con alembic-utils |
| `app/main.py` | valida la configuración del login al arrancar |
| `app/models/__init__.py` | modelos de `accounts` y entidades de base |
| `app/modules/accounts/__init__.py` (nuevo) | módulo nuevo |
| `app/modules/accounts/adapters/__init__.py` (nuevo) | paquete de adaptadores |
| `app/modules/accounts/adapters/github.py` (nuevo) | adaptador GitHub (OAuth, email verificado) |
| `app/modules/accounts/adapters/google.py` (nuevo) | adaptador Google (OpenID Connect) |
| `app/modules/accounts/admin_api.py` (nuevo) | Usuarios del backoffice: lista, detalle, tester |
| `app/modules/accounts/api.py` (nuevo) | login, sesiones, `me`, `syncUsers`, perfil, baja |
| `app/modules/accounts/consumers.py` (nuevo) | copia la foto del proveedor |
| `app/modules/accounts/dependencies.py` (nuevo) | arma servicio y adaptadores |
| `app/modules/accounts/jobs.py` (nuevo) | anonimiza cuentas pasada la gracia |
| `app/modules/accounts/models.py` (nuevo) | usuarios, identidades, sesiones, refresh tokens, `user_changes` |
| `app/modules/accounts/ports.py` (nuevo) | puerto `IdentityProvider` |
| `app/modules/accounts/repository.py` (nuevo) | consultas, con bloqueo de filas de un solo uso |
| `app/modules/accounts/router.py` (nuevo) | inicio y callback OAuth |
| `app/modules/accounts/schemas.py` (nuevo) | tipos y eventos del módulo |
| `app/modules/accounts/seed_test_users.py` (nuevo) | siembra Jugador 1 a 10 en local |
| `app/modules/accounts/service.py` (nuevo) | casos de uso: login, refresh, perfil, baja, testers, historial |
| `app/modules/accounts/tokens.py` (nuevo) | access tokens JWT y hashes |
| `app/modules/app_config/admin_api.py` | días de gracia y temas solo testers |
| `app/modules/app_config/api.py` | tema e idiomas según el tester |
| `app/modules/app_config/dependencies.py` | servicio con el lector de testers |
| `app/modules/app_config/generated_texts.py` | textos generados |
| `app/modules/app_config/models.py` | `testers_only` en temas |
| `app/modules/app_config/repository.py` | consultas de temas para testers |
| `app/modules/app_config/schemas.py` | ajuste de días de gracia |
| `app/modules/app_config/service.py` | credenciales de proveedores y temas por audiencia |
| `app/modules/app_config/text_contract.json` | contrato de textos generado |
| `app/modules/app_config/token_contract.json` | contrato de tokens generado |
| `app/modules/images/models.py` | FK de `uploaded_by_id` |
| `app/modules/images/repository.py` | URLs de varias imágenes de una vez |
| `app/modules/images/schemas.py` | importación remota |
| `app/modules/images/service.py` | `import_remote` para la foto del proveedor |
| `compose.override.yml` | `DEVELOPMENT_LOGIN` en local |
| `pyproject.toml` | pyjwt, httpx, alembic-utils |
| `schema.graphql` | esquema cliente exportado |
| `uv.lock` | lock generado |

Migraciones generadas con `alembic revision --autogenerate`: usuarios, identidades y sesiones (0038); foto y `sync_xid` (0039); baja, testers y temas solo testers (0040); `user_changes` y la FK de `images` (0041).

## Android

| Archivo | Qué hace |
|---|---|
| `app/build.gradle.kts` | Room, KSP, Browser, CanHub, Coil |
| `app/src/main/AndroidManifest.xml` | redirect del login y tema del recorte |
| `app/src/main/graphql/core/auth/Session.graphql` (nuevo) | operaciones de sesión |
| `app/src/main/graphql/features/accounts/Accounts.graphql` (nuevo) | login y `syncUsers` |
| `app/src/main/graphql/features/accounts/Profile.graphql` (nuevo) | perfil, foto, baja, sesiones |
| `app/src/main/graphql/schema.graphql` | esquema sincronizado |
| `app/src/main/java/app/base/AppShell.kt` | slot del Perfil en la navegación |
| `app/src/main/java/app/base/MainActivity.kt` | auth gate, sync y `ProfileDiscDestination` |
| `app/src/main/java/app/base/MainApplication.kt` | disparadores de la sync |
| `app/src/main/java/app/base/core/auth/ApolloSessionApi.kt` (nuevo) | sesión contra el backend |
| `app/src/main/java/app/base/core/auth/AuthModule.kt` (nuevo) | inyección de la sesión |
| `app/src/main/java/app/base/core/auth/KeystoreTokenStore.kt` (nuevo) | tokens cifrados con Keystore |
| `app/src/main/java/app/base/core/auth/Pkce.kt` (nuevo) | PKCE (RFC 7636) |
| `app/src/main/java/app/base/core/auth/SessionManager.kt` (nuevo) | sesión: login, refresh, salida |
| `app/src/main/java/app/base/core/auth/SessionTypes.kt` (nuevo) | tipos de la sesión |
| `app/src/main/java/app/base/core/auth/SignInRedirect.kt` (nuevo) | redirect del navegador |
| `app/src/main/java/app/base/core/auth/SignInRedirects.kt` (nuevo) | canal de redirects |
| `app/src/main/java/app/base/core/database/LocalDatabase.kt` (nuevo) | Room: usuarios y cursores |
| `app/src/main/java/app/base/core/network/ApolloClient.kt` | token y refresh en cada pedido |
| `app/src/main/java/app/base/core/network/ConnectionMonitor.kt` (nuevo) | estado de la conexión |
| `app/src/main/java/app/base/core/network/NetworkModule.kt` | inyección de red |
| `app/src/main/java/app/base/core/network/SignedUploader.kt` (nuevo) | PUT firmado de la foto |
| `app/src/main/java/app/base/core/sync/SyncEngine.kt` (nuevo) | sync inicial y por cursor |
| `app/src/main/java/app/base/core/sync/SyncModule.kt` (nuevo) | tipos sincronizados |
| `app/src/main/java/app/base/core/sync/SyncTriggers.kt` (nuevo) | inicio, primer plano, reconexión |
| `app/src/main/java/app/base/features/accounts/AccountsNavigation.kt` (nuevo) | entrada pública: ingreso, Perfil, sesiones |
| `app/src/main/java/app/base/features/accounts/AccountsRepository.kt` (nuevo) | contrato del login |
| `app/src/main/java/app/base/features/accounts/DeleteAccountDialog.kt` (nuevo) | diálogo de baja con sus estados |
| `app/src/main/java/app/base/features/accounts/DeleteAccountViewModel.kt` (nuevo) | estado del diálogo de baja |
| `app/src/main/java/app/base/features/accounts/PhotoMenu.kt` (nuevo) | menú galería, cámara, quitar |
| `app/src/main/java/app/base/features/accounts/ProfileAccount.kt` (nuevo) | avatar, nombre y acciones de Perfil |
| `app/src/main/java/app/base/features/accounts/ProfileDisc.kt` (nuevo) | foto chica de la navegación |
| `app/src/main/java/app/base/features/accounts/ProfileEditor.kt` (nuevo) | cambios del perfil contra el backend |
| `app/src/main/java/app/base/features/accounts/ProfileName.kt` (nuevo) | nombre editable con lápiz |
| `app/src/main/java/app/base/features/accounts/ProfilePhoto.kt` (nuevo) | recorte a JPEG cuadrado |
| `app/src/main/java/app/base/features/accounts/ProfileScreen.kt` (nuevo) | pantalla Perfil |
| `app/src/main/java/app/base/features/accounts/ProfileViewModel.kt` (nuevo) | estado de Perfil |
| `app/src/main/java/app/base/features/accounts/SessionsScreen.kt` (nuevo) | Mis sesiones |
| `app/src/main/java/app/base/features/accounts/SignInScreen.kt` | botones por proveedor |
| `app/src/main/java/app/base/features/accounts/SignInViewModel.kt` (nuevo) | estado del ingreso |
| `app/src/main/java/app/base/features/accounts/TestUsersScreen.kt` (nuevo) | login de desarrollo |
| `app/src/main/java/app/base/features/accounts/data/AccountsModule.kt` (nuevo) | inyección de la feature |
| `app/src/main/java/app/base/features/accounts/data/ApolloAccountsRepository.kt` (nuevo) | login contra el backend |
| `app/src/main/java/app/base/features/accounts/data/ApolloProfileApi.kt` (nuevo) | perfil contra el backend |
| `app/src/main/java/app/base/features/accounts/data/ApolloUsersType.kt` (nuevo) | tipo sincronizado `users` |
| `app/src/main/java/app/base/features/accounts/data/LocalAccountsRepository.kt` (nuevo) | Perfil desde Room |
| `app/src/main/java/app/base/features/appconfig/AppConfigNavigation.kt` | refresca tema y textos al cambiar la sesión |
| `app/src/main/java/app/base/features/appconfig/SessionChangeRefresh.kt` (nuevo) | aviso de cambio de sesión |
| `app/src/main/java/app/base/ui/AppImageLoader.kt` (nuevo) | cargador de imágenes |
| `app/src/main/java/app/base/ui/Avatar.kt` (nuevo) | foto o silueta, grande y chica |
| `app/src/main/java/app/base/ui/Navigation.kt` | ítem con imagen |
| `app/src/main/java/app/base/ui/NavigationItem.kt` | ítem con imagen |
| `app/src/main/java/app/base/ui/OfflineBanner.kt` (nuevo) | aviso sin conexión |
| `app/src/main/java/app/base/ui/screen/DetailScreen.kt` (nuevo) | floorplan de detalle |
| `app/src/main/java/app/base/ui/screen/FormScreen.kt` (nuevo) | floorplan de formulario |
| `app/src/main/java/app/base/ui/screen/ListScreen.kt` (nuevo) | floorplan de lista |
| `app/src/main/java/app/base/ui/text/generated/Texts.kt` | textos generados |
| `app/src/main/java/app/base/ui/theme/generated/Tokens.kt` | tokens generados |
| `app/src/main/res/drawable/ic_camera.xml` (nuevo) | ícono cámara |
| `app/src/main/res/drawable/ic_check.xml` (nuevo) | ícono tilde |
| `app/src/main/res/drawable/ic_pencil.xml` (nuevo) | ícono lápiz |
| `app/src/main/res/values/themes.xml` | tema AppCompat del recorte |
| `gradle/libs.versions.toml` | versiones nuevas |


## iOS

| Archivo | Qué hace |
|---|---|
| `App/FixedBackend.swift` (nuevo) | backend fijo de los UI tests |
| `App/MainApp.swift` | arma sesión, base local, sync y Perfil |
| `App/RootView.swift` | auth gate y `ProfileDiscDestination` |
| `Packages/API/Generated/Fragments/ProfileUser.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/CompleteSignInMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/DeleteMyAccountMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/RefreshSessionMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/RemoveProfilePhotoMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/RequestProfilePhotoUploadMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/RevokeOtherSessionsMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/RevokeSessionMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/SetProfilePhotoMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/SignInAsTestUserMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/SignOutMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Mutations/UpdateMyProfileMutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Queries/AccountDeletionGraceDaysQuery.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Queries/MySessionsQuery.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Queries/SignInProvidersQuery.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Queries/SyncUsersQuery.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Operations/Queries/TestUsersQuery.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Enums/ProfileRefusedCode.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Enums/SessionEndReason.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Enums/SignInFailureReason.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/AccountDeleted.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/ImageUpload.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/Mutation.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/PageInfo.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/ProfileRefused.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/RevokedSessions.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/Session.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SessionEnded.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SessionNotFound.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SignInFailed.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SignInProvider.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SignInSuccess.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/SignedOut.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/TestUser.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/UploadHeader.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/User.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/UserConnection.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Objects/UserEdge.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/SchemaMetadata.graphql.swift` | tipo Apollo generado |
| `Packages/API/Generated/Schema/Unions/CompleteSignInResult.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Unions/ProfilePhotoUploadResult.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Unions/ProfileResult.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Unions/RefreshSessionResult.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/API/Generated/Schema/Unions/RevokeSessionResult.graphql.swift` (nuevo) | tipo Apollo generado |
| `Packages/Catalogue/Catalogue.swift` | entradas nuevas |
| `Packages/Core/Auth/ApolloSessionAPI.swift` (nuevo) | sesión contra el backend |
| `Packages/Core/Auth/KeychainTokenStore.swift` (nuevo) | tokens en Keychain |
| `Packages/Core/Auth/SessionManager.swift` (nuevo) | sesión: login, refresh, salida |
| `Packages/Core/Auth/SessionTypes.swift` (nuevo) | tipos de la sesión |
| `Packages/Core/Auth/SignInRedirect.swift` (nuevo) | `ASWebAuthenticationSession` |
| `Packages/Core/Configuration/AppConfiguration.swift` | esquema del redirect |
| `Packages/Core/Network/ApolloClient.swift` | token y refresh |
| `Packages/Core/Network/ConnectionMonitor.swift` (nuevo) | estado de la conexión |
| `Packages/Core/Operations/Session.graphql` (nuevo) | operaciones de sesión |
| `Packages/Core/Storage/LocalStore.swift` (nuevo) | contenedor SwiftData por versión |
| `Packages/Core/Sync/SyncEngine.swift` (nuevo) | sync inicial y por cursor |
| `Packages/Core/Sync/SyncTriggers.swift` (nuevo) | inicio, primer plano, reconexión |
| `Packages/FeaturesAccounts/AccountsDestinations.swift` (nuevo) | destinos: ingreso, Perfil, sesiones |
| `Packages/FeaturesAccounts/AccountsRepository.swift` (nuevo) | contrato del login |
| `Packages/FeaturesAccounts/ActionColor.swift` (nuevo) | color explícito de acciones |
| `Packages/FeaturesAccounts/AuthGate.swift` (nuevo) | ingreso o app |
| `Packages/FeaturesAccounts/Data/ApolloAccountsRepository.swift` (nuevo) | login contra el backend |
| `Packages/FeaturesAccounts/Data/ApolloProfileAPI.swift` (nuevo) | perfil contra el backend |
| `Packages/FeaturesAccounts/Data/ApolloUsersType.swift` (nuevo) | tipo sincronizado `users` |
| `Packages/FeaturesAccounts/Data/UserRecord.swift` (nuevo) | `@Model` del usuario |
| `Packages/FeaturesAccounts/DeleteAccountDialog.swift` (nuevo) | alerta de baja y sus estados |
| `Packages/FeaturesAccounts/Operations/Accounts.graphql` (nuevo) | login y `syncUsers` |
| `Packages/FeaturesAccounts/Operations/Profile.graphql` (nuevo) | perfil, foto, baja, sesiones |
| `Packages/FeaturesAccounts/PhotoMenu.swift` (nuevo) | menú de foto |
| `Packages/FeaturesAccounts/ProfileAccount.swift` (nuevo) | avatar, nombre y acciones |
| `Packages/FeaturesAccounts/ProfileCrop.swift` (nuevo) | TOCropViewController circular |
| `Packages/FeaturesAccounts/ProfileDisc.swift` (nuevo) | foto chica de la pestaña |
| `Packages/FeaturesAccounts/ProfileEditor.swift` (nuevo) | cambios del perfil |
| `Packages/FeaturesAccounts/ProfileName.swift` (nuevo) | nombre editable |
| `Packages/FeaturesAccounts/ProfileScreen.swift` (nuevo) | pantalla Perfil |
| `Packages/FeaturesAccounts/ProfileViewModel.swift` (nuevo) | estado de Perfil y de la baja |
| `Packages/FeaturesAccounts/SessionsScreen.swift` (nuevo) | Mis sesiones |
| `Packages/FeaturesAccounts/SignInScreen.swift` | botones por proveedor |
| `Packages/FeaturesAccounts/SignInViewModel.swift` (nuevo) | estado del ingreso |
| `Packages/FeaturesAccounts/TestUsersScreen.swift` (nuevo) | login de desarrollo |
| `Packages/FeaturesAppConfig/SessionChangeRefresh.swift` (nuevo) | tema y textos al cambiar la sesión |
| `Packages/Package.resolved` | dependencias resueltas |
| `Packages/Package.swift` | TOCropViewController, targets |
| `Packages/Shell/AppShell.swift` | pestaña Perfil con foto |
| `Packages/UI/Avatar.swift` (nuevo) | foto o silueta |
| `Packages/UI/CatalogueEntry.swift` | entrada con estados |
| `Packages/UI/Navigation.swift` | pestaña con imagen |
| `Packages/UI/OfflineBanner.swift` (nuevo) | aviso sin conexión |
| `Packages/UI/RemoteImages.swift` | carga de imágenes |
| `Packages/UI/Screen/DetailScreen.swift` (nuevo) | floorplan de detalle |
| `Packages/UI/Screen/FormScreen.swift` (nuevo) | floorplan de formulario |
| `Packages/UI/Screen/ListScreen.swift` (nuevo) | floorplan de lista |
| `Packages/UI/Text/Generated/Texts.swift` | textos generados |
| `Packages/UI/Theme/Generated/Tokens.swift` | tokens generados |
| `Packages/apollo-codegen-config.json` | operaciones de `Core` |
| `graphql/schema.graphql` | esquema sincronizado |
| `project.yml` | bundle `SkeletonTests` alojado en la app |
| `tools/run-tests.sh` | corre los tests dentro de la app |


## Web

| Archivo | Qué hace |
|---|---|
| `package.json` | react-easy-crop |
| `playwright.config.ts` | backend inalcanzable |
| `pnpm-lock.yaml` | lock generado |
| `src/app/(shell)/layout.tsx` | auth gate, foto en la navegación, aviso de reactivación |
| `src/app/(shell)/profile/page.tsx` | Perfil y su idioma |
| `src/app/(shell)/profile/sessions/page.tsx` (nuevo) | Mis sesiones |
| `src/app/api/auth/callback/route.ts` (nuevo) | callback: canjea el código y deja las cookies |
| `src/app/api/auth/renew/route.ts` (nuevo) | renueva el access token y vuelve a la página |
| `src/app/api/auth/sign-out/route.ts` (nuevo) | cierra la sesión |
| `src/app/api/auth/start/[provider]/route.ts` (nuevo) | inicia el login con PKCE |
| `src/app/api/auth/test-user/route.ts` (nuevo) | login de desarrollo |
| `src/app/api/graphql/route.ts` | BFF con token y refresh |
| `src/app/backoffice/(shell)/users/[id]/page.tsx` (nuevo) | detalle de usuario |
| `src/app/backoffice/(shell)/users/page.tsx` (nuevo) | lista de usuarios |
| `src/app/sign-in/done/page.tsx` (nuevo) | destino del popup |
| `src/app/sign-in/page.tsx` | pantalla de ingreso |
| `src/app/sign-in/test-users/page.tsx` (nuevo) | usuarios de prueba |
| `src/backoffice/images/Images.tsx` | uploader en la lista |
| `src/backoffice/languages/language-text.ts` | textos del backoffice |
| `src/backoffice/settings/AccountDeletionForm.tsx` (nuevo) | días de gracia |
| `src/backoffice/settings/Settings.tsx` | pestaña Eliminación de cuentas |
| `src/backoffice/settings/operations.ts` | operaciones de la gracia |
| `src/backoffice/shell/sections.ts` | sección Usuarios |
| `src/backoffice/themes/ThemeMiniature.tsx` | sin `resolvedOverrides` |
| `src/backoffice/themes/Themes.tsx` | activar solo para testers |
| `src/backoffice/themes/operations.ts` | `testersOnly` |
| `src/backoffice/users/UserPage.tsx` (nuevo) | datos, sesiones e interruptor Tester |
| `src/backoffice/users/Users.tsx` (nuevo) | lista de usuarios |
| `src/backoffice/users/operations.ts` (nuevo) | operaciones de Usuarios |
| `src/backoffice/users/user-text.ts` (nuevo) | textos de Usuarios |
| `src/catalogue/entries/AlertDialog.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogCancel.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogContent.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogDescription.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogFooter.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogHeader.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AlertDialogTitle.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/AppShell.tsx` | con la foto |
| `src/catalogue/entries/Avatar.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/Dialog.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DialogContent.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DialogFooter.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DialogHeader.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DialogTitle.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DropdownMenu.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DropdownMenuContent.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DropdownMenuItem.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/DropdownMenuTrigger.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/FormScreen.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/Input.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/ListScreen.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/PhotoCropDialog.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/ProfileAccount.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/ProfileName.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/ReactivatedNotice.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/SessionsScreen.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/entries/SignInScreen.tsx` | con proveedores en caché |
| `src/catalogue/entries/TestUsersScreen.tsx` (nuevo) | entrada del catálogo |
| `src/catalogue/index.ts` | lista de entradas |
| `src/catalogue/samples.tsx` (nuevo) | `WithCache` y `OverlayFrame` |
| `src/components/AppShell.tsx` | ícono de Perfil |
| `src/components/Avatar.tsx` (nuevo) | foto o silueta |
| `src/components/Navigation.tsx` | ítem con imagen |
| `src/components/screen/FormScreen.tsx` (nuevo) | floorplan de formulario |
| `src/components/screen/ListScreen.tsx` (nuevo) | floorplan de lista |
| `src/components/ui/alert-dialog.tsx` | `container` del portal |
| `src/components/ui/dialog.tsx` | `container` del portal |
| `src/components/ui/dropdown-menu.tsx` (nuevo) | menú de shadcn con `anchor` y `container` |
| `src/core/auth/access-token.ts` (nuevo) | token de la cookie |
| `src/core/auth/backend.ts` (nuevo) | llamadas y un refresh en vuelo por token |
| `src/core/auth/operations.ts` (nuevo) | operaciones de sesión |
| `src/core/auth/pkce.ts` (nuevo) | PKCE y estado |
| `src/core/auth/require-session.ts` (nuevo) | auth gate |
| `src/core/auth/session.ts` (nuevo) | cookies de la sesión |
| `src/core/texts/get-texts.ts` | idiomas con el token |
| `src/core/theme/active-theme.ts` | tema con el token |
| `src/features/accounts/PhotoCropDialog.tsx` (nuevo) | recorte con react-easy-crop |
| `src/features/accounts/ProfileAccount.tsx` (nuevo) | Perfil: foto, nombre, sesiones, baja |
| `src/features/accounts/ProfileDiscDestination.tsx` (nuevo) | foto chica de la navegación |
| `src/features/accounts/ProfileName.tsx` (nuevo) | nombre editable |
| `src/features/accounts/ReactivatedNotice.tsx` (nuevo) | aviso de cuenta reactivada |
| `src/features/accounts/SessionsScreen.tsx` (nuevo) | Mis sesiones |
| `src/features/accounts/SignInDoneDestination.tsx` (nuevo) | avisa el resultado al abridor |
| `src/features/accounts/SignInScreen.tsx` | botones y popup |
| `src/features/accounts/TestUsersScreen.tsx` (nuevo) | login de desarrollo |
| `src/features/accounts/index.ts` | entrada pública |
| `src/features/accounts/operations.ts` (nuevo) | operaciones de la feature |
| `src/features/accounts/profile-name.ts` (nuevo) | texto del código de rechazo |
| `src/features/accounts/profile-photo.ts` (nuevo) | recorte a JPEG |
| `src/generated/admin-graphql/gql.ts` | generado |
| `src/generated/admin-graphql/graphql.ts` | generado |
| `src/generated/admin_schema.graphql` | generado |
| `src/generated/catalogue-docs.ts` | generado |
| `src/generated/graphql/gql.ts` | generado |
| `src/generated/graphql/graphql.ts` | generado |
| `src/generated/schema.graphql` | generado |
| `src/generated/tailwind-theme.css` | generado |
| `src/generated/texts.ts` | generado |
| `src/generated/tokens.css` | generado |
| `src/generated/tokens.ts` | generado |
| `src/proxy.ts` | manda a renovar el token vencido |


## Tests

| Archivo | Qué prueba |
|---|---|
| `android/app/src/test/java/app/base/AndroidSkeletonTest.kt` | reglas de arquitectura |
| `android/app/src/test/java/app/base/CloseE06Test.kt` (nuevo) | 0041: diálogo de baja y capturas |
| `android/app/src/test/java/app/base/ProfileAccountTest.kt` (nuevo) | 0040: perfil, foto, baja, sesiones |
| `android/app/src/test/java/app/base/ProfileSyncTest.kt` (nuevo) | 0039: Room y sync |
| `android/app/src/test/java/app/base/SocialSignInTest.kt` (nuevo) | 0038: login y sesión |
| `android/app/src/test/screenshots/AvatarGenericPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/AvatarGenericPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/AvatarPhotoPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/AvatarPhotoPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DeleteAccountDialogUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DetailScreenDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/DetailScreenDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ListScreenDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ListScreenDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/NavigationProfilePicturePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/NavigationProfilePicturePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/OfflineBannerDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/OfflineBannerDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/PhotoMenuDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/PhotoMenuDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountPhotoFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountPhotoFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountPhotoRemoveFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountPhotoRemoveFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountUploadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileAccountUploadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileNameDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileNameDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileNameErrorPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileNameErrorPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenGenericPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenGenericPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenOfflinePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenOfflinePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenPhotoPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenPhotoPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/ProfileScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenOfflinePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenOfflinePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenReadyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenReadyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SessionsScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenBusyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenBusyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenDevelopmentPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenDevelopmentPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenEmptyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenEmptyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/SignInScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenChoosingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenChoosingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/TestUsersScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/DeleteAccountDialogDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/DeleteAccountDialogDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/PhotoMenuDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/PhotoMenuDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountPhotoFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountPhotoFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountUploadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileAccountUploadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileNameDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileNameDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileNameErrorPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileNameErrorPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenGenericPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenGenericPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenOfflinePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenOfflinePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenPhotoPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenPhotoPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/ProfileScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenOfflinePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenOfflinePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenReadyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenReadyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SessionsScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenBusyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenBusyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-dark.png` | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-white.png` | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenDevelopmentPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenDevelopmentPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenEmptyPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenEmptyPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenFailedPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenFailedPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenLoadingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenUnreachablePreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/SignInScreenUnreachablePreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/TestUsersScreenChoosingPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/TestUsersScreenChoosingPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/TestUsersScreenDefaultPreview-dark.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/TestUsersScreenDefaultPreview-white.png` (nuevo) | captura de referencia |
| `android/app/src/test/screenshots/catalogue/TestUsersScreenLoadingPreview-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/CloseE06Tests.swift` (nuevo) | 0041: errores de baja y foto, nombre tal cual |
| `ios/Packages/Tests/SkeletonTests/ComponentCatalogueTests.swift` | entradas nuevas |
| `ios/Packages/Tests/SkeletonTests/ProfileAccountTests.swift` (nuevo) | 0040: perfil, foto, baja, sesiones |
| `ios/Packages/Tests/SkeletonTests/ProfileSyncTests.swift` (nuevo) | 0039: SwiftData y sync |
| `ios/Packages/Tests/SkeletonTests/SocialSignInTests.swift` (nuevo) | 0038: login y sesión |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/AppsChooseAnyLanguageTests/profile-dark.Profile-LanguagePicker-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/AppsChooseAnyLanguageTests/profile-dark.Profile-LanguagePicker-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-inicio-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-sin-conexion-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-initials-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-initials-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-photo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Avatar-photo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-fecha-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-fecha-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-hora-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-hora-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-error-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-error-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-limites-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-limites-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-failed-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-failed-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-unreachable-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DeleteAccountDialog-unreachable-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DetailScreen-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DetailScreen-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.FormScreen-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.FormScreen-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ListScreen-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ListScreen-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Navigation-con-foto-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Navigation-con-foto-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Navigation-seleccionado-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.OfflineBanner-default-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.OfflineBanner-default-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PhotoMenu-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.PhotoMenu-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-fallo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-fallo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-no-se-quito-la-foto-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-no-se-quito-la-foto-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-normal-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileAccount-normal-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileName-default-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileName-default-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileName-error-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileName-error-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-loading-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-loading-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-offline-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-offline-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-unreachable-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ProfileScreen-unreachable-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-loading-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-loading-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-offline-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-offline-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-ready-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-ready-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-unreachable-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SessionsScreen-unreachable-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-cargando-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-cargando-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-desarrollo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-desarrollo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-fallo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-fallo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-listo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-listo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-ocupado-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-ocupado-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-sin-conexion-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-sin-conexion-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-sin-formas-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-sin-formas-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-cargando-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-cargando-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-entrando-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-entrando-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-lista-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.TestUsersScreen-lista-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-fecha-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-fecha-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-hora-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-hora-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-error-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-error-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-limites-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-limites-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/FirstTextKeyTests/snapshots-dark.coming-soon-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/FirstTextKeyTests/snapshots-dark.coming-soon-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.connection-error-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.connection-error-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.home-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.home-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.navigation-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.navigation-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.sign-in-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.sign-in-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-without-store-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.update-without-store-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.AppShell-ProfilePicture-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.AppShell-ProfilePicture-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.Avatar-Generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.Avatar-Generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.DeleteAccountDialog-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.DeleteAccountDialog-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.PhotoMenu-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.PhotoMenu-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Editing-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Editing-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Error-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Error-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Offline-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileName-Offline-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileScreen-Generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.ProfileScreen-Generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Loading-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Loading-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Offline-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Offline-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Ready-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Ready-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Unreachable-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileAccountTests/snapshots-dark.SessionsScreen-Unreachable-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.Avatar-Generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.Avatar-Generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.Avatar-Photo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.Avatar-Photo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.OfflineBanner-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.OfflineBanner-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Generic-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Generic-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Loading-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Loading-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Offline-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Offline-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Photo-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Photo-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Unreachable-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ProfileSyncTests/snapshots-dark.ProfileScreen-Unreachable-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.ProfileAccount-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.ProfileAccount-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Development-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Development-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Empty-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Empty-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Failed-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Failed-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Loading-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Loading-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Ready-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.SignInScreen-Ready-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.TestUsersScreen-dark.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SocialSignInTests/snapshots-dark.TestUsersScreen-white.png` (nuevo) | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-white.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-dark.png` | captura de referencia |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-white.png` | captura de referencia |
| `ios/UITests/AppTextsUITests.swift` | con sesión fija |
| `ios/UITests/NavigationUITests.swift` | con sesión fija |
| `web/e2e/choose-app-language.spec.ts` | con sesión y el Perfil real |
| `web/e2e/choose-app-language.spec.ts-snapshots/profile-language-dark-darwin.png` | captura de referencia |
| `web/e2e/choose-app-language.spec.ts-snapshots/profile-language-white-darwin.png` | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialog-abierto-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialog-abierto-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogCancel-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogCancel-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogContent-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogContent-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogDescription-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogDescription-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogFooter-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogFooter-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogHeader-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogHeader-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogTitle-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/AlertDialogTitle-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-generic-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-generic-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-initials-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-initials-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-photo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Avatar-photo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Dialog-abierto-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Dialog-abierto-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogContent-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogContent-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogFooter-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogFooter-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogHeader-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogHeader-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogTitle-en-el-dialogo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DialogTitle-en-el-dialogo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenu-abierto-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenu-abierto-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuContent-en-el-menu-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuContent-en-el-menu-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuItem-normal-y-destructivo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuItem-normal-y-destructivo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuTrigger-con-el-menu-abierto-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/DropdownMenuTrigger-con-el-menu-abierto-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/FormScreen-guardando-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/FormScreen-guardando-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/FormScreen-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/FormScreen-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-con-error-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-con-error-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-vacio-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Input-vacio-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ListScreen-con-acciones-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ListScreen-con-acciones-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ListScreen-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ListScreen-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Navigation-seleccionado-dark-darwin.png` | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/Navigation-seleccionado-white-darwin.png` | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/PhotoCropDialog-abierto-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/PhotoCropDialog-abierto-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileAccount-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileAccount-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileName-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileName-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileName-sin-conexion-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ProfileName-sin-conexion-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ReactivatedNotice-visible-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/ReactivatedNotice-visible-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/SessionsScreen-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/SessionsScreen-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-dark-darwin.png` | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-white-darwin.png` | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/TestUsersScreen-normal-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/component-catalogue.spec.ts-snapshots/TestUsersScreen-normal-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/first-text-key.spec.ts` | con sesión |
| `web/e2e/first-text-key.spec.ts-snapshots/catalogue-coming-soon-texts-dark-darwin.png` | captura de referencia |
| `web/e2e/first-text-key.spec.ts-snapshots/catalogue-coming-soon-texts-white-darwin.png` | captura de referencia |
| `web/e2e/profile-account.spec.ts` (nuevo) | 0040: capturas de Perfil |
| `web/e2e/profile-account.spec.ts-snapshots/my-sessions-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/my-sessions-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-delete-dialog-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-delete-dialog-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-generic-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-generic-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-name-edit-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-name-edit-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-name-error-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-name-error-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-photo-menu-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-account.spec.ts-snapshots/profile-photo-menu-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-sync.spec.ts` (nuevo) | 0039: Perfil con avatar |
| `web/e2e/profile-sync.spec.ts-snapshots/profile-generic-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-sync.spec.ts-snapshots/profile-generic-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-sync.spec.ts-snapshots/profile-photo-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/profile-sync.spec.ts-snapshots/profile-photo-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/seasonal-themes.spec.ts` | con sesión |
| `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-dark-darwin.png` | captura de referencia |
| `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-white-darwin.png` | captura de referencia |
| `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-remove-dark-darwin.png` | captura de referencia |
| `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-remove-white-darwin.png` | captura de referencia |
| `web/e2e/social-sign-in.spec.ts` (nuevo) | 0038: ingreso |
| `web/e2e/social-sign-in.spec.ts-snapshots/profile-account-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/profile-account-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/profile-sign-out-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/profile-sign-out-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-development-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-development-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-empty-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-empty-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/sign-in-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/test-users-dark-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/social-sign-in.spec.ts-snapshots/test-users-white-darwin.png` (nuevo) | captura de referencia |
| `web/e2e/theme-decorations.spec.ts` | con sesión |
| `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-dark-darwin.png` | captura de referencia |
| `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-white-darwin.png` | captura de referencia |
| `web/e2e/theme-editor.spec.ts` | con sesión |
| `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-dark-darwin.png` | captura de referencia |
| `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-white-darwin.png` | captura de referencia |
| `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-dark-darwin.png` | captura de referencia |
| `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-white-darwin.png` | captura de referencia |
| `web/e2e/web-skeleton.spec.ts` | con sesión; Perfil fuera de Próximamente |
| `web/tests/app-texts-as-keys.test.tsx` | ingreso dentro de Apollo |
| `web/tests/backoffice-settings.test.tsx` | cuarta pestaña |
| `web/tests/choose-app-language.test.tsx` | Perfil real |
| `web/tests/close-e06.test.tsx` (nuevo) | 0041: errores de baja y foto, nombre, renovación |
| `web/tests/component-catalogue.test.tsx` | entradas nuevas |
| `web/tests/profile-account.test.tsx` (nuevo) | 0040: perfil |
| `web/tests/profile-sync.test.tsx` (nuevo) | 0039: avatar |
| `web/tests/seasonal-themes.test.tsx` | `testersOnly` |
| `web/tests/social-sign-in.test.tsx` (nuevo) | 0038: ingreso y BFF |
| `web/tests/theme-editor.test.tsx` | grupos de tokens nuevos |
| `backend/tests/fakes/identity_provider.py` (nuevo) | proveedor falso |
| `backend/tests/test_backoffice_access.py` | permiso `USERS` en las listas |
| `backend/tests/test_backoffice_operators.py` | permiso `USERS` |
| `backend/tests/test_backoffice_settings.py` | callback URL del 0038 |
| `backend/tests/test_close_e02.py` | permiso `USERS` |
| `backend/tests/test_close_e06.py` (nuevo) | 0041: concurrencia, claves, gracia, FK, historial, `SessionNotFound` |
| `backend/tests/test_profile_account_and_testers.py` (nuevo) | 0040: nombre, foto, baja, sesiones, testers |
| `backend/tests/test_profile_sync.py` (nuevo) | 0039: `syncUsers`, `isMe`, foto del proveedor |
| `backend/tests/test_social_sign_in.py` (nuevo) | 0038: login, códigos, refresh, sesiones |

## Cierre de la épica

La suite completa y la revisión de arquitectura (una vez, sobre `v0.5.5..v0.6.4`)
dejaron 19 hallazgos, todos aprobados y resueltos en el ticket de cierre.

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1 | Regresión | `ProfileDiscDestination` por la entrada pública de `accounts`; el PUT firmado pasó a `core/network/SignedUploader` |
| F-2 | Regresión | Los seis e2e web viejos entran con la cookie `app_refresh` y su backend falso contesta `me` (permiso del usuario) |
| F-3 | Regresión | Entradas del catálogo web para los componentes y primitivas nuevas; `OverlayFrame` aloja diálogos y menús |
| F-4 | Refactor | Bloqueo de fila en el código de un solo uso y el refresh token |
| F-5 | Refactor | Claves de firma vacías o de menos de 32 caracteres rechazadas al arrancar |
| F-6 | Refactor | Solo se reactiva dentro de la gracia; fuera, se anonimiza primero |
| F-7 | Refactor | FK `images.uploaded_by_id` con índice, migración autogenerada (sin huérfanas en staging) |
| F-8 | Requerimiento hecho en el cierre | Historial `user_changes` con el `Actor` |
| F-9 | Requerimiento hecho en el cierre | Errores de baja, días de gracia y quitar foto visibles en los tres clientes |
| F-10 | Refactor | `revokeSession` devuelve `Session \| SessionNotFound` |
| F-11 | Refactor | El nombre se manda tal cual y se muestra el código del backend |
| F-12 | Refactor | Renovación del access token por el proxy; el caché por audiencia queda en `docs/production-readiness.md` |
| F-13 | Refactor | Tokens propios `profile.name.*` y `dialog.title` |
| F-14 | Refactor | `SessionsList` pasó a `SessionsScreen` en web |
| F-15 | Refactor | El recorte se procesa en el view model |
| F-16 | Refactor | Usuarios reales con `DEFAULT_LANGUAGE` |
| F-17 | Refactor | Documentación de `DEVELOPMENT_LOGIN` alineada con `compose.override.yml` |
| F-18 | Refactor | 0040 nombra las fuentes de CanHub |
| F-19 | Refactor | DataLoader de fotos en el contexto admin |

En Android, `DeleteAccountViewModel` salió de `ProfileViewModel` por los límites de
detekt; en web, `SignInDone` pasó a `SignInDoneDestination` por la regla de nombres del
catálogo.

## Prueba manual

- 0038: web y Android (emulador `API36root`, build de debug) contra staging; iOS
  (simulador) contra el backend local con la CA de mkcert instalada.
- 0039: Perfil sin conexión en Android e iOS; se borró y recreó la cuenta de GitHub para
  ver la copia de la foto.
- 0040: foto con recorte, nombre, Mis sesiones y baja en los tres clientes; el usuario
  pidió el botón de cámara sobre el avatar, el lápiz al lado del nombre y la foto en la
  navegación, que se hicieron primero en web y después en Android e iOS.

## Pendiente para lo que viene

- Caché del tema y los idiomas por audiencia en el servidor web
  (`docs/production-readiness.md`).
- Requerimiento único para `base-framework` desde `docs/handoff/E06-to-base.md`.
- Desplegar v0.6.3 y v0.6.4 en staging (`tools/deploy.sh v0.6.4`).
- E08, red de contactos.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica, salvo las filas de abajo. | — |
| Base local de Android (`LocalDatabase.kt`) | Versión 2 (`users.alias` y `contacts`); al subir o bajar de versión la base se borra y se reconstruye, sin caída (bug B003). | E08 (`v0.8.1`, `v0.8.2`) |
| Base local de iOS (`UserRecord.swift`) | `UserRecord.alias` y `ContactRecord` en la versión 2 de SwiftData. | E08 (`v0.8.1`) |
| Sync por cursor (`app/db/sync.py`) | `sync_page` suma filas forzadas (personas que cambiaron de vínculo aunque su `sync_xid` sea viejo) con el cursor de delta `d:<floor>:<since>:<xid>:<id>`; los cursores anteriores siguen valiendo. | E08 (`v0.8.1`) |
| BFF y clientes Apollo (`src/app/api/graphql/route.ts`, `ApolloClient.kt`, `ApolloClient.swift`) | Además del token y el refresh, mandan solo el hash de la operación (trusted documents). | E08 (`v0.8.3`) |
| Perfil (`ProfileScreen`, `ProfileAccount`) | Suma la fila `@alias`, editada en el lugar como el nombre (R-FORM-7), y el interruptor Aparecer en sugerencias. | E08 (`v0.8.1`, `v0.8.6`) |
