# E08-T3 - Protección de la API: notas

Ticket: [`requirements/0045-api-protection.md`](../../requirements/0045-api-protection.md), tag
`v0.8.3`. Fase web (backend, web y backoffice); la fase móvil (AC-12) viene después de
que el usuario apruebe la web.

## Alternativas y elección

- **Quién manda los hashes en el web.** Se eligió que los mande el servidor del web
  (`/api/graphql`, patrón *backend for frontend*): el navegador sigue mandando el texto,
  el servidor lo normaliza, busca su hash en el manifiesto de su build y al backend le
  llega solo el hash. Si la operación no está en el manifiesto, responde
  `UNKNOWN_OPERATION` sin llamar al backend. Las operaciones propias del servidor (tema,
  textos, refresco de sesión, login) también van por hash. La otra opción era que el
  navegador mandara el hash directamente (APQ de Apollo); se descartó porque el
  servidor ya es el único que habla con el backend.
- **La IP del navegador.** El servidor del web reenvía `X-Forwarded-For` con un secreto
  compartido (`X-Web-Proxy-Secret`). El backend solo cree ese encabezado si el secreto
  coincide o si quien llama es un proxy de confianza (`TRUSTED_PROXIES`, la red de
  Traefik). `BACKOFFICE_PROXY_SECRET` pasó a llamarse `WEB_PROXY_SECRET` porque ahora lo
  usa todo el web, no solo el backoffice.
- **La fórmula de costo.** Primero se escribió "cada campo cuesta 1". Con eso, la
  sincronización real de 100 contactos costaba 1001 y quedaba afuera del límite de 1000.
  Se pasó al conteo de nodos de la API GraphQL de GitHub: cuesta 1 cada campo que
  selecciona un objeto o una lista, los escalares cuestan 0, y `first` multiplica lo que
  pide.
- **La sesión de registro.** La clave `OPERATIONS_REGISTRATION_KEY` abre una sesión de
  un rol nuevo, `build`, que solo tiene el permiso `RELEASES`. No se creó un permiso
  nuevo porque un test aprobado fija el conjunto de permisos.

## Instalación y configuración

- Web: `pnpm add @graphql-tools/documents` (imprime una operación de forma canónica,
  para que el texto del navegador y el del manifiesto den el mismo hash).
- Variables nuevas, todas secretas salvo `TRUSTED_PROXIES`:
  - backend `.env`: `WEB_PROXY_SECRET`, `OPERATIONS_REGISTRATION_KEY`,
    `TRUSTED_PROXIES=172.16.0.0/12`;
  - web `.env`: `WEB_PROXY_SECRET`, `OPERATIONS_REGISTRATION_KEY`.
- En los `.env` locales se renombró `BACKOFFICE_PROXY_SECRET` a `WEB_PROXY_SECRET` sin
  cambiar el valor.
- Staging (servidor, `/root/futbol-app/backend/.env`, copia previa en
  `.env.bak-0045`): se agregaron `OPERATIONS_REGISTRATION_KEY` (nueva, aleatoria),
  `WEB_PROXY_SECRET` (el mismo valor que `BACKOFFICE_PROXY_SECRET`, que queda hasta el
  deploy) y `TRUSTED_PROXIES=172.21.0.0/16` (la red `traefik` del servidor). En
  Vercel las carga el usuario a mano: no hay CLI de Vercel en la máquina.
- `.env.release` (raíz, ignorado por git): `OPERATIONS_REGISTRATION_KEY` para
  `release.py` (hoy `RELEASE_ADMIN_URL` apunta a staging), `STAGING_ADMIN_URL` y
  `STAGING_OPERATIONS_REGISTRATION_KEY` para `register_operations.py staging`.
- Fase mobile: en Android, Apollo 5 ya no deja elegir dónde escribe el manifiesto
  (`operationManifest` está deprecado); se usa `operationManifestConnection` con una
  tarea `Copy` (`:app:operationsManifest`, que corre con `preBuild`). En iOS alcanza
  con `operationManifest` y `operationDocumentFormat: ["operationId"]` en
  `apollo-codegen-config.json`, así que la app ni siquiera lleva el texto.
- Después de cambiar una operación mobile hay que registrarla:
  `python3 scripts/register_operations.py local` (o `staging`). Si no, la app recibe
  `UNKNOWN_OPERATION`, porque un hash desconocido nunca puede correr.
- `GRAPHQL_MAX_DEPTH` queda en el `.env` como valor por defecto de la profundidad hasta
  que se guarde el setting.
- Migración `add_registered_operations`, generada con autogenerate: solo crea dos
  tablas, así que es compatible con el commit anterior.
- `scripts/check_operation_costs.py` se sumó a los chequeos del workspace en
  `workflow.json`.

## Problemas y soluciones

- **El hash del codegen tenía prefijo.** La opción `"sha256"` del preset `client`
  generaba claves `sha256:…`. Después, el `documentTransforms` que agregaba `__typename`
  rompía los tipos generados (pedía `__typename` en los datos de los tests). La solución
  fue un plugin propio, `tools/codegen-persisted-documents.mjs`: arma el manifiesto con
  la misma función de Apollo (`addTypenameToDocument`) e imprime cada operación con
  `@graphql-tools/documents`, sin tocar los tipos.
- **Tests viejos con backend simulado.** Varios tests reconocían la operación leyendo
  `query` del pedido; como ahora el servidor manda solo el hash, dejaron de
  reconocerla. Con permiso del usuario se sumó `tests/support/operation-text.ts`, que
  busca el texto en el manifiesto cuando llega solo el hash.
- **`test_ac30` de contactos** pedía `first=500` y ahora se rechaza con
  `PAGE_TOO_LARGE`; con permiso pasó a `first=100`.
- **Ediciones por shell.** Dos archivos de código se editaron por shell en vez de con
  Write/Edit (regla 6): `app_config/service.py` (un heredoc de python) y
  `accounts/dependencies.py` (un `cat >>`). Después pasaron por ruff y los chequeos.
- **"No pudimos conectar con el servidor" en la primera prueba manual.** El web
  arrancó antes que el backend; su registro al arrancar recibió una respuesta vacía
  de Traefik y no volvió a intentar, así que el backend no conocía ningún hash y
  rechazaba todo. `src/instrumentation.ts` ahora reintenta en segundo plano cada 5
  segundos durante 5 minutos y deja en el log cuántas operaciones registró.
- **El formateador borra imports.** Ruff borraba un import agregado antes de su uso; se
  agrega el import después del código que lo usa.

## Otras notas

- El chequeo de cambios incompatibles del esquema va a marcar que `first` perdió su
  valor por defecto en `syncUsers` y `syncContacts`. Lo aceptó el usuario: las apps lo
  mandan.
- Detrás de Traefik, el `X-Forwarded-For` que manda el web llega reescrito: el
  Traefik de staging (v3.6) no tiene `forwardedHeaders.trustedIPs`, así que borra el
  encabezado de quien no es de confianza (Vercel) y pone la IP de Vercel. Se descartó
  configurar Traefik para confiar en Vercel, porque Vercel no tiene IPs de salida fijas.
  El usuario eligió que el web mande además `X-Web-Client-Address` (el patrón
  `True-Client-IP` de los CDN): el backend lo usa solo con el secreto correcto y, si
  no viene, sigue usando `X-Forwarded-For`. Lo usan tanto `/api/graphql` como el
  inicio de sesión del backoffice. Con permiso se sumó un test al AC-8 del backend y
  una línea al AC-9 del web; los tests de E02 no cambiaron.
- `ApiProtectionTest.kt` (Android) recorría solo `graphql/features/`; con permiso pasó
  a `graphql/`, para incluir las 4 operaciones de sesión de `graphql/core/`.
- `release.py` registra antes de escribir archivos: si el registro falla, no queda
  nada a medias. Los dos scripts leen los manifiestos ya generados y, si falta uno,
  dicen el comando que lo genera.
- Tests viejos que quedaron desactualizados con 0044 y se corrigieron en este ticket,
  con permiso del usuario: `profile-account` (el `Me` simulado ahora trae `alias`),
  `social-sign-in` AC-22 (la columna Alias, la pestaña Contactos y Sesiones abierta por
  la URL, porque desde 0044 la pestaña vive en `?tab=`) y `theme-editor` AC-6 (las 17
  entradas nuevas del catálogo).
- **El web de staging rechazaba todo con `UNKNOWN_OPERATION`.** El deploy de Vercel
  había arrancado antes de que se cargara `OPERATIONS_REGISTRATION_KEY`, y sin la
  clave el web saltea el registro sin avisar. Con el siguiente push, Vercel redesplegó
  con la clave y el web se registró solo (web build 1, 35 operaciones). Se habló de
  registrar el web en el build de Vercel, para que un error de configuración rompa el
  build en vez de publicar un web que no anda; quedó como mejora opcional.
- Desde el cierre de este ticket, `android/.env` e `ios/.env` apuntan a staging
  (`BACKEND_URL`), a pedido del usuario. Cada build de depuración con consultas nuevas
  se registra con `python3 scripts/register_operations.py staging`. El interruptor
  `graphql.trusted_documents` queda apagado en staging mientras se desarrolla: así se
  puede probar con Postman mandando el texto.
- Quedan para el cierre de la épica: `app-texts-as-keys` AC-3 y `backoffice-settings`
  AC-8 (cantidad de pestañas, ahora una más con API).
