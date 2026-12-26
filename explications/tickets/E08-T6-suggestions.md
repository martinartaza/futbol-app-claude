# E08-T6 - Sugerencias (personas que quizás conozcas): notas

Ticket: [`requirements/0048-suggestions.md`](../../requirements/0048-suggestions.md), tag
`v0.8.6`.

## Alternativas y elección

- **Dónde se ven en Contactos.** Se propuso una sección con hasta 5 personas arriba de
  la lista. Pero R-SCREEN-1 no permite dos listas en una pantalla. Se eligió una fila
  "Sugerencias" que encabeza la lista y abre su propia pantalla, el mismo patrón que la
  fila "Solicitudes" de 0044 (Instagram). También aparecen en Invitar con el campo vacío.
- **Cuándo se arma el lote del día.** Al pedirlo, no con un proceso nocturno para todos:
  no se calcula para quien no entra, y el lote igual queda fijo durante el día. El "día"
  es el día UTC, porque no se conoce la zona horaria de cada usuario.
- **Contactos en común como fuente.** Es el cierre triádico (Granovetter, 1973), la base
  de "Personas que quizás conozcas" de Facebook y LinkedIn. El índice de Adamic-Adar
  (bajar el peso de un contacto en común muy popular) quedó afuera: con grupos chicos de
  amigos alcanza la cuenta simple.
- **Seguir perfiles públicos.** Al charlar el punto anterior, el usuario planteó seguir a
  un jugador famoso sin ser su contacto. Es una relación de un solo lado y quedó como
  épica nueva, E19, para después de casi toda la app.
- **Ajustes en el backoffice.** Se pensaron dentro de "Red de contactos". Ese formulario
  se compara completo en tests aprobados de 0044 y 0047, y sumar seis campos los rompía.
  Por eso van en una pestaña propia, "Sugerencias", en Configuración, con su formulario
  (un formulario por pestaña, R-SCREEN-1).

## Otras notas

- Las señales son datos derivados: se borran cuando el contacto termina, a diferencia de
  las relaciones, que nunca se borran (ADR 0002).
- Una sugerencia ignorada vence a los `dismiss_days` días. La persona queda afuera otro
  período igual, sin contar como descarte.
- `first` de `suggestions`: el requerimiento decía "1 a `visible_max`", pero los tests
  aprobados piden `first=5` con `visibleMax=2`. Quedó así: menos de 1 responde
  `PAGE_TOO_SMALL` (código nuevo), el techo es el límite de página de ADR 0016, y la
  respuesta nunca trae más que `visible_max`. El requerimiento ya lo dice.
- El formulario de números del backoffice se sacó a `NumberSettingsForm`, compartido por
  "Actualizaciones en vivo" y "Sugerencias", para no copiar el mismo formulario.
- La lista de sugerencias de un usuario en el backoffice muestra solo los últimos 30 días.
- En el diálogo Invitar, una fila con motivo largo ensanchaba la grilla y cortaba los
  botones. Se arregló con una sola columna que se achica (`grid-cols-1`), y el avatar
  ya no se encoge (`shrink-0` en `Avatar`).
- Playwright con `--update-snapshots` no reescribe una captura si la diferencia queda
  debajo del 1% (`maxDiffPixelRatio`). Para ver un arreglo chico hay que usar
  `--update-snapshots=all`.
- Docker (OrbStack) dejó de responder durante esta fase, así que la migración quedó
  pendiente.
- Migración `20261225_1252_aaba68f3ba70_add_suggestions` (autogenerate): solo crea las
  tres tablas y sus índices, compatible con el commit anterior.
- Con el permiso del usuario se corrigió un helper del test aprobado (`days_later`):
  Postgres tomaba `:days` como fecha en `day - :days`, y `make_interval` fallaba. Se
  agregó `CAST(:days AS integer)`.

## Fase mobile

- Android: el test de invitar terminaba apenas la pantalla recibía la respuesta, pero
  la escritura en Room seguía en segundo plano; al cerrarse la base en `@After`, el
  error "Database is closed" aparecía en el test siguiente. La app nunca cierra la
  base, así que atrapar el error solo habría servido para el test. Con permiso del
  usuario, el test espera a que la invitación quede guardada como enviada.
- Android: `NetworkRepository.invite` suma `answered`, que avisa a la pantalla antes de
  escribir en la base local, el mismo patrón que `join` de 0047.
- Android: en Robolectric `ConnectionMonitor` informa sin conexión, así que el view
  model queda en `Failed` y la navegación decide "sin conexión" cruzándolo con la
  conexión (`withConnection`).
- iOS: `SuggestionsAPI` es `@MainActor` como `InviteLinkAPI`; así el fake del test
  hereda el aislamiento y puede usar valores del enum de muestras.
- iOS: el test viejo del catálogo tiene la lista fija de entradas; con permiso se
  sumaron `SuggestionRow` y `SuggestionsScreen`.
- Capturas de Android: se graban con `./gradlew :app:recordRoborazziDebug --tests
  app.base.SuggestionsTest`; el test normal solo compara.
- Operaciones nuevas registradas en local con `python3 scripts/register_operations.py
  local` (5 nuevas en Android y 5 en iOS).
