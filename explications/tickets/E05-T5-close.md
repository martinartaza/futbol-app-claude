# E05-T5 - Cierre de la E05: notas

Ticket: [`requirements/0037-close-e05.md`](../../requirements/0037-close-e05.md), tag
`v0.5.5`.

## Problemas y soluciones

- **Suite completa**: fallaban solo dos tests de UI de iOS en inglés
  (`AppTextsUITests`), también sobre el commit del 0032. La app guarda el idioma
  elegido en Perfil (`language` en UserDefaults) y en el simulador había quedado
  `es-AR`, que gana sobre `-AppleLanguages`. Se arregló en el test: lanza la app con
  `-language <>`, un dato vacío en el dominio de argumentos que oculta la elección
  guardada solo en esa ejecución. La app no cambió y la preferencia del simulador quedó
  igual.
- **Revisión de arquitectura**: los tests de identidad afirmaban los valores de este
  producto (con una marca `identity-ok` para saltear el chequeo); ahora afirman que cada
  valor existe y tiene buena forma, así funcionan igual en la base y en cualquier
  proyecto nuevo. `check_identity.py` dejó de nombrar la ruta vieja del paquete, busca
  palabras completas (un nombre corto como `base` no choca con `app.base`, y se rechaza
  si es parte del namespace) y ahora también revisa `scripts/`, `tests/` y `.claude/`.

## Otras notas

- Suite completa en verde: Android, iOS, web, backend (402) y workspace (187).
- La revisión preguntó si Android debía exigir `.env` en vez de `local.properties` para
  correr sus checks: sí, `requires` pasó a `.env`.
