# E03-T9 - Cierre de la E03: notas

Ticket: [`requirements/0023-close-e03.md`](../../requirements/0023-close-e03.md), tag
`v0.3.9`.

## Alternativas y elección

- **Si una imagen sirve para un uso (F-9).** El hallazgo proponía que la consulta
  `images` recibiera el uso. Pero `images` no puede importar `app_config`, porque lo
  impiden los contratos de import-linter, y la regla (cuadrada, 32 o 1024 px) es de
  `app_config`. Por eso se eligió una consulta propia de `app_config`,
  `imageFits(use, imageIds)`. El selector la pide después de traer la biblioteca, con
  los ids de las imágenes listas.
- **Fuentes incluidas (F-10).** Se probó deducir la lista de las fuentes que nombran
  los tokens `fontFamily`, para no tocar los fixtures de los tests. Se descartó porque
  así cualquier fuente quedaba "incluida", y un test aprobado exige que una fuente no
  incluida haga fallar el chequeo. Quedó una lista declarada en
  `font.family.$extensions.bundled`, y los árboles de prueba la declaran (con permiso).
- **Un solo cliente Apollo en iOS (F-12).** La app no importa Apollo, así que en lugar
  de pasar el cliente, `MainApp.repositories` arma los dos repositorios sobre un único
  cliente.

## Problemas y soluciones

- **Suite completa.** Fallaron tests viejos que quedaron desactualizados por cambios
  aprobados de la épica: permisos `THEMES` y `RELEASES`, mocks sin `resolvedOverrides`
  y el origen shadcn/ui de las primitivas. Se cambiaron con permiso (F-1 a F-5).
- **Revisión de arquitectura.** Dejó los hallazgos F-6 a F-18. Todos se resolvieron en
  este ticket, salvo F-17, que quedó como pregunta abierta de la E06, y F-18, que se
  escribe como bug después del cierre.
- **Script dañado.** Al probar la variante de F-10 se borraron por error las funciones
  que estaban entre `bundled_fonts` y `validate` en `scripts/sync_contracts.py`. Se
  recuperó desde la copia que los tests de pytest dejan en su carpeta temporal y se
  comparó con `diff` antes de restaurarlo.
- **Tests que piden cambio.** Además de los ya aprobados, aparecieron dos grupos más:
  la lista de entradas del catálogo, por `DetailScreen`, y los árboles de tokens de
  cuatro archivos del workspace, por la lista de fuentes. Se cambiaron con permiso.
- **F-18, consulta con dos listas (bug B001).** GraphQL resuelve en paralelo los campos
  raíz y todos comparten la única sesión del request; `AsyncSession` no admite dos
  operaciones a la vez. El usuario pidió arreglarlo dentro del cierre. Se eligió una
  sesión que hace sus operaciones de a una (`SerialAsyncSession`, un `asyncio.Lock`)
  frente a resolver los campos de a uno, que anulaba el agrupamiento de los
  DataLoaders, y frente a una sesión por campo, que rompía la transacción única.
  `scalars` no se envuelve porque llama a `execute`, y envolverla trabaría el lock.
- **Screenshot inestable de Temas.** Al cerrar, falló una vez la captura de la lista de
  temas (0020). La referencia estaba grabada antes de que las miniaturas terminaran de
  dibujarse y, si alguna llegaba antes, la imagen no coincidía. Ahora el test espera a
  que las miniaturas estén dibujadas, y las capturas se volvieron a grabar con ellas
  completas (con permiso). Pasó cinco veces seguidas.

## Otras notas

- La migración `45002b0a7195` (FK de `app_icons.image_id` y `release_icons.status`) se
  aplicó en local. En staging se aplica con el próximo deploy.
