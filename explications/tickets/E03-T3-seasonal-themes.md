# E03-T3 - Temas de temporada: notas

Ticket: [`requirements/0017-seasonal-themes.md`](../../requirements/0017-seasonal-themes.md), tag
`v0.3.3`.

## Alternativas y elección

- **Overrides en el T3 o en el T4.** El requerimiento aprobado hacía que los clientes ya
  aplicaran los overrides en el T3 (así el T4 tocaba solo backend y backoffice). Al
  planear apareció la pregunta de si un override de un rol (`primary`) debe seguir a los
  tokens de componente que lo referencian (`button.background` vale `{primary}`), porque
  el generador entrega los tokens ya resueltos. Se barajó: solo el token nombrado, que
  el override siga a sus alias en el cliente (alias de W3C Design Tokens, referencias al
  estilo Style Dictionary `outputReferences`), o que el backend mande los overrides
  expandidos. Con el usuario se decidió que en el T3 un tema no define valores propios
  (se ve igual a su base) y que aplicar overrides, con esa pregunta, pasa al T4. El
  campo `overrides` igual se guarda y viaja en `activeTheme`, vacío, para que el T4 no
  cambie la API.
- **Fecha sola o fecha y hora.** La primera versión guardaba días (`starts_on`,
  `ends_on`, el último día incluido). Probando, el usuario pidió que la activación lleve
  hora también. Se pasó a momentos (`starts_at`, `ends_at`, `timestamptz`) como
  intervalo semiabierto `[inicio, fin)`: el inicio cuenta y el fin no (Dijkstra, EWD 831;
  el `tstzrange` `[)` de PostgreSQL). Así dos temas seguidos no se pisan en el minuto
  del cambio y Hasta tiene que ser posterior a Desde. Las comparaciones son en UTC; el
  backoffice muestra y carga en hora de Argentina (`-03:00`, sin horario de verano).
- **Caché hasta `endsAt`.** El paso 1 de la capa de tema dice que la app dibuja el tema
  cacheado "si sigue en sus fechas"; para saberlo sin red, `ActiveTheme` suma `endsAt`.
- **Selector de fecha y hora.** Por ahora el diálogo usa el campo `datetime-local` del
  navegador. Un componente `DateTimePicker` para los tres clientes (fecha, hora o ambos)
  va en un ticket propio después de este.

- **Caché del tema en web.** Android guarda en DataStore e iOS en `UserDefaults`; en web
  la caché es el propio render del servidor: `getActiveTheme` es una función con
  `"use cache"` (la web tiene `cacheComponents`, que no deja leer cookies en el layout
  raíz fuera de `<Suspense>`), y cuando el backend no responde lanza un error para que
  Next conserve la última respuesta. El navegador vuelve a preguntar por
  `/api/graphql` cuando la pestaña queda visible.

## Instalación y configuración

- Android suma `androidx.datastore:datastore-preferences` 1.3.0. Las reglas Konsist solo
  dejan importar DataStore desde `core`, así que la caché del tema
  (`DataStoreThemeCache`) usa `core/preferences/DevicePreferences`, que guarda strings.
- El escalar `DateTime` de GraphQL se mapea a string en los tres clientes (codegen web,
  `mapScalarToKotlinString` en Android, el typealias generado en iOS) y cada uno lo lee
  como momento (`Instant` en Android, `Date` en iOS).

## Problemas y cómo se resolvieron

- **Build de web contra un backend viejo.** `next build` prerenderiza y llamaba a
  `activeTheme` en un backend que todavía no lo tenía, y el build fallaba. Durante el
  build (`NEXT_PHASE`) `getActiveTheme` devuelve null: el tema nunca queda horneado en
  el build.
- **Tests de iOS que se pisaban.** Las suites de Swift Testing son `.serialized` cada
  una, pero corrían en paralelo entre sí y compartían el `URLProtocol` de prueba, así
  que una le cambiaba la respuesta a la otra. `tools/run-tests.sh` corre el paquete con
  `-parallel-testing-enabled NO`.
- **Escalar viejo en iOS.** Al pasar de `Date` a `DateTime`, `apollo-ios-cli` no borra
  `CustomScalars/Date.swift` (no pisa esos archivos); se borró a mano y se volvió a
  generar.
- **Capturas que no se actualizaban.** Con `--update-snapshots=changed`, Playwright no
  reescribe una captura que difiere menos que la tolerancia (`maxDiffPixelRatio` 0.01),
  y las del backoffice seguían mostrando solo fechas. Se borraron y se generaron de nuevo.
- **Migración con datos.** El cambio de columnas se autogenera como borrar y agregar, y
  la base de desarrollo tenía un tema cargado a mano.
- **Simulador colgado.** El runner de iOS no conectaba ("The test runner hung before
  establishing connection"); se resolvió con `xcrun simctl erase` del iPhone 17 de los
  tests.

## Otras notas

- Prueba a mano acordada: celular en modo claro, se crea Halloween con base oscuro, se
  activa con fechas que incluyen hoy, y Android, iOS y web se ven en dark.
- El usuario lo probó en Android e iOS contra el backend de staging (Hetzner), con el
  backoffice de la web local apuntando a ese backend (`BACKEND_ADMIN_URL`, y
  `BACKOFFICE_PATH` y `BACKOFFICE_PROXY_SECRET` iguales a los del servidor).
- La web todavía no tiene staging propio: su `docker-compose.yml` es solo para local
  (`pnpm dev`, mkcert). Montarla en Hetzner queda como trabajo aparte.
