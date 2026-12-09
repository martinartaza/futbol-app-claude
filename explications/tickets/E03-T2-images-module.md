# E03-T2 - Módulo de imágenes: notas

Ticket: [`requirements/0016-images-module.md`](../../requirements/0016-images-module.md), tag
`v0.3.2`.

## Alternativas y elección

- **Reusar el módulo `media` de iTuc o seguir el ADR 0009.** iTuc recibe la foto por
  multipart en el backend, la procesa en el momento, la sirve con FastAPI y guarda
  nombres de archivo sin tabla de imágenes. Se siguió el ADR 0009 (subida firmada,
  worker, tabla `images`, keys con el id, servidor estático) y de iTuc se copia lo que
  encaja: el procesamiento con Pillow (`_webp_files`: orientación, sin EXIF, alfa, perfil
  de color, WebP 85), el límite de 50 millones de píxeles, los helpers de tests y el
  formulario de subida de `mail-image-gallery.tsx`.
- **Uso al subir o uso al elegir.** La primera versión pedía un *purpose* al subir
  (`theme_asset`), con tipos, tamaño y variantes propios. Al probarlo, el usuario
  prefirió que la imagen se suba sin decir para qué es: cada uso (decoración, ícono,
  avatar) lista y valida las imágenes que cumplen sus requisitos al elegirlas. Por eso
  todas las imágenes siguen las mismas reglas (JPEG, PNG, WebP o HEIC, hasta 10 MB),
  tienen las mismas cinco variantes WebP (`XS` 128, `S` 256, `M` 512, `L` 1280, `XL`
  1920) y un **master** WebP sin pérdida de hasta 2048 px que no se sirve; se guardan
  ancho, alto, transparencia y formato para que los usos filtren. Los PNG del ícono
  (T6) salen del master. ADR 0009 §3 a §7 editado en el lugar.
- **Subir varias a la vez.** iTuc ya tenía subida múltiple con arrastrar y soltar
  (`model-gallery.tsx`), pero de a una y con un solo "Subiendo N de M". Se tomó de ahí
  el soltar y su texto, y se agregó lo que el usuario pidió: hasta 20 por tanda, 3 en
  paralelo (cola con concurrencia limitada, como `parallelUploads` de Dropzone.js o
  `limit` de Uppy) y el estado de cada archivo. Cada archivo usa su propia URL
  firmada; el backend no cambió.
- **Servidor estático: Caddy o nginx.** Se eligió Caddy: los headers `immutable` y el
  filtro de rutas se escriben en pocas líneas (ADR 0009 §6 editado).
- **Limpieza.** Como ninguna tabla referencia imágenes todavía, este ticket solo vence
  las subidas sin confirmar a las 24 horas; el barrido de no referenciadas llega con T5.
- **Permiso `IMAGES`.** Lo tienen el super admin y los operadores: moderar es trabajo de
  todos los días (decisión del usuario, 2026-11-23).

## Instalación y configuración

- `uv add --dev pillow pillow-heif` en rojo, para que los tests generen imágenes; en
  verde pasan a dependencias de ejecución.
- Variables nuevas en `backend/.env`: `STORAGE_BACKEND`, `IMAGES_DIR`, `IMAGES_BASE_URL`,
  `IMAGES_SIGNING_KEY`, `IMAGES_HOST`, `IMAGES_UPLOAD_SECONDS`.
- Host local de imágenes `img.local-fulbito`: va en el certificado de mkcert y en
  `/etc/hosts`, como los otros hosts locales.
- En verde: `uv remove --dev pillow pillow-heif && uv add pillow pillow-heif`;
  `docker compose up -d --build` (la imagen necesita Pillow); migración con
  `alembic revision --autogenerate -m "add_images"`; `strawberry export-schema` del
  schema admin; `scripts/sync_contracts.py` y `pnpm codegen` en web.
- `IMAGES_UPLOAD_ORIGINS` (CORS de la subida): el backend no tenía CORS porque la web
  le habla desde su servidor; la subida, en cambio, sale del navegador directo al
  backend.
- El `Caddyfile` vive en `backend/`; Caddy sirve el volumen `images` en solo lectura y
  solo responde `images/<id>/(xs|s|m|l|xl).webp`, con `immutable`; el original, el
  master y todo lo demás es 404 (probado con `wget` dentro del contenedor).

## Problemas y soluciones

- **El formateador borró imports.** Al agregar un import y su uso en dos ediciones
  separadas, `ruff --fix` del hook borró el import todavía sin uso. Solución: import y
  uso en la misma edición.
- **`<img>` no pasa ESLint** (`@next/next/no-img-element`). La miniatura usa
  `next/image` con `fill` y `unoptimized`: las variantes ya son WebP chicos.
- **El worker no tenía jobs periódicos.** Se agregó `Job(name, every, run)` en
  `app/events/jobs.py`; el worker los corre en su ciclo, uno por intervalo y en su
  propia transacción (excepción anotada en el skill `backend-architecture`).
- **Migración de la segunda ronda.** Como la migración era de este ticket y no estaba
  commiteada, se hizo `alembic downgrade -1`, se borró el archivo y se generó de nuevo
  (sin `purpose`, con `format`, `has_alpha` y `master_key`). La base de tests quedó en
  la revisión vieja: se borraron sus dos tablas y se volvió `alembic_version` a la
  revisión anterior, y los tests la migraron solos.
- **Capturas que no se actualizaban.** `--update-snapshots` solo reescribe las que
  fallan, y cambiar el texto de una columna queda bajo el 1% de diferencia que tolera
  la configuración: se usó `--update-snapshots=all`.
- **Transparencia real.** Un PNG RGBA puede tener todos los píxeles opacos: `has_alpha`
  mira si el canal alfa tiene algún valor menor a 255 (`ImageOps.invert(alpha).getbbox()`).
- **Pillow como dependencia en rojo.** Los tests generan imágenes con Pillow; se agregó
  como dependencia de desarrollo en rojo y pasó a ejecución en verde.
