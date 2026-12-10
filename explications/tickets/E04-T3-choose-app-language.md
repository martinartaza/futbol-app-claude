# E04-T3 - El usuario elige el idioma de la app: notas

Ticket: [`requirements/0026-choose-app-language.md`](../../requirements/0026-choose-app-language.md), tag
`v0.4.3`.

## Alternativas y elección

- **Dónde se elige en Android e iOS**: en el ajuste de idioma por app del sistema
  (Android 13+: Ajustes, Apps, MatchFulbito, Idioma; iOS: Ajustes, MatchFulbito,
  Idioma), como dice el ADR 0011. Ya estaba declarado desde 0024 (`locales_config.xml`,
  `CFBundleLocalizations`), así que en las apps no hubo código nuevo.
- **Dónde va el selector en la web**: en la sección Perfil, bajo su "Próximamente".
  La otra opción era la barra de navegación, pero ahí habría cambiado todas las
  capturas viejas del shell. Perfil es además donde va a quedar la preferencia cuando
  llegue la cuenta (E06).
- **Cómo se guarda**: con una server action de Next.js (`chooseLanguage`) que pone la
  cookie `language` por un año. Al poner una cookie desde una server action, Next
  vuelve a dibujar la ruta, así que no hace falta `router.refresh()`.
- **Nombres de idioma en su propio idioma** (`Español (Argentina)`, `English`),
  práctica de W3C Internationalization: cada uno encuentra el suyo sin importar el
  idioma actual. Por eso la clave `language.name` se resuelve en el idioma de cada
  opción.

## Problemas y soluciones

- **`TextsProvider` guardaba el idioma inicial en su estado** y no tomaba el nuevo al
  volver a dibujar. Ahora, si el servidor manda otro idioma, el proveedor reinicia su
  estado (el patrón de React "ajustar el estado cuando cambia una prop").
- **Un test viejo de 0024** mockeaba solo `headers`: al leer la cookie fallaba todo y
  quedaba en inglés. Se arregló en la implementación: la cookie se lee aparte, con su
  propio `try`.
- **La regla del catálogo** exige una entrada para cada primitivo de `ui/` que usa la
  app, así que `Label` y `NativeSelect` tienen entrada propia. Dos tests viejos con la
  lista exacta de entradas se actualizaron con permiso del usuario.
- **El selector a lo ancho de toda la pantalla** se veía mal en escritorio: quedó
  centrado con `max-w-sm`.
