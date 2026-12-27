# E09-T1 - RadarChart y RadarSliders: notas

Ticket: [`requirements/0050-radar-chart.md`](../../requirements/0050-radar-chart.md), tag
`v0.9.1`.

## Alternativas y elección

- **Cantidad de lados**: se habló de un rango de 3 a 10 lados; el usuario lo corrigió:
  el radar tiene los seis lados de EA Sports FC, y el código toma la cantidad de los
  datos para poder seguir un cambio (EA agrega un lado o lo decidimos nosotros) con la
  edición de pocos archivos. Un test dibuja un séptimo lado para probarlo.
- **El switch Campo / Arquero**: el usuario propuso un booleano "mostrar switch"; se
  eligió un parámetro opcional con las opciones, la elegida y el cambio (sin él no se
  dibuja ni deja lugar), para no tener un "flag argument" (Martin Fowler) que pueda
  quedar sin datos. Control segmentado (Apple HIG "Segmented controls", Material 3
  "Segmented buttons").
- **Promedio**: el ADR 0002 decía promedio bayesiano; se cambió por la media simple
  con el conteo de votos, porque en un grupo de amigos cada voto se conoce.

## Instalación y configuración

- Web: `pnpm dlx shadcn@latest add slider toggle-group` (estilo base-nova, Base UI)
  creó `src/components/ui/slider.tsx`, `toggle.tsx` y `toggle-group.tsx`; iTuc no los
  tiene (ADR 0010: iTuc, después shadcn). Cambios mínimos: `cn` desde `@/lib/utils`,
  `bg-white` por `bg-background`, los `rounded-[min(...)]` por `rounded-md` (la regla
  `no-literal-style`), y el bloque de documentación de cada función (el catálogo lo
  pide).
- Como la app importa esos tres primitivos, el catálogo pide una entrada para cada uno:
  `Slider`, `ToggleGroup` y `ToggleGroupItem`.
- Textos: 36 claves `radar.*` en `texts/base.json` y tokens `radar-chart.*` y
  `radar-sliders.*` en `design-tokens/base.json`; después `python3
  scripts/sync_contracts.py`.

## Problemas y soluciones

- **Sliders invisibles en jsdom**: el `Slider` de shadcn usa `thumbAlignment="edge"`,
  que oculta el thumb hasta medir el layout; jsdom no mide, así que el input quedaba
  oculto para Testing Library. `RadarSliders` pasa `thumbAlignment="center"`.
- **Arrastre en varios pasos**: escalar el lado desde los valores ya redondeados de cada
  paso acumulaba redondeo (Ritmo 40/60 arrastrado al centro quedaba 3/6 en lugar de
  4/5). El arrastre escala siempre desde los valores del momento en que empezó, así el
  resultado no depende del camino.
- **El test de arrastre del navegador** apuntaba a coordenadas fuera de la pantalla:
  el estado "Vinculado" queda abajo de los otros dos y hay que hacer scroll antes de
  medir.

- **El servidor de desarrollo local no encontraba `@/components/radar`** (Next.js
  "stale", Turbopack): la carpeta nueva no llegó al watcher del contenedor montado desde
  macOS. Se resolvió con `docker compose restart web` desde `web/`.

- **Margen de los sliders**: el usuario vio en web que `RadarSliders` quedaba pegado a la
  izquierda mientras el radar trae el aire de sus etiquetas; se propuso dejar el margen
  a la pantalla, pero decidió que el componente lleve el suyo (token
  `radar-sliders.padding-inline`, 16 px), para que radar y sliders queden alineados bajo
  el mismo margen de pantalla. Al regenerar las capturas, `--update-snapshots` solo
  reescribe las que superan el umbral de diferencia (1 %); una captura larga con un
  corrimiento chico necesita `--update-snapshots=all`.

- **Radar chico**: con los nombres al costado de cada esquina y lejos de ella, el
  hexágono usaba poco más de la mitad del ancho (radio 110 en un cuadro de 400). El
  usuario lo marcó en web; los nombres pasaron arriba o abajo de su esquina, pegados a
  ella, inclinados hacia afuera en las esquinas laterales para no pisar los bordes, y el
  radio pasó a 150 (36 % más grande). En una segunda vuelta el ancho del cuadro se ajusta a las
  etiquetas reales (se miden con `getBBox` después de dibujar, y otra vez cuando cargan
  las fuentes), simétrico para que el radar siga centrado; sin layout, como en jsdom, se
  usa el cuadro completo.

## Otras notas

- `scaleSide`: escala proporcional, recorte en 1 y 100 repartiendo el resto
  (water-filling) y redondeo por mayor resto (Hamilton) hasta que el lado muestra el
  valor pedido. Los casos de la tabla del requerimiento se verificaron con un script
  antes de escribir los tests.

## Fase móvil: iOS

- Archivos en `ios/Packages/UI/Radar/`: tipos (`RadarTypes`), la lógica (`ScaleSide`), la vista (`RadarChart`), el dibujo (`RadarPlot`), los sliders (`RadarSliders`) y el catálogo (`RadarCatalogue`).
- El ancho que se ajusta a las etiquetas se resolvió con un `Layout` propio de SwiftUI (`RadarPlotLayout`): mide cada etiqueta y agranda el hexágono hasta que la más ancha toca el borde, igual que el `getBBox` de la web y el `Layout` de Compose.
- VoiceOver: cada manija es un elemento ajustable (`accessibilityAdjustableAction`) que sube o baja de a 5.
- El lint de iOS no acepta pesos de letra literales: por eso se agregaron los tokens `radar-chart.label.weight`, `radar-chart.value.weight` y `radar-sliders.heading.weight`, que también usa Android.
- Los sliders del catálogo van dentro de un `ScrollView`: si no, la captura los mostraba cortados arriba.
- La primera corrida de los tests de captura siempre "falla", porque graba la referencia; la segunda pasa.

## Fase móvil: Android

- **Límite de la JVM en `Tokens`**: con los tokens del radar, la `data class Tokens` generada pasó los 255 lugares de argumentos que admite un método de la JVM (cada `Color` ocupa dos, porque es un `ULong` envuelto) y los tests caían con `ClassFormatError: Too many arguments`. Con el OK del usuario, el generador ahora arma una `class Tokens` que guarda un mapa por nombre de token y lee cada propiedad tipada una sola vez; cada tema arma sus valores en una función propia, para que ningún método generado pase los 64 KB. El código que usa los tokens no cambió. Se adaptaron las aserciones de `tests/test_sync_contracts_android.py`. La otra opción que se habló, una clase por componente (`tokens.radarChart.gap`), cambiaba todos los usos.
- El test de idiomas (AC-10) llamaba dos veces a `setContent`, y Compose no lo permite; con el permiso del usuario ahora dibuja los dos idiomas en una sola composición.
- Capturas: `./gradlew :app:recordRoborazziDebug --tests app.base.RadarChartTest` (el test común no graba).
- El `Slider` de Material 3 dibuja un punto al final de la pista; se sacó con `drawStopIndicator = null` para que se vea como en la web.
- Las vistas previas de los sliders van con `verticalScroll`: si no, en la captura los últimos sliders quedaban encimados.
