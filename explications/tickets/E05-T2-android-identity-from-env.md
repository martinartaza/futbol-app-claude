# E05-T2 - Android bajo app.base y su identidad desde android/.env: notas

Ticket: [`requirements/0034-android-identity-from-env.md`](../../requirements/0034-android-identity-from-env.md), tag
`v0.5.2`.

## Alternativas y elección

- **Paquete del código**: Kotlin no puede tomar el `package` de una variable, así que se
  separó `namespace` (fijo, `app.base`, elegido por el usuario) de `applicationId` (del
  `.env`). Es la separación que Android permite desde AGP 7.
- **`rootProject.name`**: `base` y no `app`, porque una raíz con el mismo nombre que su
  módulo `:app` le da a los dos proyectos las mismas coordenadas en Gradle.
- **Regenerar `release-icons`**: el módulo lo escribe `release.py` y los hooks prohíben
  editarlo a mano. Se barajó una edición mecánica única o correr el generador; el
  usuario eligió correr `python3 scripts/release.py 1.1.0` contra staging. Efecto: el
  contador de build compartido pasó de 11 a 12 (solo tiene que crecer; lo último
  publicado es 7).

## Instalación y configuración

- `android/.env` (git-ignorado) con `APP_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL` y
  `BACKEND_URL_RELEASE`; los dos URLs se copiaron de `local.properties`, que ahora solo
  guarda `sdk.dir` (las dos líneas viejas se pueden borrar).
- `build.gradle.kts` lee el `.env` con un lector propio de líneas `KEY=value`; sin el
  archivo, o sin `APP_ID` o `APP_DISPLAY_NAME`, Gradle se corta con "copy .env.example to
  .env". `-PenvFile=<ruta>` lee otro archivo (lo usan los tests).
- El nombre del launcher sale de `resValue("string", "app_name", ...)`, que necesita
  `buildFeatures { resValues = true }` en AGP 9.

## Problemas y soluciones

- Después de mover los paquetes, Hilt falló con "Could not find class file for
  com.sebastianartaza.fulbito.MainApplication": eran salidas viejas del build. Se
  resolvió con `./gradlew clean` una vez.
- `check_identity.py` encontró "fulbito" en el docstring de un test del backend recién
  al quedar versionado (los archivos sin seguimiento no se revisan); se corrigió el
  docstring y se rehízo el commit local del 0033.

## Otras notas

- La mudanza se hizo con `git mv` (71 archivos de Kotlin reescritos: `package`, `import`
  e imports reordenados), así git conserva la historia de cada archivo.
- `AppIconsPerReleaseTest` separa el namespace (nombres de alias y de la actividad) del
  paquete instalado (`BuildConfig.APPLICATION_ID`).
- Los 129 tests de Android pasan sin cambiar ninguna captura de pantalla.
