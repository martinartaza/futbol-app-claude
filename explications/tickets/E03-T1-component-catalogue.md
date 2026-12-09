# E03-T1 - Catálogo de componentes: notas

Ticket: [`requirements/0015-component-catalogue.md`](../../requirements/0015-component-catalogue.md),
tag `v0.3.1`.

## Alternativas y elección

- **Catálogo en Android e iOS**: se barajó una pantalla de catálogo dentro de la app de
  debug (un segundo ícono en Android con Showkase, sacudir el teléfono en iOS) frente a
  usar los previews del IDE (`@Preview` en Android Studio, `PreviewProvider` en Xcode).
  Se eligieron los previews: el desarrollador prueba los themes en la app real del
  emulador y mira el catálogo en el backoffice web, así que la pantalla dentro de la
  app no aportaba. La ADR 0008 sección 9 se corrigió en el lugar.
- **Web: `iframe` por entrada** frente a encerrar la entrada en un `div` con otro
  theme. El `iframe` da su propia ventana (breakpoints de teléfono), su propio `body`
  (los portales de diálogos quedan en el theme de la entrada) y su propio theme (blanco
  y oscuro lado a lado), mientras el backoffice mantiene su theme fijo y sigue legible
  con cualquier theme que previsualice. Es el patrón de Storybook (manager y preview).
- **Regla de "el backoffice no tiene theme"**: el usuario preguntó si complicaba el
  preview; se mantuvo, porque protege el editor de themes de un theme mal hecho.
- **Primitivas de shadcn**: solo llevan entrada las que usa la app (hoy `button`); las
  que usa solo el backoffice quedan afuera.
- **`CATALOGUE` para super admin y operadores**.
- **Nombres de entrada = nombres de componente**: el Home es la entrada `AppShell`; en
  web se sacaron `AppShell`, `ConnectionError` y `SignInScreen` para que los tres
  clientes tengan los mismos componentes; en iOS `AppShell` pasó a un target `Shell` y
  el registro a un target `Catalogue` (la capa `UI` no puede importar las features).
- **Screenshots de la E01**: se mantienen; el cierre de la épica saca los que el
  catálogo repite, cada uno con permiso.
- **Test de 0010**: el usuario dio permiso para cambiar la línea que esperaba que el rol
  operador no tuviera permisos.

## Instalación y configuración

- Android, dependencias de test: `io.github.sergio-sastre.ComposablePreviewScanner:android`
  0.9.3 y `io.github.takahirom.roborazzi:roborazzi-compose-preview-scanner-support`
  1.79.0, en `gradle/libs.versions.toml` y `app/build.gradle.kts`. Los screenshots se
  graban con `./gradlew :app:recordRoborazziDebug --tests ...ComponentCatalogueTest`
  y quedan en `app/src/test/screenshots/catalogue/`.
- Web: el archivo generado `src/generated/catalogue-docs.ts` se registró en
  `generated` de `workflow.json` (lo escribe `sync_contracts.py`). Los screenshots de
  Playwright se crearon con `--update-snapshots=missing`.
- iOS: dos targets nuevos en `Packages/Package.swift`: `Shell` (en el producto, lo
  importa `App/RootView.swift`) y `Catalogue` (solo lo usa el test). Después de mover
  `AppShell` hay que correr `xcodegen generate`.
- Backend: `Permission.CATALOGUE`; el esquema admin se exportó con
  `uv run strawberry export-schema app.api.admin_schema:schema --output admin_schema.graphql`
  y la web regeneró sus tipos con `pnpm codegen`.

## Problemas y soluciones

- **ComposablePreviewScanner 0.10.1 no anda con Roborazzi 1.79.0**: el test fallaba
  con `NoSuchMethodError: ComposablePreview.invoke(Composer, int)`. En 0.10 la interfaz
  `ComposablePreview` pasó a heredar `invoke` de una interfaz nueva, y Roborazzi 1.79.0
  está compilado contra 0.9.x. Se bajó a 0.9.3, la última compatible.
- **iOS y Swift 6**: el test lee `entries`, `component` y `states` desde una función
  sin actor, pero `PreviewProvider` y las vistas son del main actor. Los requisitos del
  protocolo son `nonisolated` y cada estado guarda un closure que arma la vista en el
  main actor (`CatalogueState.view`).
- **El compilador de Swift 6.4.2 se caía** (crash en SILGen) cuando el test leía
  propiedades estáticas a través de `any CatalogueEntry.Type`. El registro devuelve
  valores (`CatalogueListing(ButtonEntry.self)`) en vez de metatipos.
- **`catalogue-docs.ts` "desactualizado" justo después de generar** en los tests viejos
  de `sync_contracts`: la condición era que exista `web/src/`, carpeta que crea la
  primera corrida. Ahora depende de `web/src/components/`.
- **Botón deshabilitado sin token de opacidad**: el árbol de tokens no tiene tipo
  opacidad. Android e iOS usan los mismos colores del botón a media opacidad, igual que
  la web (`disabled:opacity-50` de shadcn).
- **Test viejo de 0010 `test_ac4_the_session_names_the_super_admin_with_every_permission`**
  espera la lista `["OPERATORS", "SETTINGS"]`; con `CATALOGUE` falla. El usuario dio
  permiso y la lista esperada suma `"CATALOGUE"`.
- **El cierre (`tdd.py done`) se trabó dos veces**: primero esperando el lock de tests,
  que tenía un proceso de Playwright colgado de una corrida anterior; después porque
  Docker (OrbStack) dejó de responder y el backend no llegaba a la base de tests. Con
  Docker andando de nuevo, el cierre pasó en verde.
- **detekt marcaba los previews `private` como no usados** (`UnusedPrivateMember`). Se
  hicieron `internal` en lugar de agregar una excepción a la configuración de detekt.

## Otras notas
