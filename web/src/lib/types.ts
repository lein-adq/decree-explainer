// Mirrors ingest/src/observatorio/analysis/schema.py: the JSON stored in fichas.ficha.

export type Cita = { article_key: string; fragment: string };
export type Claim = { text: string; citations: Cita[] };
export type Scenario = { condition: string; consequence: string; citations: Cita[] };
export type Purpose = {
  purpose: Claim | null;
  character: Claim | null;
  scope: Claim | null;
  executor: Claim | null;
  term: Claim | null;
  legal_framework: Claim[];
};
export type Change = { target: string; before: string | null; after: string | null; comparable: boolean };
export type Ficha = {
  what_it_says: Claim[];
  purpose_and_mechanisms: Purpose;
  affected: Claim[];
  in_force: Claim | null;
  needs_regulation: Claim[];
  scenarios: Scenario[];
  limits: string[];
  changes: Change[];
};

export type Kind = "DS" | "DP";
export type FichaStatus = "verificada" | "pendiente" | null;

export type NormSummary = {
  kind: Kind;
  number: number;
  slug: string;
  decreeDate: string;
  publishedDate: string;
  edition: string;
  summary: string;
  fichaStatus: FichaStatus;
  modifies: string[];
};

export type RefView = {
  label: string;
  article: string | null;
  status: "resuelta" | "sin_resolver";
  articleFound: boolean | null;
  slug: string | null;
};

export type ArticleView = {
  key: string;
  kind: string;
  number: string;
  heading: string | null;
  chapter: string | null;
  text: string;
};

export type NormDetail = NormSummary & {
  articles: ArticleView[];
  ficha: Ficha | null;
  fichaMeta: { model: string; promptVersion: string; generatedAt: string } | null;
  cites: RefView[];
  citedBy: RefView[];
  pdfUrl: string;
};
