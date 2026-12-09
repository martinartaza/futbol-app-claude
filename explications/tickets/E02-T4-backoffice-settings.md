# E02-T4 - Configuración del backoffice: notas

Ticket: [`requirements/0013-backoffice-settings.md`](../../requirements/0013-backoffice-settings.md),
tag `v0.2.4`.

## Alternativas y elección

- **Decisiones del usuario (2026-11-20)**: cada guardado escribe historial
  (`app_setting_changes`) y un evento `app_config.settings_changed`; la callback
  `/accounts/oauth/<proveedor>/callback` del backend queda fija desde ahora; activar un
  proveedor exige Client ID y un secret legible; la web mantiene su versión mínima.
- **Formularios de proveedor**: el `ProviderForm` de iTuc
  (`login-providers-settings.tsx`), uno por pestaña en lugar de los bloques con
  "Configurar"; la callback pasó de `<code>` a un `Input` de solo lectura con su
  etiqueta, para que se lea y se copie igual.

## Instalación y configuración

- `uv add cryptography` (Fernet para los secrets).
- `SETTINGS_ENCRYPTION_KEY` en el `.env` del backend: una clave Fernet por entorno,
  generada con
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
  Si cambia, los secrets guardados pasan a "No se puede leer: cargalo de nuevo".
- `BACKEND_HOST` (ya estaba para Traefik) ahora también lo lee el backend, para armar la
  callback URL que muestra el backoffice.
- Migración `add_app_setting_changes` generada con autogenerate: tabla
  `app_setting_changes` y columna `app_settings.updated_by_operator`.
- La caché de configuración ahora vence a los 30 segundos (ADR 0007 §5); antes solo se
  vaciaba al escribir.
- Web: `copy-button.tsx` copiado de iTuc a `src/backoffice/`.

## Problemas y soluciones

- **Historial con valores vacíos**: una columna JSONB guarda `null` de JSON en lugar de
  `NULL` de SQL; se declaró `JSONB(none_as_null=True)` en `old_value` y `new_value`.
- **Imports quitados por el formateador**: al agregar un import antes de usarlo, ruff
  lo borra (F821 después); se agregó después del uso.
- **Dos tests del 0010**: con Configuración hecha ya no queda sección "Próximamente".
  Con permiso del usuario, "Configuración shows Próximamente" pasó a "Configuración
  opens its section" (espera la pestaña "GitHub") y la captura "Próximamente" se borró
  con sus dos PNG.
- **Contrato de independencia de módulos**: `app_config/admin_api.py` necesitaba
  `Permission` y `requires`, que vivían en `backoffice_auth/permissions.py`, y un
  módulo no puede importar internos de otro. Con permiso del usuario el archivo pasó a
  `backend/app/core/backoffice_permissions.py` (como `Actor`), y los tres tests de
  backend del backoffice cambiaron esa línea de import. Se actualizaron el ADR 0007 y
  la skill `backend-architecture`.
- **Un desliz**: `app_config/schemas.py` se editó una vez desde la shell (regla 6); se
  verificó después con ruff y mypy.

- **"No se pudo cargar la configuración" al probar a mano**: la página pide
  `loginProviders` y `minimumVersions` en una operación; GraphQL resuelve los dos campos
  a la vez sobre la misma sesión de SQLAlchemy, que no admite dos consultas simultáneas
  ("This session is provisioning a new connection; concurrent operations are not
  permitted"). Los tests pedían cada campo por separado. Se agregó un test con los dos
  campos juntos y la carga de la caché pasó a hacerse de a una (`asyncio.Lock` en el
  servicio).
