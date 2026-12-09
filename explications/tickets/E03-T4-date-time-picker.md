# E03-T4 - DateTimePicker: notas

Ticket: [`requirements/0018-date-time-picker.md`](../../requirements/0018-date-time-picker.md), tag
`v0.3.4`.

## Alternativas y elección

- **Selector propio o el de cada plataforma**: se eligió el nativo de cada una
  (Material 3 en Android, `DatePicker` de SwiftUI en iOS, `Calendar` de shadcn en web),
  porque es el que la gente ya conoce y trae accesibilidad y teclado resueltos. El
  componente propio es solo el campo (etiqueta, valor, error), igual en las tres.
- **Formato de fechas**: lo da la plataforma a partir de un *skeleton* CLDR (UTS #35):
  `ddMMyyyy` y `HHmm` dan `25/10/2026` y `20:30` en es-AR
  (`getBestDateTimePattern` en Android, `setLocalizedDateFormatFromTemplate` en iOS,
  `Intl.DateTimeFormat` en web). Cuando llegue la capa de textos (E04), basta con
  cambiar el idioma.
- **Zona horaria**: un parámetro `timeZone`, por defecto la del dispositivo. El
  backoffice usa la de Argentina.

## Instalación y configuración

- Web: `pnpm dlx shadcn@latest add calendar popover` instaló `react-day-picker` 10 y
  `date-fns` 4 y copió `calendar.tsx` y `popover.tsx`. La CLI preguntó si pisaba
  `button.tsx` y se le contestó que no, para conservar el nuestro de iTuc. Los archivos
  copiados importaban `cn` desde `"cn"`; se corrigió a `@/lib/utils`.
- `scripts/catalogue.py` ahora genera la documentación de todas las entradas del
  catálogo, aunque la app todavía no importe el componente.
- Tokens nuevos `date-time-picker.*` en `design-tokens/base.json`, generados con
  `scripts/sync_contracts.py`.

## Problemas y soluciones

- **Web, foco del calendario**: al abrir con Enter, el foco iba a "Ir al mes anterior"
  y no al día. Se arregló en dos partes: `initialFocus={false}` en el popover con
  `autoFocus` en el calendario, y el `ref` que DayPicker usa para enfocar el día, que
  la copia de shadcn de `CalendarDayButton` creaba pero no pasaba al botón.
- **Web, modo hora**: `RangeError: Invalid time value` al calcular los días límite
  cuando el límite es una hora. Se resolvió con un control que solo calcula días
  cuando el valor tiene día.
- **Web, popover al costado**: dentro del diálogo de Temas, con una ventana de 720 px,
  el calendario se abre a la derecha del campo y no debajo. Se midió en un navegador
  real: es la colisión de Base UI, porque no hay lugar ni arriba ni abajo. No es un
  error.
- **Android, idioma del calendario**: en Robolectric (en-US), el diálogo de Material
  salía en inglés ("Select date"). Ahora los diálogos se dibujan con la configuración
  del idioma de la app (`InAppLanguage`), igual que el campo.
- **Android, detekt**: el archivo superaba las 11 funciones y el método 60 líneas.
  Se separó en `DateTimeDialogs.kt`, `DateTimePicker.kt` (con `PickerField`) y
  `DateTimePickerPreviews.kt`. Este último lleva `@file:Suppress("TooManyFunctions")`
  porque son 11 estados del catálogo. No hay token de ancho de borde, así que se usa
  `Dp.Hairline`.
- **Capturas del catálogo**: el test del catálogo del 0015 (web e2e e iOS) también
  saca una captura por cada entrada, así que DateTimePicker tiene sus capturas ahí y
  también en las del 0018.

## Otras notas

- En web, los estados "Abierto" del catálogo dibujan `DateTimePickerPanel` dentro del
  cuadro, porque el popover se abre en un portal y quedaría fuera de la captura.
- En iOS el calendario gráfico muestra fecha y hora en el mismo panel, dentro de una
  hoja con Cancelar y Aceptar. En Android son dos diálogos seguidos.
- Prueba a mano: el usuario lo probó en web (Temas). En Android e iOS lo va a probar
  cuando una pantalla de la app lo use; el ticket se cerró el 2026-11-27.
