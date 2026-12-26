# E08-T7 - Cierre de la E08: notas

Ticket: [`requirements/0049-close-e08.md`](../../requirements/0049-close-e08.md), tag
`v0.8.7`.

## Qué encontraron la suite completa y la revisión

La suite completa (`tdd.py suite`) y el `architecture-reviewer` dieron 21 hallazgos;
corrigiendo aparecieron tres más (F-22 a F-24). La tabla y el detalle de cada arreglo
están en el ticket. En resumen:

- **Regresiones de la E08**: faltaban entradas del catálogo (0048); el test de
  invitaciones de Android terminaba antes de la escritura en Room (0047, el mismo
  problema que el 0048); tipos de Apollo en un view model de Android (0046); piezas del
  0047 importadas por `MainActivity` fuera de la entrada pública de la feature.
- **Tests viejos desactualizados a propósito** (cambiados con permiso del usuario, uno
  por uno): listas fijas de la web (pestañas, catálogo, grupos de tokens); el test de
  textos sin proveedor de Apollo; el test de idiomas que leía el texto de la consulta
  cuando desde el 0045 la web manda solo el hash (`operationText`); el menú del
  backoffice con "Live"; Contactos y Notificaciones ya no son "Próximamente" (web e
  iOS); `WEB_HOST` en `android/.env.example`; la regla de capas de iOS, que ahora acepta
  dependencias entre features sin ciclos.
- **Regresiones reales del 0044 que encontró la suite**: la `Snackbar` del catálogo web
  era `fixed` y su estado no ocupaba lugar (se dibuja dentro de `OverlayFrame`); la
  campana de iOS perdió el rasgo `isSelected` de accesibilidad que tenía el ítem de
  navegación del 0007.
- **Refactors del revisor**: `LiveService` (`app/live/service.py`) para el cupo por IP y
  el límite por usuario del WebSocket, y para la cifra del backoffice; dos contratos de
  import-linter para `app.live`; los clientes piden 50 sugerencias y el servidor recorta
  con `visible_max`; las URLs de la página de invitación en la feature de red; los tipos
  `PersonView` y `SuggestionView` derivados de los generados.

## Alternativas y elección

- **Metadatos de la página `/i/[token]`**: el revisor pedía moverlos a la feature. Se
  probó y se volvió atrás: el índice `@/features/network` lo importan componentes de
  cliente y `previewText` usa `next/headers`, así que arrastraba código de servidor al
  navegador. Quedaron en la ruta, como `/i/[token]/image`; a la feature pasaron solo las
  URLs (`invitationLinks`), que son código puro.
- **El consumer de eventos en vivo (F-19)**: el revisor pedía pasar `notify` por el
  puerto `LiveChannel`. No se cambió: el consumer ya recibe la función inyectada y
  `app/consumers.py` es el punto de ensamblado, como con `build_storage`.
- **Transacciones**: el WebSocket (abrir y olvidar una conexión), el latido del hub y la
  consulta `suggestions` (que escribe el lote del día) quedaron como excepciones
  aprobadas por el usuario de la regla "una transacción por request", escritas en la
  skill `backend-architecture`.

## Problemas y soluciones

- **Docker (OrbStack) colgado**: la primera corrida del backend dio 622 errores, todos
  por tiempo de espera. `orb restart docker` también se colgó; se cerró OrbStack
  (`osascript -e 'quit app "OrbStack"'`) y se abrió de nuevo (`open -a OrbStack`), sin
  borrar volúmenes. Después el backend pasó completo: 799 tests.
- **Detekt `TooManyFunctions`**: al mover las piezas del 0047 a `NetworkNavigation.kt`
  el archivo pasó el máximo de funciones. Como la regla de Konsist acepta cualquier
  `*Navigation.kt` de la feature como entrada pública, se creó `InviteLinksNavigation.kt`.
- **Capturas del catálogo web**: las pantallas de la E08 nunca habían tenido captura
  base porque el test se cortaba antes (en la `Snackbar`); se grabaron y se revisaron a
  ojo.
