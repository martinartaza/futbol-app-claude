# E09-T2 - Mi radar: notas

## Antes de escribir el requerimiento

- Se charló con el usuario dónde guardar cada dato, con un diagrama Mermaid de la base:
  - **Año de nacimiento** en `users` (no la edad, ni la fecha completa: minimización de datos), edades de 0 a 120. Primero se propusieron de 13 a 100 años (COPPA); el usuario eligió 0 a 120, pensando en memes y tarjetas tipo FIFA más adelante.
  - **Posiciones** en `player_positions` y el **paso inicial** en `radar_prompts`; se descartó una tabla `players` que juntaba todo.
  - **Historial**: se habló de guardar solo valor anterior y actual (SCD tipo 3) contra una tabla de historial (SCD tipo 4). El usuario eligió el historial completo desde ya: `self_rating_history`, una fila por radar guardado con las 12 habilidades en una columna JSON. Costo estimado: unos 300 bytes por fila.
  - **Compresión mensual** (para otra épica): una foto por usuario, radar y mes del promedio vigente a fin de mes, borrando el detalle viejo (downsampling con retención). Así un año de evolución son 12 filas por radar.

## Fase web: implementación

- **Migración en dos pasos**: `alembic_utils` compara los triggers contra la base y falla si la tabla todavía no existe. Primero se generaron las tablas sin los triggers en `DATABASE_ENTITIES`, se aplicó la migración y después se generaron los triggers `radar_prompts_sync_xid` y `self_ratings_sync_xid` (igual que en `contacts`).
- **El `CheckConstraint` de `users.birth_year`** no lo detecta autogenerate en una tabla que ya existe.
- **Variables de texto `first` y `last`**: `from` es palabra reservada de Python y rompía `generated_texts.py`.
- **Pregunta "Afinar" 0,5 s después del snackbar**: el diálogo modal deja inerte el resto de la página (`aria-hidden`), así que el "Guardamos tu radar." se anuncia antes.
- **El caché de Apollo** identifica `Player` por `userId`, así el guardado actualiza también la consulta del paso inicial (`RadarPromptGate`) y no vuelve a mandar al usuario a Mi radar.
- **El catálogo del radar** viene del backend (`radarCatalogue`); la web arma los lados con `catalogueSides` y resuelve las etiquetas por su `labelKey` en la capa de textos.
- Con permiso del usuario se corrigieron dos tests aprobados: el backend falso ahora espera la respuesta pendiente (`await given(call)`), y el e2e del encabezado fijo busca el texto visible "Resistencia", porque Base UI esconde el input range. `ck_users_birth_year` se agregó a mano a la migración generada.
- **Bucle de recargas en local tras reiniciar la web**: el caché de Turbopack del volumen `next-cache` (`.next/dev`, 1,8 GB) quedó inconsistente y en cada conexión el servidor mandaba `restart` del chunk de entrada de Next, así que el navegador recargaba sin parar y el backend respondía 429 por la ráfaga. Arreglo: parar la web, borrar `/app/.next/dev` con `docker compose run --rm --no-deps --entrypoint sh web -c "rm -rf /app/.next/dev"` y levantarla de nuevo. No era código del ticket.

## Fase web: ronda 1 de correcciones

- **Sin título visible**: `FormScreen` gana `titleHidden`; el `h1` "Mi radar" queda solo para lectores de pantalla (excepción a R-SCREEN-4 anotada en el requerimiento).
- **Selector Campo / Arquero siempre arriba**: las posiciones ya no deciden qué radar se ve; todos pueden autoevaluarse en los dos.
- **Foto detrás del radar**: `RadarChart` gana `backdrop` (foto o silueta en un círculo un poco más grande que el radar, con un velo del color de superficie para que se lea el radar). El botón de cámara va sobre el borde inferior del círculo, entre Gambeta y Pase (a 45° tapaba el valor de Pase). Tokens nuevos `radar-chart.backdrop.veil`, `empty` y `silhouette`; la primera silueta con los colores del avatar quedaba demasiado oscura bajo el velo.
- **Menú de foto compartido**: el menú de Perfil se movió a `useProfilePhoto` en `accounts`, que usan Perfil y Mi radar.
- **Encabezado**: nombre y "Año de nacimiento" con el año y el lápiz; se quitaron las claves `player-header.age` y `add-birth-year`, y el token `player-header.age.color` pasó a `year.color`.
- **"Detalle" pasa a "Detalles"**.
- Probado en local con una foto subida desde el botón nuevo de Mi radar (usuario de prueba "Jugador 9").

## Fase web: ronda 2 de correcciones

- **"Campo" pasa a "Jugador"** en el selector (`radar.outfield`, en inglés "Player"); con permiso se ajustó la línea del test del 0050 que comprueba esa clave. Los tests del 0050 en Android e iOS comprueban lo mismo y se ajustan en la fase mobile.
- **Menú de cuenta** sobre la foto de la navegación (patrón *account menu*, Material 3 Menus): Perfil (Mi radar), Cuenta (la página de antes, sin sesiones ni cierre de sesión), Mis sesiones y Cerrar sesión con confirmación. El usuario eligió la opción "Cuenta como cuarta opción" en vez de meter todo en Mi radar, para no mezclar dos formas de guardar.
- `AccountMenu` y `useLeave` (cerrar sesión, vaciar el caché de Apollo e ir al ingreso) en `accounts`; `AppShell` recibe `profile` para dibujar el menú en lugar del link.
- **Regresión para el cierre de la épica**: las specs e2e con backend falso (por ejemplo `profile-account.spec.ts`) no contestan `myPlayer`, así que el `RadarPromptGate` las rompe; hay que sumar esa respuesta a sus backends falsos.

## Fase web: ronda 4 de correcciones

- **El radar cambiaba de tamaño al pasar de Jugador a Arquero**: el ancho del dibujo se ajusta a las etiquetas del radar visible y "Ubicación" es más ancha que "Físico", así que todo se achicaba (de 391 a 367 px de alto en el test). `RadarChart` gana `fitTo`: los lados de los otros radares se dibujan ocultos (`visibility="hidden"`, sin `data-corner`, con valores en 100) y entran en el cálculo del ancho, así los dos radares comparten tamaño. Lo cubre un test e2e nuevo en `my-radar.spec.ts` (AC-13). El ejemplo del catálogo del 0050 no se tocó para no cambiar sus capturas aprobadas.

## Ronda web 5: un rol por jugador (2026-12-26)

- El usuario no quería que un arquero se autoevaluara en los dos radares. Se acordó **un rol por jugador**, Jugador por defecto o Arquero, que **sale de las posiciones**: Arquero es tener solo la posición `GOALKEEPER`. No hay columna ni migración nueva; los valores del otro radar quedan guardados, ocultos, por si la persona vuelve.
- Se descartó una columna `role` explícita, porque necesitaba migración y repetía lo que ya dicen las posiciones.
- El selector Jugador / Arquero se reemplazó por una **fila de rol**: el rol vigente es un botón relleno con tilde ("✓ Jugador"), el otro un botón de texto suave con signo de pregunta ("¿Arquero?"). Cada uno queda siempre en su lado. Tocar el otro abre una confirmación ("¿Cambiar a arquero?", con Cancelar y Cambiar a arquero). El rol se guarda con Guardar.
- El usuario pidió primero que el otro botón se viera "deshabilitado". Se ajustó a texto suave pero legible, porque un control con aspecto deshabilitado parece que no se puede tocar y no cumple el contraste AA.
- Guardar manda solo el radar del rol. Detalles muestra Defensor, Mediocampista y Delantero solo con el rol Jugador; con Arquero, solo los sliders. Volver a Jugador recupera las posiciones de campo que tenía.
- Backend: `saveMyRadar` rechaza `GOALKEEPER` junto con otras posiciones, con el código nuevo `INVALID_POSITIONS` (cambio aditivo del esquema). Se cambió el test de AC-3, que guardaba Defensor y Arquero juntos.
- El backoffice sigue mostrando los dos radares con el selector, para que el operador vea todo.
- Se ajustaron el ADR 0002 (sección 9), el requerimiento y la épica E09 en el lugar.
- No se agregó un estado del catálogo con el diálogo abierto: un diálogo modal vuelve inertes las demás regiones del catálogo y rompe sus capturas.

## Fase mobile (Android e iOS)

- Ubicación del menú de la cuenta en los teléfonos (acordada con el desarrollador, 2026-12-26): la pestaña Perfil abre Mi radar; su barra superior tiene Guardar y el botón "Menú de la cuenta" (los tres puntos de Android, `ellipsis.circle` en iOS) con Cuenta, Mis sesiones y Cerrar sesión. Cuenta y Mis sesiones se abren como páginas encima de Mi radar y se cierran con atrás. Cerrar sesión y Mis sesiones salieron de la página de la cuenta.
- Datos locales: Android (Room) suma las tablas `players`, `self_ratings` y `radar_catalogue` y la columna `users.birth_year`, versión 3 de la base; iOS (SwiftData) suma `PlayerRecord`, `SelfRatingRecord` y `CatalogueRecord`, versión 3 del almacén. Al cambiar la versión la base se rehace vacía (ADR 0014), así que no hay migración local.
- El catálogo de radares se guarda la primera vez que se lee online, para que Mi radar abra sin conexión.
- La mutación devuelve el `Player` sin id de cada autoevaluación, así que las filas locales se identifican por usuario y radar.
- El paso inicial se pide cuando el tipo `players` terminó su primera descarga y no hay un paso cerrado: el backend no devuelve fila de jugador para quien nunca guardó ni omitió.
- Android: `RatingsModule` (Hilt) agrega los dos tipos sincronizados al motor con `@IntoSet`; `FormScreen` ganó título oculto, progreso al guardar, acción a la izquierda y acciones extra; `RadarChart` ganó la foto de fondo y `fitTo`, como en web.
- iOS: target nuevo `FeaturesRatings`; `FormScreen` ganó `FormScreenOptions`. El protocolo `MyRadarAPI` quedó aislado al actor principal: la clase falsa del test usa valores del actor principal, y así hereda ese aislamiento sin tocar el test.
- Se registraron las operaciones nuevas en el backend local (`scripts/register_operations.py local`): 6 nuevas por plataforma.
- Tests viejos cambiados con permiso: "Campo" pasó a "Jugador" en `RadarChartTest` y `RadarChartTests`, y Cerrar sesión pasó al menú en `ProfileAccountTest`, `ProfileSyncTest`, `SocialSignInTest` y sus pares de iOS. Se regrabaron las capturas de `ProfileAccount` de iOS, que ya no muestra esos botones.
- Ronda 2 de mobile: en Android la pestaña Perfil muestra solo la foto, sin la palabra debajo, como iOS; la palabra queda para TalkBack. Con permiso se cambió el test viejo de 0039 que pedía la foto sobre el nombre. De paso apareció un fallo propio del ticket: `AppShell` sin perfil ya no mostraba el selector de idioma (`AppsChooseAnyLanguageTest`); se corrigió en la implementación. La suite completa de Android pasó (630 tests).
- 2026-12-27: Android e iOS aprobados por el usuario en el emulador y el simulador contra el backend local; tarea `0051-my-radar-mobile` cerrada, requerimiento en `done`.
