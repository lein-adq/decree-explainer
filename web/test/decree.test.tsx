// @vitest-environment jsdom
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import DecreePage from "@/app/decreto/[slug]/page";
import { FichaView } from "@/components/FichaView";
import { RefList } from "@/components/RefList";
import { TextoOficial } from "@/components/TextoOficial";
import type { Ficha } from "@/lib/types";
import { renderServer, text } from "./render";
import { setupTestDb } from "./testdb";

let db: Awaited<ReturnType<typeof setupTestDb>>;
beforeAll(async () => {
  db = await setupTestDb();
});
afterAll(async () => db.teardown());

const page = (slug: string) => renderServer(DecreePage({ params: Promise.resolve({ slug }) }));
const cite = (key: string, fragment: string) => [{ article_key: key, fragment }];

const FICHA: Ficha = {
  what_it_says: [{ text: "Cambia la frecuencia.", citations: cite("art-unico", "dos veces al año") }],
  purpose_and_mechanisms: {
    purpose: { text: "Capacitar.", citations: cite("considerando", "capacitación") },
    character: null, scope: null, executor: null, term: null, legal_framework: [],
  },
  affected: [{ text: "Abogados del Estado.", citations: cite("art-unico", "abogados") }],
  in_force: null,
  needs_regulation: [],
  scenarios: [{ condition: "Si la Escuela organiza dos cursos,", consequence: "entonces cumple el texto.", citations: cite("art-unico", "dos veces") }],
  limits: ["El texto no indica el costo."],
  changes: [
    { target: "Decreto Supremo N° 789, Artículo 18", before: "una vez al año", after: "dos veces al año", comparable: true },
    { target: "Decreto Supremo N° 789, Artículo 19", before: null, after: null, comparable: false },
  ],
};

describe("decree page", () => {
  it("test_ficha_view_renders_all_sections_in_order", async () => {
    const { doc } = await renderServer(<FichaView ficha={FICHA} />);
    expect([...doc.querySelectorAll("h2")].map((h) => h.textContent)).toEqual([
      "Qué dice",
      "Finalidad declarada y mecanismos",
      "Qué cambia, cuándo rige y qué falta",
      "Lo que podría ocurrir",
      "Lo que el texto no permite saber",
    ]);
    expect(text(doc)).toContain("«dos veces al año»");
    expect(text(doc)).toContain("El texto no indica el costo.");
    const diff = text(doc);
    expect(diff).toContain("− una vez al año");
    expect(diff).toContain("+ dos veces al año");
  });

  it("test_scenarios_block_has_not_predictions_caption", async () => {
    const { doc } = await renderServer(<FichaView ficha={FICHA} />);
    const section = [...doc.querySelectorAll("section")].find((s) => s.querySelector("h2")?.textContent === "Lo que podría ocurrir");
    expect(section?.textContent).toContain("Supuestos que dependen de cómo se aplique el decreto. No son predicciones.");
    expect(section?.textContent).toContain("Si la Escuela organiza dos cursos, entonces cumple el texto.");
  });

  it("test_citation_chip_links_to_article_anchor", async () => {
    const ficha = await renderServer(<FichaView ficha={FICHA} />);
    const chip = ficha.doc.querySelector('a[href="#art-art-unico"]');
    expect(chip?.textContent).toBe("Art. Único");
    const texto = await renderServer(
      <TextoOficial articles={[{ key: "art-unico", kind: "articulo", number: "UNICO", heading: "MODIFICACIÓN", chapter: null, text: "Se modifica." }]} />,
    );
    expect(texto.doc.getElementById("art-art-unico")?.textContent).toContain("Se modifica.");
  });

  it("test_unresolved_reference_chip_and_article_not_found_notice", async () => {
    const { doc } = await renderServer(
      <RefList
        cites={[
          { label: "Constitución Política del Estado", article: "Art. 229", status: "sin_resolver", articleFound: null, slug: null },
          { label: "Ley 64", article: "Art. 7", status: "resuelta", articleFound: false, slug: null },
          { label: "DS 789", article: "Art. 18", status: "resuelta", articleFound: true, slug: "ds-789" },
        ]}
        citedBy={[]}
      />,
    );
    expect(doc.querySelector(".ref-unresolved")?.textContent).toBe("Constitución Política del Estado · Art. 229 · sin resolver");
    expect(text(doc)).toContain("artículo no encontrado");
    expect(doc.querySelector('a[href="/decreto/ds-789"]')?.textContent).toBe("DS 789 · Art. 18");
    expect(text(doc)).toContain("Ninguna por ahora.");
  });

  it("test_non_comparable_change_shows_notice", async () => {
    const { doc } = await renderServer(<FichaView ficha={FICHA} />);
    expect(text(doc)).toContain("No se pudo comparar el texto con la norma anterior.");
  });

  it("verified page shows header, ficha, official text and references", async () => {
    const { doc } = await page("ds-5780");
    expect(doc.querySelector("h1")?.textContent).toBe("Decreto Supremo N.º 5780");
    expect(text(doc)).toContain("Ficha verificada: las citas coinciden con el texto");
    expect(text(doc)).toContain("Generada el 22 de noviembre de 2026 · Versión de prompt 1.0");
    expect(doc.querySelector('a[href="https://gacetaoficialdebolivia.gob.bo/normas/descargarNrms/300"]')?.textContent).toBe(
      "Ver PDF oficial en la Gaceta",
    );
    expect(doc.getElementById("art-disp-final-primera")).not.toBeNull();
    expect(text(doc)).toContain("Normas que cita");
  });

  it("test_pending_ficha_hides_ai_content", async () => {
    const { doc } = await page("ds-5779");
    expect(text(doc)).toContain("Ficha pendiente de verificación");
    expect(text(doc)).not.toContain("TEXTO DE IA NO VERIFICADO");
    expect(doc.querySelectorAll("h2")).not.toContain("Qué dice");
    expect([...doc.querySelectorAll("h2")].map((h) => h.textContent)).not.toContain("Qué dice");
  });

  it("test_dp_page_shows_template_and_no_ficha", async () => {
    const { doc } = await page("dp-5786");
    expect(text(doc)).toContain("Decreto presidencial: sin análisis de IA");
    expect(text(doc)).toContain("Designa ministro interino de Economía.");
    expect(doc.querySelector('a[href="https://gacetaoficialdebolivia.gob.bo/normas/descargarNrms/400"]')).not.toBeNull();
    expect([...doc.querySelectorAll("h2")].map((h) => h.textContent)).not.toContain("Qué dice");
  });

  it("test_unknown_slug_is_not_found", async () => {
    for (const slug of ["ds-999999", "xx-12", "ds-abc", "ds-0012", "DS-5780"]) {
      await expect(page(slug)).rejects.toThrow("NEXT_NOT_FOUND");
    }
  });
});

describe("about page", () => {
  it("has the four method paragraphs", async () => {
    const About = (await import("@/app/acerca/page")).default;
    const { doc } = await renderServer(<About />);
    expect(doc.querySelector("h1")?.textContent).toBe("Acerca de este sitio");
    expect(doc.querySelectorAll("main p, article p, section p").length).toBeGreaterThanOrEqual(4);
    expect(text(doc)).toContain("Gaceta Oficial de Bolivia");
  });
});
