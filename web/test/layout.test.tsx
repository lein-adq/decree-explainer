import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import RootLayout from "@/app/layout";
import { SiteHeader } from "@/components/SiteHeader";

const BANNER = "Sitio no oficial. El texto que rige es el publicado por la Gaceta Oficial de Bolivia.";
const FOOTER =
  "Fuente: gacetaoficialdebolivia.gob.bo. El análisis lo genera una IA y se verifica automáticamente contra el texto del decreto. No es asesoría legal ni un sitio oficial.";

describe("layout", () => {
  it("test_layout_renders_banner_and_footer_copy_exactly", () => {
    const html = renderToStaticMarkup(<RootLayout><p>contenido</p></RootLayout>);
    expect(html).toContain('<html lang="es"');
    expect(html).toContain(BANNER);
    expect(html).toContain(FOOTER);
    expect(html).toContain("contenido");
  });

  it("test_header_has_no_layer2_links", () => {
    const html = renderToStaticMarkup(<SiteHeader />);
    const links = [...html.matchAll(/<a [^>]*href="([^"]+)"[^>]*>([^<]*)</g)].map((m) => [m[1], m[2]]);
    expect(links.filter(([, t]) => t)).toEqual([["/", "Inicio"], ["/archivo", "Archivo"], ["/acerca", "Acerca de"]]);
    expect(html).not.toMatch(/Comparar|Preguntar/);
  });
});
