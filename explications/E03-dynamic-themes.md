# E03 - Temas dinámicos: catálogo, imágenes, temas de temporada e íconos por versión

Épica: [`epics/E03-dynamic-themes.md`](../epics/E03-dynamic-themes.md)
(versión `v0.3`, ADR 0008, con las ADR 0004 y 0009). Proyectos: **backend, android,
ios y web**. Fecha: 2026-12-06.
Alcance: `git diff v0.2.5 v0.3.9` (545 archivos: 100 de android, 125 de ios, 224 de web, 50 de backend y 46 de tests).

## Qué resuelve

Las tres apps se pueden "vestir" para una fecha (Halloween, Navidad, la Copa) sin
publicar una versión nueva. Un operador arma el tema en el backoffice, lo ve en vivo
sobre los componentes reales, le pone fechas, y Android, iOS y web lo aplican solos
mientras esté vigente. Las imágenes y el ícono de la app también siguen al tema.

| Caso | Qué pasa |
|---|---|
| Un operador abre el Catálogo | Ve cada componente de la app en blanco y oscuro, uno al lado del otro, con sus estados. |
| Sube imágenes | Las arrastra a Imágenes (hasta 20, 3 en paralelo); el worker las limpia y saca variantes WebP. |
| Crea un tema "Halloween" con base oscuro | Le pone Desde y Hasta con fecha y hora; mientras no esté habilitado y vigente, nadie lo ve. |
| Edita sus tokens | Cambia colores, radios o fuentes en el editor, ve el cambio en el marco y el contraste; guarda con control de versión. |
| Le pone fondo y favicon | Elige una imagen de la biblioteca; el backend la valida y la convierte en URL. |
| El tema entra en vigencia | Las apps lo piden al abrir y al volver, lo cachean hasta `endsAt` y dibujan su base y sus overrides, aunque el teléfono esté en modo claro. |
| Se publica una versión en las tiendas | `release.py` empaqueta los íconos de los temas de esa versión; la app cambia de ícono mientras el tema está vigente y vuelve al de siempre al terminar. |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.3.1` | [`requirements/0015-component-catalogue.md`](../requirements/0015-component-catalogue.md) | Catálogo de componentes en los tres clientes, con capturas por tema. |
| `v0.3.2` | [`requirements/0016-images-module.md`](../requirements/0016-images-module.md) | Módulo `images`: subida firmada, worker con variantes y servidor estático. |
| `v0.3.3` | [`requirements/0017-seasonal-themes.md`](../requirements/0017-seasonal-themes.md) | Temas de temporada con base y fechas, aplicados por las tres apps. |
| `v0.3.4` | [`requirements/0018-date-time-picker.md`](../requirements/0018-date-time-picker.md) | Componente `DateTimePicker` en los tres clientes. |
| `v0.3.5` | [`requirements/0019-theme-editor.md`](../requirements/0019-theme-editor.md) | Editor de tokens en el catálogo; las apps aplican los overrides. |
| `v0.3.6` | [`requirements/0020-themes-list-miniature-and-duplicate.md`](../requirements/0020-themes-list-miniature-and-duplicate.md) | Miniatura del inicio en la lista de temas, y Duplicar. |
| `v0.3.7` | [`requirements/0021-theme-decorations.md`](../requirements/0021-theme-decorations.md) | Fondo del inicio y favicon como decoraciones del tema. |
| `v0.3.8` | [`requirements/0022-app-icons-per-release.md`](../requirements/0022-app-icons-per-release.md) | Íconos de la app por versión de tienda, empaquetados por `release.py`. |
| `v0.3.9` | [`requirements/0023-close-e03.md`](../requirements/0023-close-e03.md) | Cierre: suite completa, revisión de arquitectura y el bug B001. |

## Cómo se implementó

### Catálogo de componentes

- **Android e iOS: previews del IDE.** Se barajó una pantalla de catálogo dentro de la
  app de debug (Showkase en Android, sacudir el teléfono en iOS). Se eligieron los
  previews (`@Preview`, `PreviewProvider`), porque el catálogo se mira en el backoffice
  web y los temas se prueban en la app real. Los previews también son los tests de
  captura: en Android, ComposablePreviewScanner 0.9.3 con Roborazzi 1.79.0 (la 0.10 no
  es compatible: `NoSuchMethodError`); en iOS, un target `Catalogue` que solo usa el
  test.
- **Web: un `iframe` por estado**, frente a un `div` con otro tema. El `iframe` tiene
  su propia ventana (breakpoints de teléfono), su propio `body` (los portales quedan
  con el tema de la entrada) y su propio tema, mientras el backoffice mantiene el suyo
  fijo. Es el patrón *manager* y *preview* de Storybook.
- **Mismos nombres en los tres clientes.** El inicio es la entrada `AppShell`; en web
  `SignInScreen` y `ConnectionError` se movieron a sus features; en iOS `AppShell` pasó
  al target `Shell` (la capa `UI` no puede importar features).
- **Documentación generada.** `scripts/catalogue.py` lee el docstring de cada
  componente y `sync_contracts.py` escribe `src/generated/catalogue-docs.ts`.
- **Problemas.** Swift 6 se caía al leer propiedades estáticas por `any
  CatalogueEntry.Type`: el registro guarda valores (`CatalogueListing(ButtonEntry.self)`).
  detekt marcaba los previews `private` como no usados: pasaron a `internal`.

### Imágenes

- **ADR 0009 frente al `media` de iTuc.** iTuc procesa la foto en el request y la sirve
  con FastAPI. Se siguió el ADR: el navegador pide una URL firmada, sube los bytes
  directo a `PUT /images/upload/{id}`, confirma, y el worker la procesa. De iTuc se copió
  el procesamiento con Pillow (orientación, sin EXIF, alfa, perfil de color, WebP 85) y
  el límite de 50 millones de píxeles.
- **El uso se decide al elegir, no al subir.** La primera versión pedía un *purpose* al
  subir. El usuario prefirió subir sin decir para qué: todas las imágenes tienen las
  mismas reglas (JPEG, PNG, WebP o HEIC, hasta 10 MB), cinco variantes WebP (`XS` 128 a
  `XL` 1920) y un master sin pérdida de 2048 px que no se sirve. Se guardan ancho, alto,
  transparencia y formato para que cada uso filtre.
- **Servidor estático: Caddy** frente a nginx, porque `immutable` y el filtro de rutas
  son pocas líneas. Solo responde las variantes y los PNG de íconos; el original y el
  master dan 404.
- **Jobs periódicos.** El worker no tenía: se agregó `Job(name, every, run)`, y el
  primero vence las subidas sin confirmar a las 24 horas.
- **Instalación.**

  ```bash
  uv add pillow pillow-heif
  docker compose up -d --build
  docker compose exec backend alembic revision --autogenerate -m "add_images"
  ```

  Variables nuevas en `backend/.env`: `STORAGE_BACKEND`, `IMAGES_DIR`,
  `IMAGES_BASE_URL`, `IMAGES_SIGNING_KEY`, `IMAGES_HOST`, `IMAGES_UPLOAD_SECONDS` e
  `IMAGES_UPLOAD_ORIGINS` (CORS: la subida sale del navegador y no pasa por Next). El
  host local de imágenes va en `/etc/hosts` y en el certificado de mkcert; en staging,
  un subdominio con Let's Encrypt.
- **Problemas.** Un PNG RGBA puede ser todo opaco: `has_alpha` mira si algún píxel
  tiene alfa menor a 255. El formateador borraba imports agregados antes de su uso: se
  agregan en la misma edición.

### Temas de temporada

- **Momentos, no días.** Primero se guardaban días; el usuario pidió hora. Quedó un
  intervalo semiabierto `[starts_at, ends_at)` en `timestamptz` (Dijkstra, EWD 831; el
  `tstzrange` de PostgreSQL), así dos temas seguidos no se pisan. El backoffice muestra
  hora de Argentina.
- **Caché hasta `endsAt`.** `activeTheme` trae `endsAt` para que la app dibuje el tema
  cacheado sin red mientras siga vigente: DataStore en Android (detrás de
  `core/preferences`), `UserDefaults` en iOS (detrás de `Core/Preferences` desde el
  cierre) y, en web, el propio render del servidor (`getActiveTheme` con
  `"use cache"`). El navegador vuelve a preguntar cuando la pestaña queda visible.
- **Build de web.** `next build` prerenderizaba contra un backend sin `activeTheme`:
  durante el build `getActiveTheme` devuelve null y el tema nunca queda horneado.
- **iOS.** Las suites compartían el `URLProtocol` de prueba: `tools/run-tests.sh` corre
  sin paralelismo entre suites.

### DateTimePicker

- **El selector de cada plataforma** (Material 3, `DatePicker` de SwiftUI, `Calendar` de
  shadcn) frente a uno propio: la gente ya lo conoce y trae accesibilidad. Lo propio es
  el campo (etiqueta, valor, error).
- **Formato CLDR**: un *skeleton* (`ddMMyyyy`, `HHmm`) que cada plataforma convierte al
  formato del idioma (UTS #35).
- **Instalación web**: `pnpm dlx shadcn@latest add calendar popover` (sin pisar
  `button.tsx`).
- **Problemas.** El foco del calendario iba a "mes anterior": faltaba pasar el `ref` del
  día en la copia de shadcn. En Robolectric el diálogo salía en inglés: se dibuja con el
  idioma de la app.

### Editor de temas

- **Qué es Paleta, Roles o componente** lo marca `base.json`
  (`$extensions.kind`), no una lista fija en el script. `sync_contracts.py` genera el
  contrato de tokens editables que usan el backend y el panel.
- **El borrador llega al marco por `postMessage`**: el `iframe` avisa
  `theme-draft-ready` y la página le manda los valores resueltos.
- **Guardar con versión** (*Optimistic Offline Lock*, Fowler): si otro operador guardó
  antes, el guardado se rechaza con `VERSION_CHANGED`.
- **Las apps aplican los overrides.** En Android detekt rechazó un `when` de 204 ramas:
  el generador escribe una tabla `"token" to { value -> … }`.
- **Problemas.** En web, `Button` y `DateTimePicker` usan los nombres de shadcn, así que
  sus cambios solo se ven en Android e iOS: el panel lo avisa. El marco no puede
  importar código de servidor: importa `override-style` directo.

### Lista con miniatura y Duplicar

- **Miniatura: el marco real del catálogo** (`AppShell` en estado "Inicio") achicado,
  frente a una muestra de colores. No agrega código de dibujo y nunca queda
  desactualizada. Hasta que el marco avisa que está listo, queda invisible para no
  mostrar un instante la base equivocada.
- **Duplicar** guarda el origen en `source_id` del historial; las fechas del duplicado
  quedan vacías.

### Decoraciones

- **Fondo del inicio**: imagen a pantalla completa con una capa semitransparente
  (`home.background-scrim`, el *scrim* de Material). El contraste se mide contra el peor
  caso, la capa sobre negro y sobre blanco puros.
- **Favicon**: imagen cuadrada de la biblioteca, variante `XS`.
- **El override guarda el id** y el backend lo resuelve a la URL de la variante a
  través del puerto `ImageLookup` de `app_config`. Una imagen que ya no está lista
  queda afuera.
- **Por cliente.** Web precarga la imagen antes de dibujar; Android usa Coil 3.6.3 e
  iOS `RemoteImages` (`URLSession` y `NSCache`).
- **Web en Vercel** se configuró por primera vez: el plan Hobby solo despliega commits
  del autor conectado, y las variables necesitan un Redeploy.

### Íconos por versión

- **Android: un módulo `:release-icons` entero generado** (manifest con los
  `activity-alias`, recursos y mapa), que el merge de manifests suma a `app`. Se
  descartó escribir entre marcadores en el manifest de `app`.
- **iOS: un catálogo `ReleaseIcons.xcassets` aparte** y un `ReleaseIcons.xcconfig`
  incluido desde `App.xcconfig`.
- **`scripts/release.py`** pide al backend la versión, baja los PNG que el worker derivó
  de cada ícono y escribe los archivos de las dos apps. Lee `RELEASE_ADMIN_URL`,
  `RELEASE_ADMIN_USER` y `RELEASE_ADMIN_PASSWORD` del entorno; contra el backend local
  necesita `SSL_CERT_FILE="$(mkcert -CAROOT)/rootCA.pem"`.
- **Cambio de ícono.** Android cambia el alias al pasar a segundo plano
  (`ProcessLifecycleOwner`, para que el launcher no cierre la app) y vuelve al de
  siempre con un trabajo de WorkManager en `endsAt`. iOS usa `setAlternateIconName`.
- **Backoffice.** Toast (`sonner`) y `alert-dialog` de shadcn, sin `next-themes`.
- **Problemas.** El contenedor `images` sigue sirviendo el `Caddyfile` viejo después de
  editarlo: `docker compose restart images`, también en staging después del deploy.

### Cierre

- **Qué imagen sirve para un uso** pasó al backend (`imageFits`), porque `images` no
  puede importar las reglas de `app_config`.
- **Bug B001.** GraphQL resuelve en paralelo los campos raíz y todos comparten la sesión
  del request. Se eligió `SerialAsyncSession` (un `asyncio.Lock`), frente a resolver los
  campos de a uno (anulaba los DataLoaders) o una sesión por campo (rompía la
  transacción única).
- **Screenshot inestable.** La lista de temas se capturaba antes de que dibujaran las
  miniaturas: el test ahora las espera.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Un árbol de tokens W3C; blanco y oscuro incluidos; temas de temporada como overrides en tiempo de ejecución | ADR 0008 |
| 2 | Catálogo con los previews del IDE en Android e iOS y un `iframe` por estado en web | Desarrollador, ADR 0008 sección 9 |
| 3 | El backoffice no tiene tema propio editable | Desarrollador |
| 4 | Subida firmada, worker con variantes WebP y servidor estático Caddy | ADR 0009 |
| 5 | El uso de una imagen se decide al elegirla | Desarrollador |
| 6 | Vigencia como intervalo semiabierto con fecha y hora | Desarrollador, Requerimiento 0017 |
| 7 | Caché del tema hasta `endsAt` en los tres clientes | Requerimiento 0017 |
| 8 | Selector de fecha y hora nativo de cada plataforma, formato CLDR | Requerimiento 0018 |
| 9 | Clase de token marcada en `base.json` | Implementación |
| 10 | Guardado con versión (*Optimistic Offline Lock*) | Requerimiento 0019 |
| 11 | Miniatura con el marco real del catálogo | Desarrollador |
| 12 | Contraste del fondo contra el peor caso | Requerimiento 0021 |
| 13 | Los operadores tienen todos los permisos menos los de dinero | Desarrollador |
| 14 | `:release-icons` y `ReleaseIcons.xcassets` enteros generados | Implementación, ADR 0008 sección 10 |
| 15 | `imageFits` en `app_config`; fuentes incluidas declaradas en `base.json` | Cierre de la épica |
| 16 | Una operación de base a la vez por sesión (`SerialAsyncSession`) | Cierre de la épica, bug B001 |

## Mapa

```mermaid
flowchart LR
    Op[Operador en el backoffice] --> Cat[Catálogo y editor]
    Op --> Img[Imágenes]
    Op --> Rel[Versiones]
    Cat --> Admin[API admin]
    Img --> Admin
    Rel --> Admin
    Admin --> AC[app_config]
    Admin --> IM[images]
    AC -->|ImageLookup| IM
    IM --> W[Worker]
    W --> Disk[(Disco de imágenes)]
    Disk --> Caddy[Caddy]
    AC --> DB[(PostgreSQL)]
    IM --> DB
    App[Android, iOS y web] -->|activeTheme| Pub[API pública]
    Pub --> AC
    App -->|imágenes| Caddy
    RS[release.py] --> Admin
    RS --> Caddy
    RS --> Files[Íconos en Android e iOS]
```

## Cómo funciona

### Subir una imagen

```mermaid
sequenceDiagram
    participant B as Navegador
    participant A as API admin
    participant U as Subida firmada
    participant W as Worker
    participant C as Caddy
    B->>A: pedir subida
    A-->>B: URL firmada
    B->>U: PUT con los bytes
    B->>A: confirmar
    A->>W: evento de imagen subida
    W->>W: limpiar EXIF, variantes WebP
    W->>A: imagen lista
    B->>C: pedir variante
```

### Aplicar el tema vigente

```mermaid
sequenceDiagram
    participant App as App
    participant Cache as Caché del tema
    participant API as API pública
    App->>Cache: tema guardado
    Cache-->>App: tema si sigue antes de endsAt
    App->>API: activeTheme
    API-->>App: base, overrides con URLs, endsAt
    App->>Cache: guardar
    App->>App: dibujar base y overrides
```

### Editar un tema

```mermaid
sequenceDiagram
    participant P as Panel de tokens
    participant F as Marco de la entrada
    participant A as API admin
    F->>P: theme-draft-ready
    P->>F: valores resueltos
    P->>A: guardar overrides con versión
    A-->>P: nueva versión o VERSION_CHANGED
```

### Ícono por versión

```mermaid
sequenceDiagram
    participant Dev as Desarrollador
    participant R as release.py
    participant A as API admin
    participant App as App instalada
    Dev->>R: release.py 1.1.0
    R->>A: versión y sus íconos
    R->>R: escribir alias y catálogo de íconos
    App->>App: tema vigente con ícono
    App->>App: cambiar ícono y volver en endsAt
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.env.example` | Variables nuevas `IMAGES_*` y `STORAGE_BACKEND`. |
| `Caddyfile` (nuevo) | Servidor estático de imágenes: solo variantes WebP y PNG de íconos, con `immutable`. |
| `admin_schema.graphql` | Esquema admin exportado (generado). |
| `alembic/versions/20261123_2330_84c1e05018dc_add_images.py` (nuevo) | Migración: tablas `images` e `image_changes`. |
| `alembic/versions/20261124_0527_90a1cc0694d9_add_seasonal_themes.py` (nuevo) | Migración: temas de temporada y su historial. |
| `alembic/versions/20261124_1841_09da05cffa6b_seasonal_themes_moments.py` (nuevo) | Migración: de días a momentos (`starts_at`, `ends_at`). |
| `alembic/versions/20261129_0133_d889318b2624_seasonal_theme_changes_source.py` (nuevo) | Migración: `source_id` del tema duplicado. |
| `alembic/versions/20261204_0218_3fabc8eda497_releases_and_app_icons.py` (nuevo) | Migración: `releases`, `release_changes`, `app_icons` y `release_icons`. |
| `alembic/versions/20261205_1504_45002b0a7195_app_icon_image_key_and_release_icon_.py` (nuevo) | Migración del cierre: FK de `app_icons.image_id` y `release_icons.status`. |
| `app/api/admin_context.py` | Contexto admin: servicios del request y DataLoaders (overrides, íconos, temas de una versión). |
| `app/api/admin_router.py` | Ruta admin: suma los servicios de imágenes y versiones al contexto. |
| `app/api/admin_schema.py` | Esquema admin: suma catálogo, imágenes, temas, versiones e `imageFits`. |
| `app/api/context.py` | Contexto público: lleva el servicio de `app_config` para `activeTheme`. |
| `app/api/router.py` | Monta la ruta de subida de imágenes. |
| `app/api/schema.py` | Esquema público: suma `activeTheme`. |
| `app/consumers.py` | Arma consumidores y jobs periódicos del worker. |
| `app/core/backoffice_permissions.py` | Permisos nuevos `CATALOGUE`, `IMAGES`, `THEMES` y `RELEASES`. |
| `app/core/config.py` | Configuración de imágenes (`IMAGES_*`) y orígenes de subida. |
| `app/db/session.py` | `SerialAsyncSession`: una operación de base a la vez por request (bug B001). |
| `app/events/jobs.py` (nuevo) | `Job(name, every, run)`: jobs periódicos del worker. |
| `app/events/worker.py` | El worker corre también los jobs periódicos. |
| `app/models/__init__.py` | Registra los modelos de `images`. |
| `app/modules/app_config/admin_api.py` | API admin de temas, editor de tokens, versiones, íconos e `imageFits`. |
| `app/modules/app_config/api.py` (nuevo) | API pública: `activeTheme` con sus overrides resueltos. |
| `app/modules/app_config/consumers.py` (nuevo) | Consumidor que deriva los PNG de cada ícono nuevo. |
| `app/modules/app_config/dependencies.py` | Cableado de servicios de temas y versiones, y del puerto `ImageLookup`. |
| `app/modules/app_config/models.py` | Modelos de temas, historial, versiones e íconos. |
| `app/modules/app_config/repository.py` | Consultas de temas, versiones e íconos, también por lotes. |
| `app/modules/app_config/schemas.py` | Reglas de temas, overrides, contraste, íconos y usos de imagen. |
| `app/modules/app_config/service.py` | Servicios de temas (crear, duplicar, guardar overrides con versión) y de versiones. |
| `app/modules/app_config/token_contract.json` (nuevo) | Contrato de tokens editables (generado por `sync_contracts.py`). |
| `app/modules/images/__init__.py` (nuevo) | Módulo nuevo de imágenes. |
| `app/modules/images/adapters/__init__.py` (nuevo) | Adaptadores del módulo. |
| `app/modules/images/adapters/local_file_storage.py` (nuevo) | `ObjectStorage` sobre el disco del servidor. |
| `app/modules/images/adapters/pillow_processor.py` (nuevo) | `ImageProcessor` con Pillow: orientación, sin EXIF, variantes WebP y PNG. |
| `app/modules/images/admin_api.py` (nuevo) | API admin: biblioteca, pedir subida, confirmar, quitar. |
| `app/modules/images/consumers.py` (nuevo) | Consumidor que procesa cada subida confirmada. |
| `app/modules/images/dependencies.py` (nuevo) | Cableado del almacenamiento y el procesador. |
| `app/modules/images/jobs.py` (nuevo) | Job que vence las subidas sin confirmar a las 24 horas. |
| `app/modules/images/models.py` (nuevo) | Modelos `Image` e historial. |
| `app/modules/images/ports.py` (nuevo) | Puertos `ObjectStorage` e `ImageProcessor`. |
| `app/modules/images/repository.py` (nuevo) | Consultas de imágenes. |
| `app/modules/images/router.py` (nuevo) | `PUT /images/upload/{id}`: la subida firmada, con CORS. |
| `app/modules/images/schemas.py` (nuevo) | Variantes, límites, firma de URLs y datos de cada imagen. |
| `app/modules/images/service.py` (nuevo) | Ciclo de una imagen: pedida, subida, procesada, lista o rechazada. |
| `compose.staging.yml` | Staging: servicio `images` con certificado de Let's Encrypt. |
| `docker-compose.yml` | Servicio `images` (Caddy) y volumen compartido. |
| `pyproject.toml` | Dependencias `pillow` y `pillow-heif`. |
| `schema.graphql` | Esquema público exportado (generado). |
| `uv.lock` | Lock de dependencias (generado). |

Migraciones: `84c1e05018dc`, `90a1cc0694d9`, `09da05cffa6b`, `d889318b2624`,
`3fabc8eda497` y `45002b0a7195`.

## Android

| Archivo | Qué hace |
|---|---|
| `README.md` (nuevo) | Cómo se generan y prueban los íconos por versión. |
| `app/build.gradle.kts` | DataStore, Coil, WorkManager, scanner de previews y el módulo `:release-icons`. |
| `app/src/main/AndroidManifest.xml` | Actividad principal detrás de los alias de íconos. |
| `app/src/main/graphql/features/appconfig/ActiveTheme.graphql` (nuevo) | Operación `ActiveTheme`. |
| `app/src/main/graphql/schema.graphql` | Esquema público copiado (generado). |
| `app/src/main/java/com/sebastianartaza/fulbito/AppShell.kt` | El inicio dibuja `HomeBackground`. |
| `app/src/main/java/com/sebastianartaza/fulbito/MainActivity.kt` | Aplica el tema de temporada al arrancar y al volver. |
| `app/src/main/java/com/sebastianartaza/fulbito/MainApplication.kt` | Registra el cambio de ícono al pasar a segundo plano. |
| `app/src/main/java/com/sebastianartaza/fulbito/core/preferences/DevicePreferences.kt` (nuevo) | Preferencias del dispositivo sobre DataStore (solo `core`). |
| `app/src/main/java/com/sebastianartaza/fulbito/features/accounts/SignInScreen.kt` | Preview del catálogo. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/AppConfigNavigation.kt` | Expone tema e ícono a la app. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/AppIconSwitcher.kt` (nuevo) | Elige el alias del ícono según el tema vigente. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/OnForeground.kt` (nuevo) | Ciclo de vida del proceso (`ProcessLifecycleOwner`). |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/PackageManagerLauncherAliases.kt` (nuevo) | Habilita y deshabilita `activity-alias`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/SeasonalThemeSource.kt` (nuevo) | Tema cacheado primero, después el de la red. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/ThemeViewModel.kt` (nuevo) | Estado del tema para la UI. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/UpdateScreen.kt` | Preview del catálogo. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/WorkManagerIconReturn.kt` (nuevo) | Vuelve al ícono de siempre en `endsAt` (WorkManager). |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/ApolloActiveThemeRepository.kt` (nuevo) | Pide `activeTheme` con Apollo. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/DataStoreThemeCache.kt` (nuevo) | Caché del tema hasta `endsAt`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/ThemeModule.kt` (nuevo) | Cableado del repositorio y la caché. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/health/HealthNavigation.kt` | Preview de `ConnectionError`. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/Button.kt` | Previews del catálogo y estado deshabilitado. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/ComingSoon.kt` | Previews del catálogo. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimeDialogs.kt` (nuevo) | Diálogos de fecha y hora de Material 3. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimePicker.kt` (nuevo) | Campo `DateTimePicker`. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimePickerPreviews.kt` (nuevo) | Estados del catálogo de `DateTimePicker`. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimeValue.kt` (nuevo) | Valor, formato CLDR y límites del selector. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/HomeBackground.kt` (nuevo) | Fondo del inicio con capa (Coil). |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/Message.kt` | Previews del catálogo. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/Navigation.kt` | Previews del catálogo. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/AppTheme.kt` | Base del tema y overrides aplicados. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/SeasonalTheme.kt` (nuevo) | Modelo del tema de temporada. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/ThemePreviews.kt` (nuevo) | Anotación de previews blanco y oscuro. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/generated/Tokens.kt` | Tokens y tabla de overrides (generado). |
| `build.gradle.kts` | Plugin de Roborazzi. |
| `gradle/libs.versions.toml` | Versiones de las librerías nuevas. |
| `release-icons/build.gradle.kts` (nuevo) | Módulo `:release-icons`, escrito por `release.py`. |
| `release-icons/src/main/AndroidManifest.xml` (nuevo) | Alias de íconos por tema (generado). |
| `release-icons/src/main/java/com/sebastianartaza/fulbito/releaseicons/ReleaseIcons.kt` (nuevo) | Mapa tema → alias (generado). |
| `release-icons/src/main/res/mipmap-anydpi-v26/release_icon_7639409dedd74178ac4c0818d8b4ccb5.xml` (nuevo) | Ícono adaptativo del tema (generado). |
| `release-icons/src/main/res/values/release_icons.xml` (nuevo) | Recursos de los alias (generado). |
| `settings.gradle.kts` | Incluye `:release-icons`. |
| `release-icons/src/main/res/mipmap-hdpi/release_icon_7639409dedd74178ac4c0818d8b4ccb5_foreground.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |
| `release-icons/src/main/res/mipmap-mdpi/release_icon_7639409dedd74178ac4c0818d8b4ccb5_foreground.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |
| `release-icons/src/main/res/mipmap-xhdpi/release_icon_7639409dedd74178ac4c0818d8b4ccb5_foreground.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |
| `release-icons/src/main/res/mipmap-xxhdpi/release_icon_7639409dedd74178ac4c0818d8b4ccb5_foreground.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |
| `release-icons/src/main/res/mipmap-xxxhdpi/release_icon_7639409dedd74178ac4c0818d8b4ccb5_foreground.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |

## iOS

| Archivo | Qué hace |
|---|---|
| `App/Generated/ReleaseIcons.swift` (nuevo) | Mapa tema → ícono (generado). |
| `App/MainApp.swift` | Un cliente Apollo para salud y tema; tema e ícono al activarse. |
| `App/ReleaseIcons.xcassets/Contents.json` (nuevo) | Catálogo de íconos por versión (generado). |
| `App/ReleaseIcons.xcassets/ReleaseIcon7639409dedd74178ac4c0818d8b4ccb5.appiconset/Contents.json` (nuevo) | Ícono del tema (generado). |
| `App/RootView.swift` | Raíz con el tema y `AppShell` desde `Shell`. |
| `Config/App.xcconfig` | Incluye `ReleaseIcons.xcconfig`. |
| `Config/ReleaseIcons.xcconfig` (nuevo) | Nombres de íconos alternativos (generado). |
| `LintRules/Sources/LintRules/NoUserDefaultsOutsideCore.swift` (nuevo) | Regla: `UserDefaults` solo en Core (F-7). |
| `LintRules/Sources/lint-rules/main.swift` | Registra la regla nueva. |
| `Packages/API/Generated/Operations/Queries/ActiveThemeQuery.graphql.swift` (nuevo) | Operación `ActiveTheme` (generado). |
| `Packages/API/Generated/Schema/CustomScalars/DateTime.swift` (nuevo) | Escalar `DateTime` (generado). |
| `Packages/API/Generated/Schema/CustomScalars/ID.swift` (nuevo) | Escalar `ID` (generado). |
| `Packages/API/Generated/Schema/Enums/ThemeBase.graphql.swift` (nuevo) | Enum `ThemeBase` (generado). |
| `Packages/API/Generated/Schema/Objects/ActiveTheme.graphql.swift` (nuevo) | Tipo `ActiveTheme` (generado). |
| `Packages/API/Generated/Schema/Objects/ThemeOverride.graphql.swift` (nuevo) | Tipo `ThemeOverride` (generado). |
| `Packages/API/Generated/Schema/SchemaMetadata.graphql.swift` | Metadatos del esquema (generado). |
| `Packages/Catalogue/Catalogue.swift` (nuevo) | Registro de entradas del catálogo. |
| `Packages/Core/Preferences/DevicePreferences.swift` (nuevo) | Preferencias del dispositivo sobre `UserDefaults` (F-7). |
| `Packages/FeaturesAccounts/SignInScreen.swift` | Entrada del catálogo. |
| `Packages/FeaturesAppConfig/AppIconSwitcher.swift` (nuevo) | Elige el ícono alternativo según el tema. |
| `Packages/FeaturesAppConfig/Data/ApolloActiveThemeRepository.swift` (nuevo) | Pide `activeTheme` con Apollo. |
| `Packages/FeaturesAppConfig/Data/ApplicationAlternateIcons.swift` (nuevo) | `setAlternateIconName` de UIKit. |
| `Packages/FeaturesAppConfig/Data/UserDefaultsThemeCache.swift` (nuevo) | Caché del tema sobre `DevicePreferences`. |
| `Packages/FeaturesAppConfig/Operations/ActiveTheme.graphql` (nuevo) | Operación `ActiveTheme`. |
| `Packages/FeaturesAppConfig/SeasonalThemeSource.swift` (nuevo) | Tema cacheado primero, después el de la red. |
| `Packages/FeaturesAppConfig/ThemeViewModel.swift` (nuevo) | Estado del tema para la UI. |
| `Packages/FeaturesAppConfig/UpdateScreen.swift` | Entrada del catálogo. |
| `Packages/FeaturesHealth/ConnectionError.swift` | Entrada del catálogo. |
| `Packages/Package.swift` | Targets nuevos `Shell`, `Catalogue` y `Core/Preferences`. |
| `Packages/Shell/AppShell.swift` (movido) | `AppShell` movido al target `Shell`, con fondo del inicio. |
| `Packages/UI/Button.swift` | Entrada del catálogo. |
| `Packages/UI/CatalogueEntry.swift` (nuevo) | Protocolo de una entrada del catálogo. |
| `Packages/UI/ComingSoon.swift` | Entrada del catálogo. |
| `Packages/UI/DateTimePicker.swift` (nuevo) | Campo `DateTimePicker` con hoja de SwiftUI. |
| `Packages/UI/DateTimeValue.swift` (nuevo) | Valor, formato CLDR y límites del selector. |
| `Packages/UI/HomeBackground.swift` (nuevo) | Fondo del inicio con capa. |
| `Packages/UI/Message.swift` | Entrada del catálogo. |
| `Packages/UI/Navigation.swift` | Entrada del catálogo. |
| `Packages/UI/RemoteImages.swift` (nuevo) | Carga de imágenes con `URLSession` y `NSCache`. |
| `Packages/UI/Theme/AppTheme.swift` | Base del tema y overrides aplicados. |
| `Packages/UI/Theme/Generated/Tokens.swift` | Tokens y tabla de overrides (generado). |
| `Packages/UI/Theme/SeasonalTheme.swift` (nuevo) | Modelo del tema de temporada. |
| `README.md` (nuevo) | Cómo se generan y prueban los íconos por versión. |
| `graphql/schema.graphql` | Esquema público copiado (generado). |
| `project.yml` | Catálogo de íconos y configuración. |
| `tools/run-tests.sh` | Tests sin paralelismo entre suites. |
| `App/ReleaseIcons.xcassets/ReleaseIcon7639409dedd74178ac4c0818d8b4ccb5.appiconset/icon.png` (nuevos) | Íconos del tema por densidad (generados por `release.py`). |

## Web

| Archivo | Qué hace |
|---|---|
| `.env.example` | Una línea en blanco. |
| `README.md` (nuevo) | Cómo se generan y prueban los íconos por versión. |
| `codegen.ts` | Escalar `DateTime` como string. |
| `package.json` | `react-day-picker`, `date-fns` y `sonner`. |
| `pnpm-lock.yaml` | Lock de dependencias. |
| `src/app/(shell)/layout.tsx` | Layout de la app con `AppShell` y fondo. |
| `src/app/(shell)/page.tsx` | Inicio. |
| `src/app/(shell)/sections.tsx` (borrado) | secciones movidas a `AppShell`. |
| `src/app/backoffice/(shell)/catalogue/[entry]/page.tsx` (nuevo) | Página de una entrada del catálogo y del editor. |
| `src/app/backoffice/(shell)/catalogue/layout.tsx` (nuevo) | Layout del catálogo. |
| `src/app/backoffice/(shell)/catalogue/page.tsx` (nuevo) | Índice del catálogo. |
| `src/app/backoffice/(shell)/images/page.tsx` (nuevo) | Sección Imágenes. |
| `src/app/backoffice/(shell)/layout.tsx` | Layout del backoffice con su tema fijo y el toast. |
| `src/app/backoffice/(shell)/releases/[version]/page.tsx` (nuevo) | Página de una versión. |
| `src/app/backoffice/(shell)/releases/page.tsx` (nuevo) | Sección Versiones. |
| `src/app/backoffice/(shell)/themes/page.tsx` (nuevo) | Sección Temas. |
| `src/app/backoffice/catalogue/[entry]/frame/page.tsx` (nuevo) | El `iframe` de una entrada, con el tema de la vista previa. |
| `src/app/backoffice/layout.tsx` (borrado) | el tema fijo pasó al layout de `(shell)` y al de sign-in. |
| `src/app/backoffice/sign-in/layout.tsx` (nuevo) | Layout del sign-in con el tema fijo. |
| `src/app/layout.tsx` | Layout raíz: tema activo, favicon y `ThemeRefresher`. |
| `src/app/sign-in/page.tsx` | Usa `SignInScreen` de la feature. |
| `src/backoffice/argentina-time.ts` | Fechas y horas en hora de Argentina. |
| `src/backoffice/catalogue/Catalogue.tsx` (nuevo) | Catálogo: entradas, estados y marcos blanco y oscuro. |
| `src/backoffice/catalogue/CatalogueFrame.tsx` (nuevo) | Dentro del `iframe`: aplica el borrador recibido por `postMessage`. |
| `src/backoffice/catalogue/ImagePicker.tsx` (nuevo) | Elegir imagen de la biblioteca, con `imageFits` del backend. |
| `src/backoffice/catalogue/ThemeDraft.tsx` (nuevo) | Borrador de overrides de un tema y su guardado con versión. |
| `src/backoffice/catalogue/ThemePanel.tsx` (nuevo) | Panel de tokens: valor, referencia, imagen y contraste. |
| `src/backoffice/catalogue/TokenBoard.tsx` (nuevo) | Tablero de muestras de Paleta y Roles. |
| `src/backoffice/catalogue/operations.ts` (nuevo) | Operaciones GraphQL del catálogo y el editor. |
| `src/backoffice/catalogue/token-pages.ts` (nuevo) | Agrupa los tokens en Paleta, Roles y componentes. |
| `src/backoffice/catalogue/use-frame-values.ts` (nuevo) | Manda los valores al `iframe` cuando avisa que está listo. |
| `src/backoffice/confirm-remove-dialog.tsx` | Descripción y botón de confirmar configurables. |
| `src/backoffice/data-list/data-list.tsx` | Columna con etiqueta solo para lectores de pantalla. |
| `src/backoffice/images/Images.tsx` (nuevo) | Biblioteca de imágenes. |
| `src/backoffice/images/UploadImageDialog.tsx` (nuevo) | Subida de hasta 20 imágenes, 3 en paralelo. |
| `src/backoffice/images/operations.ts` (nuevo) | Operaciones de imágenes. |
| `src/backoffice/releases/AddReleaseDialog.tsx` (nuevo) | Agregar versión. |
| `src/backoffice/releases/AppIconPreview.tsx` (nuevo) | Vista previa del ícono en las dos plataformas. |
| `src/backoffice/releases/ReleaseIconDialog.tsx` (nuevo) | Elegir el ícono de un tema para una versión. |
| `src/backoffice/releases/ReleasePage.tsx` (nuevo) | Página de una versión sobre `DetailScreen`. |
| `src/backoffice/releases/Releases.tsx` (nuevo) | Lista de versiones. |
| `src/backoffice/releases/operations.ts` (nuevo) | Operaciones de versiones. |
| `src/backoffice/releases/release-text.ts` (nuevo) | Textos de estado de una versión. |
| `src/backoffice/shell/BackofficeShell.tsx` | Monta el toast (`sonner`). |
| `src/backoffice/shell/sections.ts` | Secciones Catálogo, Imágenes, Temas y Versiones. |
| `src/backoffice/theme.module.css` (movido) | Tema fijo del backoffice (movido). |
| `src/backoffice/themes/ThemeDialog.tsx` (nuevo) | Agregar y editar tema con `DateTimePicker`. |
| `src/backoffice/themes/ThemeMiniature.tsx` (nuevo) | Miniatura del inicio de cada tema. |
| `src/backoffice/themes/Themes.tsx` (nuevo) | Lista de temas, Duplicar y Quitar. |
| `src/backoffice/themes/operations.ts` (nuevo) | Operaciones de temas. |
| `src/catalogue/entries/AppShell.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/Button.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/ComingSoon.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/ConnectionError.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/DateTimePicker.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/DetailScreen.tsx` (nuevo) | Entrada del catálogo (cierre, F-14). |
| `src/catalogue/entries/HomeBackground.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/Message.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/Navigation.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/SignInScreen.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/UpdateScreen.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/index.ts` (nuevo) | Registro de entradas. |
| `src/catalogue/types.ts` (nuevo) | Tipos de entrada y estado. |
| `src/components/AppShell.tsx` (nuevo) | Marco de la app con navegación y fondo del inicio. |
| `src/components/HomeBackground.tsx` (nuevo) | Fondo del inicio: precarga la imagen y dibuja la capa. |
| `src/components/Navigation.tsx` | Navegación con sus tokens. |
| `src/components/screen/DetailScreen.tsx` (nuevo) | Floorplan `DetailScreen` (ADR 0012, F-14). |
| `src/components/ui/alert-dialog.tsx` (nuevo) | Primitiva de shadcn/ui. |
| `src/components/ui/calendar.tsx` (nuevo) | Calendario de shadcn/ui, con el foco corregido. |
| `src/components/ui/date-time-picker.tsx` (nuevo) | Campo `DateTimePicker` sobre calendario y popover. |
| `src/components/ui/popover.tsx` (nuevo) | Primitiva de shadcn/ui. |
| `src/components/ui/sonner.tsx` (nuevo) | Toast de shadcn/ui, sin `next-themes`. |
| `src/core/theme/ThemeRefresher.tsx` (nuevo) | Vuelve a pedir el tema cuando la pestaña queda visible. |
| `src/core/theme/active-theme.ts` (nuevo) | `getActiveTheme` con `"use cache"` en el servidor. |
| `src/core/theme/index.ts` (nuevo) | Exporta la capa de tema. |
| `src/core/theme/operations.ts` (nuevo) | Operación `ActiveTheme`. |
| `src/core/theme/override-style.ts` (nuevo) | Overrides a variables CSS. |
| `src/core/theme/theme-attribute.ts` (nuevo) | Atributo `data-theme` según la base. |
| `src/features/accounts/SignInScreen.tsx` (nuevo) | `SignInScreen` movido a su feature. |
| `src/features/accounts/index.ts` (nuevo) | Exporta la feature. |
| `src/features/health/ConnectionError.tsx` (nuevo) | `ConnectionError` movido a su feature. |
| `src/features/health/ConnectionGate.tsx` | Usa `ConnectionError`. |
| `src/features/health/index.ts` | Exporta `ConnectionError`. |
| `src/generated/admin-graphql/gql.ts` | Tipos admin (generado). |
| `src/generated/admin-graphql/graphql.ts` | Tipos admin (generado). |
| `src/generated/admin_schema.graphql` | Esquema admin copiado (generado). |
| `src/generated/catalogue-docs.ts` (nuevo) | Documentación de las entradas (generado). |
| `src/generated/graphql/gql.ts` | Tipos públicos (generado). |
| `src/generated/graphql/graphql.ts` | Tipos públicos (generado). |
| `src/generated/schema.graphql` | Esquema público copiado (generado). |
| `src/generated/tailwind-theme.css` | Tema de Tailwind (generado). |
| `src/generated/tokens.css` | Variables de tokens (generado). |
| `src/generated/tokens.ts` | Tokens y fuentes incluidas (generado). |
| `src/styles/theme.css` | Nombres de shadcn sobre los tokens. |

## Tests

| Archivo | Qué prueba |
|---|---|
| `android/app/src/test/java/com/sebastianartaza/fulbito/AppIconsPerReleaseTest.kt` (nuevo) | 0022: alias e ícono de vuelta. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/ComponentCatalogueTest.kt` (nuevo) | 0015: captura de cada preview. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/DateTimePickerTest.kt` (nuevo) | 0018: selector de fecha y hora. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/SeasonalThemesTest.kt` (nuevo) | 0017: base, caché y `endsAt`. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/ThemeDecorationsTest.kt` (nuevo) | 0021: fondo del inicio. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/ThemeEditorTest.kt` (nuevo) | 0019: overrides aplicados. |
| `ios/LintRules/Tests/LintRulesTests/CloseE03Tests.swift` (nuevo) | Cierre: regla de `UserDefaults`. |
| `ios/Packages/Tests/SkeletonTests/AppIconsPerReleaseTests.swift` (nuevo) | 0022: ícono alternativo. |
| `ios/Packages/Tests/SkeletonTests/ComponentCatalogueTests.swift` (nuevo) | 0015: captura de cada entrada. |
| `ios/Packages/Tests/SkeletonTests/DateTimePickerTests.swift` (nuevo) | 0018: selector de fecha y hora. |
| `ios/Packages/Tests/SkeletonTests/SeasonalThemesTests.swift` (nuevo) | 0017: base, caché y `endsAt`. |
| `ios/Packages/Tests/SkeletonTests/ThemeDecorationsTests.swift` (nuevo) | 0021: fondo del inicio. |
| `ios/Packages/Tests/SkeletonTests/ThemeEditorTests.swift` (nuevo) | 0019: overrides aplicados. |
| `web/e2e/app-icons-per-release.spec.ts` (nuevo) | 0022: Versiones e íconos. |
| `web/e2e/backoffice-images.spec.ts` (nuevo) | 0016: sección Imágenes. |
| `web/e2e/component-catalogue.spec.ts` (nuevo) | 0015: captura de cada entrada. |
| `web/e2e/date-time-picker.spec.ts` (nuevo) | 0018: selector de fecha y hora. |
| `web/e2e/seasonal-themes.spec.ts` (nuevo) | 0017: inicio con tema y sección Temas. |
| `web/e2e/theme-decorations.spec.ts` (nuevo) | 0021: fondo y favicon. |
| `web/e2e/theme-editor.spec.ts` (nuevo) | 0019: editor y overrides en el inicio. |
| `web/e2e/themes-list-duplicate.spec.ts` (nuevo) | 0020: miniaturas y Duplicar. |
| `web/tests/app-icons-per-release.test.tsx` (nuevo) | 0022: Versiones e íconos. |
| `web/tests/backoffice-images.test.tsx` (nuevo) | 0016: biblioteca y subida. |
| `web/tests/component-catalogue.test.tsx` (nuevo) | 0015: registro y páginas del catálogo. |
| `web/tests/date-time-picker.test.tsx` (nuevo) | 0018: selector; cambiado en el cierre (F-4). |
| `web/tests/seasonal-themes.test.tsx` (nuevo) | 0017: sección Temas. |
| `web/tests/setup.ts` | `setPointerCapture` vacío para Sonner. |
| `web/tests/theme-decorations.test.tsx` (nuevo) | 0021: decoraciones en el editor. |
| `web/tests/theme-editor.test.tsx` (nuevo) | 0019: editor de temas. |
| `web/tests/themes-list-duplicate.test.tsx` (nuevo) | 0020: miniaturas y Duplicar. |
| `web/tests/web-components-from-ituc.test.tsx` | 0011, cambiado en el cierre: origen shadcn (F-5). |
| `backend/tests/fakes/image_processor.py` (nuevo) | Procesador falso en memoria (F-11). |
| `backend/tests/fakes/object_storage.py` (nuevo) | Almacenamiento falso en memoria (F-11). |
| `backend/tests/test_app_icons_per_release.py` (nuevo) | 0022: versiones, íconos y la API de `release.py`. |
| `backend/tests/test_backoffice_access.py` | 0010, cambiado en el cierre: permisos nuevos (F-1). |
| `backend/tests/test_backoffice_operators.py` | 0012, cambiado en el cierre: permisos nuevos (F-2). |
| `backend/tests/test_close_e02.py` | Cierre de la E02, cambiado en el cierre: permisos nuevos (F-3). |
| `backend/tests/test_close_e03.py` (nuevo) | Cierre de la E03: usos de imagen, DataLoaders, FK y B001. |
| `backend/tests/test_component_catalogue.py` (nuevo) | 0015: permiso `CATALOGUE` y documentación del catálogo. |
| `backend/tests/test_image_ports_contract.py` (nuevo) | Contrato común de los puertos de imágenes, real y falso (F-11). |
| `backend/tests/test_images_module.py` (nuevo) | 0016: subida firmada, worker, variantes y limpieza. |
| `backend/tests/test_seasonal_themes.py` (nuevo) | 0017: temas, fechas y `activeTheme`. |
| `backend/tests/test_staging_compose.py` | Staging con el servicio `images`. |
| `backend/tests/test_theme_decorations.py` (nuevo) | 0021: overrides de imagen resueltos a URL. |
| `backend/tests/test_theme_editor.py` (nuevo) | 0019: contrato de tokens, overrides, contraste y versión. |
| `backend/tests/test_themes_list_duplicate.py` (nuevo) | 0020: Duplicar y `resolvedOverrides`. |
| `android/app/src/test/screenshots/catalogue/AppShellHomePreview-dark.png`, `android/app/src/test/screenshots/catalogue/AppShellHomePreview-white.png`, `android/app/src/test/screenshots/catalogue/AppShellUnavailablePreview-dark.png`, `android/app/src/test/screenshots/catalogue/AppShellUnavailablePreview-white.png`, `android/app/src/test/screenshots/catalogue/ButtonDisabledPreview-dark.png`, `android/app/src/test/screenshots/catalogue/ButtonDisabledPreview-white.png`, `android/app/src/test/screenshots/catalogue/ButtonEnabledPreview-dark.png`, `android/app/src/test/screenshots/catalogue/ButtonEnabledPreview-white.png`, `android/app/src/test/screenshots/catalogue/ComingSoonSectionPreview-dark.png`, `android/app/src/test/screenshots/catalogue/ComingSoonSectionPreview-white.png`, `android/app/src/test/screenshots/catalogue/ConnectionErrorDefaultPreview-dark.png`, `android/app/src/test/screenshots/catalogue/ConnectionErrorDefaultPreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerBoundsPreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerBoundsPreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerDisabledPreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerDisabledPreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyDatePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyDatePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyDateTimePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyDateTimePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyTimePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerEmptyTimePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerErrorPreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerErrorPreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerOpenDatePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerOpenDatePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerOpenTimePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerOpenTimePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueDatePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueDatePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueDateTimePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueDateTimePreview-white.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueTimePreview-dark.png`, `android/app/src/test/screenshots/catalogue/DateTimePickerValueTimePreview-white.png`, `android/app/src/test/screenshots/catalogue/MessageDefaultPreview-dark.png`, `android/app/src/test/screenshots/catalogue/MessageDefaultPreview-white.png`, `android/app/src/test/screenshots/catalogue/MessageErrorPreview-dark.png`, `android/app/src/test/screenshots/catalogue/MessageErrorPreview-white.png`, `android/app/src/test/screenshots/catalogue/NavigationSelectedPreview-dark.png`, `android/app/src/test/screenshots/catalogue/NavigationSelectedPreview-white.png`, `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-dark.png`, `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-white.png`, `android/app/src/test/screenshots/catalogue/UpdateScreenDefaultPreview-dark.png`, `android/app/src/test/screenshots/catalogue/UpdateScreenDefaultPreview-white.png` (nuevos) | Capturas del catálogo (Roborazzi), blanco y oscuro. |
| `android/app/src/test/screenshots/seasonal/home-device-dark-base-dark.png`, `android/app/src/test/screenshots/seasonal/home-device-dark-base-white.png`, `android/app/src/test/screenshots/seasonal/home-device-white-base-dark.png`, `android/app/src/test/screenshots/seasonal/home-device-white-base-white.png` (nuevos) | Capturas de 0017. |
| `android/app/src/test/screenshots/theme-decorations/home-background-dark.png`, `android/app/src/test/screenshots/theme-decorations/home-background-white.png` (nuevos) | Capturas de 0021. |
| `android/app/src/test/screenshots/theme-editor/home-overrides-dark.png`, `android/app/src/test/screenshots/theme-editor/home-overrides-white.png` (nuevos) | Capturas de 0019. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-inicio-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-inicio-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-sin-conexion-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.AppShell-sin-conexion-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Button-deshabilitado-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Button-deshabilitado-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Button-habilitado-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Button-habilitado-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ComingSoon-seccion-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ComingSoon-seccion-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ConnectionError-normal-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.ConnectionError-normal-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-abierto-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-error-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-error-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-limites-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-limites-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-fecha-y-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-fecha-y-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-con-valor-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-deshabilitado-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-deshabilitado-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-fecha-y-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-fecha-y-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.DateTimePicker-vacio-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.HomeBackground-inicio-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.HomeBackground-inicio-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Message-error-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Message-error-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Message-normal-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Message-normal-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Navigation-seleccionado-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.Navigation-seleccionado-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-normal-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-normal-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.UpdateScreen-con-tienda-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.UpdateScreen-con-tienda-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.UpdateScreen-sin-tienda-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.UpdateScreen-sin-tienda-white.png` (nuevos) | Capturas del catálogo, blanco y oscuro. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-abierto-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-error-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-error-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-limites-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-limites-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-fecha-y-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-fecha-y-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-con-valor-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-deshabilitado-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-deshabilitado-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-fecha-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-fecha-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-fecha-y-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-fecha-y-hora-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-hora-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/DateTimePickerTests/snapshots-dark.DateTimePicker-vacio-hora-white.png` (nuevos) | Capturas de 0018. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-white.png` (nuevos) | Capturas de 0017. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-white.png` (nuevos) | Capturas de 0021. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-white.png` (nuevos) | Capturas de 0019. |
| `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-icon-dialog-dark-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-icon-dialog-white-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-locked-dark-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-locked-white-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-page-dark-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-release-page-white-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-releases-add-dark-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-releases-add-white-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-releases-list-dark-darwin.png`, `web/e2e/app-icons-per-release.spec.ts-snapshots/backoffice-releases-list-white-darwin.png` (nuevos) | Capturas de 0022. |
| `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-empty-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-empty-white-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-reject-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-reject-white-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-error-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-error-white-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-long-names-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-long-names-white-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-several-dark-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-upload-several-white-darwin.png`, `web/e2e/backoffice-images.spec.ts-snapshots/backoffice-images-white-darwin.png` (nuevos) | Capturas de 0016. |
| `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-inicio-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-inicio-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-sin-conexion-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-sin-conexion-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Button-deshabilitado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Button-deshabilitado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Button-habilitado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Button-habilitado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ComingSoon-seccion-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ComingSoon-seccion-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ConnectionError-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ConnectionError-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-fecha-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-fecha-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-error-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-error-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-limites-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-limites-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-fecha-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-fecha-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-fecha-y-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-fecha-y-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-con-valor-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-deshabilitado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-deshabilitado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-fecha-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-fecha-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-fecha-y-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-fecha-y-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-vacio-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DetailScreen-con-acciones-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DetailScreen-con-acciones-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DetailScreen-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DetailScreen-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/HomeBackground-inicio-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/HomeBackground-inicio-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Message-error-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Message-error-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Message-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Message-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Navigation-seleccionado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Navigation-seleccionado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/UpdateScreen-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/UpdateScreen-normal-white-darwin.png` (nuevos) | Capturas del catálogo, blanco y oscuro. |
| `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-fecha-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-fecha-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-hora-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-error-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-error-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-limites-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-limites-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-fecha-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-fecha-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-fecha-y-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-fecha-y-hora-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-con-valor-hora-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-deshabilitado-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-deshabilitado-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-fecha-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-fecha-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-fecha-y-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-fecha-y-hora-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-vacio-hora-white-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/backoffice-themes-date-time-picker-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/backoffice-themes-date-time-picker-white-darwin.png` (nuevos) | Capturas de 0018. |
| `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-add-error-white-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-empty-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-empty-white-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-remove-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-remove-white-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/backoffice-themes-white-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/home-theme-dark-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/home-theme-dark-white-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/home-theme-white-dark-darwin.png`, `web/e2e/seasonal-themes.spec.ts-snapshots/home-theme-white-white-darwin.png` (nuevos) | Capturas de 0017 (las de Temas regrabadas en el cierre). |
| `web/e2e/theme-decorations.spec.ts-snapshots/backoffice-themes-background-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/backoffice-themes-background-white-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-white-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-picker-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-picker-white-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/home-background-dark-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/home-background-dark-white-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/home-background-white-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/home-background-white-white-darwin.png` (nuevos) | Capturas de 0021. |
| `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-dark-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-contrast-white-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-dark-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/catalogue-theme-navigation-white-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/home-overrides-dark-dark-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/home-overrides-dark-white-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/home-overrides-white-dark-darwin.png`, `web/e2e/theme-editor.spec.ts-snapshots/home-overrides-white-white-darwin.png` (nuevos) | Capturas de 0019. |
| `web/e2e/themes-list-duplicate.spec.ts-snapshots/backoffice-themes-duplicate-dark-darwin.png`, `web/e2e/themes-list-duplicate.spec.ts-snapshots/backoffice-themes-duplicate-white-darwin.png`, `web/e2e/themes-list-duplicate.spec.ts-snapshots/backoffice-themes-miniatures-dark-darwin.png`, `web/e2e/themes-list-duplicate.spec.ts-snapshots/backoffice-themes-miniatures-white-darwin.png` (nuevos) | Capturas de 0020. |

## Cierre de la épica

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1 a F-3 | regresión | Tests de permisos del backend actualizados con `THEMES` y `RELEASES` (con permiso). |
| F-4 | regresión | Mock de temas con `resolvedOverrides: []` (con permiso). |
| F-5 | regresión | `alert-dialog` y `sonner` aceptados con origen shadcn/ui (con permiso). |
| F-6 | refactor | FK de `app_icons.image_id` a `images.id` (migración `45002b0a7195`). |
| F-7 | refactor | `DevicePreferences` en Core de iOS y regla de lint `NoUserDefaultsOutsideCore`. |
| F-8 | refactor | DataLoaders para overrides, íconos y temas de una versión (sin N+1). |
| F-9 | refactor | Consulta `imageFits`: el backend dice si una imagen sirve para favicon o ícono. |
| F-10 | refactor | Fuentes incluidas declaradas en `font.family.$extensions.bundled` y generadas. |
| F-11 | refactor | Fakes en memoria y contrato común de `ObjectStorage` e `ImageProcessor`. |
| F-12 | refactor | Un solo cliente Apollo en iOS. |
| F-13 | refactor | La disposición del ícono de la app pasó a `app_config`. |
| F-14 | refactor | Floorplan `DetailScreen` en web, usado por la página de una versión. |
| F-15 | refactor | Quitar un ícono marca `status` `removed` en vez de borrar la fila. |
| F-16 | refactor | `fetch` del componente de servidor aceptado como excepción y documentado. |
| F-17 | requerimiento | Paginar y buscar en el selector de imágenes: pregunta abierta de la E06. |
| F-18 | bug B001 | `SerialAsyncSession`: dos listas en una consulta admin ya no fallan. |
| Captura de Temas | regresión | El test espera las miniaturas; capturas regrabadas (con permiso). |

## Prueba manual

- Temas de temporada: con el celular en modo claro, Halloween con base oscuro se vio
  oscuro en Android, iOS y web contra staging.
- DateTimePicker: probado en la sección Temas de la web.
- Decoraciones: fondo y favicon probados en staging (web en Vercel, imágenes en su
  subdominio).
- Íconos: en el emulador de Android, al pasar a segundo plano se habilitó el alias del
  tema y el cajón mostró su ícono; en iOS, probado en el simulador. Versión 1.1.0 con el
  ícono de "hallowen" y `release.py` contra staging (build 11).

## Pendiente para lo que viene

- Paginar y buscar en el selector de imágenes (F-17, E06).
- Textos e idiomas en tiempo de ejecución (E04): el formato de fechas ya sale del idioma.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica, salvo las filas de abajo. | — |
| Módulo Hilt de `appconfig` en Android | `ThemeModule.kt` ya no existe: es `features/appconfig/data/AppConfigModule.kt`, que también cablea textos e idiomas. | E04 (`v0.4.4`) |
| Código de Android (`app/src/main/java/com/sebastianartaza/fulbito/...`, `app/src/test/...`, `detekt-rules/...`) | Vive bajo el namespace fijo `app.base` (`app/src/main/java/app/base/...`, `detekt-rules/.../app/base/detekt/`), mismo código y mismas carpetas debajo; el `applicationId` sale de `android/.env` (`APP_ID`). | E05 (`v0.5.2`) |
| Íconos por versión en Android (`release-icons/...`) | `release.py` genera los alias `app.base.ReleaseIcon<id>` sobre `app.base.MainActivity` y `ReleaseIcons.kt` en `release-icons/src/main/java/app/base/releaseicons/`. | E05 (`v0.5.2`) |
| Compose de backend y web (`docker-compose.yml`) | Los routers de Traefik (backend, imágenes, web) se nombran desde `COMPOSE_PROJECT_NAME`. | E05 (`v0.5.1`, `v0.5.4`) |
| Tema vigente (`app_config/service.py`, `Themes.tsx`, `src/core/theme/active-theme.ts`) | Un tema puede activarse solo para testers (`testers_only`); el tema que recibe cada cliente depende de si el usuario es tester, y la web lo pide con el access token. | E06 (`v0.6.3`) |
| Imágenes (`images/models.py`, `images/service.py`) | `uploaded_by_id` es FK a `users`; `import_remote` copia la foto del proveedor del login. | E06 (`v0.6.2`, `v0.6.4`) |
| Subida firmada (`app/modules/images/router.py`) | Los orígenes permitidos salen de `WEB_ORIGINS` (antes `IMAGES_UPLOAD_ORIGINS`), la misma variable que usa el socket en vivo. | E08 (`v0.8.4`) |
