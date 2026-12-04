import { query } from "./db";
import { articleLabel, normLabel, slugFor } from "./labels";
import type { Ficha, FichaStatus, Kind, NormDetail, NormSummary, RefView } from "./types";

export const PAGE_SIZE = 50 as const;
const GACETA = "https://gacetaoficialdebolivia.gob.bo";

type SummaryRow = {
  gaceta_id: number;
  kind: Kind;
  number: number;
  decree_date: string;
  published_date: string;
  edition: string;
  summary: string;
  ficha_status: FichaStatus;
  modifies: { kind: string; number: string; article: string | null; paragraph: string | null }[] | null;
};

const SUMMARY_SELECT = `
  select n.gaceta_id, n.kind, n.number, n.decree_date, n.published_date, n.edition, n.summary,
         f.status as ficha_status,
         (select json_agg(json_build_object('kind', r.target_kind, 'number', r.target_number,
                                            'article', r.target_article, 'paragraph', r.target_paragraph)
                          order by r.id)
            from norm_references r
           where r.origin_gaceta_id = n.gaceta_id and r.relation = 'modifica') as modifies
    from norms n
    left join fichas f on f.gaceta_id = n.gaceta_id`;

function toSummary(r: SummaryRow): NormSummary {
  const modifies = [
    ...new Set(
      (r.modifies ?? []).map((m) => {
        const art = articleLabel(m.article, m.paragraph);
        return art ? `${normLabel(m.kind, m.number)} · ${art}` : normLabel(m.kind, m.number);
      }),
    ),
  ];
  return {
    kind: r.kind,
    number: r.number,
    slug: slugFor(r.kind, r.number),
    decreeDate: r.decree_date,
    publishedDate: r.published_date,
    edition: r.edition,
    summary: r.summary,
    fichaStatus: r.ficha_status ?? null,
    modifies,
  };
}

export async function getLatestNorms(opts: { kind?: Kind; limit: number }): Promise<NormSummary[]> {
  const rows = await query<SummaryRow>(
    `${SUMMARY_SELECT}
      where ($1::text is null or n.kind = $1)
      order by n.published_date desc, n.number desc
      limit $2`,
    [opts.kind ?? null, opts.limit],
  );
  return rows.map(toSummary);
}

/** 'YYYY-MM-DD' that is a real calendar date, else null. */
export function validDate(v: string | undefined | null): string | null {
  if (!v || !/^\d{4}-\d{2}-\d{2}$/.test(v)) return null;
  const d = new Date(`${v}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === v ? v : null;
}

export async function searchNorms(opts: {
  q?: string;
  from?: string;
  to?: string;
  kind?: Kind;
  page: number;
}): Promise<{ items: NormSummary[]; total: number; pageSize: typeof PAGE_SIZE }> {
  const q = (opts.q ?? "").trim().slice(0, 200);
  const digits = /^\d{1,7}$/.test(q) ? Number(q) : null;
  const from = validDate(opts.from);
  const to = validDate(opts.to);
  const page = Number.isInteger(opts.page) && opts.page > 0 ? opts.page : 1;
  // websearch_to_tsquery never raises on user syntax (&, |, !, parentheses...).
  const where = `
      where ($1::text = '' or n.number = $2::int
             or to_tsvector('spanish', n.summary) @@ websearch_to_tsquery('spanish', $1)
             or exists (select 1 from articles a where a.gaceta_id = n.gaceta_id
                          and to_tsvector('spanish', a.text) @@ websearch_to_tsquery('spanish', $1)))
        and ($3::date is null or n.decree_date >= $3::date)
        and ($4::date is null or n.decree_date <= $4::date)
        and ($5::text is null or n.kind = $5)`;
  const params = [q, digits, from, to, opts.kind ?? null];
  const [{ total }] = await query<{ total: number }>(`select count(*)::int as total from norms n ${where}`, params);
  const rows = await query<SummaryRow>(
    `${SUMMARY_SELECT} ${where}
      order by (n.number = $2::int) desc nulls last, n.published_date desc, n.number desc
      limit ${PAGE_SIZE} offset $6`,
    [...params, (page - 1) * PAGE_SIZE],
  );
  return { items: rows.map(toSummary), total, pageSize: PAGE_SIZE };
}

export async function getFreshness(): Promise<{ lastPublished: string | null; edition: string | null }> {
  const rows = await query<{ published_date: string; edition: string }>(
    "select published_date, edition from norms order by published_date desc, number desc limit 1",
  );
  return { lastPublished: rows[0]?.published_date ?? null, edition: rows[0]?.edition ?? null };
}

/** Presidential decrees published in the window ending at the latest publication. */
export async function getRecentPresidential(days: number): Promise<{ count: number; from: string | null; to: string | null }> {
  const [row] = await query<{ count: number; first: string | null; last: string | null }>(
    `with latest as (select max(published_date) as d from norms)
     select count(*)::int as count, min(n.published_date) as first, max(n.published_date) as last
       from norms n, latest
      where n.kind = 'DP' and n.published_date > latest.d - $1::int`,
    [days],
  );
  return { count: row.count, from: row.first, to: row.last };
}

type RefRow = {
  target_kind: string;
  target_number: string;
  target_article: string | null;
  target_paragraph: string | null;
  resolution_status: "resuelta" | "sin_resolver";
  article_found: boolean | null;
  resolved_kind: string | null;
  resolved_number: number | null;
};

export async function getNorm(kind: Kind, number: number): Promise<NormDetail | null> {
  const [row] = await query<SummaryRow & { ficha: Ficha | null; model: string | null; prompt_version: string | null; generated_at: Date | null }>(
    `select s.*, f.ficha, f.model, f.prompt_version, f.generated_at
       from (${SUMMARY_SELECT} where n.kind = $1 and n.number = $2) s
       left join fichas f on f.gaceta_id = s.gaceta_id`,
    [kind, number],
  );
  if (!row) return null;
  const id = row.gaceta_id;

  const [articles, cites, citedBy] = await Promise.all([
    query<NormDetail["articles"][number]>(
      "select key, kind, number, heading, chapter, text from articles where gaceta_id = $1 order by ordinal",
      [id],
    ),
    query<RefRow>(
      `select r.target_kind, r.target_number, r.target_article, r.target_paragraph, r.resolution_status,
              r.article_found, t.kind as resolved_kind, t.number as resolved_number
         from norm_references r left join norms t on t.gaceta_id = r.resolved_gaceta_id
        where r.origin_gaceta_id = $1 order by r.id`,
      [id],
    ),
    query<{ kind: string; number: number; origin_article_key: string | null; article_found: boolean | null }>(
      `select distinct on (o.gaceta_id, r.origin_article_key) o.kind, o.number, r.origin_article_key, r.article_found
         from norm_references r join norms o on o.gaceta_id = r.origin_gaceta_id
        where r.resolved_gaceta_id = $1
        order by o.gaceta_id, r.origin_article_key`,
      [id],
    ),
  ]);

  const verified = row.ficha_status === "verificada";
  return {
    ...toSummary(row),
    articles,
    ficha: verified ? row.ficha : null,
    fichaMeta:
      verified && row.model && row.prompt_version && row.generated_at
        ? { model: row.model, promptVersion: row.prompt_version, generatedAt: new Date(row.generated_at).toISOString() }
        : null,
    cites: cites.map(
      (r): RefView => ({
        label: normLabel(r.target_kind, r.target_number),
        article: articleLabel(r.target_article, r.target_paragraph),
        status: r.resolution_status,
        articleFound: r.article_found,
        slug: r.resolved_kind && r.resolved_number ? slugFor(r.resolved_kind, r.resolved_number) : null,
      }),
    ),
    citedBy: citedBy.map(
      (r): RefView => ({
        label: normLabel(r.kind, String(r.number)),
        article: articleLabel(r.origin_article_key),
        status: "resuelta",
        articleFound: r.article_found,
        slug: slugFor(r.kind, r.number),
      }),
    ),
    pdfUrl: `${GACETA}/normas/descargarNrms/${id}`,
  };
}
