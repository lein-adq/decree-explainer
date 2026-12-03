import type { Kind } from "./types";

export const KIND_LABEL: Record<Kind, string> = { DS: "Decreto Supremo", DP: "Decreto Presidencial" };
const TARGET_LABEL: Record<string, string> = { DS: "DS", DP: "DP", DL: "DL", LEY: "Ley" };

export function slugFor(kind: string, number: number | string): string {
  return `${kind.toLowerCase()}-${number}`;
}

/** 'ds-5780' → { kind: 'DS', number: 5780 }; anything else → null. */
export function parseSlug(slug: string): { kind: Kind; number: number } | null {
  const m = /^(ds|dp)-([1-9]\d{0,6})$/.exec(slug);
  return m ? { kind: m[1].toUpperCase() as Kind, number: Number(m[2]) } : null;
}

export function normLabel(kind: string, number: string): string {
  if (kind === "CPE") return "Constitución Política del Estado";
  return `${TARGET_LABEL[kind] ?? kind} ${number}`.trim();
}

/** 'art-18' → 'Art. 18', 'art-unico' → 'Art. Único', 'disp-adicional-quinta' → 'Disposición Adicional Quinta'. */
export function articleLabel(key: string | null, paragraph?: string | null): string | null {
  if (!key) return null;
  let label: string;
  if (key === "art-unico") label = "Art. Único";
  else if (key.startsWith("art-")) label = `Art. ${key.slice(4).toUpperCase()}`;
  else if (key.startsWith("disp-"))
    label = "Disposición " + key.slice(5).split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");
  else if (key === "considerando") label = "Considerando";
  else label = key;
  return paragraph ? `${label}, Par. ${paragraph}` : label;
}

const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
  "octubre", "noviembre", "diciembre"];

/** '2026-11-19' → '19 de noviembre de 2026' */
export function longDate(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} de ${MONTHS[m - 1]} de ${y}`;
}

/** '2026-11-19' → '19 de noviembre' */
export function dayMonth(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} de ${MONTHS[m - 1]}`;
}
