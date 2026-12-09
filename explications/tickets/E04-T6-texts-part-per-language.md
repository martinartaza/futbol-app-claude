# E04-T6 - Una pestaña por idioma en Textos: notas

Ticket: [`requirements/0029-texts-part-per-language.md`](../../requirements/0029-texts-part-per-language.md),
tag `v0.4.6`.

- `TextsPart` pide `languages` (el mismo query de la sección Idiomas) para el nombre de
  cada pestaña y para saber qué idiomas son creados. No hizo falta tocar el backend:
  `catalogueTexts` ya trae un valor por idioma no inactivo desde 0028.
- Sin traducción, la pestaña lleva un punto "Sin traducir" y el editor queda vacío con
  el texto del respaldo como placeholder.
- El placeholder no usa la extensión `Placeholder` de TipTap (no está instalada): el
  editor recibe `aria-placeholder` y un párrafo detrás mientras `editor.isEmpty`.
