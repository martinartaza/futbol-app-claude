# E03-T7 - Decoraciones del tema: notas

Ticket: [`requirements/0021-theme-decorations.md`](../../requirements/0021-theme-decorations.md),
tag `v0.3.7`.

## Alternativas y elección

- **Fondo del inicio**: imagen que cubre el área de contenido con una capa
  semitransparente encima (`home.background-scrim`, el *scrim* de Material), en lugar de
  una ilustración chica en una esquina. Luce más y no obliga a decidir posición y tamaño
  por plataforma.
- **Contraste sobre una foto**: el editor no sabe qué colores tiene la imagen, así que
  mide el peor caso: la capa puesta sobre negro puro y sobre blanco puro, y el texto
  tiene que pasar 4.5:1 contra los dos. Es una cota garantizada sin analizar la foto.
- **Favicon**: una imagen cuadrada de la biblioteca, variante `XS` en WebP. SVG quedó
  afuera porque puede llevar scripts y el proceso de imágenes lo pasa a mapa de bits.
- **De dónde salen las imágenes**: una sola biblioteca, la sección Imágenes, con
  "Subir" desde el editor (el patrón *media library*). El override guarda el id de la
  imagen y el backend lo resuelve a la URL de la variante.
- **Permisos**: se pensó que `images` se pudiera leer también con `THEMES`, pero hoy
  ningún rol tiene uno sin el otro. El usuario definió que los operadores pueden hacer
  todo menos lo relacionado con dinero (cuentas bancarias, Mercado Pago), así que el
  selector pide `IMAGES` como la sección Imágenes y se mantiene un permiso por campo.

## Cómo se construyó

- **Backend**: el módulo `images` expone `image_facts(ids)` (si está `ready`, tamaño y
  URL de cada variante) y `app_config` lo recibe por un puerto (`ImageLookup`), cableado
  en su `dependencies.py`. Un override de imagen guarda el id; al responder
  `activeTheme`, `resolvedOverrides` y la vista previa se cambia por la URL de la
  variante del contrato (`XL` para el fondo, `XS` para el favicon) y se deja afuera si la
  imagen ya no está lista. Como eso necesita la base, `applied_overrides` pasó a ser
  async y los campos GraphQL se volvieron resolvers.
- **Web**: `HomeBackground` lee `--home-background-image` del `<html>` (lo escriben el
  render del servidor y `ThemeRefresher`), precarga la imagen y recién entonces dibuja
  imagen y capa. Para que el fondo cubra toda la pantalla, el `main` de `AppShell` es una
  columna flex y el layout de la app ocupa al menos el alto de la ventana. Un primer
  intento con `position: fixed` tapaba la navegación y en el catálogo cubría también el
  estado "Sin conexión".
- **Android**: Coil 3.6.3. Con `onSuccess` la imagen aparecía un cuadro antes que la
  capa; ahora las dos se dibujan juntas desde el estado del painter.
- **iOS**: `RemoteImages` (URLSession y `NSCache`) va en el environment. `ComingSoon`
  pinta su propio fondo opaco; sacárselo cambiaba las capturas oscuras de otras
  pantallas, así que `HomeBackground` vuelve transparente `page.background` solo para su
  contenido mientras hay imagen.

## Problemas

- **Regla 6**: `scripts/sync_contracts.py` se editó una vez con un heredoc de Python
  desde el shell en vez de Write/Edit; después se pasó por Edit para que el hook lo
  formateara y revisara.
- **Tests aprobados corregidos con permiso**: el helper del backend insertaba
  `uploaded_by_kind = 'super_admin'`, que no es un `ActorKind`, y pasó a `'backoffice'`.
  En dos e2e se agregó la espera de "Próximamente" antes de lanzar `visibilitychange`,
  como en 0017, porque el evento a veces llegaba antes de la hidratación.
- **Entrada de catálogo**: `HomeBackground` se sumó, con permiso, a las listas esperadas
  de los tests de 0015 (web e iOS) y al mapa de grupos del test de 0019.
- **Fallas que ya estaban**: en la web, `tests/date-time-picker.test.tsx` (AC-7) y el
  origen iTuc de `calendar.tsx`; quedan para el cierre de la épica.
- **Capturas del catálogo regrabadas**: la página del catálogo muestra el docstring de
  `AppShell`, que creció una línea; las dos capturas del control de imagen se corrieron
  20 px y se regrabaron con permiso. Una captura de página entera depende de todo lo que
  la página muestra, no solo del componente.
- **Tema "habilitado" pero sin verse**: la app solo muestra un tema habilitado y dentro
  de sus fechas; la vista previa del backoffice dibuja el borrador sin mirarlas.
- **Host de imágenes en local**: `img.local-fulbito` necesitó su línea en `/etc/hosts` y
  el certificado de mkcert regenerado con los tres nombres. Traefik solo carga un
  certificado propio por el *file provider*; las labels solo piden uno a un resolver
  ACME, que es lo que usa staging con Let's Encrypt.
- **Staging**: subdominio `img.` en el DNS, variables `IMAGES_*` y
  `BACKOFFICE_PROXY_SECRET` en el `.env` del servidor. `tools/deploy.sh` es de bash
  (`sh` falla en `pipefail`) y pide la rama o el tag.
- **Web en Vercel** (primera vez): el plan Hobby solo despliega commits cuyo autor es la
  cuenta de GitHub conectada (un commit con el correo nuevo lo destrabó); las variables
  son `BACKEND_URL`, `BACKEND_ADMIN_URL`, `BACKOFFICE_PATH`, `BACKOFFICE_PROXY_SECRET` y
  `BUILD_NUMBER`, y no se aplican sin un Redeploy. Faltaba `BUILD_NUMBER`: la ruta
  `/api/graphql` devolvía 500 y la app mostraba "No pudimos conectar con el servidor".
  `IMAGES_UPLOAD_ORIGINS` lleva el dominio fijo del proyecto, no la URL de cada deploy.
- **Emulador de Android desactualizado**: abrir la app no la reinstala; hizo falta
  `./gradlew installDebug`.
