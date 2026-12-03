# Observatorio de Decretos de Bolivia

Decretos de la Gaceta Oficial de Bolivia, con una ficha de IA por decreto cuyas citas se verifican contra el texto.
Diseño: `docs/superpowers/specs/2026-12-02-gaceta-decretos-design.md`. Plan de la capa 1: `docs/superpowers/plans/2026-12-03-capa1-ingesta-y-web.md`.

## Decisiones

- **Texto: PDF como fuente principal** (comparado en DS 5780, 2026-12-03). El PDF es el documento oficial y trae el mismo contenido que la vista HTML `verGratis_gob`; sus saltos de línea no afectan la validación de citas porque `normalize` colapsa los espacios.
  La vista HTML conserva mejor los párrafos, pero mezcla la plantilla del sitio y habría que limpiarla aparte; queda como respaldo posible, sin implementar.
  Se quitan los pies «TEXTO DE CONSULTA», «Gaceta Oficial de Bolivia» y «Derechos Reservados © AAAA»; el OCR (Tesseract `spa`) solo corre si el PDF no tiene capa de texto.
