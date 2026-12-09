# E04-T2 - Todos los textos de las apps como claves: notas

Ticket: [`requirements/0025-app-texts-as-keys.md`](../../requirements/0025-app-texts-as-keys.md), tag
`v0.4.2`.

## Alternativas y elección

- **Tipo `plain` además de `rich`.** Los textos cortos (pestañas, botones, títulos) se
  dibujan como string, no como documento con formato. En lugar de un formato nuevo, un
  texto plano es el mismo documento TipTap con un solo párrafo y sin marcas: el editor
  del backoffice es el mismo (`RichTextEditor` con `plain`, sin barra de formato) y el
  contrato lo valida en `scripts/texts.py` y en el backend (`text_problems`).
- **Una regla de lint por cliente contra textos literales** (ESLint en web, detekt en
  Android, `LintRules` en iOS), en vez de revisarlo a mano. Acepta los ejemplos del
  catálogo (previews en Android, tipos `...Entry`/`...Sample` y `Packages/Catalogue/` en
  iOS, el backoffice en web) y los textos sin letras.
- **El selector de fecha sigue el idioma de la app**: el formato (`25/10/2026` en es-AR,
  `10/25/2026` en en), el calendario del sistema y los botones Aceptar y Cancelar.

## Problemas y soluciones

- **El generador de TypeScript** pedía un argumento aun para las claves sin variables
  (error TS2554). Ahora genera `name: (): TextCall => ...`.
- **Tests viejos afectados** (se cambiaron con permiso del usuario):
  - el ejemplo de código del test de ESLint de la web (`hola` por `{null}`);
  - las expectativas en inglés de 0024 (`Grupos` por `Groups`, porque el nombre de la
    sección ahora también es una clave);
  - la captura del control de imagen del catálogo AppShell (la doc de AppShell tiene una
    línea más y la lista suma RichText);
  - el placeholder del selector en Android e iOS, que ahora es la clave del modo.
- **detekt seguía marcando un aviso ya resuelto**: el daemon de Gradle tenía cargada la
  versión vieja de la regla. Se resolvió con `./gradlew --stop`.
- **`TooManyFunctions`** marcaba el `Texts` generado y las clases de test. Ahora excluye
  `test/`, `androidTest/` y `ui/text/generated/`.
- **En iOS**, un valor por defecto de un parámetro público no puede leer una propiedad
  `internal`, así que `DateTimeValue.defaultLanguage` pasó a ser pública.
- **El test de UI de iOS en inglés** (`-AppleLanguages (en)`) anduvo sin agregar
  carpetas `.lproj`.

## Otras notas

- Las capturas en es-AR de los tres clientes no cambiaron (AC-8): verificadas con las
  pruebas de capturas de cada uno.
