# E03-T6 - Lista de temas con miniatura y Duplicar: notas

Ticket: [`requirements/0020-themes-list-miniature-and-duplicate.md`](../../requirements/0020-themes-list-miniature-and-duplicate.md),
tag `v0.3.6`.

## Alternativas y elección

- **Miniatura**: se eligió el frame real del catálogo web (entrada `AppShell`, estado
  "Inicio") en la base del tema con sus overrides resueltos, achicado a 160 × 100, en
  lugar de una muestra de círculos con los colores principales. El frame real no agrega
  código de dibujo, nunca queda desactualizado y muestra el conjunto (fondo, tarjetas,
  botones); la muestra de colores era más liviana pero decía mucho menos. Se acepta que
  muestra el inicio de web, no el de Android ni el de iOS.
- **Origen de un duplicado**: se guarda en una columna nueva `source_id` de
  `seasonal_theme_changes` (solo en las filas `duplicated`) y también va en el evento.
  La otra opción era ponerlo solo en el evento, sin migración, pero el historial que se
  audita no diría de qué tema salió la copia.
- **Fechas al duplicar**: quedan vacías. Correrlas un año acertaba en Navidad pero se
  equivocaba en fechas que cambian cada año (Copa América, fin de temporada).

## Instalación y configuración

- Migración `d889318b2624_seasonal_theme_changes_source`, generada con
  `alembic revision --autogenerate` dentro del contenedor del backend.
- Después de exportar el schema de admin: `python3 scripts/sync_contracts.py` desde la
  raíz y `pnpm codegen` en `web/`.

## Problemas y soluciones

- **La foreign key sin nombre**: la primera migración generada no podía bajar
  (`drop_constraint(None, ...)`), porque el modelo no tiene convención de nombres. Se le
  puso nombre a la foreign key en el modelo y se volvió a generar.
- **La miniatura se veía oscura mientras cargaba**: el documento del iframe sigue el
  modo del dispositivo hasta que `CatalogueFrame` fuerza `data-theme` al hidratarse, así
  que en modo oscuro un tema de base blanca aparecía negro un instante (se vio en una
  captura del 0017). `useFrameValues` ahora avisa cuándo el frame dijo que está listo, y
  hasta entonces la miniatura queda invisible y el recuadro muestra el fondo de la base.
- **Los tests del 0017 imitaban la respuesta vieja**: sus temas de prueba no traían
  `resolvedOverrides` y la miniatura fallaba. Con permiso del usuario se agregó
  `resolvedOverrides: []` y se volvieron a grabar las capturas de la lista.

## Otras notas

- "Tema duplicado" se confirma en una línea `role="status"` arriba de la lista, como
  confirma la configuración del backoffice; el backoffice no tiene un toast.
