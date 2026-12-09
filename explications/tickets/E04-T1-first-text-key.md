# E04-T1 - Primera clave de texto: notas

Ticket: [`requirements/0024-first-text-key.md`](../../requirements/0024-first-text-key.md), tag
`v0.4.1`.

## Alternativas y elección

- **Alcance de la bala trazadora**: una sola clave (`coming-soon.body`) en `es-AR` y
  `en`, de punta a punta. Se dejaron para tickets siguientes los idiomas creados en el
  backoffice, la vista del traductor, el selector de idioma de la web, los plurales, la
  regla de lint contra textos fijos y el pseudo-locale. Elegido por el usuario: probar
  primero el camino entero con un texto.
- **Qué muestra `{app.version}`**: se barajaron la versión de tienda (`package.json` de
  la web actualizado por `release.py`), una variable nueva `APP_VERSION` en Vercel y el
  número de build. El usuario eligió el **número de build** en los tres clientes:
  Android `versionCode` e iOS `CURRENT_PROJECT_VERSION` (un contador compartido que
  escribe `release.py`) y en la web `BUILD_NUMBER`, el mismo valor de la compuerta de
  versión mínima, sin configuración nueva.

## Otras notas

- Los textos cambiados en el backoffice no tienen tabla propia: son filas de
  `app_settings` con la clave `text:<clave>:<idioma>`, con su historial en
  `app_setting_changes` y el evento `app_config.settings_changed`.
- Un workspace sin `texts/` (los workspaces temporales de los tests anteriores) no
  genera archivos de textos.
- **Web, idioma por pedido**: el layout raíz lee `Accept-Language` con `headers()`.
  Con `cacheComponents` eso bloquea el prerender, así que el layout raíz declara
  `instant = false` (las páginas de la app ya lo tenían). Los textos del backend se
  piden con `"use cache"` igual que el tema.
- **Web, barrel de servidor**: `@/core/texts` (index) importa `next/headers`, así que
  solo lo usa el layout. Los componentes cliente (`ComingSoon`, el frame del catálogo)
  importan directo `TextsProvider.tsx` y `resolve.ts`; si no, el build falla.
- **Web, editor**: TipTap 3.31.4 (la versión de iTuc), copiando `rich-text-editor.tsx`
  de iTuc y recortándolo a negrita, cursiva, enlace y variables. El valor pasa a ser el
  documento JSON en vez de HTML, y las variables tienen chips en la barra.
- **Android**: `TextsViewModel` usa inyección asistida de Hilt
  (`@HiltViewModel(assistedFactory = ...)`) para recibir el idioma, que sale de
  `LocalConfiguration` (respeta el idioma por app de Android 13+ gracias a
  `locales_config.xml`). El escalar `JSON` de Apollo Kotlin llega como `Map` y se guarda
  como texto con `JSONObject(map).toString()`.
- **iOS**: Apollo iOS genera el escalar `JSON` como `typealias JSON = String`, en un
  archivo que Apollo deja para editar a mano (`API/Generated/Schema/CustomScalars/JSON.swift`).
  Con permiso del usuario lo reemplazamos por un struct que guarda el documento como
  texto, y `workflow.json` tiene una regla que permite (preguntando) editar esa carpeta.
- **Catálogo**: los envoltorios terminados en `Layer` (`TextLayer`, `AppTextLayer`) no
  necesitan entrada, como los `Destination` y `Gate` (`scripts/catalogue.py`).
- **Tests viejos cambiados con permiso**: el test de AC-6 del backend pasó a esperar 404
  sin sesión (ADR 0007); los "Próximamente" exactos de web, Android e iOS pasaron a
  "contiene"; `RichText` se sumó a las listas del catálogo en `component-catalogue` y
  `theme-editor`; se volvieron a grabar las capturas con `ComingSoon`. Playwright corre
  en `es-AR` por defecto (antes tomaba `en-US` y mostraba el texto en inglés).
- **Probado en staging** por el usuario: backoffice en
  `futbol-app-web.vercel.app/<BACKOFFICE_PATH>/`, web, iPhone y Android (emulador con la
  app en español por `adb shell cmd locale set-app-locales`). Lecciones: el host del
  backend no sirve el backoffice; un deploy del backend necesita el commit pusheado
  (el servidor hace checkout de `origin`); un override solo en `es-AR` no se ve con el
  dispositivo en inglés.
