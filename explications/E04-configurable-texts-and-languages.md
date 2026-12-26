# E04 - Textos configurables e idiomas: cómo se construyó la épica

Épica: [`epics/E04-configurable-texts-and-languages.md`](../epics/E04-configurable-texts-and-languages.md)
(versión `v0.4`, ADR 0011). Proyectos: **backend, android, ios y web**. Fecha:
2026-12-09.
Alcance: `git diff v0.3.10 v0.4.9` (274 archivos: 63 de android, 60 de ios, 92 de web, 12 de backend y 47 de tests).

## Qué resuelve

La app anterior tenía los textos fijos en castellano, y cambiarlos costaba demasiado.
En esta épica cada texto que muestran las apps pasa a ser una **clave** con su valor en
`es-AR` y en `en`. Desde el backoffice se puede cambiar cualquier texto, se pueden
crear idiomas nuevos y traducirlos, y cada usuario elige el idioma de su app.

| Caso | Qué pasa |
|---|---|
| Un operador cambia "Próximamente" en el catálogo | Edita el texto en la parte Textos de la entrada `ComingSoon`, guarda, y las tres apps lo muestran al volver a primer plano. |
| Alguien abre la app con el teléfono en portugués de Portugal | Si `pt-BR` está activo, la app arranca en `pt-BR` (mismo idioma base). Si no, en `en`. |
| Un usuario prefiere otro idioma que el del sistema | Lo elige en Perfil. La elección queda en el dispositivo, y "Idioma del sistema" la borra. |
| Se crea `pt-BR` con respaldo `es-AR` | Queda en Borrador: se traduce sin que las apps lo ofrezcan. Las claves sin traducir muestran el texto en `es-AR`. |
| Se activa `pt-BR` | Aparece en el selector de Perfil de las tres apps. |
| Se desactiva un idioma que alguien eligió | Esa app muestra el respaldo, y el campo vuelve a decir "Idioma del sistema". |
| Un traductor quiere ver todo lo que falta | La vista del traductor lista todas las claves de un idioma junto al idioma de referencia, con filtro "Solo sin traducir". |

## Recorrido

| Tag | Ticket | En una línea |
|---|---|---|
| `v0.4.1` | [`requirements/0024-first-text-key.md`](../requirements/0024-first-text-key.md) | Bala trazadora: "Próximamente" es la primera clave, rica, con variables, editable en el catálogo y vista en los tres clientes. |
| `v0.4.2` | [`requirements/0025-app-texts-as-keys.md`](../requirements/0025-app-texts-as-keys.md) | Todos los textos de las apps como claves, y una regla de lint por cliente contra textos fijos. |
| `v0.4.3` | [`requirements/0026-choose-app-language.md`](../requirements/0026-choose-app-language.md) | El usuario elige el idioma: ajuste por app en Android e iOS, selector en Perfil en la web. |
| `v0.4.4` | [`requirements/0027-close-e04.md`](../requirements/0027-close-e04.md) | Primer cierre: suite completa, revisión y sus arreglos. |
| `v0.4.5` | [`requirements/0028-languages-from-the-backoffice.md`](../requirements/0028-languages-from-the-backoffice.md) | Sección Idiomas: crear idiomas de una lista cerrada, con respaldo y estado. |
| `v0.4.6` | [`requirements/0029-texts-part-per-language.md`](../requirements/0029-texts-part-per-language.md) | La parte Textos tiene una pestaña por idioma, con marca "Sin traducir". |
| `v0.4.7` | [`requirements/0030-apps-choose-any-language.md`](../requirements/0030-apps-choose-any-language.md) | Las apps siguen el idioma del sistema y ofrecen en Perfil cualquier idioma activo. |
| `v0.4.8` | [`requirements/0031-translator-view.md`](../requirements/0031-translator-view.md) | Vista del traductor: todas las claves de un idioma en un lugar. |
| `v0.4.9` | [`requirements/0032-close-e04-languages.md`](../requirements/0032-close-e04-languages.md) | Segundo cierre: Idiomas como `DataList`, arranque en el idioma elegido, borradores protegidos. |

## Cómo se implementó

### El contrato de claves

Igual que los colores salen de `design-tokens/`, los textos salen de un solo archivo,
`texts/base.json`. Cada clave tiene:

- su tipo: `plain` para pestañas, botones y títulos, o `rich` para textos con negrita,
  cursiva o enlace;
- sus variables, con tipo (`{screen}`, `{app.version}`);
- dónde se edita (`catalogue:ComingSoon` o, más adelante, `feature:<sección>`);
- sus valores en `es-AR` y `en`.

`scripts/sync_contracts.py` genera desde ese archivo un accesor por cliente. Hay
`Texts.kt` en Android, `Texts.swift` en iOS y `texts.ts` en la web, y en el backend
`generated_texts.py` más `text_contract.json`. El accesor es una función por clave
(`Texts.comingSoonBody(screen)`): una clave mal escrita o una variable que falta no
compila. El generador de TypeScript generaba las claves sin variables con un argumento
obligatorio (error TS2554). Se arregló generando `name: (): TextCall => ...`.

**Formato de los textos.** Se barajaron HTML, Markdown y el documento JSON de TipTap.
Se eligió TipTap porque el backoffice ya usaba el editor de iTuc
(`RichTextEditor`, TipTap 3.31.4). Así el editor guarda directamente lo que las apps
dibujan. Las variables son nodos del documento: el editor solo ofrece las permitidas
para esa clave, y no hay que parsear `{...}` en el texto. Un texto `plain` es el mismo
documento con un solo párrafo y sin marcas. El editor lo muestra sin barra de formato,
y el contrato lo valida en `scripts/texts.py` y en el backend (`text_problems`). Cada
cliente dibuja el documento de forma nativa:

- Android, con `AnnotatedString` y `LinkAnnotation`;
- iOS, con `AttributedString`;
- la web, con `RichText`.

**Qué muestra `{app.version}`.** Se barajaron la versión de tienda, una variable
nueva en Vercel y el número de build. El desarrollador eligió el **número de build**,
porque es el mismo valor que usa la compuerta de versión mínima y no pide
configuración nueva. Es el `versionCode` en Android, `CURRENT_PROJECT_VERSION` en iOS
y `BUILD_NUMBER` en la web.

**Regla de lint contra textos fijos**, una por cliente: ESLint
(`tools/no-literal-text.mjs`), detekt (`NoLiteralText.kt`) y `LintRules` en iOS
(`NoLiteralText.swift`). Aceptan los ejemplos del catálogo y los textos sin letras. En
Android, detekt siguió marcando un aviso ya resuelto porque el daemon de Gradle tenía
cargada la regla vieja; se arregló con `./gradlew --stop`.

### Overrides en tiempo de ejecución

Un texto cambiado no tiene tabla propia. Es un setting de `app_config` con la clave
`text:<clave>:<idioma>`, así hereda lo que ya tenían los settings: caché, historial en
`app_setting_changes`, el evento `app_config.settings_changed` y la versión de textos.
Las apps preguntan `texts(language)` y reciben solo los overrides. El resto viene en
el accesor generado, así que la app funciona sin red.

- **Android**: `TextsViewModel` usa inyección asistida de Hilt
  (`@HiltViewModel(assistedFactory = ...)`) para recibir el idioma. Muestra primero lo
  que tiene en caché (`DataStoreTextsCache`), pregunta al backend y vuelve a preguntar
  al volver a primer plano. El escalar `JSON` de Apollo Kotlin llega como `Map` y se
  guarda como texto.
- **iOS**: lo mismo, con `UserDefaultsTextsCache`, y pregunta cuando `scenePhase` pasa
  a `.active`. Apollo iOS genera el escalar `JSON` como `typealias JSON = String` en un
  archivo pensado para editarse a mano. Con permiso del desarrollador se reemplazó por
  un struct (`API/Generated/Schema/CustomScalars/JSON.swift`).
- **Web**: el layout raíz decide el idioma en el servidor y pide los textos con
  `"use cache"`, igual que el tema. Leer `Accept-Language` con `headers()` bloquea el
  prerender con `cacheComponents`, así que el layout declara `instant = false`. El
  índice `@/core/texts` importa `next/headers`, así que solo lo usa el layout; los
  componentes cliente importan directo `TextLayer.tsx` y `resolve.ts`. Si no, el build
  falla.

### Dónde se edita un texto

Un texto de la interfaz se edita en la entrada del catálogo del componente que lo
muestra, en la parte **Textos** (`TextsPart.tsx`). Tiene una pestaña por idioma, y
Guardar y Restablecer por texto. Mientras se edita, el frame del catálogo recibe el
borrador por `postMessage` (`{type: "texts"}`) y lo dibuja. Cuando un idioma creado no
tiene traducción, su pestaña lleva un punto "Sin traducir" y el editor queda vacío con
el texto del respaldo de fondo. No se usó la extensión `Placeholder` de TipTap, porque
no está instalada: el editor recibe `aria-placeholder` y un párrafo detrás mientras
`editor.isEmpty`.

La **vista del traductor** (`TranslatorView.tsx`, ruta `languages/[tag]`) muestra todas
las claves de un idioma en un solo query admin, `languageTexts(language)`. Cada clave
va junto a su referencia:

- para un idioma creado, la referencia es su respaldo;
- para `es-AR` y `en`, es el otro idioma incluido.

La vista reusa el mismo `LanguageEditor`, así guardar y restablecer funcionan igual en
los dos lugares. Se descartó `DataList` porque cada clave lleva un editor completo. La
búsqueda y el filtro se resuelven en el cliente (el contrato tiene pocas decenas de
claves) y quedan en la URL (`q`, `sin-traducir=1`).

### Idiomas creados desde el backoffice

Al probar los tres primeros tickets, el desarrollador pidió sumar a esta épica lo que
estaba en "Más idiomas" (E17). E04 se reabrió con los tickets 0028 a 0032.

- **Dónde se guardan**: se barajaron una tabla nueva y los settings de `app_config`.
  Se eligieron los settings (`language:<tag>` con `fallback` y `status`), que heredan
  caché, historial y evento sin migración.
- **Lista cerrada** (`LANGUAGE_CHOICES`): 12 idiomas de escritura latina, de izquierda
  a derecha, cada uno con su nombre en su propio idioma (`Português (Brasil)`), según
  la práctica de W3C Internationalization.
- **Estados**: `draft`, `active` e `inactive`, y un idioma nunca se borra. Solo los
  activos se ofrecen a las apps. Un idioma inactivo sigue respondiendo `texts(tag)`,
  para quien lo tenía elegido.
- **Respaldo**: cada idioma creado elige `es-AR` o `en`. La resolución de un texto es
  override propio → valor incluido propio → override del respaldo → valor del respaldo.
- **Lista**: la sección Idiomas es un `DataList` sobre `languageList(query)`, paginado
  en memoria con `LANGUAGE_COLUMNS` como el resto de las listas del backoffice. Como
  una acción de `DataList` no se puede mostrar deshabilitada, "Nuevo idioma" se oculta
  cuando ya están todos creados, y queda el aviso.

### El idioma de la app

El idioma por defecto se elige así entre los idiomas del dispositivo o del navegador:

1. la etiqueta exacta;
2. si no hay, el mismo idioma base (`pt-PT` da `pt-BR`);
3. si tampoco hay, `en`.

Es el *lookup* de RFC 4647 con un paso de idioma base (`matchLanguage`, `languageOf`).

- **Primera versión (0026)**: en Android e iOS se usó el ajuste de idioma por app del
  sistema (`locales_config.xml`, `CFBundleLocalizations`). En la web, un selector en
  Perfil guarda la cookie `language` con una server action. Se barajó ponerlo en la
  barra de navegación, pero cambiaba todas las capturas del shell, y Perfil es donde va
  a vivir la preferencia de la cuenta.
- **Con idiomas creados (0030)**: el sistema operativo no conoce `pt-BR` si la app no
  lo declara, así que las tres apps tienen su `LanguagePicker` en Perfil. Ofrece
  "Idioma del sistema" más los idiomas que responde `languages`. La elección queda en
  DataStore en Android, en `UserDefaults` en iOS y en la cookie en la web.
- **Pedido de textos de un idioma creado**: en Android e iOS, el query `Texts` pide
  `fallback` y `fallbackOverrides` solo para un idioma creado
  (`@include(if: $created)`). Así las respuestas de `es-AR` y `en` no cambian de forma,
  y las pruebas viejas que las simulan siguen valiendo.
- **Arranque (0032)**: cada app guarda la última lista de idiomas ofrecidos
  (`DataStoreLanguagesCache`, `UserDefaultsLanguagesCache`) y arranca desde ella. Sin
  eso, un usuario con `pt-BR` elegido veía primero el idioma del sistema hasta que
  respondía el backend.

Los nombres de idioma se muestran en su propio idioma: la clave `language.name` se
resuelve en el idioma de cada opción.

### La tipografía

Inter no traía Latin Extended-A (ő, ł, č…), que necesitan varios idiomas de la lista.
Se rearmó desde el release Inter 4.1 con fonttools:

```bash
fonttools varLib.instancer Inter.ttf opsz=14 -o instanced.ttf
pyftsubset instanced.ttf --unicodes=<caracteres viejos>,U+00A0-00FF,U+0100-017F
```

Después se copiaron de la fuente vieja los nombres de familia (IDs 0, 1, 3, 4, 6, 13 y
14), las métricas de Windows, `gasp` y `prep`. El primer intento copió la tabla `name`
entera y rompió las instancias de peso en iOS: los títulos salían sin negrita. Con la
versión final, todas las capturas viejas coinciden.

`scripts/fonts.py` lee la tabla `cmap` (formatos 4 y 12) sin dependencias, y
`sync_contracts.py` falla si un texto usa un carácter que alguna fuente no trae. Quedan
afuera el guion suave y `ŉ`, que Unicode desaconseja.

## Decisiones

| # | Decisión | De dónde |
|---|---|---|
| 1 | Un contrato de claves en `texts/`, generado a los tres clientes y al backend | ADR 0011 |
| 2 | Textos como documento TipTap, dibujados nativos, con solo negrita, cursiva y enlace | ADR 0011 |
| 3 | `plain` es el mismo documento con un párrafo y sin marcas | Implementación |
| 4 | `{app.version}` es el número de build | Desarrollador |
| 5 | Overrides como settings `text:<clave>:<idioma>` de `app_config` | Requerimiento 0024 |
| 6 | Un texto se edita en la entrada del catálogo de su componente | ADR 0011, ADR 0008 |
| 7 | Regla de lint contra textos fijos en los tres clientes | Requerimiento 0025 |
| 8 | Idiomas como settings `language:<tag>`, lista cerrada, nunca borrados | Requerimiento 0028 |
| 9 | Un respaldo `es-AR` o `en` por idioma creado | ADR 0011 |
| 10 | Nombres de idioma en su propio idioma | Desarrollador (W3C Internationalization) |
| 11 | Coincidencia por etiqueta, después idioma base, después `en` | Requerimiento 0030 (RFC 4647) |
| 12 | Selector de idioma en Perfil de las tres apps; la elección queda en el dispositivo | Desarrollador |
| 13 | Inter rearmada con Latin Extended-A y chequeo de cobertura | Requerimiento 0030 |
| 14 | `@include(if: $created)` en el query de textos | Implementación |
| 15 | Idiomas como `DataList`; "Nuevo idioma" oculto cuando no hay más | Cierre de la épica |
| 16 | Las apps guardan la última lista de idiomas para arrancar en el elegido | Cierre de la épica |
| 17 | Toda la épica en tanda: el desarrollador prueba al final | Desarrollador |

## Mapa

```mermaid
flowchart LR
    C[texts/base.json] --> G[sync_contracts.py]
    G --> KA[Texts.kt]
    G --> KI[Texts.swift]
    G --> KW[texts.ts]
    G --> KB[generated_texts.py]
    BO[Backoffice Textos e Idiomas] --> ADM[admin GraphQL]
    ADM --> S[app_config service]
    S --> DB[(app_settings)]
    S --> API[texts y languages]
    API --> A[Android TextLayer]
    API --> I[iOS TextLayer]
    API --> W[Web TextLayer]
    KA --> A
    KI --> I
    KW --> W
```

## Cómo funciona

### Arranque de una app

```mermaid
sequenceDiagram
    participant U as Usuario
    participant A as App
    participant D as Dispositivo
    participant B as Backend
    U->>A: abre la app
    A->>D: lee elección, idiomas y textos guardados
    A->>A: elige idioma (elegido, sistema o en)
    A->>U: dibuja con lo guardado
    A->>B: languages
    B-->>A: idiomas activos
    A->>D: guarda la lista
    A->>B: texts(idioma)
    B-->>A: overrides y respaldo
    A->>D: guarda los textos
    A->>U: vuelve a dibujar
```

### Un operador traduce un texto

```mermaid
sequenceDiagram
    participant O as Operador
    participant W as Backoffice
    participant B as Backend
    participant A as App
    O->>W: abre Textos o la vista del traductor
    W->>B: catalogueTexts o languageTexts
    O->>W: escribe y guarda
    W->>B: saveText
    B->>B: setting text:clave:idioma y versión de textos
    A->>B: texts(idioma) al volver a primer plano
    B-->>A: el override nuevo
```

## Backend

| Archivo | Qué hace |
|---|---|
| `admin_schema.graphql` | Esquema admin exportado (generado). |
| `schema.graphql` | Esquema de clientes exportado (generado). |
| `app/api/admin_schema.py` | Suma las consultas y mutaciones de textos e idiomas al esquema admin. |
| `app/core/backoffice_permissions.py` | Permiso nuevo `TEXTS`. |
| `app/core/errors.py` | Código `BAD_LANGUAGE` para un idioma que no se ofrece. |
| `app/modules/app_config/admin_api.py` | `catalogueTexts`, `saveText`, `languages`, `languageList`, `languageChoices`, `addLanguage`, `editLanguage`, `languageTexts`. |
| `app/modules/app_config/api.py` | Queries de clientes `texts(language)` y `languages`. |
| `app/modules/app_config/generated_texts.py` (nuevo) | Contrato de claves para el backend (generado). |
| `app/modules/app_config/schemas.py` | Tipos de textos, idiomas, `LANGUAGE_CHOICES` y `LANGUAGE_COLUMNS`. |
| `app/modules/app_config/service.py` | Validar y guardar textos, crear y editar idiomas, resolver respaldo y referencia, listar idiomas. |
| `app/modules/app_config/text_contract.json` (nuevo) | Copia del contrato de textos que lee el backend (generado). |
| `app/modules/app_config/token_contract.json` | Tokens del `LanguagePicker` (generado). |

Sin migración: textos e idiomas son settings de `app_config`.

## Android

| Archivo | Qué hace |
|---|---|
| `app/src/main/AndroidManifest.xml` | Declara `locales_config` para el idioma por app. |
| `app/src/main/graphql/features/appconfig/Languages.graphql` (nuevo) | Query de idiomas ofrecidos. |
| `app/src/main/graphql/features/appconfig/Texts.graphql` (nuevo) | Query de overrides, con el respaldo solo para un idioma creado. |
| `app/src/main/graphql/schema.graphql` | Esquema sincronizado (generado). |
| `app/src/main/java/com/sebastianartaza/fulbito/AppShell.kt` | Textos por clave, enlaces internos, Perfil con el selector. |
| `app/src/main/java/com/sebastianartaza/fulbito/MainActivity.kt` | Envuelve la app en `AppTextLayer`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/accounts/SignInScreen.kt` | Textos por clave. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/AppConfigNavigation.kt` | `AppTextLayer`: une idioma, textos y selector. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/LanguageSource.kt` (nuevo) | Puertos `LanguagesRepository`, `LanguageChoice` y `LanguagesCache`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/LanguageViewModel.kt` (nuevo) | Idiomas ofrecidos, elección y decisión del idioma. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/TextsSource.kt` (nuevo) | Puertos `TextsRepository` y `TextsCache`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/TextsViewModel.kt` (nuevo) | Overrides: caché, servidor y de nuevo en primer plano. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/UpdateScreen.kt` | Textos por clave. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/ApolloLanguagesRepository.kt` (nuevo) | Idiomas por Apollo. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/ApolloTextsRepository.kt` (nuevo) | Overrides por Apollo. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/AppConfigModule.kt` (nuevo) | Módulo Hilt de `appconfig` (era `ThemeModule`). |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/DataStoreLanguageChoice.kt` (nuevo) | Guarda la elección de idioma. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/DataStoreLanguagesCache.kt` (nuevo) | Guarda la última lista de idiomas. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/DataStoreTextsCache.kt` (nuevo) | Guarda los últimos overrides. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/appconfig/data/ThemeModule.kt` (borrado) | Pasó a `AppConfigModule.kt`. |
| `app/src/main/java/com/sebastianartaza/fulbito/features/health/HealthNavigation.kt` | Textos por clave. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/ComingSoon.kt` | "Próximamente" como texto rico con variables. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimeDialogs.kt` | Botones por clave, en el idioma de la app. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimePicker.kt` | Placeholder por clave. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/DateTimeValue.kt` | Formato de fecha en el idioma de la app. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/LanguagePicker.kt` (nuevo) | Selector de idioma de Perfil, con nombre accesible. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/text/RichText.kt` (nuevo) | Documento TipTap a `AnnotatedString`. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/text/TextLayer.kt` (nuevo) | Capa de textos, resolución con respaldo y `matchLanguage`. |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/text/generated/Texts.kt` (nuevo) | Accesor de claves (generado). |
| `app/src/main/java/com/sebastianartaza/fulbito/ui/theme/generated/Tokens.kt` | Tokens del selector (generado). |
| `app/src/main/res/font/inter.ttf` | Inter con Latin Extended-A. |
| `app/src/main/res/xml/locales_config.xml` (nuevo) | Idiomas incluidos para el ajuste por app. |
| `config/detekt/detekt.yml` | Activa `NoLiteralText` y excluye los generados. |
| `detekt-rules/src/main/kotlin/com/sebastianartaza/fulbito/detekt/LocalRuleSetProvider.kt` | Registra la regla nueva. |
| `detekt-rules/src/main/kotlin/com/sebastianartaza/fulbito/detekt/NoLiteralText.kt` (nuevo) | Regla contra textos fijos en la interfaz. |

## iOS

| Archivo | Qué hace |
|---|---|
| `.swiftlint.yml` | Excluye el accesor generado. |
| `App/MainApp.swift` | Une idioma, textos y selector en la raíz. |
| `LintRules/Sources/LintRules/NoLiteralText.swift` (nuevo) | Regla contra textos fijos en la interfaz. |
| `LintRules/Sources/lint-rules/main.swift` | Corre la regla nueva. |
| `Packages/API/Generated/Operations/Queries/ActiveThemeQuery.graphql.swift` | Regenerado (generado). |
| `Packages/API/Generated/Operations/Queries/LanguagesQuery.graphql.swift` (nuevo) | Query de idiomas (generado). |
| `Packages/API/Generated/Operations/Queries/TextsQuery.graphql.swift` (nuevo) | Query de textos (generado). |
| `Packages/API/Generated/Schema/CustomScalars/JSON.swift` (nuevo) | Escalar `JSON` como struct con el documento en texto. |
| `Packages/API/Generated/Schema/Objects/Language.graphql.swift` (nuevo) | Tipo generado. |
| `Packages/API/Generated/Schema/Objects/TextOverride.graphql.swift` (nuevo) | Tipo generado. |
| `Packages/API/Generated/Schema/Objects/Texts.graphql.swift` (nuevo) | Tipo generado. |
| `Packages/API/Generated/Schema/SchemaMetadata.graphql.swift` | Metadatos del esquema (generado). |
| `Packages/Catalogue/Catalogue.swift` | Entradas `RichText` y `LanguagePicker`. |
| `Packages/FeaturesAccounts/SignInScreen.swift` | Textos por clave. |
| `Packages/FeaturesAppConfig/Data/ApolloLanguagesRepository.swift` (nuevo) | Idiomas por Apollo. |
| `Packages/FeaturesAppConfig/Data/ApolloTextsRepository.swift` (nuevo) | Overrides por Apollo. |
| `Packages/FeaturesAppConfig/Data/UserDefaultsLanguageChoice.swift` (nuevo) | Guarda la elección de idioma. |
| `Packages/FeaturesAppConfig/Data/UserDefaultsLanguagesCache.swift` (nuevo) | Guarda la última lista de idiomas. |
| `Packages/FeaturesAppConfig/Data/UserDefaultsTextsCache.swift` (nuevo) | Guarda los últimos overrides. |
| `Packages/FeaturesAppConfig/LanguageViewModel.swift` (nuevo) | Idiomas ofrecidos, elección y decisión del idioma. |
| `Packages/FeaturesAppConfig/Operations/Languages.graphql` (nuevo) | Query de idiomas. |
| `Packages/FeaturesAppConfig/Operations/Texts.graphql` (nuevo) | Query de overrides, con el respaldo solo para un idioma creado. |
| `Packages/FeaturesAppConfig/TextsSource.swift` (nuevo) | Protocolos de textos, idiomas, elección y caché. |
| `Packages/FeaturesAppConfig/TextsViewModel.swift` (nuevo) | Overrides: caché, servidor y de nuevo al activarse. |
| `Packages/FeaturesAppConfig/UpdateScreen.swift` | Textos por clave. |
| `Packages/FeaturesHealth/ConnectionError.swift` | Textos por clave. |
| `Packages/Shell/AppShell.swift` | Textos por clave, enlaces internos, Perfil con el selector. |
| `Packages/UI/ComingSoon.swift` | "Próximamente" como texto rico con variables. |
| `Packages/UI/DateTimePicker.swift` | Placeholder y botones por clave. |
| `Packages/UI/DateTimeValue.swift` | Formato de fecha en el idioma de la app. |
| `Packages/UI/LanguagePicker.swift` (nuevo) | Selector de idioma de Perfil. |
| `Packages/UI/Resources/Inter.ttf` | Inter con Latin Extended-A. |
| `Packages/UI/Text/Generated/Texts.swift` (nuevo) | Accesor de claves (generado). |
| `Packages/UI/Text/RichText.swift` (nuevo) | Documento TipTap a `AttributedString`. |
| `Packages/UI/Text/TextLayer.swift` (nuevo) | Capa de textos, resolución con respaldo y `matchLanguage`. |
| `Packages/UI/Theme/Generated/Tokens.swift` | Tokens del selector (generado). |
| `graphql/schema.graphql` | Esquema sincronizado (generado). |
| `project.yml` | `CFBundleLocalizations` con los idiomas incluidos. |

## Web

| Archivo | Qué hace |
|---|---|
| `codegen.ts` | Escalar `JSON` de los textos. |
| `eslint.config.mjs` | Activa `no-literal-text`. |
| `package.json` | TipTap 3.31.4. |
| `playwright.config.ts` | Navegador en `es-AR`. |
| `pnpm-lock.yaml` | Lock de dependencias (generado). |
| `src/app/(shell)/feed/page.tsx` | Título por clave. |
| `src/app/(shell)/groups/page.tsx` | Título por clave. |
| `src/app/(shell)/network/page.tsx` | Título por clave. |
| `src/app/(shell)/notifications/page.tsx` | Título por clave. |
| `src/app/(shell)/page.tsx` | Título por clave. |
| `src/app/(shell)/profile/page.tsx` | Perfil con el selector de idioma. |
| `src/app/backoffice/(shell)/languages/[tag]/page.tsx` (nuevo) | Ruta de la vista del traductor. |
| `src/app/backoffice/(shell)/languages/page.tsx` (nuevo) | Ruta de la sección Idiomas. |
| `src/app/layout.tsx` | Decide el idioma y pide los textos en el servidor. |
| `src/backoffice/catalogue/Catalogue.tsx` | Parte Textos en cada entrada; aviso al salir con cambios. |
| `src/backoffice/catalogue/CatalogueFrame.tsx` | Recibe los textos en edición por `postMessage`. |
| `src/backoffice/catalogue/TextsPart.tsx` (nuevo) | Pestaña por idioma, `LanguageEditor`, Guardar y Restablecer. |
| `src/backoffice/catalogue/operations.ts` | `catalogueTexts` y `saveText`. |
| `src/backoffice/languages/LanguageDialog.tsx` (nuevo) | Diálogos Nuevo idioma y Editar, con errores bajo cada campo. |
| `src/backoffice/languages/Languages.tsx` (nuevo) | Sección Idiomas como `DataList`. |
| `src/backoffice/languages/TranslatorView.tsx` (nuevo) | Vista del traductor. |
| `src/backoffice/languages/language-text.ts` (nuevo) | Textos de estado y de error de la sección. |
| `src/backoffice/languages/operations.ts` (nuevo) | Operaciones admin de idiomas. |
| `src/backoffice/languages/use-languages.ts` (nuevo) | Idiomas del backoffice: nombres e incluidos. |
| `src/backoffice/leave-guard.ts` (nuevo) | `useLeaveGuard`: avisa antes de salir con cambios sin guardar. |
| `src/backoffice/rich-text-editor.tsx` (nuevo) | Editor TipTap copiado de iTuc, con chips de variables. |
| `src/backoffice/shell/BackofficeShell.tsx` | Dibuja el backoffice con los textos incluidos en `es-AR`. |
| `src/backoffice/shell/sections.ts` | Sección Idiomas. |
| `src/catalogue/entries/Label.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/LanguagePicker.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/NativeSelect.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/entries/RichText.tsx` (nuevo) | Entrada del catálogo. |
| `src/catalogue/index.ts` | Registra las entradas nuevas. |
| `src/components/AppShell.tsx` | Pestañas por clave. |
| `src/components/ComingSoon.tsx` | "Próximamente" como texto rico con variables. |
| `src/components/LanguagePicker.tsx` (nuevo) | Selector de idioma de Perfil. |
| `src/components/RichText.tsx` (nuevo) | Dibuja un documento TipTap. |
| `src/components/ui/date-time-picker.tsx` | Formato y botones en el idioma de la app. |
| `src/core/texts/TextLayer.tsx` (nuevo) | Proveedor cliente del idioma y los overrides. |
| `src/core/texts/TextsRefresher.tsx` (nuevo) | Vuelve a pedir los textos al volver a la pestaña. |
| `src/core/texts/actions.ts` (nuevo) | Server action `chooseLanguage`. |
| `src/core/texts/get-texts.ts` (nuevo) | Idiomas ofrecidos, idioma del pedido y textos, en el servidor. |
| `src/core/texts/index.ts` (nuevo) | Entrada de servidor del módulo. |
| `src/core/texts/language-cookie.ts` (nuevo) | Nombre y duración de la cookie `language`. |
| `src/core/texts/operations.ts` (nuevo) | Queries `Texts` y `Languages`. |
| `src/core/texts/resolve.ts` (nuevo) | `languageOf` y `resolveText` con respaldo. |
| `src/features/accounts/SignInScreen.tsx` | Textos por clave. |
| `src/features/app_config/UpdateScreen.tsx` | Textos por clave. |
| `src/features/health/ConnectionError.tsx` | Textos por clave. |
| `src/generated/admin-graphql/gql.ts` | Tipos admin (generado). |
| `src/generated/admin-graphql/graphql.ts` | Tipos admin (generado). |
| `src/generated/admin_schema.graphql` | Esquema admin sincronizado (generado). |
| `src/generated/catalogue-docs.ts` | Documentación del catálogo (generado). |
| `src/generated/graphql/gql.ts` | Tipos de clientes (generado). |
| `src/generated/graphql/graphql.ts` | Tipos de clientes (generado). |
| `src/generated/schema.graphql` | Esquema sincronizado (generado). |
| `src/generated/tailwind-theme.css` | Tokens para Tailwind (generado). |
| `src/generated/texts.ts` (nuevo) | Accesor de claves (generado). |
| `src/generated/tokens.css` | Tokens (generado). |
| `src/generated/tokens.ts` | Tokens (generado). |
| `tools/eslint-plugin-local.mjs` | Registra la regla nueva. |
| `tools/no-literal-text.mjs` (nuevo) | Regla ESLint contra textos fijos. |

## Tests

| Archivo | Qué prueba |
|---|---|
| `backend/tests/test_first_text_key.py` | 0024: contrato, override, validación de variables, permiso. |
| `backend/tests/test_app_texts_as_keys.py` | 0025: textos `plain` y su validación. |
| `backend/tests/test_close_e04.py` | 0027: hallazgos del primer cierre (`attrs` inválido). |
| `backend/tests/test_languages_from_the_backoffice.py` | 0028: crear, editar, estados, respaldo, `languages` y `texts`. |
| `backend/tests/test_translator_view.py` | 0031: `languageTexts` y su referencia. |
| `backend/tests/test_close_e04_languages.py` | 0032: `languageList` y `already-created` sin caché. |
| `backend/tests/test_backoffice_access.py` | Permiso `TEXTS` en las listas viejas. |
| `backend/tests/test_backoffice_operators.py` | Permiso `TEXTS` en las listas viejas. |
| `backend/tests/test_close_e02.py` | Permiso `TEXTS` en las listas viejas. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/FirstTextKeyTest.kt` | 0024: "Próximamente", variables, caché y overrides. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/AppTextsAsKeysTest.kt` | 0025: textos por clave en inglés y castellano. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/CloseE04Test.kt` | 0027: enlaces internos y botón del selector. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/AppsChooseAnyLanguageTest.kt` | 0030: coincidencia de idioma, selector, respaldo. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/CloseE04LanguagesTest.kt` | 0032: arranque desde la lista guardada, nombre accesible. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/AndroidSkeletonTest.kt` | Textos de 0001 por clave. |
| `android/app/src/test/java/com/sebastianartaza/fulbito/DateTimePickerTest.kt` | Selector de fecha en el idioma de la app. |
| `android/detekt-rules/src/test/kotlin/com/sebastianartaza/fulbito/detekt/NoLiteralTextTest.kt` | 0025: la regla de detekt. |
| `android/app/src/test/screenshots/LanguagePickerChosenPreview-dark.png`, `android/app/src/test/screenshots/LanguagePickerChosenPreview-white.png`, `android/app/src/test/screenshots/LanguagePickerSystemPreview-dark.png`, `android/app/src/test/screenshots/LanguagePickerSystemPreview-white.png` | Capturas del selector. |
| `android/app/src/test/screenshots/catalogue/LanguagePickerChosenPreview-dark.png`, `android/app/src/test/screenshots/catalogue/LanguagePickerChosenPreview-white.png`, `android/app/src/test/screenshots/catalogue/LanguagePickerSystemPreview-dark.png`, `android/app/src/test/screenshots/catalogue/LanguagePickerSystemPreview-white.png` | Capturas del catálogo del selector. |
| `android/app/src/test/screenshots/catalogue/AppShellHomePreview-dark.png`, `android/app/src/test/screenshots/catalogue/AppShellHomePreview-white.png`, `android/app/src/test/screenshots/catalogue/ComingSoonSectionPreview-dark.png`, `android/app/src/test/screenshots/catalogue/ComingSoonSectionPreview-white.png`, `android/app/src/test/screenshots/catalogue/HomeBackgroundEmptyPreview-dark.png`, `android/app/src/test/screenshots/catalogue/HomeBackgroundEmptyPreview-white.png`, `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-dark.png`, `android/app/src/test/screenshots/catalogue/SignInScreenDefaultPreview-white.png` | Capturas regrabadas con el texto rico. |
| `android/app/src/test/screenshots/first-text-key/coming-soon-dark.png`, `android/app/src/test/screenshots/first-text-key/coming-soon-white.png` | Capturas de 0024. |
| `android/app/src/test/screenshots/home-dark.png`, `android/app/src/test/screenshots/home-white.png`, `android/app/src/test/screenshots/seasonal/home-device-dark-base-dark.png`, `android/app/src/test/screenshots/seasonal/home-device-dark-base-white.png`, `android/app/src/test/screenshots/seasonal/home-device-white-base-dark.png`, `android/app/src/test/screenshots/seasonal/home-device-white-base-white.png`, `android/app/src/test/screenshots/theme-decorations/home-background-dark.png`, `android/app/src/test/screenshots/theme-decorations/home-background-white.png`, `android/app/src/test/screenshots/theme-editor/home-overrides-dark.png`, `android/app/src/test/screenshots/theme-editor/home-overrides-white.png` | Capturas viejas regrabadas con "Próximamente" rico. |
| `ios/Packages/Tests/SkeletonTests/FirstTextKeyTests.swift` | 0024: "Próximamente", variables, caché y overrides. |
| `ios/Packages/Tests/SkeletonTests/AppTextsAsKeysTests.swift` | 0025: textos por clave. |
| `ios/Packages/Tests/SkeletonTests/CloseE04Tests.swift` | 0027: enlaces internos y botón del selector. |
| `ios/Packages/Tests/SkeletonTests/AppsChooseAnyLanguageTests.swift` | 0030: coincidencia de idioma, selector, respaldo. |
| `ios/Packages/Tests/SkeletonTests/CloseE04LanguagesTests.swift` | 0032: arranque desde la lista guardada. |
| `ios/Packages/Tests/SkeletonTests/ComponentCatalogueTests.swift` | Lista del catálogo con `RichText` y `LanguagePicker`. |
| `ios/Packages/Tests/SkeletonTests/DateTimePickerTests.swift` | Selector de fecha en el idioma de la app. |
| `ios/LintRules/Tests/LintRulesTests/AppTextsLintTests.swift` | 0025: la regla de iOS. |
| `ios/LintRules/Tests/LintRulesTests/CloseE04LintTests.swift` | 0027: los dos casos que la regla dejaba pasar. |
| `ios/UITests/AppTextsUITests.swift` | 0025: la app en inglés con `-AppleLanguages (en)`. |
| `ios/UITests/NavigationUITests.swift` | Navegación con los textos nuevos. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/AppsChooseAnyLanguageTests/profile-dark.Profile-LanguagePicker-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/AppsChooseAnyLanguageTests/profile-dark.Profile-LanguagePicker-white.png` | Capturas de Perfil con el selector. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.LanguagePicker-english-elegido-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.LanguagePicker-english-elegido-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.LanguagePicker-idioma-del-sistema-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.LanguagePicker-idioma-del-sistema-white.png` | Capturas del catálogo del selector. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/FirstTextKeyTests/snapshots-dark.coming-soon-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/FirstTextKeyTests/snapshots-dark.coming-soon-white.png` | Capturas de 0024. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-normal-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ComponentCatalogueTests/snapshots-dark.SignInScreen-normal-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.home-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.home-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.sign-in-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/IOSSkeletonTests/snapshots-dark.sign-in-white.png` | Capturas viejas regrabadas. |
| `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-dark-base-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/SeasonalThemesTests/snapshots-dark.home-device-white-base-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeDecorationsTests/snapshots.home-background-white.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-dark.png`, `ios/Packages/Tests/SkeletonTests/__Snapshots__/ThemeEditorTests/snapshots.home-overrides-white.png` | Capturas viejas regrabadas con "Próximamente" rico. |
| `web/tests/first-text-key.test.tsx` | 0024: texto rico, variables, edición en el catálogo. |
| `web/tests/app-texts-as-keys.test.tsx` | 0025: textos por clave y la regla de ESLint. |
| `web/tests/choose-app-language.test.tsx` | 0026: cookie, `Accept-Language` y selector. |
| `web/tests/close-e04.test.tsx` | 0027: aviso al salir sin guardar, hallazgos del primer cierre. |
| `web/tests/languages-from-the-backoffice.test.tsx` | 0028: sección Idiomas, crear y editar. |
| `web/tests/texts-part-per-language.test.tsx` | 0029: pestañas por idioma y "Sin traducir". |
| `web/tests/apps-choose-any-language.test.tsx` | 0030: coincidencia de idioma, idiomas creados y respaldo. |
| `web/tests/translator-view.test.tsx` | 0031: vista del traductor. |
| `web/tests/close-e04-languages.test.tsx` | 0032: `DataList`, respaldos, URL, borradores, errores por campo. |
| `web/tests/component-catalogue.test.tsx` | Lista del catálogo con las entradas nuevas. |
| `web/tests/date-time-picker.test.tsx` | Selector de fecha en el idioma de la app. |
| `web/tests/seasonal-themes.test.tsx` | Textos por clave. |
| `web/tests/theme-editor.test.tsx` | Lista del catálogo con `RichText`. |
| `web/tests/themes-list-duplicate.test.tsx` | Botón "Elegir" del selector de fecha. |
| `web/tests/web-skeleton.test.tsx` | Textos por clave. |
| `web/e2e/first-text-key.spec.ts` | 0024 de punta a punta: editar y ver el texto. |
| `web/e2e/choose-app-language.spec.ts` | 0026: elegir idioma en Perfil. |
| `web/e2e/seasonal-themes.spec.ts` | Textos por clave. |
| `web/e2e/web-skeleton.spec.ts` | Textos por clave. |
| `web/e2e/choose-app-language.spec.ts-snapshots/profile-language-dark-darwin.png`, `web/e2e/choose-app-language.spec.ts-snapshots/profile-language-white-darwin.png` | Capturas de Perfil. |
| `web/e2e/first-text-key.spec.ts-snapshots/catalogue-coming-soon-texts-dark-darwin.png`, `web/e2e/first-text-key.spec.ts-snapshots/catalogue-coming-soon-texts-white-darwin.png`, `web/e2e/first-text-key.spec.ts-snapshots/groups-coming-soon-dark-darwin.png`, `web/e2e/first-text-key.spec.ts-snapshots/groups-coming-soon-white-darwin.png` | Capturas de 0024. |
| `web/e2e/component-catalogue.spec.ts-snapshots/Label-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/Label-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/LanguagePicker-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/LanguagePicker-normal-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/NativeSelect-deshabilitado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/NativeSelect-deshabilitado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/NativeSelect-habilitado-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/NativeSelect-habilitado-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/RichText-marcas-y-variable-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/RichText-marcas-y-variable-white-darwin.png` | Capturas de las entradas nuevas del catálogo. |
| `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-inicio-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/AppShell-inicio-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ComingSoon-seccion-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/ComingSoon-seccion-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-hora-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/DateTimePicker-abierto-hora-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/HomeBackground-inicio-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/HomeBackground-inicio-white-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-dark-darwin.png`, `web/e2e/component-catalogue.spec.ts-snapshots/SignInScreen-normal-white-darwin.png` | Capturas viejas regrabadas. |
| `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-hora-dark-darwin.png`, `web/e2e/date-time-picker.spec.ts-snapshots/DateTimePicker-abierto-hora-white-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-dark-darwin.png`, `web/e2e/theme-decorations.spec.ts-snapshots/catalogue-theme-image-control-white-darwin.png` | Capturas viejas regrabadas (botón "Elegir", control de imagen). |

## Cierre de la épica

La épica se cerró dos veces: 0027 después de los tres primeros tickets, y 0032 después
de reabrirla con los idiomas.

| Hallazgo | Tipo | Cómo se resolvió |
|---|---|---|
| 0027: cuatro tests viejos del backend sin el permiso `TEXTS` | regresión | Sumado el permiso, con permiso del desarrollador. |
| 0027: un enlace a `/groups` cerraba la app en Android y no hacía nada en iOS | regresión | Android con `LinkAnnotation.Clickable` y `LocalOpenRoute`; iOS atiende `openURL` sin esquema. |
| 0027: un texto sin guardar se perdía al salir | regresión | `useUnsavedGuard` del catálogo también para los textos. |
| 0027: el botón del selector de fecha decía Aceptar (R-FORM-3) | regresión | Dice `Elegir` / `Choose`. |
| 0027: renombres entre plataformas | refactor | `TextsProvider` → `TextLayer`; `ThemeModule` → `AppConfigModule`. |
| 0032 F-1: Idiomas era una tabla a mano | refactor | `DataList` sobre `languageList`. |
| 0032 F-2: un idioma creado elegido arrancaba en el del sistema | regresión | Lista de idiomas guardada en el dispositivo. |
| 0032 F-3: respaldos copiados en la web | refactor | Salen de `languages` (`use-languages.ts`). |
| 0032 F-4: el traductor perdía borradores; búsqueda fuera de la URL | regresión | `leave-guard.ts`; `q` y `sin-traducir` en la URL. |
| 0032 F-5: campo de idioma sin nombre para TalkBack | regresión | `contentDescription` en el campo. |
| 0032 F-6 y F-7: error de `languageChoices` mal dicho; errores lejos del campo | regresión | Mensaje con Reintentar; cada error bajo su campo. |
| 0032 F-8: pestaña de idioma creado dependía de `languages` | regresión | Se decide por la etiqueta; arregló también el nombre "English" en una pestaña de `pt-BR`. |
| 0032 F-9, F-10, F-12, F-13 | refactor | Nombre del idioma en el título, enlace al catálogo solo para `catalogue:`, decisión del idioma en el `LanguageViewModel`, `already-created` sin caché. |

## Prueba manual

El desarrollador probó la épica al final, en staging:

- en el backoffice (`futbol-app-web.vercel.app/<BACKOFFICE_PATH>/`) creó `pt-BR`,
  tradujo textos y lo activó;
- en la web, Perfil ofrece `pt-BR` una vez activo (en Borrador no aparece, como pide
  0028);
- en Android (emulador) y en el iPhone (simulador), eligió `pt-BR`, cerró y volvió a
  abrir la app, y volvió a "Idioma del sistema".

Lecciones de staging: el host del backend no sirve el backoffice; un deploy del backend
necesita el commit pusheado; un override solo en `es-AR` no se ve con el dispositivo en
inglés.

## Pendiente para lo que viene

- Los textos de una funcionalidad (`feature:<sección>`) se editan en su sección del
  backoffice, desde la épica que la trae; la vista del traductor ya los agrupa.
- La etapa "testers primero" de un idioma llega con los testers (E06).
- Plurales (uno y otros) con el primer texto que cuente algo.
- La preferencia de idioma pasa a la cuenta cuando llegue el login de usuarios (E06).
- Las capturas e2e de Linux para CI, regrabadas en la próxima corrida.

## Cómo está hoy

| Pieza | Hoy | Cambió en |
|---|---|---|
| Toda esta épica | Igual que en esta épica, salvo las filas de abajo. | — |
| Código de Android (`app/src/main/java/com/sebastianartaza/fulbito/...`, `app/src/test/...`, `detekt-rules/...`) | Vive bajo el namespace fijo `app.base` (`app/src/main/java/app/base/...`, `detekt-rules/.../app/base/detekt/`), mismo código y mismas carpetas debajo; el `applicationId` sale de `android/.env` (`APP_ID`). | E05 (`v0.5.2`) |
| Selector de idioma en Perfil (`src/app/(shell)/profile/page.tsx`) | Perfil es la pantalla real del usuario (foto, nombre, sesiones, baja) y el campo de idioma vive en ella. | E06 (`v0.6.1`, `v0.6.3`) |
| Idiomas ofrecidos (`src/core/texts/get-texts.ts`, `app_config/api.py`) | Los idiomas solo para testers llegan a los testers; la web los pide con el access token. | E06 (`v0.6.3`) |
