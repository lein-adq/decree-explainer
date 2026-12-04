export const FOOTER_TEXT =
  "Fuente: gacetaoficialdebolivia.gob.bo. El análisis lo genera una IA y se verifica automáticamente contra el texto del decreto. No es asesoría legal ni un sitio oficial.";

export function SiteFooter() {
  return <footer className="footer">{FOOTER_TEXT}</footer>;
}
