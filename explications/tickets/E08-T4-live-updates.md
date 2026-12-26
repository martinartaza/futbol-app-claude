# E08-T4 - Actualizaciones en vivo: notas

Ticket: [`requirements/0046-live-updates.md`](../../requirements/0046-live-updates.md), tag
`v0.8.4`.

## Alternativas y elección

- **Autenticación del socket en la web.** El navegador no tiene el token (está en
  cookies `HttpOnly` del servidor de Next.js) y Vercel no sostiene WebSockets. Se
  barajaron una cookie compartida entre la web y el backend (descartada: los dominios no
  son fijos y staging usa `vercel.app`) y un ticket de un solo uso pedido por el servidor
  de Next.js. Se eligió el ticket (ticket-based WebSocket authentication).
- **Varias pestañas.** El usuario propuso el modelo de WhatsApp ("abierto en otra
  pestaña, ¿cuál usar?"). Se eligió un solo socket por navegador compartido entre
  pestañas (Web Locks y `BroadcastChannel`): cuesta lo mismo y todas las pestañas siguen
  andando.
- **Límite de conexiones.** El usuario fijó 2 (teléfono y notebook). Para que una
  reconexión no quede rechazada mientras el socket muerto sigue contado, la conexión
  nueva cierra la más vieja (`4409`).
- **Historial de conexiones.** Se graba ya el pico por hora; el gráfico, las alertas y
  la sección propia quedan para la épica E18 (Monitoring), creada como idea.
- **Variable del dominio web.** El usuario notó que `LIVE_ORIGINS` repetía el valor de
  `IMAGES_UPLOAD_ORIGINS`: se renombró a `WEB_ORIGINS`, una sola variable para las subidas
  y el socket.

## Instalación y configuración

- Backend, dependencias de desarrollo para los tests: `httpx-ws` (sockets sobre
  `ASGIWebSocketTransport`) y `asgi-lifespan` (arrancar el lifespan de la app en los
  tests), con `uv add --dev`.
- Staging, 2026-12-21: se agregó `WEB_ORIGINS=https://futbol-app-web.vercel.app` en
  `/root/futbol-app/backend/.env` junto a `IMAGES_UPLOAD_ORIGINS` (copia previa en
  `.env.bak-2026-12-21`). La variable vieja se borra después del deploy del 0046
  (expand and contract, ADR 0015).

## Otras notas

- La tabla `live_processed_events` del borrador se quitó: los consumidores ya registran
  los eventos procesados en `event_processed`.

## Problemas y cómo se resolvieron (fase web)

- **Protocolo a mano.** El manejador WebSocket de Strawberry no permite decidir las
  credenciales, los límites ni los códigos de cierre propios (`4401`, `4403`, `4409`,
  `4429`). Se apagó (`subscription_protocols=()`) y `app/api/live_router.py` habla
  `graphql-transport-ws`; la suscripción igual corre por `Schema.subscribe`, así que
  aplican las extensiones (versión mínima, trusted documents, límites de forma).
- **Una conexión de base por suscripción larga.** Las extensiones leen la base al
  arrancar la suscripción; para no retener una conexión del pool mientras el socket
  vive, el resolver de `myUpdates` llama a `release()` y cierra esa sesión antes de
  esperar señales.
- **Error de trusted documents en el socket.** Una extensión que rechaza la operación
  lanza la excepción en vez de devolver un `PreExecutionError`; el relay la convierte
  en el mensaje `error` del protocolo.
- **Contrato de arquitectura.** `app.api` no puede importar SQLAlchemy: se agregó el
  alias `DatabaseSession` en `app/db/session.py` y el router usa `sessionmaker_of`.
- **Hash en el navegador.** El manifiesto se calcula con `node:crypto`, que no existe en
  el navegador; el socket calcula el hash de `MyUpdates` con Web Crypto y la misma
  impresión canónica, sin mandar el manifiesto al cliente.
- **Para probar en local**, ni el backend ni el worker se recargan solos:
  `docker compose restart backend worker` desde `backend/`, para que carguen el socket
  y el consumidor `live.updates`. La web también: `docker compose restart web` desde
  `web/`, porque registra su manifiesto de operaciones al arrancar
  (`instrumentation.ts`). Sin eso el backend rechazaba `IssueLiveTicket` como operación
  no registrada, `/api/live-ticket` respondía 502 y el socket nunca se conectaba; la
  campanita y las listas quedaban con lo que tenían en caché.
- **Lista vieja al abrir Solicitudes** (prueba en web): la campanita subía al instante,
  pero Solicitudes mostraba las invitaciones viejas. El aviso refrescaba solo las
  pantallas abiertas; la lista estaba cerrada y al abrirla Apollo la leía de la caché
  (`cache-first`). Se agregó al requerimiento que una pantalla de red abierta después
  vuelve a leer al abrirse, un test nuevo aprobado por el usuario, y `use-people.ts` y
  `PersonScreen.tsx` pasaron a `cache-and-network` (stale-while-revalidate, RFC 5861):
  muestra lo que hay y lo reemplaza por lo del servidor. Persona además no escuchaba
  `CONTACTS`; ahora sí.

## Fase móvil

- **El contador de la campanita viene del backend** en Android e iOS (0044), no de la
  base local; por eso el aviso `CONTACTS`, además de correr el sync, vuelve a pedir el
  número.
- **Android**: OkHttp ya estaba como dependencia; el socket es `newWebSocket` con el
  subprotocolo `graphql-transport-ws` y los encabezados `X-Client-Platform` y
  `X-Client-Version` (el backend los usa para el control de versión). Los tests usan
  `MockWebServer` con `webSocketUpgrade`, un servidor real en memoria.
- **Problema**: los tests de los disparadores con `runTest` no veían nada porque
  `advanceUntilIdle()` no corre tareas de `backgroundScope` cuando no quedan otras;
  se cambió a `runCurrent()` con permiso del usuario.
- **Detekt** marcó 8 parámetros en el constructor de `LiveConnection`; el usuario
  aprobó `@Suppress("LongParameterList")` en ese constructor.
- **iOS**: Apollo genera las operaciones dentro de `GraphQLSchema`; el socket real es
  `URLSessionWebSocketTask` detrás del protocolo `LiveSocket`, y en los tests un socket
  falso en memoria. Con Swift 6 y iOS 17, leer un `AsyncStream` con el iterador a mano
  no compila (`next(isolation:)` es de iOS 18); el socket falso lee con `for await`.
- SwiftLint corrigió solo `count == 0` a `isEmpty` en un test, y no compilaba porque el
  view model no es una colección; quedó `count < 1`.
- `MainApp.swift` llegó al límite de 400 líneas: la fábrica del socket y la del sign-in
  pasaron a `MainApp+Factories.swift`.
