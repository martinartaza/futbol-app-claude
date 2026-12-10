---
id: "0016"
title: Images module with signed uploads, worker variants and a static server
status: done
kind: feature
projects: [backend, web]
created: 2026-11-23
approved: 2026-11-23
done: 2026-11-23
depends_on: ["0002", "0012", "0015"]
epic: E03
tag: v0.3.2
---

# 0016 - Images module with signed uploads, worker variants and a static server

## Goal

Seasonal themes need decorations (E03 T5), the store releases need app icons (T6) and
profiles need photos (E06). This ticket builds the one way every image enters and leaves
the system (ADR 0009): an image is uploaded without saying what it is for, a worker makes
it safe, keeps a clean master and writes fixed sizes, and a static server serves them
with immutable caching. Later tickets add a use: a reference to an image and the list of
the images that meet that use's requirements.

## Scope

**In scope**

- Backend module `images` (skill `new-module`) with:
  - the `ObjectStorage` port and its first adapter `LocalFileStorage` on a Docker
    volume;
  - the `images` table and its status history;
  - the signed upload: `requestImageUpload`, the HMAC-checked upload endpoint and
    `confirmImageUpload`;
  - the worker consumer of `image.uploaded`, which checks, converts and writes the
    master and the variants, and records the facts a use checks;
  - a periodic job in the worker that expires uploads never confirmed;
  - reject by an `Actor` (ADR 0009 section 8).
- A static file server, **Caddy**, as a service of the backend compose in local and in
  staging, reading the images volume read-only behind Traefik on its own host.
- Admin GraphQL: the image list, upload and reject, under a new permission `IMAGES`.
- Web backoffice section **Imágenes**: list, upload and reject.
- Processing code copied from iTuc's `media/adapters/local_image_store.py` (`_webp_files`,
  the pixel limit), adapted to the port of ADR 0009; the web upload dialog copied from
  iTuc's `mail-image-gallery.tsx` (ADR 0010).

**Out of scope** (each in its own ticket)

- The uses and their requirements: theme decorations (T5), app icons with the store PNGs
  derived from the master (T6), profile photos with the provider picture copy and the
  camera upload (E06).
- Any table that references an image, the client GraphQL type `Image` with
  `url(size: ImageSize)`, the image component with its fallback in the three clients,
  and the sweep of unreferenced images: the first reference arrives with T5.
- Android and iOS: no screen shows an image in this ticket.
- Account deletion of image files (E06).
- The S3-compatible adapter (ADR 0009 section 9).

## Behaviour

```mermaid
sequenceDiagram
    actor Op as Operator
    participant Web as Backoffice (web)
    participant API as Backend
    participant W as Worker
    participant C as Caddy
    Op->>Web: Subir (file)
    Web->>API: requestImageUpload(contentType, byteSize)
    API-->>Web: image id, upload URL, headers, expiry
    Web->>API: PUT upload URL (bytes)
    API-->>Web: 204
    Web->>API: confirmImageUpload(id)
    API->>W: outbox image.uploaded
    W->>W: check, HEIC, EXIF out, orientation, master, WebP variants, original deleted
    W->>API: status ready (or rejected) and outbox event
    Web->>C: GET variant by key
```

### Rules of every image

| Accepted types (by content) | Max size | Master | Variants (longest side, WebP) |
|---|---|---|---|
| JPEG, PNG, WebP, HEIC | 10 MB | lossless WebP, at most 2048 px, never served | `XS` 128, `S` 256, `M` 512, `L` 1280, `XL` 1920 px |

- The rules are fixed in code, not settings.
- An image smaller than a size is never upscaled: that variant (or the master) keeps the
  original size.
- Transparency and the colour profile are kept; EXIF is removed after its orientation is
  applied to the pixels; variants at WebP quality 85 (as iTuc).
- A file above 50 million pixels is rejected (decompression bomb guard, as iTuc).
- Facts stored for the uses to check: width and height (upright), `has_alpha` (any
  transparent pixel) and `format` (`jpeg`, `png`, `webp`, `heif`, as uploaded).

### Upload

1. `requestImageUpload(contentType, byteSize)` checks the declared type and size
   against the rules, creates the row in `pending` and returns:
   - the image id;
   - the upload URL: the backend endpoint `PUT /images/upload/{id}` with `expires` and
     `signature` (HMAC-SHA256 with `IMAGES_SIGNING_KEY` over id, content type, size and
     expiry);
   - the headers to send (`Content-Type`);
   - the expiry, **5 minutes** after the request.
2. The upload endpoint refuses (and writes nothing) a wrong or missing signature, an
   expired URL, a `Content-Type` other than the signed one, a body larger than the
   signed size (counted while reading, never trusting `Content-Length`), an image not in
   `pending`, or a second upload of the same id. It writes the original at
   `images/<id>/original` through the port.
3. `confirmImageUpload(id)` checks the original exists, records the change and writes
   the outbox event `image.uploaded` in the same transaction. Confirming twice is
   harmless.
4. The worker consumer is idempotent: an image that is not `pending` is skipped.

### Processing (worker)

- The real type is read from the content (Pillow, with `pillow-heif` for HEIC); a type
  outside the rules, an unreadable file or too many pixels → `rejected` with reason
  `invalid_file`.
- Otherwise the master is written at `images/<id>/master.webp` and the variants at
  `images/<id>/<size>.webp`, the original is deleted, the facts and the keys are stored,
  and the image becomes `ready`.
- Each status change writes a history row and an outbox event (`image.ready`,
  `image.rejected`).

### Expiry of unconfirmed uploads

- Every hour the worker marks `rejected` with reason `expired` every image still
  `pending` 24 hours after it was requested, and deletes its original if there is one.
  Actor: `Actor.system`.

### Reject

- `rejectImage(id)` through the `images` service with the operator's `Actor`: a `ready`
  or `pending` image becomes `rejected` with reason `moderation`; its files stay (ADR
  0009 section 8: only account deletion removes files), and no URL is given for it
  again.
- Rejecting a rejected image is an error `IMAGE_ALREADY_REJECTED`.

### Serving

- Caddy serves the images volume read-only at the host of `IMAGES_BASE_URL`, with
  `Cache-Control: public, max-age=31536000, immutable`, without directory listings.
- The original and the master are never reachable: Caddy serves only
  `images/<id>/(xs|s|m|l|xl).webp`.
- The URL of a variant is `IMAGES_BASE_URL` + the stored key, built when answering;
  rows hold keys only.

## Screens

Backoffice section **Imágenes** (web only; the backoffice has its fixed theme, ADR 0007),
in the menu for the permission `IMAGES`.

- **List** (`DataList` from iTuc, ADR 0010; one list alone in its page): columns
  miniature (`S`), size (width × height), status, uploaded by, date; filter by status;
  newest first; pages.
  - loading: the `DataList` skeleton;
  - empty: "Todavía no hay imágenes";
  - error: the `DataList` error with "Reintentar";
  - data: a `pending` row shows "Procesando" instead of the miniature; a `rejected` row
    shows its reason ("Archivo inválido", "Venció la subida", "Rechazada").
- **Subir** (list action, dialog): several files at once, up to **20**, chosen with the
  file picker (limited to the accepted types) or **dropped** on the dialog ("También
  podés soltar las imágenes acá.", from iTuc's `model-gallery.tsx`); the rules in one
  line ("JPEG, PNG, WebP o HEIC, hasta 10 MB").
  - Each file is listed by name with its state: "En espera", "Subiendo…", "Subida", or
    its reason in Spanish (type, size, expired link, network).
  - Each file goes through its own signed upload; **3 at a time**, the rest wait.
  - A file refused by type or size is caught in the browser before asking for a URL
    (the backend checks again); a refused file never stops the others.
  - Beyond 20 files, only the first 20 are kept, with "Se pueden subir hasta 20
    imágenes por vez."
  - Done: when every file was uploaded the dialog closes; when one failed it stays open
    with the reasons. The list refreshes when at least one file was uploaded; its rows
    show "Procesando" until the worker finishes.
- **Rechazar** (row action, confirmation dialog: "La imagen deja de mostrarse en la app.
  Los archivos se conservan."): hidden for rejected images.
- Without the permission: "No tenés acceso a esta sección" (ADR 0007).

## Data model

| Table | Column | Type | Notes |
|---|---|---|---|
| `images` | `id` | uuid | primary key, generated by the backend |
| `images` | `status` | string | `pending`, `ready`, `rejected`, `deleted` |
| `images` | `rejection_reason` | string, null | `invalid_file`, `expired`, `moderation` |
| `images` | `content_type` | string | declared at request |
| `images` | `byte_size` | integer | declared at request |
| `images` | `format` | string, null | read from the content, set when `ready` |
| `images` | `width` | integer, null | upright, set when `ready` |
| `images` | `height` | integer, null | idem |
| `images` | `has_alpha` | boolean, null | any transparent pixel, set when `ready` |
| `images` | `master_key` | string, null | set when `ready` |
| `images` | `variants` | jsonb, null | size name → key, set when `ready` |
| `images` | `uploaded_by_kind` | string | `ActorKind` |
| `images` | `uploaded_by_id` | uuid, null | user id (from E06) |
| `images` | `uploaded_by_operator` | string, null | `super-admin` or the operator's email |
| `images` | `created_at` | timestamptz | indexed (expiry job, list order) |
| `images` | `updated_at` | timestamptz | |
| `image_status_changes` | `id` | integer | primary key |
| `image_status_changes` | `image_id` | uuid | foreign key to `images`, indexed |
| `image_status_changes` | `old_status` | string, null | null on creation |
| `image_status_changes` | `new_status` | string | |
| `image_status_changes` | `reason` | string, null | |
| `image_status_changes` | `actor_kind` | string | |
| `image_status_changes` | `changed_by_id` | uuid, null | |
| `image_status_changes` | `changed_by_operator` | string, null | |
| `image_status_changes` | `changed_at` | timestamptz | |

## API

Admin GraphQL (`admin_schema.graphql`), every field with the permission `IMAGES`:

| Kind | Field | Request | Response |
|---|---|---|---|
| query | `images` | list arguments of `app/core/listing.py` (filter `status`) | page of `AdminImage` (id, status, rejectionReason, format, width, height, hasAlpha, uploadedBy, createdAt, `url(size)` only when `ready`) |
| mutation | `requestImageUpload` | `contentType`, `byteSize` | `ImageUpload` (imageId, url, headers, expiresAt) or `IMAGE_TYPE_NOT_ALLOWED` / `IMAGE_TOO_LARGE` |
| mutation | `confirmImageUpload` | `id` | `AdminImage` or `IMAGE_NOT_UPLOADED` / `NOT_FOUND` |
| mutation | `rejectImage` | `id` | `AdminImage` or `IMAGE_ALREADY_REJECTED` / `NOT_FOUND` |

REST, backend host:

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| PUT | `/images/upload/{id}?expires=…&signature=…` | the signature | the bytes, `Content-Type` as signed | 204; 403 bad or expired signature; 409 not `pending` or already uploaded; 413 too large; 415 wrong type |

The upload endpoint answers CORS for the web origins of `IMAGES_UPLOAD_ORIGINS`.

The client schema (`schema.graphql`) does not change in this ticket.

## Where the rule lives

- `images.service`: `request_upload`, `store_upload`, `confirm_upload`, `process`,
  `expire_pending`, `reject`, each taking an `Actor`; the only code that calls
  `ObjectStorage`.
- `images.consumers`: the `image.uploaded` consumer calls `process`; `images.jobs`: the
  hourly job calls `expire_pending`. Both registered in the worker's `app/consumers.py`.

## Configuration

Backend `.env`:

| Variable | Default | Notes |
|---|---|---|
| `STORAGE_BACKEND` | `local` | the only adapter today |
| `IMAGES_DIR` | `/data/images` | the volume inside backend and worker |
| `IMAGES_BASE_URL` | none, required | the Caddy host, e.g. the local images host |
| `IMAGES_SIGNING_KEY` | none, required | random secret, never in `app_config` |
| `IMAGES_UPLOAD_SECONDS` | `300` | how long a signed upload URL is valid |
| `IMAGES_UPLOAD_ORIGINS` | empty | web origins allowed to `PUT` an upload (CORS), comma-separated |
| `IMAGES_HOST` | none, required | host for the Traefik rule of the Caddy service |

Local host: `img.local-fulbito` (the user adds it to the mkcert certificate and
`/etc/hosts`, like the other local hosts). None is overridable in the backoffice.

## Acceptance criteria

- [x] AC-1: `requestImageUpload` with an allowed type and size creates a `pending` image
  with the operator as uploader and returns a URL that expires in 5 minutes.
- [x] AC-2: `requestImageUpload` with a type outside the rules or above 10 MB is refused
  with `IMAGE_TYPE_NOT_ALLOWED` / `IMAGE_TOO_LARGE` and creates no row.
- [x] AC-3: the upload endpoint refuses a wrong signature (403), an expired URL (403), a
  different `Content-Type` (415), a body larger than signed (413, nothing written) and
  a second upload or an image not `pending` (409).
- [x] AC-4: a valid upload writes the original through the port; `confirmImageUpload`
  writes `image.uploaded` and a history row in the same transaction; confirming an
  image without its original answers `IMAGE_NOT_UPLOADED`.
- [x] AC-5: processing a JPEG with EXIF (orientation and GPS) writes the five WebP
  variants and the lossless master with the orientation applied and no EXIF, deletes
  the original, stores the facts (`jpeg`, upright width and height, no alpha) and the
  keys (never URLs) and marks it `ready` with its event.
- [x] AC-6: a HEIC and a transparent PNG are processed (the PNG keeps its alpha and is
  stored with `has_alpha`); an image smaller than a size is not upscaled; the master of
  a large image is 2048 px and lossless.
- [x] AC-7: a file whose content is not an allowed type (a renamed text file, a GIF), or
  above 50 million pixels, becomes `rejected` with `invalid_file` and its event.
- [x] AC-8: processing the same event twice changes nothing the second time.
- [x] AC-9: the expiry job rejects with `expired` images `pending` for more than 24
  hours (and deletes their original) and leaves newer ones.
- [x] AC-10: `rejectImage` marks `moderation` with the operator in the history and an
  event, keeps the files, stops returning its URL; rejecting again answers
  `IMAGE_ALREADY_REJECTED`; the list filters by status, newest first.
- [x] AC-11: every image field needs `IMAGES`; the super admin and the operators hold
  it.
- [x] AC-12: a variant is served by Caddy with `Cache-Control: public, max-age=31536000,
  immutable`; the original, the master and a directory answer 404 (checked by hand in
  local and staging).
- [x] AC-13: the import-linter contract allows storage access only through the `images`
  port.
- [x] AC-14: web **Imágenes**: the list shows loading, empty, error and data with the
  size, "Procesando" and the rejection reasons; "Subir" uploads a file end to end and
  the row turns ready; a file of the wrong type or size is refused in the browser;
  "Rechazar" asks and removes the miniature; without `IMAGES` the section is hidden and
  its page says "No tenés acceso a esta sección".
- [x] AC-15: the section has screenshot tests in white and dark of the backoffice theme
  (backoffice components have no catalogue entry, requirement 0015).
- [x] AC-16: "Subir" takes several files from the picker or dropped on the dialog, up to
  20; each file has its own signed upload, 3 at a time, and its own state; a file
  refused in the browser or by the backend does not stop the others; the dialog closes
  only when every file was uploaded, and the list refreshes once at the end.

## Open questions

- None. Operators hold `IMAGES` (decided 2026-11-23). Images have no purpose: a use
  lists and checks the images that meet its requirements (decided 2026-11-23, ADR 0009
  section 4).

## Implementation checklist

- [x] Backend: module `images` (port, `LocalFileStorage`, service, admin API, upload
  router, consumer, expiry job), permission `IMAGES`, `pillow` and `pillow-heif` with
  `uv add`, Caddy service and volume in `docker-compose.yml` and `compose.staging.yml`
- [x] Migration generated with autogenerate and applied
- [x] Web: section **Imágenes** (DataList, upload dialog, reject)
- [x] Tests for every acceptance criterion (one new test file per project)
- [x] Lint, types and the requirement's tests green

## Implementation notes

- **Backend**: module `app/modules/images/` (`schemas`, `models`, `ports` with
  `ObjectStorage` and `ImageProcessor`, `adapters/local_file_storage.py`,
  `adapters/pillow_processor.py` from iTuc's `_webp_files`, `repository`, `service`,
  `dependencies`, `router` for the signed `PUT` and its CORS, `admin_api`, `consumers`,
  `jobs`); periodic jobs in the worker (`app/events/jobs.py`, `Worker(jobs=...)`, one
  transaction per run); `app/consumers.py` builds consumers and jobs from the settings;
  permission `IMAGES` for both roles; settings `STORAGE_BACKEND`, `IMAGES_*`;
  `Caddyfile` and the `images` service; import-linter contract for Pillow and the
  adapters.
- **Migration**: `84c1e05018dc_add_images.py` (tables `images`, `image_status_changes`),
  generated again in the second round.
- **Web**: `src/backoffice/images/` (`Images`, `UploadImageDialog`, `operations`), route
  `(shell)/images/`, menu entry; `ConfirmRemoveDialog` gained `description` and
  `confirmLabel`.
- **Deviations agreed with the user**: `IMAGES_UPLOAD_SECONDS` added for the expiry
  test; the upload shows "Subiendo…" without a percentage; `IMAGES_UPLOAD_ORIGINS`
  added because the backend had no CORS before; AC-15 has no catalogue entries
  (backoffice components are outside the catalogue).
- **Second round (2026-11-23)**: purposes removed; every image gets the same rules,
  five variants, a lossless master and the facts a use checks (ADR 0009 sections 4 and
  5 edited).
- **Third round (2026-11-23)**: several files per upload (up to 20, 3 at a time) and
  drag and drop on the dialog (AC-16); the backend does not change.
