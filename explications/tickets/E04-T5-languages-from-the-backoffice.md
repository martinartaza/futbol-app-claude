# E04-T5 - Idiomas desde el backoffice: notas

Ticket: [`requirements/0028-languages-from-the-backoffice.md`](../../requirements/0028-languages-from-the-backoffice.md),
tag `v0.4.5`.

## Por qué se reabrió E04

Después de probar web y backend, el usuario pidió sumar a E04 lo que estaba en la
épica "Más idiomas" (E16): crear idiomas desde el backoffice, una pestaña por idioma,
elegir el idioma desde Perfil en las tres plataformas y la vista de traductor. E16 se
borró y su contenido pasó a E04 (tickets 0028 a 0032).

## Decisiones

- **Dónde se guardan los idiomas**: como settings declarados de `app_config`
  (`language:<tag>` con `fallback` y `status`), no en una tabla nueva. Así heredan la
  caché, el historial (`app_setting_changes`) y el evento de cambio, sin migración.
- **Lista cerrada**: 12 idiomas de escritura latina, izquierda a derecha, cada uno con
  su nombre en sí mismo (`Português (Brasil)`).
- **Estados**: `draft` → `active`, e `inactive`. La etapa de testers llega con los
  testers (E06).
- **Versión de textos**: cambia también cuando cambia un idioma, así las apps vuelven a
  pedir.
- **`bundled` de un idioma creado** en `catalogueTexts`: es el texto que muestra sin
  traducción (el de su respaldo), así "Restablecer" y el placeholder salen solos.

## Problemas

- Un script que reemplazaba un bloque del servicio buscó `async def add_theme(` y
  encontró primero la del `Protocol`, duplicando media clase; se quitó el bloque
  repetido y los tests pasaron.
