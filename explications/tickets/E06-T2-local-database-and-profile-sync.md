# E06-T2 - Base local, sincronización del perfil y foto del proveedor: notas

Ticket: [`requirements/0039-local-database-and-profile-sync.md`](../../requirements/0039-local-database-and-profile-sync.md), tag
`v0.6.2`.

## Alternativas y elección

- **La foto entra en este ticket y no en el 3.** La idea original era sincronizar
  solo el nombre, pero el usuario señaló que así no había nada visible para probar la
  sincronización sin señal. Se trajo la copia de la foto del proveedor (ADR 0009 §7) a
  este ticket; al ticket 3 le queda editar el nombre y cambiar la foto.
- **Una consulta de sync por tipo (`syncUsers`) en lugar de una `sync` única.** Cada
  tipo tiene su propio cursor; paginar varios tipos con un solo cursor complica el
  keyset, y cada épica suma su consulta sin tocar las demás.
- **Cerrar sesión sin señal.** Se tomó como excepción a "escrituras solo online": borra
  todo en el dispositivo al instante y avisa al servidor solo con red, sin reintento.
- **Cómo sabe el cliente cuál es su usuario.** Leer el `sub` del access token acopla el
  cliente al formato del token (los access tokens son opacos para el cliente, RFC
  9068); se agregó `User.isMe` al API y la base local busca la fila propia por él.
- **Dónde viven las entidades de Room.** Room necesita todas las entidades en la clase
  `@Database`, que está en `core`, y las reglas de Konsist no dejan que `core` importe
  una feature. Se siguió el patrón de *Now in Android* (Google): entidades y DAOs en
  `core/database`; los repositorios de cada feature los usan. En iOS los `@Model` sí
  viven en la feature, porque el contenedor se arma en la app con la lista de modelos.

## Instalación y configuración

- `uv add alembic-utils`: la función `set_sync_xid()` y el trigger `<tabla>_sync_xid`
  se declaran en código (`PGFunction`, `PGTrigger` en `app/db/sync.py`), se listan en
  `DATABASE_ENTITIES` (`app/models/__init__.py`) y `alembic/env.py` los registra con
  `register_entities`; así `alembic revision --autogenerate` los crea y los compara
  como a las tablas.
- `alembic/env.py` tiene un `render_item` que escribe el tipo `Xid8` con su import, para
  que la migración generada no haya que tocarla.
- Después de agregar la dependencia hay que reconstruir las imágenes del backend
  (`docker compose build`): `migrate`, `backend` y `worker` tienen cada una la suya.

## Problemas y soluciones

- **Migración editada a mano (corregido).** La primera versión de la migración se generó
  con autogenerate y después se le agregaron a mano el trigger (`op.execute`), el
  import del tipo `xid8` y el nombre de la FK. El usuario lo frenó: las migraciones
  salen solo de las herramientas. Se bajó la migración, se borró, se declaró el trigger
  con `alembic_utils`, se configuró el render del tipo en `env.py`, se nombró la FK en
  el modelo y se regeneró sin tocar el archivo. La base de tests quedó marcada con la
  revisión borrada y se vació su esquema (`DROP SCHEMA public CASCADE`) para que los
  tests la migren de nuevo.
- asyncpg tiene codec binario para `xid8` y espera un `int`, no texto: los cursores
  comparan con `CAST(<int> AS xid8)`.
- Token `avatar.size` renombrado a `avatar.diameter`: `sync_contracts.py` convierte
  todo token que termina en `size` en tamaño de texto de Tailwind (`--text-*`);
  `diameter` queda como espaciado (`size-avatar-diameter`).
- Web: el `Avatar` de shadcn (Base UI) muestra el `<img>` recién cuando la imagen cargó,
  y las iniciales mientras tanto; el test aprobado espera el `<img>` con su `src` de
  entrada, así que el `Avatar` es propio, con `next/image` `unoptimized` como el resto
  del proyecto (el backend ya entrega las variantes WebP).
- Android: Room 2.8.5 (`room-runtime`, `room-ktx`, `room-compiler` por KSP). Hilt
  encontró un ciclo `SessionManager` → `ApolloClient` → `ApolloUsersType` →
  `SyncEngine` → `SessionManager`; se cortó con `dagger.Lazy<SyncEngine>` en
  `AuthModule` (la sesión solo necesita el motor al terminar).
- Android: sin conexión el shell ya no muestra el error de conexión, abre las secciones
  (que leen la base local) y vuelve a chequear `health` cuando vuelve la red
  (`MainActivity`). Con red y backend caído sigue mostrando el error.
- iOS: cada versión de esquema vive en su archivo (`local-v<N>.store` en Application
  Support/local) y al abrir se borran los de otras versiones. El ciclo sesión → cliente
  → tipo sincronizado → motor se resolvió con `StoreWiper` en `MainApp`, que recibe el
  motor después de crear la sesión. `onEnd` de `SessionManager` es un cierre `async`
  común, no `@MainActor`: Swift 6 no deja convertir el cierre no `Sendable` del test a
  uno `@MainActor`. Los UI tests (`BACKEND_STUB=healthy`) sincronizan un usuario fijo,
  "Jugador 1".
- iOS: `run-tests.sh` corre todo el bundle `SkeletonTests`, así que aparecieron los tests
  viejos afectados (listas del catálogo y capturas de `ProfileAccount`). El usuario
  autorizó corregirlos. Igual que en Android, el test del borrado verificaba solo el
  último cursor, y se cambió para verificar la secuencia completa `[nil, "c1", nil, "c1"]`.
- Web: dos tests de `component-catalogue.test.tsx` fallan desde 0038 (`SignInScreen`
  dibujado sin cliente Apollo); se confirmó sin los cambios de este ticket y quedan para
  el cierre de la épica.

- El test de iOS superaba las 400 líneas que permite SwiftLint (`file_length`): se
  juntaron casos en tests parametrizados y se reusaron los fakes de sesión del 0038
  (`FakeSessionAPI`, `MemoryTokenStore`), que están en el mismo bundle de tests.

## Otras notas
- Prueba a mano: el simulador de iPhone tenía instalada una compilación vieja (anterior
  al ticket), por eso no aparecía la foto; se recompiló e instaló. Una cuenta creada
  antes del despliegue no tiene foto (el consumidor solo escucha `user_created` e
  `identity_linked`): se borró la cuenta de GitHub en local y en staging y se volvió a
  entrar. La web local y Android usan backends distintos (local y staging).
- Staging: el backend se desplegó desde la rama `0039-profile-sync`
  (`./tools/deploy.sh 0039-profile-sync`) antes de cerrar el ticket, para probar Android.
- Cierre: la entrada del catálogo web de `SignInScreen` recibe un cliente Apollo con los
  proveedores en caché (`ApolloLink.empty()`), y el test de la 0015 que esperaba
  «Próximamente» se reemplazó, con permiso del usuario, por uno que verifica el título y
  un botón por proveedor.
