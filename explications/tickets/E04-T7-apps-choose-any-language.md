# E04-T7 - Las apps siguen el idioma del sistema y se elige cualquier idioma: notas

Ticket: [`requirements/0030-apps-choose-any-language.md`](../../requirements/0030-apps-choose-any-language.md),
tag `v0.4.7`.

- El idioma por defecto se busca en orden en los idiomas del dispositivo o del
  navegador: primero la etiqueta exacta, después el mismo idioma base (`pt-PT` da
  `pt-BR`), y si no hay nada, `en`. Es el *lookup* de RFC 4647 con un paso de idioma base.
- La elección queda en el dispositivo: DataStore en Android, `UserDefaults` en iOS y la
  cookie `language` en la web. "Idioma del sistema" la borra.
- Un idioma elegido que después se desactiva muestra su respaldo: la app pide
  `texts(idioma)`, que el backend sigue respondiendo mientras el idioma está inactivo.
- En Android e iOS el query `Texts` pide `fallback` y `fallbackOverrides` solo para un
  idioma creado (`@include(if: $created)`). Así las respuestas de los idiomas incluidos
  no cambian, y las pruebas viejas que las simulan siguen valiendo.
- Fuente: Inter no traía Latin Extended-A (ő, ł, č…). Se rearmó desde el release
  Inter 4.1 con fonttools: `varLib.instancer` con `opsz=14`, `subset` con los
  caracteres viejos más los dos rangos, y se copiaron de la fuente vieja los nombres de
  familia, las métricas de Windows, `gasp` y `prep`. Copiar la tabla `name` entera rompía
  las instancias de peso en iOS (los títulos salían sin negrita): hay que conservar los
  nombres de las instancias de la fuente nueva.
- `scripts/fonts.py` lee la tabla `cmap` (formatos 4 y 12) sin dependencias. Quedan
  afuera el guion suave y `ŉ`, que Unicode desaconseja y que Inter no trae.
- Pruebas viejas cambiadas con permiso: la lista del catálogo de iOS (0015) y el valor
  esperado del campo Idioma en la e2e de 0026, con sus dos capturas regrabadas. La
  captura de la web ya estaba desactualizada desde 0027 (campo angosto): la tolerancia
  de Playwright la dejaba pasar.
