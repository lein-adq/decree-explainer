// @vitest-environment jsdom
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import HomePage from "@/app/page";
import { NormCard } from "@/components/NormCard";
import type { NormSummary } from "@/lib/types";
import { renderServer, text } from "./render";
import { setupTestDb } from "./testdb";

let db: Awaited<ReturnType<typeof setupTestDb>>;
beforeAll(async () => {
  db = await setupTestDb();
  await db.exec(`insert into norms (gaceta_id, kind, number, decree_date, published_date, edition, summary) values
    (600, 'DP', 5784, '2026-11-25', '2026-11-25', '2133NEC', 'Designa ministro interino.'),
    (700, 'DP', 5700, '2026-11-10', '2026-11-10', '2120NEC', 'Designación antigua.')`);
});
afterAll(async () => db.teardown());

const base: NormSummary = { kind: "DS", number: 5780, slug: "ds-5780", decreeDate: "2026-11-19", publishedDate: "2026-11-21",
  edition: "2135NEC", summary: "Modifica el Artículo 18.", fichaStatus: "verificada", modifies: ["DS 789 · Art. 18"] };

describe("home", () => {
  it("test_norm_card_shows_verified_and_pending_chips", async () => {
    const v = await renderServer(<NormCard norm={base} />);
    expect(text(v.doc)).toContain("Ficha verificada");
    expect(text(v.doc)).toContain("Modifica: DS 789 · Art. 18");
    expect(v.doc.querySelector("a")?.getAttribute("href")).toBe("/decreto/ds-5780");
    const p = await renderServer(<NormCard norm={{ ...base, fichaStatus: "pendiente" }} />);
    expect(text(p.doc)).toContain("Ficha pendiente de verificación");
    expect(text(p.doc)).not.toContain("Ficha verificada");
  });

  it("test_norm_card_without_ficha_shows_no_chip", async () => {
    const { doc } = await renderServer(<NormCard norm={{ ...base, fichaStatus: null, modifies: [] }} />);
    expect(text(doc)).not.toMatch(/Ficha (verificada|pendiente)/);
    expect(text(doc)).not.toContain("Modifica:");
  });

  it("test_home_presidential_panel_counts_last_14_days", async () => {
    const { doc } = await renderServer(HomePage({ searchParams: Promise.resolve({}) }));
    expect(text(doc)).toContain(
      "Entre el 25 de noviembre y el 2 de diciembre se publicaron 3 decretos presidenciales. No llevan análisis de IA.",
    );
  });

  it("home shows title, freshness line, search form and kind filters", async () => {
    const { doc } = await renderServer(HomePage({ searchParams: Promise.resolve({ kind: "DS" }) }));
    expect(doc.querySelector("h1")?.textContent).toBe("Qué dice cada decreto, con el texto a la vista");
    expect(text(doc)).toContain("Última actualización: 2 de diciembre de 2026 · Edición 2136NEC");
    const form = doc.querySelector("form");
    expect([form?.getAttribute("action"), form?.getAttribute("method")]).toEqual(["/archivo", "get"]);
    const current = doc.querySelector('[aria-current="page"]');
    expect(current?.textContent).toBe("Decretos Supremos");
    const cards = [...doc.querySelectorAll("article a")].map((a) => a.getAttribute("href"));
    expect(cards).toEqual(["/decreto/ds-5780", "/decreto/ds-5779", "/decreto/ds-789"]);
    expect(text(doc)).toContain("Cómo leer cada ficha");
  });
});
