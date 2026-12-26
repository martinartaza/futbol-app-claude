# E06-T4 - Cierre de la E06: notas

Ticket: [`requirements/0041-close-e06.md`](../../requirements/0041-close-e06.md), tag
`v0.6.4`.

## Qué encontraron la suite y la revisión

- **Suite completa antes de arreglar**: el backend y iOS pasaban. En Android fallaba
  la regla de arquitectura de Konsist, porque `MainActivity` importaba `ProfileDisc` y
  `ApolloProfileApi` usaba OkHttp fuera de `core`. En web fallaban 42 e2e, porque
  abrían las secciones sin sesión después del 0038. En el workspace faltaban entradas
  del catálogo.
- **Revisión de arquitectura**: encontró 16 puntos. Los más importantes:
  - el código de un solo uso y el refresh token sin bloqueo;
  - claves de firma vacías;
  - la reactivación fuera de los días de gracia;
  - `images.uploaded_by_id` sin clave foránea;
  - cambios de tester y de estado sin historial;
  - errores tragados al borrar la cuenta y al quitar la foto;
  - la regla del nombre copiada en los tres clientes;
  - el caché del tema y los idiomas guardado por token, que en la web vence a los 15
    minutos.

## Problemas y soluciones

- **Concurrencia**: el código y el refresh token se leen con `FOR UPDATE` y
  `populate_existing`, así el segundo pedido espera y los ve usados. Un test de
  concurrencia lo cubre.
- **Historial**: hay una tabla `user_changes` con el `Actor`. La escriben el borrado, la
  reactivación, el tester y la anonimización.
- **Migración**: la base local tenía una imagen con un uploader inexistente. Se le puso
  `NULL` para poder crear la clave foránea. Staging hay que revisarlo igual antes de
  desplegar.
- **Catálogo web**: los diálogos modales dejaban inertes las regiones del marco y el
  e2e no las encontraba. Se dibujan dentro de un `OverlayFrame`, a través del
  `container` del portal, una prop nueva en `AlertDialogContent`, `DialogContent` y
  `DropdownMenuContent`.
- **E2e sin `me`**: el ícono de Perfil de la navegación pide `me`, y si el backend
  falso no lo contestaba se rompía la página entera.
- **Detekt**: `ProfileViewModel` superaba los límites de parámetros y de funciones. El
  borrado pasó a `DeleteAccountViewModel`.
- **Renovación del token en la web**: un render del servidor no puede escribir cookies,
  y el proxy no puede esperar al backend sin romper los tests aprobados. Por eso el
  proxy manda la página a `/api/auth/renew`, que renueva y vuelve. Detrás del proxy, la
  ruta ve `localhost` como host. Por eso redirige con un `Location` relativo, porque
  con uno absoluto el navegador cambiaba de origen y perdía las cookies. El proxy, en
  cambio, tiene que redirigir con URL absoluta, porque Next no acepta un `Location`
  relativo ahí.

## Otras notas

- Con permiso se cambiaron tests aprobados:
  - los dos `test_ac11` del backend;
  - los tests de la regla del nombre en los tres clientes;
  - los seis e2e web;
  - nueve tests unitarios web que E06 había dejado desactualizados.
- El caché del tema y los idiomas por audiencia (testers o todos) quedó como fila de
  `docs/production-readiness.md`.
