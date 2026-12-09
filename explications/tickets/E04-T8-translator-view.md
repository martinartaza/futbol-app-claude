# E04-T8 - La vista del traductor: notas

Ticket: [`requirements/0031-translator-view.md`](../../requirements/0031-translator-view.md),
tag `v0.4.8`.

- El backend responde todas las claves del contrato en un solo query admin,
  `languageTexts(language)`. Cada clave trae su lugar (`where`), el texto del idioma de
  referencia, el texto sin override y el override.
- La referencia es el respaldo de un idioma creado. Para un idioma incluido es el otro
  incluido: `en` para `es-AR` y `es-AR` para `en`.
- La vista agrupa por lugar y reusa el editor de la parte Textos del catálogo
  (`LanguageEditor`, ahora exportado). Así guardar y restablecer funcionan igual en los
  dos lugares, con la misma mutación `saveText`.
- No se usó `DataList`: es una tabla paginada, y acá cada clave lleva un editor
  completo. La búsqueda y el filtro "Solo sin traducir" filtran en el cliente, porque
  el contrato tiene pocas decenas de claves.
- Al guardar, la vista actualiza su copia de la clave, así el conteo "N de M
  traducidos" y el filtro siguen sin volver a pedir los datos.
