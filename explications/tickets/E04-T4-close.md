# E04-T4 - Cierre de E04: notas

Ticket: [`requirements/0027-close-e04.md`](../../requirements/0027-close-e04.md), tag
`v0.4.4`.

## Qué encontraron la suite y la revisión

- **Suite completa**: workspace, Android, iOS y web pasaban. En el backend fallaban 4
  tests viejos que no esperaban el permiso `TEXTS` (agregado a propósito en 0024).
  Había además una línea larga en `scripts/texts.py`.
- **Revisión de arquitectura** (una vez por épica):
  - un enlace a una pantalla de la app (`/groups`) cerraba la app en Android y no hacía
    nada en iOS;
  - un texto editado sin guardar se perdía sin aviso en el backoffice;
  - el botón del selector de fecha decía `Aceptar`/`OK` (R-FORM-3);
  - un `attrs` mal armado daba error del servidor;
  - el chequeo de cobertura de la tipografía no existía;
  - las reglas de lint dejaban pasar dos casos;
  - nombres desparejos entre plataformas y en los documentos;
  - los nombres de idioma estaban escritos dos veces;
  - había varios `Guardar` principales en la página.

## Cómo se resolvió

- **Enlaces a pantallas de la app**:
  - En Android, `richText` dibuja un enlace que empieza con `/` como
    `LinkAnnotation.Clickable`, que llama a `LocalOpenRoute`. Ese `CompositionLocal`
    lo pone `AppShell` con su navegación; una ruta que no existe se ignora.
  - En iOS, `AppShell` atiende `openURL` cuando la dirección no tiene esquema
    (`AppShell.route(for:)`).
  - El test de iOS se caía porque `AppShell` es una vista (va en el hilo principal); se
    resolvió marcando la suite con `@MainActor`.
- **Aviso al salir sin guardar**: `LanguageEditor` avisa si su borrador difiere del
  valor vigente. `TextsPart` junta esos avisos y se los pasa al catálogo. El
  `useUnsavedGuard` del catálogo pregunta también ante un enlace a otra entrada, porque
  los textos son de la entrada; el borrador del tema, en cambio, es compartido por
  todas.
- **Botón del selector de fecha**: dice `Elegir` / `Choose`. Se cambió el nombre del
  botón en los tests viejos que lo buscan (con permiso) y se regrabaron las capturas web
  del selector de hora abierto.
- **Renombres**: en la web `TextsProvider` pasó a ser `TextLayer`, como en Android e
  iOS. En Android `ThemeModule` pasó a ser `AppConfigModule`.
- **detekt**: al sumar la navegación por enlaces, el `Scaffold` del shell quedó con
  demasiados parámetros. Se separó en `ShellScaffold`, que calcula la sección elegida
  por su cuenta.
- **Cobertura de la tipografía**: el chequeo pasó a E16, donde aparecen idiomas con
  otros acentos. El ADR 0011 lo dice.
- **Varios `Guardar` en la página**: quedó anotado como excepción de R-ACTION-1 en
  0024, porque cada texto se guarda solo.
- **Generados desactualizados**: el primer `tdd.py done` falló porque
  `catalogue-docs.ts` no estaba al día (cambió la documentación del selector). Se
  corrió `sync_contracts.py` y pasó.
