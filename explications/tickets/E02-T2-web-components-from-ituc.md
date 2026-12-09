# E02-T2 - Componentes web de iTuc: notas

Ticket: [`requirements/0011-web-components-from-ituc.md`](../../requirements/0011-web-components-from-ituc.md),
tag `v0.2.2`. Decisión: ADR 0010.

## Alternativas y elección

- **Por qué cambió**: la web se había hecho con componentes propios y CSS modules sin
  que nadie lo decidiera (salió de las reglas de tokens del ADR 0008). Al ir a hacer el
  `DataList` del 0012 se vio que iTuc ya tenía resuelto y probado `DataList`,
  diálogos, pestañas, etc. con shadcn/ui, Base UI y Tailwind 4. El usuario pidió que el
  objetivo sea **traer componentes de iTuc** con el mínimo cambio.
- **Opciones barajadas**: seguir con CSS modules (reescribir todo lo de iTuc); solo una
  librería sin estilos con CSS modules (igual había que reestilar cada componente de
  iTuc); el mismo stack de iTuc (elegido).
- **Menú de usuario y diálogo de ingreso de iTuc**: no se trajeron. El usuario eligió
  cambiar solo el aspecto y mantener el botón "Cerrar sesión" visible y la página de
  ingreso del 0010, que verifican sus tests aprobados.

## Instalación y configuración

- `pnpm add @base-ui/react class-variance-authority cn lucide-react shadcn tw-animate-css`
  y `pnpm add -D tailwindcss @tailwindcss/postcss`, con las versiones que tiene iTuc.
- `web/postcss.config.mjs` y `web/components.json` (estilo `base-nova`), copiados de
  iTuc.
- CSS, en este orden en `src/app/globals.css`: Tailwind, `tw-animate-css`,
  `shadcn/tailwind.css`, `src/styles/theme-reset.css` (borra la paleta, fuentes, radios
  y sombras por defecto de Tailwind, y define la variante `dark` por clase como iTuc),
  `src/generated/tailwind-theme.css` (generado) y `src/styles/theme.css` (los nombres
  de shadcn apuntando a nuestros roles).
- `scripts/sync_contracts.py` genera `tailwind-theme.css`: cada rol y token de
  componente pasa a ser una utilidad (`bg-nav-background`,
  `text-coming-soon-title-size`, `rounded-nav-item-radius`). Los primitivos y las
  escalas no, igual que en Stylelint. El grupo `backoffice` ya no va a Android ni iOS
  (es solo web, ADR 0007).
- Tokens nuevos: los primitivos `color.neutral.200` y `700`, el rol `outline` (bordes)
  y el rol `corner-radius` (el `--radius` de shadcn). El grupo `backoffice` se rehízo con
  los nombres de shadcn (`background`, `primary`, `muted-foreground`, `sidebar`...).
- El backoffice reasigna los nombres de shadcn a sus tokens fijos en
  `src/app/backoffice/layout.module.css`, sobre el `body` mientras se ve una página del
  backoffice, para que los diálogos que se dibujan en un portal también los tomen.
- ESLint: la regla `no-literal-style` de iTuc en `web/tools/no-literal-style.mjs`.

## Problemas y soluciones

- **`--radius` en ciclo**: shadcn define `--radius-md` como `calc(var(--radius) * .8)`,
  y nuestro primitivo también se llama `--radius-md`. Si `--radius` apuntaba al
  primitivo, quedaba un ciclo. Se agregó el rol `corner-radius` y `--radius` apunta ahí.
- **Stylelint rechazó `var(--font-body)`**: la regla prohíbe leer primitivos
  `--font-*`. La variable de la fuente se llama `--body-font`.
- **`dark:` de shadcn**: con la variante por defecto, el modo oscuro del sistema
  cambiaba el fondo de los campos del backoffice. Como iTuc, `dark` queda por clase
  (`.dark`), que nunca se pone: el modo oscuro de la app sale de los tokens.
- **El test de compilación no encontraba `tw-animate-css`**: el paquete solo exporta su
  CSS (`style`), sin `main`. El test lee el `package.json` desde `node_modules`.

- **`Cannot find module '@tailwindcss/postcss'` en local**, después de
  `docker compose up -d --build`: el `docker-compose.yml` de la web monta `node_modules`
  en un volumen con nombre, que Docker llena desde la imagen solo la primera vez; después
  tapa el `node_modules` nuevo de la imagen. Además Turbopack guardó el error en su
  caché (`.next`). Solución: `docker compose exec web pnpm install --frozen-lockfile`,
  borrar `/app/.next/dev` y `/app/.next/cache` dentro del contenedor y
  `docker compose restart web`. Para que no vuelva a pasar, el usuario pidió que alcance
  con `docker compose up -d --build`: el `docker-compose.yml` corre
  `pnpm install --frozen-lockfile --prefer-offline` al arrancar, antes de `pnpm dev`, así
  el volumen se pone al día con el lockfile (sin cambios tarda menos de un segundo).

- **Aviso de Next "Could not validate that a segment in your UI has instant
  navigation"** en las páginas del backoffice (solo en desarrollo). El layout del
  backoffice espera la petición (`connection()` para leer `BACKOFFICE_PATH`), así que
  Next no llega a dibujar la página al validar la navegación instantánea. Poner
  `instant = false` en el layout no alcanza: va en cada página. Las páginas de
  Operadores y Configuración pasaron a ser de servidor (`RequirePermission` ya es de
  cliente) para poder exportar `instant = false`, igual que la portada.

## Otras notas

- Las capturas de Playwright de macOS se generaron de nuevo. Las de Linux de la app
  (`*-linux.png`) no se regeneraron acá: se generan en Linux.
- Los tests del 0004 y del 0010 pasaron sin tocarlos.
