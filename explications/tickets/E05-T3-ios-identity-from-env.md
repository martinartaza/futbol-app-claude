# E05-T3 - La identidad de iOS desde ios/.env: notas

Ticket: [`requirements/0035-ios-identity-from-env.md`](../../requirements/0035-ios-identity-from-env.md), tag
`v0.5.3`.

## Alternativas y elección

- **Cómo llega el `.env` a Xcode**: Xcode no lee `.env`, sí archivos `.xcconfig`. Se
  genera `Config/Local.xcconfig` con un script; el archivo ya existía (lo editaba el
  desarrollador a mano) y ahora es generado.
- **Cuándo se corre el script**: como `preGenCommand` de XcodeGen, así cada
  `xcodegen generate` lo refresca sin un paso aparte, y al principio de
  `tools/run-tests.sh`.
- **`#include` obligatorio**: `App.xcconfig` incluye `Local.xcconfig` sin `?`, así un
  archivo faltante corta el build en vez de compilar con un bundle id vacío.

## Instalación y configuración

- `ios/.env` (git-ignorado) con `APP_BUNDLE_ID`, `APP_DISPLAY_NAME`, `BACKEND_URL`
  (escrita normal, `https://…`) y `APP_STORE_URL` (vacía hasta tener la app en la App
  Store, con la cuenta de desarrollador).
- El script escribe `//` como `/$()/`, porque en un `.xcconfig` `//` empieza un
  comentario; antes había que escribirlo a mano.

## Problemas y soluciones

- El script se escribió sin arreglos asociativos: macOS trae Bash 3.2 y XcodeGen lo
  corre con ese.
- Dos tests de UI en inglés (`AppTextsUITests`) fallan en el simulador del desarrollador
  antes y después del cambio (se probó sobre el commit del 0032 con `git stash`): la app
  guarda el idioma elegido a mano en Perfil (`es-AR`) y esa elección gana sobre
  `-AppleLanguages`. No es parte de este ticket; queda anotado para el cierre de la
  épica.

## Otras notas

- `release.py` (corrido en el ticket de Android) dejó el contador de build en 12 en
  `project.yml`; se versiona con este ticket.
