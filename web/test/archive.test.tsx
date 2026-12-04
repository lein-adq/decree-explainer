// @vitest-environment jsdom
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import ArchivePage from "@/app/archivo/page";
import { Pagination } from "@/components/Pagination";
import { renderServer, text } from "./render";
import { setupTestDb } from "./testdb";

let db: Awaited<ReturnType<typeof setupTestDb>>;
beforeAll(async () => {
  db = await setupTestDb();
});
afterAll(async () => db.teardown());

const archive = (sp: Record<string, string | string[]>) => renderServer(ArchivePage({ searchParams: Promise.resolve(sp) }));
const slugs = (doc: Document) => [...doc.querySelectorAll("article a")].map((a) => a.getAttribute("href"));

describe("archive", () => {
  it("test_archive_empty_result_message", async () => {
    const { doc } = await archive({ q: "palabrainexistente" });
    expect(text(doc)).toContain("No se encontraron decretos.");
  });

  it("test_archive_ignores_invalid_dates_and_negative_page_without_error", async () => {
    const { doc } = await archive({ from: "2026-13-45", to: "ayer", page: "-3", kind: "XX" });
    expect(slugs(doc)).toHaveLength(5);
  });

  it("test_archive_q_with_tsquery_special_characters_does_not_error", async () => {
    const { doc } = await archive({ q: "a & | ! (" });
    expect(text(doc)).toContain("No se encontraron decretos.");
  });

  it("test_archive_digits_query_lists_exact_number_first", async () => {
    const { doc } = await archive({ q: "789" });
    expect(slugs(doc)[0]).toBe("/decreto/ds-789");
  });

  it("archive keeps the query in the form and filters by kind", async () => {
    const { doc } = await archive({ q: "designa", kind: "DP" });
    expect((doc.querySelector('input[name="q"]') as HTMLInputElement).value).toBe("designa");
    expect(slugs(doc)).toEqual(["/decreto/dp-5787", "/decreto/dp-5786"]);
  });

  it("test_pagination_links_keep_filters", async () => {
    const { doc } = await renderServer(
      <Pagination page={2} total={160} pageSize={50} params={{ q: "pan", kind: "DS", from: "2026-01-01" }} />,
    );
    const hrefs = [...doc.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual([
      "/archivo?q=pan&kind=DS&from=2026-01-01&page=1",
      "/archivo?q=pan&kind=DS&from=2026-01-01&page=3",
    ]);
    expect(text(doc)).toContain("Página 2 de 4");
  });
});
