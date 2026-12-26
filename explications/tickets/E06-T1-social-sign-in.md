# E06-T1 - Login social, sesiones y auth gate: notas

Ticket: [`requirements/0038-social-sign-in-and-auth-gate.md`](../../requirements/0038-social-sign-in-and-auth-gate.md),
tag `v0.6.1`.

## Alternativas y elección

- **Cómo se abre el login del proveedor.** Se barajaron el SDK nativo de cada proveedor
  (Credential Manager de Google en Android, con su hoja propia) y el navegador del
  sistema con el backend como intermediario (RFC 8252, OAuth 2.0 for Native Apps, con
  PKCE de RFC 7636 entre la app y el backend). Se eligió el navegador del sistema para
  todos los clientes y proveedores: un solo flujo, sin SDK de proveedores en las apps, y
  GitHub no tiene SDK nativo. En Android se ve como una hoja de Custom Tabs y en iOS como
  la hoja de `ASWebAuthenticationSession`.
- **Por qué no un iframe o un WebView.** El desarrollador preguntó si el login podía ir
  en un iframe modal. Google bloquea el login dentro de WebViews (error
  `disallowed_useragent`, desde 2016) y Google y GitHub prohíben mostrarse en iframes
  (`X-Frame-Options`), porque la app podría leer la contraseña. La hoja del navegador del
  sistema se ve como un modal pero la app no puede leer lo que se escribe.
- **La web.** Se barajaron navegar en la misma pestaña y una ventana emergente chica.
  Se eligió el popup (unos 500 por 600) que avisa a la página con `postMessage`, solo
  del mismo origen, y se cierra; si el navegador lo bloquea, sigue en la misma pestaña.
- **La sección Usuarios del backoffice.** Se barajó dejarla para el ticket de testers o
  hacerla en este ticket. Se eligió hacerla ahora, de solo lectura (lista y detalle con
  Datos y Sesiones, permiso `USERS` para los dos roles): la regla del ADR 0007 pide la
  sección del backoffice en el mismo ticket y sirve para ver usuarios y sesiones
  mientras se prueba el login.
- **Las credenciales de Google y GitHub.** Ya se guardaban en el backoffice desde el
  requerimiento 0013 (habilitado, client id y secret encriptado, con la callback URL
  `https://<host del backend>/accounts/oauth/<proveedor>/callback`). Los adaptadores las
  leen con una sola función pública de `app_config`; no hay variables nuevas para eso.

## Instalación y configuración

- Variables nuevas del backend: `ACCESS_TOKEN_SIGNING_KEY` (firma de los access tokens),
  `SIGN_IN_REDIRECT_URIS` (destinos aceptados: `<APP_ID>:/oauth`,
  `<APP_BUNDLE_ID>:/oauth` y `https://<WEB_HOST>/api/auth/callback`) y
  `DEVELOPMENT_LOGIN` (solo en `local`; el arranque falla si está en otro entorno).
- Usuarios de prueba en local: `python -m app.modules.accounts.seed_test_users`
  (Jugador 1 a Jugador 10).

- Dependencias nuevas: `pyjwt` y `httpx` en el backend (`uv add`), `androidx.browser`
  (Custom Tabs) en Android. iOS usa `AuthenticationServices` del sistema y la web
  `node:crypto`.
- En local, `backend/.env` tiene una clave de firma generada, los destinos de Android
  (`<APP_ID>:/oauth`) y de la web local, y `DEVELOPMENT_LOGIN=true`.
- El `schema.graphql` exportado incluye los campos del login de desarrollo
  (`testUsers`, `signInAsTestUser`) para que los clientes generen sus operaciones; el
  servidor solo los sirve con `DEVELOPMENT_LOGIN=true`.
- iOS: las operaciones de sesión viven en `Core/Operations/` (se sumó esa ruta a
  `apollo-codegen-config.json`), porque el `SessionManager` está en `Core`.

## Problemas y soluciones

- **El formateador borraba imports.** Ruff quita un import que todavía no se usa; los
  imports se agregaron después de escribir el código que los usa.
- **El refresh compartido en la web.** Un primer intento reusaba el resultado de un
  refresh durante 30 segundos y se filtraba entre tests y pedidos; quedó solo
  "un refresh en vuelo por token" (se borra al terminar). Es por instancia del
  servidor: con varias instancias, dos refresh simultáneos del mismo dispositivo pueden
  cruzarse y el segundo cerrar la sesión por reuso.
- **Perfil dejó de ser "Próximamente".** En Android, el perfil se pasa al `AppShell`
  como un slot desde `MainActivity`, para que el shell no pida un view model de Hilt en
  sus vistas previas ni en sus tests; en iOS, lo mismo con un `AnyView`.
- **`DEVELOPMENT_LOGIN` en `.env` rompía los tests.** Los tests arman una configuración
  de staging y leen `backend/.env`; con el login de desarrollo ahí, la validación los
  rechazaba. Pasó a `compose.override.yml`, que solo se usa en local.
- **El Keychain en los tests de iOS.** Los tests del paquete corrían sin app y el
  Keychain respondía `-34018` (falta de entitlement). Pasaron a un bundle de tests
  alojado en la app (`SkeletonTests` en `project.yml`, corrido por
  `tools/run-tests.sh`); dentro de la app el área segura corre las vistas unos 7 puntos,
  así que todas las capturas de iOS se grabaron de nuevo.
- **Detekt en Android.** `SignInRedirects` pasó de `AccountsNavigation.kt` a
  `core/auth` (un archivo de navegación no puede tener una sola clase con otro nombre).

## Otras notas

- Los tests de tiempo (código de 1 minuto, intento de 10 minutos, 90 días de sesión) mueven
  las fechas guardadas al pasado o emiten un token en un momento pasado; nunca esperan.
