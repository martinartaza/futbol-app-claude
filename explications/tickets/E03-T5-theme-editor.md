# E03-T5 - Editor de temas: notas

Ticket: [`requirements/0019-theme-editor.md`](../../requirements/0019-theme-editor.md), tag
`v0.3.5`.

## Alternativas y elección

- **Cómo sabe el contrato qué es Paleta, Roles o componente.** Se pensó en una lista fija
  de grupos en `sync_contracts.py`, pero entonces cada grupo nuevo de roles obligaría a
  tocar el script. Se eligió marcarlo en `base.json`: `$extensions.kind` en el grupo de
  primer nivel (`palette` en `color`, `space`, `radius`, `icon`, `font`; `role` en
  `team` y `radar`). Los tokens sueltos de primer nivel son roles, y el resto de los
  grupos, componentes.
- **Qué dibujan los frames de Paleta y Roles.** Un tablero de muestras: colores como
  cuadrados con su nombre, dimensiones como barras y pesos con un texto de ejemplo.
- **Cómo llega el borrador al frame del tema.** Por `window.postMessage` (HTML Living
  Standard), con el mismo origen. El frame avisa que está listo
  (`theme-draft-ready`) y la página le manda los valores resueltos.
- **Guardar con versión.** *Optimistic Offline Lock* (Fowler, PoEAA): el guardado manda
  la versión leída y se rechaza con `VERSION_CHANGED` si otro operador guardó antes.
- **Referencias**: se aceptan en todos los tipos, siempre que el token referido sea del
  mismo tipo y no sea `backoffice.*`. El panel las ofrece solo para colores.

## Problemas y soluciones

- En web, `Button` y `DateTimePicker` dibujan los nombres shadcn (`bg-primary`,
  `rounded-lg`), no sus tokens de componente, porque el backoffice los usa con su tema
  fijo. En el frame web, entonces, un cambio de `button.*` o `date-time-picker.*` no se
  ve. Las capturas de AC-9 usan `Navigation`, que en web sí dibuja sus tokens. Las dos
  entradas declaran `nativeOnlyTokens` y el panel lo avisa ("sus cambios se ven en
  Android e iOS").
- El formateador de Python (ruff con fix al editar) borra los imports que todavía no se
  usan. En `service.py` los imports se agregaron al final, cuando el código ya los usaba.
- El hook de React (`react-hooks/set-state-in-effect`) no deja poner "cargando" dentro
  del efecto. El estado de carga se deriva de la última respuesta (tema y número de
  recarga), y el borrador vive en un componente con `key` por tema, así que cambiar de
  tema arranca un borrador limpio sin efectos que reseteen estado.
- El marco del catálogo es un componente cliente: importar `@/core/theme` (que exporta
  también código de servidor con `cacheLife`) rompía el build. Importa directo
  `@/core/theme/override-style`.
- Salir del catálogo con cambios sin guardar: `beforeunload` para cerrar o recargar la
  pestaña, y un listener de clic en captura sobre `document` que pregunta antes de
  seguir un link fuera de `/catalogue` (los links de Next respetan `preventDefault`).
- detekt rechazó el `withOverrides` de Kotlin escrito como un `when` de 204 ramas
  (complejidad ciclomática), y partirlo en funciones chocaba con `TooManyFunctions`. El
  generador escribe una tabla `"token" to { value -> … }` y `withOverrides` la consulta
  por nombre. El usuario aprobó cambiar las líneas de los tests que esperaban `->` y,
  en Swift, `public let` en vez de `public private(set) var`.
- La web local apuntaba al backend remoto (`BACKEND_ADMIN_URL`), que no tenía 0019: el
  panel mostraba "No se pudieron cargar los tokens". Para probar, la web local tiene
  que apuntar al backend local.
- A pedido del usuario, el panel de tokens va debajo de los dos marcos, en una grilla.
- Los snapshots de iOS se graban en la primera corrida (que falla) y pasan en la
  segunda; Roborazzi graba con `-Proborazzi.test.record=true`; Playwright con
  `--update-snapshots=missing`.
