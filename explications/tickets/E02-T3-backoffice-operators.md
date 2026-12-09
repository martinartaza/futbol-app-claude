# E02-T3 - Operadores del backoffice: notas

Ticket: [`requirements/0012-backoffice-operators.md`](../../requirements/0012-backoffice-operators.md),
tag `v0.2.3`.

## Alternativas y elección

- **Helper de listas**: se copió el de iTuc (`backend/app/core/listing.py` y
  `backend/app/db/listing.py`) en lugar de escribir uno que lea el `ListQuery` de
  GraphQL. iTuc lee las listas por REST con parámetros `sort`, `page` y `f.<columna>`;
  acá `app/api/admin_listing.py` convierte el input `ListQuery` del schema de admin a
  esos mismos parámetros, y del lado web `src/backoffice/data-list/list-input.ts` hace
  la conversión inversa desde la URL. Así el helper y el `DataList` quedan iguales a
  los de iTuc, con sus tests.
- **Textos de la lista**: se usaron los de iTuc ("No hay resultados para estos
  filtros", error sin "Reintentar") en lugar de los que decía el requerimiento, que se
  ajustó.
- **Decisiones del usuario (2026-11-20)**: quitar deja la fila en `removed` y volver a
  agregar el email la reactiva; contraseña de al menos 12 caracteres; todo operador
  tiene el rol `operator`.

## Instalación y configuración

- `uv add argon2-cffi` (hash Argon2id de las contraseñas, `PasswordHasher` con sus
  parámetros por defecto; al ingresar se vuelve a hashear si los parámetros cambiaron).
- Migración `add_backoffice_operators` generada con autogenerate: tablas
  `backoffice_operators` y `backoffice_operator_changes`.
- Web: `data-list/` (`data-list.tsx`, `filter-panel.tsx`, `query.ts`), `list-pager.tsx`
  y `confirm-remove-dialog.tsx` copiados de iTuc a `src/backoffice/`; `shop-time.ts` de
  iTuc pasó a `argentina-time.ts`.

## Problemas y soluciones

- **mypy y `@strawberry.field(extensions=...)`**: con argumentos el decorador queda sin
  tipos ("untyped decorator"). Los resolvers pasaron a ser funciones del módulo,
  asignadas con `strawberry.field(resolver=..., extensions=[...])`.
- **Primer evento publicado por un módulo**: el contrato del import-linter "Outside
  app.events, only the worker entry reaches the event bus internals" se rompe, porque
  `app.events.publish` (la entrada pública) importa el repositorio del outbox y el
  contrato no permite imports indirectos. Con permiso del usuario se le agregó
  `allow_indirect_imports = true` en `backend/pyproject.toml`: importar directo los
  internos sigue prohibido.
- **Choque de nombres en los tests aprobados**: los helpers `call` y `data` tienen un
  parámetro `query`, igual que la variable GraphQL `query` de la lista, y Python
  falla con "got multiple values for argument 'query'". Con permiso del usuario el
  parámetro pasó a llamarse `document`.
- **Dos tests del 0010**: "Operadores" ya no dice "Próximamente"; con permiso del
  usuario esos dos tests e2e usan "Configuración".
- **Reuse guard de la web**: pidió revisar los componentes existentes antes de crear
  `Operators.tsx` y `OperatorDialog.tsx`; son composiciones de la sección con
  `DataList`, `Dialog`, `Input`, `Label`, `Button` y `ConfirmRemoveDialog`.
