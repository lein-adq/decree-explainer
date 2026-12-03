# Observatorio de Decretos de Bolivia

Decretos de la Gaceta Oficial de Bolivia, con una ficha de IA por decreto cuyas citas se verifican contra el texto.
Diseño: `docs/superpowers/specs/2026-12-02-gaceta-decretos-design.md`. Plan de la capa 1: `docs/superpowers/plans/2026-12-03-capa1-ingesta-y-web.md`.

## Decisiones

- **Texto: PDF como fuente principal** (comparado en DS 5780, 2026-12-03). El PDF es el documento oficial y trae el mismo contenido que la vista HTML `verGratis_gob`; sus saltos de línea no afectan la validación de citas porque `normalize` colapsa los espacios.
  La vista HTML conserva mejor los párrafos, pero mezcla la plantilla del sitio y habría que limpiarla aparte; queda como respaldo posible, sin implementar.
  Se quitan los pies «TEXTO DE CONSULTA», «Gaceta Oficial de Bolivia» y «Derechos Reservados © AAAA»; el OCR (Tesseract `spa`) solo corre si el PDF no tiene capa de texto.

### Fuentes para normas citadas (resolución de un salto)

- **Gaceta, búsqueda por número:** el formulario "Búsqueda por Número de Norma" de `/normas/busqueda` envía `GET /normas/busqueda?n=<número>`, que redirige a `/normas/buscar/<número>`. Devuelve tarjetas con el mismo formato que el listado, pero de todos los tipos (Ley, Decreto Supremo, Decreto Presidencial, Decreto Ley). Se filtra por tipo y número; si hay más de una coincidencia (p. ej. hay dos Leyes N° 789, de 1986 y de 2016), solo se elige una si la fecha de la referencia la distingue; si no, la referencia queda `sin_resolver`. El texto se toma del PDF (`/normas/descargarNrms/<id>`). Fixture: `ingest/tests/fixtures/gaceta_search_789.html`. Los formularios `/normas/busquedag1` (texto libre, `q`) y `/normas/busquedaAvanzada` (`data[TipoNorma][id_tipo_norma]`, `q`, `s`) no buscan por número y no se usan.
- **Lexivox (respaldo):** `https://www.lexivox.org/norms/BO-{DS|L|DL|DP}-{número}.html`. El texto está en `#normTxtId`; la fecha, en el `<title>` ("Bolivia: Ley Nº 789, 7 de febrero de 1986"). Una norma inexistente responde 200 con "Norma inexistente", sin `#normTxtId`. Fixtures: `lexivox_l789.html`, `lexivox_missing.html`.
