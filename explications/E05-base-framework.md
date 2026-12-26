# E05 - Base para cualquier app: la identidad sale del .env

Épica: [`epics/E05-base-framework.md`](../epics/E05-base-framework.md)
(versión `v0.5`, ADR 0013). Proyectos: **backend, android, ios y web**. Fecha:
2026-12-10.
Alcance: `git diff v0.4.9 v0.5.5` (119 archivos: 66 de android, 8 de ios, 4 de web, 5 de backend y 36 de tests).

## Qué resuelve

Después de la E04 los cuatro proyectos ya no tenían nada propio del fútbol: esqueleto,
backoffice, temas, textos e idiomas, imágenes. El desarrollador quería usar ese estado
como punto de partida de cualquier app nueva. Lo que lo impedía era el nombre del
producto escrito en el código: el paquete de Android en cada archivo de Kotlin, el
bundle id de iOS, los nombres de compose y de Traefik, los scripts y los tests.

| Caso | Qué pasa |
|---|---|
| Arrancar otra app desde esta base | Se copian los proyectos y se editan los cuatro `.env`; el código no cambia. |
| Fulbito sigue igual | Sus `.env` tienen `com.sebastianartaza.fulbito`, `MatchFulbito`, `fulbito` y `fulbito-web`: misma identidad de tienda, mismos volúmenes, mismos routers. |
| Falta el `.env` o un valor | Gradle, el script de iOS y compose se cortan con "copy .env.example to .env". |
| Alguien escribe el nombre del producto en el código | `check_identity.py` lo marca en los checks de cada proyecto y del workspace. |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.5.1` | [`requirements/0033-backend-identity-from-env.md`](../requirements/0033-backend-identity-from-env.md) | Backend: nombre de compose y routers desde `COMPOSE_PROJECT_NAME`, `glossary.json`, `check_identity.py`. |
| `v0.5.2` | [`requirements/0034-android-identity-from-env.md`](../requirements/0034-android-identity-from-env.md) | Android: código bajo `app.base`, `applicationId`, nombre y URLs desde `android/.env`. |
| `v0.5.3` | [`requirements/0035-ios-identity-from-env.md`](../requirements/0035-ios-identity-from-env.md) | iOS: `ios/.env` genera `Config/Local.xcconfig` antes de cada `xcodegen generate`. |
| `v0.5.4` | [`requirements/0036-web-identity-from-env.md`](../requirements/0036-web-identity-from-env.md) | Web: nombre de compose y router desde `COMPOSE_PROJECT_NAME`. |
| `v0.5.5` | [`requirements/0037-close-e05.md`](../requirements/0037-close-e05.md) | Cierre: suite completa en verde y la revisión de arquitectura aplicada. |

## Cómo se implementó

### Un `.env` por proyecto (Twelve-Factor, factor III)

Se barajaron tres caminos: un script que busca y reemplaza el nombre en cada proyecto
nuevo, un motor de plantillas con variables en las rutas, o sacar el nombre del código
por completo. Se eligió lo último: la configuración vive en el entorno (The Twelve-Factor
App, factor III, Adam Wiggins, 2011) con la convención dotenv (`.env` ignorado,
`.env.example` versionado). Los `.env.example` llevan los valores reales de fulbito, que
no son secretos, para que sirvan de ejemplo del próximo proyecto.

| Proyecto | Variables de identidad |
|---|---|
| backend | `COMPOSE_PROJECT_NAME=fulbito` |
| web | `COMPOSE_PROJECT_NAME=fulbito-web` |
| android | `APP_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `BACKEND_URL_RELEASE` |
| ios | `APP_BUNDLE_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`, `APP_STORE_URL` |

### Android: `namespace` separado de `applicationId`

Kotlin no puede tomar el `package` de una variable: cada archivo lo declara y vive en la
carpeta que le corresponde. Desde AGP 7 el `namespace` (el paquete del código) y el
`applicationId` (la identidad en la tienda) son valores distintos. El código se mudó una
sola vez al namespace fijo `app.base`, elegido por el desarrollador, y el
`applicationId` sale del `.env`, así la tienda sigue viendo `com.sebastianartaza.fulbito`.

- La mudanza se hizo con `git mv` (71 archivos de Kotlin, con `package` e `import`
  reescritos e imports reordenados), así git conserva la historia de cada archivo.
- `build.gradle.kts` tiene su propio lector de líneas `KEY=value`; `-PenvFile=<ruta>` lee
  otro archivo (lo usan los tests), y `-Pbackend.url` sigue pisando una URL.
- El nombre del launcher sale de `resValue("string", "app_name", ...)`, que en AGP 9
  necesita `buildFeatures { resValues = true }`.
- `rootProject.name` es `base` y no `app`: una raíz con el nombre de su módulo `:app`
  les da a los dos las mismas coordenadas en Gradle.
- El módulo `release-icons` lo genera `release.py` y no se edita a mano. Se barajó una
  edición mecánica única o correr el generador; el desarrollador eligió correr
  `python3 scripts/release.py 1.1.0` contra staging, que subió el contador de build de
  11 a 12 (solo tiene que crecer; lo último publicado es 7).
- Problema: después de la mudanza Hilt falló con "Could not find class file for
  com.sebastianartaza.fulbito.MainApplication". Eran salidas viejas del build: se
  resolvió con `./gradlew clean`.

### iOS: un `.xcconfig` generado desde el `.env`

Xcode no lee `.env` pero sí archivos `.xcconfig`. `tools/env-to-xcconfig.sh` escribe
`Config/Local.xcconfig` (antes se editaba a mano, ahora es generado) y escapa las `//`
de las URLs como `/$()/`, porque en un `.xcconfig` `//` abre un comentario. Corre como
`preGenCommand` de XcodeGen, así cada `xcodegen generate` lo refresca, y al principio de
`tools/run-tests.sh`. `App.xcconfig` lo incluye como obligatorio: si falta, el build se
corta en vez de compilar con un bundle id vacío. El script evita los arreglos asociativos
porque macOS trae Bash 3.2.

### Compose y Traefik: `COMPOSE_PROJECT_NAME`

Las dos compose usan `name: ${COMPOSE_PROJECT_NAME:?copy .env.example to .env}`. Se
barajó sacar la línea `name:` y dejar que Compose tome la variable solo, pero sin la
línea un `.env` incompleto hace que el proyecto se llame como la carpeta (`backend`) sin
avisar, y Compose nombra los volúmenes con ese nombre: la base aparecería vacía. Por eso
el valor de un deploy existente nunca cambia, y el servidor de staging recibió
`COMPOSE_PROJECT_NAME=fulbito` en su `.env` antes del deploy.

Web y backend tienen nombres distintos (`fulbito-web` y `fulbito`): con el mismo nombre
Compose los ve como un solo proyecto y el `--remove-orphans` de `tools/deploy.sh` bajaría
los contenedores del otro. Los routers del backend son `<nombre>-backend` y
`<nombre>-images`; el del web es el nombre del proyecto solo, así sigue siendo
`fulbito-web` y no `fulbito-web-web`.

### `check_identity.py` y el glosario del producto

`scripts/check_identity.py <carpeta>...` lee las variables de identidad de los cuatro
`.env.example` (y cada id también como ruta de paquete) y marca cada archivo versionado
que tenga uno como palabra completa, en cualquier mayúscula. Saltea los `.env.example`,
los archivos generados y los que no están versionados, y rechaza un valor que sea parte
de `app.base`. Es un check de cada proyecto y del workspace (`scripts`, `tests`,
`.claude`). Los tests nunca afirman el valor del producto: afirman que existe y tiene
buena forma, y los ejemplos usan nombres reservados (`example.test`, `example.com`, RFC
2606 y 6761).

`scripts/glossary.py` quedó con las palabras genéricas; las del fútbol pasaron a
`glossary.json` en la raíz, y una palabra en los dos lados es un error.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | La identidad de cada proyecto vive solo en su `.env`; `.env.example` lleva los valores de fulbito | Desarrollador, ADR 0013 |
| 2 | El código de Android vive bajo el namespace fijo `app.base` | Desarrollador, ADR 0013 |
| 3 | `rootProject.name = "base"` | Implementación (0034) |
| 4 | `release-icons` se regenera con `release.py` contra staging | Desarrollador (0034) |
| 5 | `Local.xcconfig` se genera por `preGenCommand` y se incluye como obligatorio | ADR 0013, 0035 |
| 6 | La línea `name:` de compose se queda con la variable obligatoria | Implementación (0033), ADR 0013 ajustado |
| 7 | El router del web es el nombre del proyecto, distinto del backend | Implementación (0036), ADR 0013 ajustado |
| 8 | Los tests afirman forma, nunca el valor del producto; chequeo por palabra completa | Cierre de la épica |
| 9 | Una épica nueva renumera las siguientes (la E05 corrió E05–E16 a E06–E17) | Desarrollador |

## Mapa

```mermaid
flowchart LR
    AE["android/.env"] --> G["build.gradle.kts"]
    G --> AID["applicationId, app_name, BACKEND_URL"]
    IE["ios/.env"] --> X["env-to-xcconfig.sh"]
    X --> L["Local.xcconfig"]
    L --> B["bundle id, nombre, BackendURL"]
    BE["backend/.env"] --> C["compose: proyecto, volúmenes, routers"]
    WE["web/.env"] --> CW["compose del web: proyecto y router"]
    EX[".env.example de los cuatro"] --> K["check_identity.py"]
    K -.->|sin nombre del producto| CODE["código versionado"]
```

## Cómo funciona

### Arrancar el build de Android

```mermaid
sequenceDiagram
    participant D as Desarrollador
    participant G as Gradle
    participant E as android/.env
    D->>G: ./gradlew assembleDebug
    G->>E: leer KEY=value
    alt falta el archivo, APP_ID o APP_DISPLAY_NAME
        G-->>D: copy .env.example to .env
    else completo
        G->>G: applicationId, app_name, BACKEND_URL
        G-->>D: APK con la identidad del producto
    end
```

### Generar el proyecto de iOS

```mermaid
sequenceDiagram
    participant D as Desarrollador
    participant X as xcodegen
    participant S as env-to-xcconfig.sh
    participant L as Local.xcconfig
    D->>X: xcodegen generate
    X->>S: preGenCommand
    S->>L: KEY = valor, con las barras escapadas
    X-->>D: App.xcodeproj con bundle id y nombre del .env
```

### El chequeo de identidad

```mermaid
sequenceDiagram
    participant H as Check del proyecto
    participant K as check_identity.py
    participant E as .env.example
    participant Git as git ls-files
    H->>K: check_identity.py .
    K->>E: valores de identidad
    K->>Git: archivos versionados
    K-->>H: archivo:línea: valor, o nada
```

## Backend

| Archivo | Qué hace |
|---|---|
| `.env.example` | Suma `COMPOSE_PROJECT_NAME=fulbito`, con la advertencia de que un deploy no lo cambia. |
| `docker-compose.yml` | Proyecto `${COMPOSE_PROJECT_NAME}` obligatorio; routers y servicios `<nombre>-backend` y `<nombre>-images`. |
| `compose.staging.yml` | Los resolvers de certificados con el nombre del proyecto. |
| `tools/deploy.sh` | El encabezado pide `COMPOSE_PROJECT_NAME` en el `.env` del servidor. |
| `app/modules/app_config/service.py` | El ejemplo del comentario de la regex con `example.com`. |

Sin migración.

## Android

| Archivo | Qué hace |
|---|---|
| `.env.example` (nuevo) | Nuevo: los valores de este producto (`APP_ID`, `APP_DISPLAY_NAME`, URLs del backend) como ejemplo. |
| `.gitignore` | Ignora `.env`. |
| `README.md` | Cómo copiar y completar `.env`; `local.properties` queda solo con `sdk.dir`. |
| `app/build.gradle.kts` | Lee `.env` (o `-PenvFile`), corta sin `APP_ID`/`APP_DISPLAY_NAME`; `applicationId`, `app_name` por `resValue`, URLs; namespace y paquete de Apollo `app.base`. |
| `app/src/main/java/app/base/AppShell.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/MainActivity.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/MainApplication.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/core/network/ApolloClient.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/core/network/NetworkModule.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/core/network/VersionGate.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/core/preferences/DevicePreferences.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/accounts/SignInScreen.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/AppConfigNavigation.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/AppIconSwitcher.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/LanguageSource.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/LanguageViewModel.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/OnForeground.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/PackageManagerLauncherAliases.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/SeasonalThemeSource.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/TextsSource.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/TextsViewModel.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/ThemeViewModel.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/UpdateScreen.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/WorkManagerIconReturn.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/ApolloActiveThemeRepository.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/ApolloLanguagesRepository.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/ApolloTextsRepository.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/AppConfigModule.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/DataStoreLanguageChoice.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/DataStoreLanguagesCache.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/DataStoreTextsCache.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/appconfig/data/DataStoreThemeCache.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/health/ConnectionViewModel.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/health/HealthNavigation.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/health/HealthRepository.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/health/data/ApolloHealthRepository.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/features/health/data/HealthModule.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/Button.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/ComingSoon.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/DateTimeDialogs.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/DateTimePicker.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/DateTimePickerPreviews.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/DateTimeValue.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/HomeBackground.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/LanguagePicker.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/Message.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/MessageTone.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/Navigation.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/NavigationItem.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/text/RichText.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/text/TextLayer.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/text/generated/Texts.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/theme/AppTheme.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/theme/SeasonalTheme.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/theme/ThemePreviews.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/java/app/base/ui/theme/generated/Tokens.kt` (movido) | Mismo código, paquete `app.base`. |
| `app/src/main/res/values/strings.xml` | Sin `app_name`: el nombre visible sale de `.env`. |
| `detekt-rules/src/main/kotlin/app/base/detekt/LocalRuleSetProvider.kt` (movido) | Mismo código, paquete `app.base`. |
| `detekt-rules/src/main/kotlin/app/base/detekt/NoFunctionBodyComments.kt` (movido) | Mismo código, paquete `app.base`. |
| `detekt-rules/src/main/kotlin/app/base/detekt/NoLiteralDesignValues.kt` (movido) | Mismo código, paquete `app.base`. |
| `detekt-rules/src/main/kotlin/app/base/detekt/NoLiteralText.kt` (movido) | Mismo código, paquete `app.base`. |
| `detekt-rules/src/main/resources/META-INF/services/io.gitlab.arturbosch.detekt.api.RuleSetProvider` | Nombra el proveedor de reglas en `app.base.detekt`. |
| `release-icons/build.gradle.kts` | Namespace `app.base.releaseicons`. |
| `release-icons/src/main/AndroidManifest.xml` | Generado por `release.py`: alias `app.base.ReleaseIcon<id>` sobre `app.base.MainActivity`. |
| `release-icons/src/main/java/app/base/releaseicons/ReleaseIcons.kt` (movido) | Generado por `release.py` en el paquete nuevo. |
| `settings.gradle.kts` | `rootProject.name = "base"`. |

## iOS

| Archivo | Qué hace |
|---|---|
| `.env.example` (nuevo) | Los valores de este producto como ejemplo, con `APP_STORE_URL` vacía. |
| `.gitignore` | Ignora `.env`. |
| `Config/App.xcconfig` | Declara las variables vacías e incluye `Local.xcconfig` como obligatorio. |
| `Config/Local.example.xcconfig` (borrado) | Lo reemplaza `.env.example`. |
| `README.md` | Cómo completar `.env` y cuándo correr `xcodegen generate`. |
| `project.yml` | `preGenCommand`, bundle ids y nombre visible desde variables; contador de build 12. |
| `tools/env-to-xcconfig.sh` (nuevo) | Escribe `Config/Local.xcconfig` desde `.env`, escapando las URLs; se corta si falta identidad. |
| `tools/run-tests.sh` | Corre el script antes de los tests. |

## Web

| Archivo | Qué hace |
|---|---|
| `.env.example` | Suma `COMPOSE_PROJECT_NAME=fulbito-web`, distinto del backend. |
| `README.md` | Sin nombre del producto; explica `COMPOSE_PROJECT_NAME`. |
| `docker-compose.yml` | Proyecto obligatorio desde `.env`; router y servicio con el nombre del proyecto. |
| `src/backoffice/rich-text-editor.tsx` | El ejemplo del comentario de la regex con `example.com`. |

## Tests

| Archivo | Qué prueba |
|---|---|
| `backend/tests/test_identity_from_env.py` (nuevo) | 0033, AC-1 a AC-3: proyecto, routers y certificados desde `COMPOSE_PROJECT_NAME`; sin la variable compose se corta; el ejemplo tiene un nombre válido. |
| `backend/tests/test_backoffice_settings.py` | Host de ejemplo `api.example.test`. |
| `backend/tests/test_first_text_key.py` | Links de ejemplo con `example.com`. |
| `backend/tests/test_images_module.py` | Hosts de ejemplo y `COMPOSE_PROJECT_NAME=example` en la compose. |
| `backend/tests/test_staging_compose.py` | Router `example-backend` con `COMPOSE_PROJECT_NAME=example`. |
| `android/app/src/test/java/app/base/AndroidSkeletonTest.kt` (movido) | Paquete de ejemplo `com.example.app` en el link a la tienda. |
| `android/app/src/test/java/app/base/AppIconsPerReleaseTest.kt` (movido) | Separa el namespace (alias) del paquete instalado (`BuildConfig.APPLICATION_ID`). |
| `android/app/src/test/java/app/base/AppTextsAsKeysTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/AppsChooseAnyLanguageTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/CloseE04LanguagesTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/CloseE04Test.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/ComponentCatalogueTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/DateTimePickerTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/FirstTextKeyTest.kt` (movido) | Link de ejemplo con `example.com`. |
| `android/app/src/test/java/app/base/IdentityFromEnvTest.kt` (nuevo) | 0034, AC-1 a AC-4: `applicationId`, nombre y URL desde `.env`; todo el Kotlin bajo `app.base`. |
| `android/app/src/test/java/app/base/SeasonalThemesTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/ThemeDecorationsTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/java/app/base/ThemeEditorTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/app/src/test/resources/architecture/allowed/features/groups/ui/GroupsScreen.kt` | Fixture de arquitectura con el paquete `app.base`. |
| `android/app/src/test/resources/architecture/violations/Shell.kt` | Fixture de arquitectura con el paquete `app.base`. |
| `android/app/src/test/resources/architecture/violations/features/feed/data/FeedClient.kt` | Fixture de arquitectura con el paquete `app.base`. |
| `android/app/src/test/resources/architecture/violations/features/groups/ui/GroupsScreen.kt` | Fixture de arquitectura con el paquete `app.base`. |
| `android/app/src/test/resources/architecture/violations/ui/Banner.kt` | Fixture de arquitectura con el paquete `app.base`. |
| `android/detekt-rules/src/test/kotlin/app/base/detekt/LocalRulesTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `android/detekt-rules/src/test/kotlin/app/base/detekt/NoLiteralTextTest.kt` (movido) | Mismo test, paquete `app.base`. |
| `ios/Packages/Tests/SkeletonTests/FirstTextKeyTests.swift` | Link de ejemplo con `example.com`. |
| `ios/UITests/AppTextsUITests.swift` | Arranca con `-language <>` para que un idioma guardado en el simulador no pise el inglés (cierre, F-1). |
| `web/e2e/backoffice-access.spec.ts` | Host de ejemplo `api.example.test`. |
| `web/e2e/backoffice-images.spec.ts` | Host de imágenes `img.example.test`. |
| `web/e2e/backoffice-settings.spec.ts` | Host de ejemplo `api.example.test`. |
| `web/tests/backoffice-images.test.tsx` | Hosts de ejemplo. |
| `web/tests/backoffice-settings.test.tsx` | Host de ejemplo. |
| `web/tests/first-text-key.test.tsx` | Host y link de ejemplo. |
| `web/tests/seasonal-themes.test.tsx` | Host de ejemplo. |
| `web/tests/theme-decorations.test.tsx` | Host de ejemplo. |
| `web/tests/theme-editor.test.tsx` | Host de ejemplo. |

Los tests del workspace (`tests/test_identity_tooling.py`, `tests/test_android_identity.py`,
`tests/test_ios_identity.py`, `tests/test_web_identity.py`) viven en el repositorio de
documentos: prueban `check_identity.py`, el glosario, el corte de Gradle sin `.env`, los
scripts bajo `app/base`, el script de iOS y las build settings, y la compose del web.

## Cierre de la épica

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| F-1: dos tests de UI de iOS en inglés fallaban (también antes de la épica) porque el simulador guardaba `es-AR` elegido en Perfil | regresión | El test arranca con `-language <>`; la app no cambió y la preferencia del simulador quedó igual. |
| F-2: tests que afirmaban los valores de fulbito, con una marca `identity-ok` | refactor | Afirman forma (id inverso, nombre no vacío); el glosario se prueba con uno inventado; la marca se fue. |
| F-3: la ruta vieja del paquete escrita en `check_identity.py` | refactor | Borrada: cada id ya cuenta como ruta de paquete. |
| F-4: el workspace no se chequeaba y quedaba un literal | refactor | Check `identity` sobre `scripts tests .claude`; literal a `example.com`. |
| F-5: la búsqueda por subcadena chocaría con nombres cortos | refactor | Palabra completa; un valor dentro de `app.base` se rechaza. |
| F-6: el test de Android leía el `.env` distinto que Gradle | refactor | Saca las comillas igual que `envOf`. |
| F-7: los checks de Android exigían `local.properties` | refactor | Exigen `.env`. |

## Prueba manual

- El desarrollador agregó `COMPOSE_PROJECT_NAME=fulbito` al `.env` de staging y
  desplegó `v0.5.5`: `/health` responde `{"status": "ok"}` y el backoffice en Vercel
  anda igual.
- `docker compose config` local resolvió los mismos nombres de antes (`fulbito`,
  `fulbito-backend`, `fulbito-images`, `fulbito-web`) y los mismos volúmenes.

## Pendiente para lo que viene

- Crear `~/trabajo/base-framework/` desde `v0.5.5` con la identidad neutra, para la
  próxima app.
- `android/local.properties` todavía tiene las dos líneas de URL viejas: se pueden
  borrar.
- `APP_STORE_URL` se completa cuando la app exista en la App Store.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica. | — |
