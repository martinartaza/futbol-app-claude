# E03-T8 - Íconos de la app por versión: notas

Ticket: [`requirements/0022-app-icons-per-release.md`](../../requirements/0022-app-icons-per-release.md),
tag `v0.3.8`.

## Alternativas y elección

- **Dónde escribe el script en Android**: los `activity-alias` tienen que estar en un
  manifest. Se eligió un módulo Gradle propio, `:release-icons` (Android library), cuyo
  `src/main/` es entero generado (manifest con los alias, recursos y el mapa en Kotlin);
  el merge de manifests de AGP suma los alias al de `app`. Se descartó escribir entre
  marcadores dentro del manifest de `app`, porque deja un archivo mitad a mano y mitad
  generado que el guard de edición no puede proteger.
- **Dónde escribe el script en iOS**: un catálogo de assets aparte
  (`ios/App/ReleaseIcons.xcassets/`, Xcode compila juntos todos los catálogos del
  target), un `ios/Config/ReleaseIcons.xcconfig` con
  `ASSETCATALOG_COMPILER_ALTERNATE_APPICON_NAMES` incluido desde `App.xcconfig`, y el
  mapa en `ios/App/Generated/ReleaseIcons.swift`. `project.yml` solo cambia en la
  versión y el número de build, como `build.gradle.kts` en Android.
- **Archivos derivados de un ícono**: `app-icons/<id>/android/foreground-<densidad>.png`,
  `app-icons/<id>/android/monochrome-<densidad>.png` y `app-icons/<id>/ios.png`; la API
  los da como URLs, así que el script no conoce las rutas.

- **Toast y confirmación en el backoffice**: no había toast ni `alert-dialog` en el
  proyecto ni en iTuc, así que, siguiendo el ADR 0010, se agregaron los de shadcn:
  `sonner` (montado una vez en `BackofficeShell`, con "Deshacer" para Quitar) y
  `alert-dialog` (para "Marcar como subida"). Se instalaron con
  `pnpm exec shadcn add sonner alert-dialog` (sin pisar `button.tsx`) y después se
  reescribieron a mano: se sacó `next-themes` (`pnpm remove next-themes`), porque el
  backoffice tiene un tema fijo.
- **Regreso al ícono de siempre en Android**: un trabajo único de WorkManager
  (`androidx.work:work-runtime-ktx` 2.12.0) programado al `endsAt` del tema; sobrevive
  a un reinicio del teléfono. El cambio de alias se hace al pasar a segundo plano
  (`ProcessLifecycleOwner`, `androidx.lifecycle:lifecycle-process`), así el launcher no
  cierra la app mientras se usa.

## Instalación y configuración

- Migración `3fabc8eda497` (tablas `releases`, `release_changes`, `app_icons` y
  `release_icons`), generada con
  `docker compose exec backend alembic revision --autogenerate` y aplicada.
- Caddy (`backend/Caddyfile`) ahora también sirve los PNG de
  `/app-icons/<id>/android/(foreground|monochrome)-<densidad>.png` y
  `/app-icons/<id>/ios.png`.
- `scripts/release.py` lee `RELEASE_ADMIN_URL`, `RELEASE_ADMIN_USER` y
  `RELEASE_ADMIN_PASSWORD` del entorno de la terminal. Contra el backend local con el
  certificado de mkcert, Python necesita la CA de mkcert:
  `SSL_CERT_FILE="$(mkcert -CAROOT)/rootCA.pem"`.
- Los primeros archivos generados salieron de `release.py 1.1.0` contra el backend local,
  con una versión 1.1.0 sin íconos: los dos contadores de build quedaron en 9.

## Problemas y soluciones

- Konsist marcó que `MainApplication` usaba una clase interna de la feature `appconfig`:
  desde afuera de una feature solo se usa lo declarado en su `<Feature>Navigation.kt`,
  así que `AppIconOnBackground` se movió a `AppConfigNavigation.kt`.
- `field_permissions` solo leía los campos raíz; ahora también lee los campos protegidos
  de los demás tipos como `Tipo.campo` (`AdminSeasonalTheme.iconReleases`).
- La preset `client` de GraphQL Codegen enmascara los fragments, así que las operaciones
  de Versiones repiten los campos de la versión en vez de usar un fragment.
- jsdom no tiene `setPointerCapture`, que Sonner usa al tocar un toast: se agregó un
  reemplazo vacío en `web/tests/setup.ts`.
- El tema del backoffice llega hasta `rounded-2xl` (los radios por defecto de Tailwind
  están reseteados), así que la vista previa grande usa ese.

- En local, el contenedor `images` siguió sirviendo el `Caddyfile` viejo (el archivo
  montado se reemplaza al editarlo) y `release.py` falló con 404 al bajar los PNG: se
  resolvió con `docker compose restart images`. En staging, `deploy.sh` tampoco recrea
  ese contenedor, así que después del deploy también se reinicia.
- Probar en el emulador contra el backend local no sirvió: los builds de las apps hablan
  con staging, y el mapa tema → ícono usa los ids del backend del que lee el script.
  La prueba se hizo en staging: deploy del backend, imagen subida por la API admin,
  versión 1.1.0 con el ícono de "hallowen" y `release.py` contra staging (build 11).

## Cómo se probó

- Android: instalado en el emulador; al pasar a segundo plano se habilitó el alias del
  tema y se deshabilitó `.UsualIcon` (`dumpsys package`), y el cajón de apps mostró el
  ícono del tema. El launcher sacó el acceso directo del dock (caso aceptado).
- iOS: probado a mano por el usuario en el simulador.
- `.env.release` (raíz del workspace, ignorado por git) guarda las tres variables de
  `release.py` contra staging, copiadas del `.env` del server.

## Otras notas

- Referencias: *Adaptive icons* de Android (108 dp, zona segura de 66 dp, capa
  monocromática desde Android 13), `activity-alias` con
  `setComponentEnabledSetting(..., DONT_KILL_APP)`, *Alternate app icons* de Apple
  (`setAlternateIconName`), y el merge de manifests de AGP.
