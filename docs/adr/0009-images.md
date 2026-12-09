---
id: "0009"
title: "Images: an ObjectStorage port, server disk first, signed uploads and pre-generated variants"
status: accepted
date: 2026-11-04
supersedes: null
superseded_by: null
---

# 0009. Images: an ObjectStorage port, server disk first, signed uploads and pre-generated variants

## Context

- Images appear in several epics: profile photos (E05), decorations of seasonal themes
  uploaded in the backoffice (E03), and later group crests, pitch photos and feed
  images.
- The app starts with few users and must keep hosting costs low; it runs on one server
  with Docker and Traefik. If it grows, images must move to a bucket service without a
  new app release.
- Phone photos are large, come in HEIC on iPhone and carry EXIF metadata, including the
  GPS location.
- Social login providers give a profile picture URL that may change or expire.
- ADR 0002: no polymorphic references, no hard deletes, account deletion anonymises.
  ADR 0006: background work runs in the worker from outbox events. ADR 0003: old app
  versions keep working.

## Decision

```mermaid
sequenceDiagram
    participant App
    participant API as Backend
    participant S as ObjectStorage
    participant W as Worker
    participant F as Static file server
    App->>API: requestImageUpload(contentType, byteSize)
    API-->>App: signed upload URL and headers
    App->>S: PUT original
    App->>API: confirmImageUpload(id)
    API->>W: image.uploaded event
    W->>S: master and variants in WebP
    W->>API: image ready or rejected
    App->>F: GET variant by key
```

### 1. An `ObjectStorage` port; the first adapter is the server disk

- The `images` module owns an `ObjectStorage` port (put, get, delete, signed upload).
- The first adapter, `LocalFileStorage`, writes to a Docker volume, the same in local and
  in production.
- An S3-compatible adapter (S3, Cloudflare R2) is added when scale asks for it, chosen
  by `STORAGE_BACKEND` in the backend `.env`.

*Why*: no external provider or cost while there are few users, and one change of
configuration when there are many.

### 2. The database stores keys, never URLs

- Rows store the object key (`images/<id>/<variant>.webp`).
- The public URL is built when answering, from `IMAGES_BASE_URL` in the backend `.env`.

*Why*: moving images to another storage or domain changes no row.

### 3. Uploads go directly to storage with a signed URL

- `requestImageUpload(contentType, byteSize)` returns a URL and headers that are valid
  for a few minutes, limited to that content type and size. Every image follows the
  same rules: JPEG, PNG, WebP or HEIC, up to 10 MB.
- With `LocalFileStorage` the URL points to a backend upload endpoint that checks an
  HMAC signature. With S3 it is a presigned URL. The client does the same `PUT` in both
  cases.
- `confirmImageUpload(id)` marks the upload as finished.
- The signing key lives in the environment (`IMAGES_SIGNING_KEY`), never in
  `app_config`.

*Why*: the client contract does not change when the storage does, and with S3 the photo
bytes never pass through the backend.

### 4. One `images` table; an image has no use until it is chosen for one

`images` has these columns:
- id;
- `uploaded_by` (the actor, ADR 0007);
- status: `pending` → `ready` or `rejected`, and `deleted` (section 8);
- the facts a use checks: width and height (upright), whether it has transparency, and
  the format it was uploaded in;
- the master and the variants generated.

An image is uploaded without saying what it is for. A use (a theme decoration, an app
icon, a profile photo) is a foreign key `image_id` in the table of what uses it (ADR
0002), and each use states its own requirements (for example an app icon: square, at
least 1024 px, no transparency for iOS). Choosing an image for a use lists only the
images that meet them, and the service of the using module checks them again.

Images uploaded from the backoffice form the backoffice's library; a user's images
(their profile photo) are used only by that user.

An image is never changed: a new photo is a new image, and the reference moves to it.

### 5. The worker processes and generates fixed variants

On `image.uploaded` (ADR 0006), the worker:
- checks the real file type from its content, not from the name;
- converts HEIC;
- removes EXIF metadata;
- applies the orientation;
- keeps a **master**: lossless WebP, at most 2048 px on its longest side, never served;
- generates the same fixed variants for every image in WebP, by longest side and never
  upscaled: `XS` 128, `S` 256, `M` 512, `L` 1280 and `XL` 1920 px;
- deletes the original;
- marks the image `ready`.

A use that needs another file derives it from the master when the image is chosen for
it: the app icon's lossless PNGs at the store sizes (ADR 0008 section 10). A file that
fails any check is marked `rejected`. Libraries: Pillow and pillow-heif.

*Why*: one place applies privacy and size rules; fixed sizes need no image service
running; the master, already without EXIF, gives any later size or format without asking
for the photo again.

### 6. Serving

- Caddy, a service of the backend compose, reads the images volume read-only behind
  Traefik on its own host, and serves only the variants (never the original, the master
  or a directory listing).
- Responses carry `Cache-Control: public, max-age=31536000, immutable`.
- Keys contain the image id, which cannot be guessed, and since an image never changes,
  caches never go stale.
- GraphQL exposes `url(size: ImageSize)`, and each client picks the size for the
  screen density.
- While an image is not `ready`, or when it was rejected, clients show the fallback of
  the place that uses it (initials for an avatar, nothing for a decoration slot).

### 7. Profile picture from social login

On sign-up, the worker copies the provider's picture into storage as a normal image, used
as the profile photo; the user can replace it with a photo uploaded from the camera or
the gallery through the same signed upload. Provider URLs are never shown to clients. *Why*: provider URLs change
or expire, and loading them tells the provider who views each profile.

### 8. Moderation and deletion

- The backoffice can reject an image through the `images` service, with an `Actor`;
  clients then show the fallback.
- Deleting an account (ADR 0002) deletes its image files. This is the one physical
  deletion, for privacy; the rows stay with status `deleted` and no keys.
- Images no longer referenced are removed by a periodic job in the worker after a grace
  period.

### 9. Moving to a bucket later

1. Add the S3-compatible adapter.
2. Copy the volume to the bucket with `rclone sync`.
3. Change `STORAGE_BACKEND` and `IMAGES_BASE_URL`.

No migration of rows and no app release are needed.

### 10. How it is enforced

- Import-linter: storage access only through the `images` module's port.
- Backend tests:
  - a signed upload with a wrong signature, after it expires, or with the wrong type or
    size is refused;
  - EXIF is removed;
  - a key is stored, never a URL.
- `architecture-reviewer`:
  - an image URL stored in a table;
  - an image reference that is not a foreign key to `images`;
  - image bytes sent through GraphQL;
  - a provider picture URL shown to clients;
  - a storage call outside the port.

## Consequences

Good:

- No storage provider or cost at the start.
- The change to a bucket is configuration plus one copy, invisible to the apps.
- Privacy rules (EXIF, provider URLs, deletion) apply in one place.
- A new size or format comes from the master, without asking for the photo again.

Bad:

- While images are on the server disk, uploads pass through the backend, and the disk
  is a limit to watch (about 30 KB per variant).
- The images volume must be included in the server backup with the database.
- The master is kept for every image, the largest file of each (lossless, up to 2048
  px).

## Alternatives considered

- **A bucket provider from the first day**: lower operation later, cost and an external
  account from the start.
- **An on-the-fly resizing service** (imgproxy, Cloudflare Images): any size, one more
  service to run or pay for.
- **Images stored in the database**: simple backup, heavy database and no static
  caching.

## References

- Alistair Cockburn, "Hexagonal Architecture": the `ObjectStorage` port.
- Microsoft, *Cloud Design Patterns*, "Valet Key" (around 2014): signed, time-limited
  upload URLs; AWS S3 presigned URLs.
- RFC 8246, HTTP immutable responses: `Cache-Control: immutable`.
- Rails Active Storage and Django `FileField`: storing keys and building URLs from the
  configured storage, with derived variants.
