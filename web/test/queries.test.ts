import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { getFreshness, getLatestNorms, getNorm, searchNorms } from "@/lib/queries";
import { setupTestDb } from "./testdb";

let db: Awaited<ReturnType<typeof setupTestDb>>;
beforeAll(async () => {
  db = await setupTestDb();
});
afterAll(async () => db.teardown());

describe("queries", () => {
  it("test_getLatestNorms_orders_by_published_desc_and_filters_kind", async () => {
    const all = await getLatestNorms({ limit: 10 });
    expect(all.map((n) => n.slug)).toEqual(["dp-5787", "dp-5786", "ds-5780", "ds-5779", "ds-789"]);
    const ds = await getLatestNorms({ kind: "DS", limit: 2 });
    expect(ds.map((n) => n.slug)).toEqual(["ds-5780", "ds-5779"]);
    expect(ds[0]).toMatchObject({ kind: "DS", number: 5780, decreeDate: "2026-11-19", publishedDate: "2026-11-21",
      edition: "2135NEC", fichaStatus: "verificada", modifies: ["DS 789 · Art. 18"] });
    expect(ds[1]).toMatchObject({ fichaStatus: "pendiente", modifies: ["DS 5595"] });
    expect(all.find((n) => n.slug === "ds-789")?.fichaStatus).toBeNull();
  });

  it("test_getNorm_returns_ficha_only_when_verificada", async () => {
    const verified = await getNorm("DS", 5780);
    expect(verified?.ficha?.what_it_says[0].citations[0].article_key).toBe("art-unico");
    expect(verified?.fichaMeta).toEqual({ model: "claude-sonnet-5-5", promptVersion: "1.0", generatedAt: "2026-11-22T10:00:00.000Z" });
    expect(verified?.articles.map((a) => a.key)).toEqual(["considerando", "art-unico", "disp-final-primera"]);
    expect(verified?.pdfUrl).toBe("https://gacetaoficialdebolivia.gob.bo/normas/descargarNrms/300");
    expect(verified?.cites).toEqual([
      { label: "DS 789", article: "Art. 18", status: "resuelta", articleFound: true, slug: "ds-789" },
      { label: "Constitución Política del Estado", article: "Art. 229", status: "sin_resolver", articleFound: null, slug: null },
      { label: "Ley 64", article: "Art. 7, Par. II", status: "resuelta", articleFound: false, slug: null },
    ]);
    const pending = await getNorm("DS", 5779);
    expect(pending?.fichaStatus).toBe("pendiente");
    expect(pending?.ficha).toBeNull();
    expect(pending?.fichaMeta).toBeNull();
    const cited = await getNorm("DS", 789);
    expect(cited?.citedBy).toEqual([{ label: "DS 5780", article: "Art. Único", status: "resuelta", articleFound: true, slug: "ds-5780" }]);
  });

  it("test_getNorm_unknown_returns_null", async () => {
    expect(await getNorm("DS", 999999)).toBeNull();
    expect(await getNorm("DP", 5780)).toBeNull();
  });

  it("test_searchNorms_digits_match_number_first", async () => {
    const r = await searchNorms({ q: "789", page: 1 });
    expect(r.items[0].slug).toBe("ds-789");
    expect(r.items.map((n) => n.slug)).toContain("ds-5780"); // its summary mentions 789
    expect(r.pageSize).toBe(50);
    expect(r.total).toBe(r.items.length);
  });

  it("searchNorms filters by words, dates and kind and tolerates tsquery syntax", async () => {
    expect((await searchNorms({ q: "simplificación", page: 1 })).items.map((n) => n.slug)).toEqual(["ds-5779"]);
    expect((await searchNorms({ q: "capacitación", page: 1 })).items.map((n) => n.slug)).toEqual(["ds-5780", "ds-789"]);
    expect((await searchNorms({ q: "a & | ! (", page: 1 })).total).toBe(0);
    const range = await searchNorms({ from: "2026-11-20", to: "2026-12-31", kind: "DP", page: 1 });
    expect(range.items.map((n) => n.slug)).toEqual(["dp-5787", "dp-5786"]);
  });

  it("getFreshness returns the latest publication and its edition", async () => {
    expect(await getFreshness()).toEqual({ lastPublished: "2026-12-02", edition: "2136NEC" });
  });
});
