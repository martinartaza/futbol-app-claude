# E09-T3 - Tarjeta de jugador: notas

Ticket: [`requirements/0052-player-card.md`](../../requirements/0052-player-card.md), tag
`v0.9.3`.

## Alternativas y elección

- **Media general**: promedio simple de los seis lados contra pesos por posición (como
  EA FC). El usuario eligió el promedio simple; la media por posición quedó como
  posible requerimiento de una épica futura.
- **Posición con varias marcadas**: mostrar una principal (otro dato y otra pantalla)
  contra todas en orden fijo. Se eligió todas, en orden DEF · MED · DEL, y ARQ en la
  tarjeta de arquero.
- **Dos equipos**: una tarjeta con los dos radares superpuestos contra dos tarjetas lado
  a lado (no entran en un teléfono). Una sola, sin foto ni posición y con marco neutro.
- **Valores en las puntas**: con la fila de valores, las puntas muestran solo el nombre
  del lado; la punta que se arrastra muestra su valor mientras tanto. Es una opción de
  `RadarChart` (`cornerValues`), que por defecto sigue como en el 0050.
- **Umbrales de nivel**: en el catálogo del backend, como los pesos (son datos del
  negocio), y no en el código de cada cliente.

## Problemas y soluciones

- **Tintes en oscuro**: el marco es un `div` con el color del nivel y padding, y adentro
  otro con el tinte. Con un tinte semitransparente se veía el color del marco por debajo
  y la tarjeta entera quedaba dorada. Se usaron tintes opacos en oscuro (el color del
  nivel al 20 % sobre la superficie oscura, calculado a mano).
- **Tests del 0051**: con permiso del usuario se adaptaron siete verificaciones que
  leían el valor en la punta (ahora se leen en la fila de la tarjeta), el catálogo falso
  ganó `levels` y `shortLabelKey`, y se volvieron a grabar las seis capturas de
  `MyRadarScreen` en los dos temas.

## Fase web: ronda 1 de correcciones

- El usuario comparó con una carta de EA FC y pidió tres cosas: fondo degradado, un
  marco con forma de carta (no un rectángulo) y tamaño fijo.
- **Forma propia**: esquinas de arriba cortadas en diagonal y abajo una punta suave,
  con un `clip-path: polygon(...)` que comparten el marco y su interior (token
  `player-card.cut`, 28 px, y `padding-bottom` para el lugar de la punta). No se copió
  la silueta ni las texturas de EA: la tarjeta tiene diseño propio.
- **Degradado** vertical por nivel, de `tint` a `tint-end`, cada uno emparejado con el
  texto que va encima para el control de contraste.
- La media va directo sobre el degradado y la posición en una pastilla del color del
  marco.
- **Tamaño fijo**: la fila reservaba la línea de la diferencia solo cuando había una,
  así que la tarjeta crecía al aparecer el primer +5. Ahora cada celda guarda siempre
  ese lugar (con un texto invisible) y todas las líneas tienen la misma altura.

- **Generador de textos**: `player-card.label` es la primera clave con cuatro variables y
  su accesor de Python pasaba los 100 caracteres, así que ruff fallaba en el archivo
  generado. `scripts/texts.py` ahora corta la línea como lo haría `ruff format`.
- **`RadarLegend`**: al exportarlo para la tarjeta, el control del catálogo pidió su
  entrada; se agregó con una y dos series.

## Fase web: ronda 2 de correcciones

- El usuario quería de fondo las cartas de oro, plata y bronce de EA FC. Se le explicó
  que son arte de EA (silueta, planchas en diagonal, franja) y que publicarlas expone la
  app a un reclamo en las tiendas, aunque las haya hecho otra IA. Se le armó un prompt
  para una carta propia (chaflán recto, panal de hexágonos, cancha) y con su IA generó
  un diseño original; se le pidió sacar el hexágono grande (chocaba con el radar).
- **Dibujado en código, no como imagen**: el diseño final se dibuja con CSS y SVG en
  capas recortadas a la misma silueta (bisel de `edge-light` a `edge-dark`, línea
  oscura, metal cepillado con brillo diagonal, panal en unidades de pantalla y línea
  divisoria clara), con los colores de cada nivel en tokens. Así funciona en blanco y
  oscuro, no se pixela y se puede llevar igual a Android e iOS.
- Contraste: el rojo y el azul de la fila en blanco son más oscuros que los del radar
  (`#A3241D`, `#155A9E`) para pasar AA sobre el metal claro; los metales en oscuro se
  oscurecieron hasta que el rojo claro pasara AA.

## Fase web: ronda 3 (pruebas sobre la rama)

- La ronda 2 quedó guardada en la rama `0052-player-card-web` de los cinco repositorios
  para poder probar otras ideas y elegir.
- Foto más nítida: en la tarjeta la foto va sin el velo del color de fondo y las series
  del radar sin relleno, solo con el contorno, así la foto se ve a través del hexágono.
  Son dos opciones nuevas con valor por defecto igual que antes (`veil` en el fondo y
  `filled` en `RadarChart`).

- Ronda 4: los nombres de las puntas, solo en la tarjeta, más grandes, en negrita y cada
  uno sobre una pastilla (oscura en blanco, clara en oscuro). La pastilla se mide con
  `getBBox` del texto ya dibujado, y se vuelve a medir cuando cargan las fuentes.

## Otras notas

- `PlayerHeader` deja el nombre opcional: Mi radar lo muestra en la tarjeta y debajo
  queda solo la línea del año de nacimiento.
- `RadarChart` gana también `legend` (por defecto visible) y exporta `RadarLegend`, para
  que la tarjeta dibuje la leyenda debajo de su fila.
- Paletas nuevas `color.bronze`, `color.silver` y `color.gold`; los marcos pasan el
  control de contraste AA en blanco y oscuro.
- La parte fija de Mi radar ahora es más alta (unos 550 px a 390 de ancho), así que en
  un teléfono estándar quedan menos sliders a la vista con Detalles abierto.
