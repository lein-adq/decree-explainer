import { validDate } from "./queries";
import type { Kind } from "./types";

export type RawParams = Record<string, string | string[] | undefined>;

const first = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

/** Archive/home query string → safe values with defaults. Never throws. */
export function readParams(sp: RawParams) {
  const kindRaw = first(sp.kind)?.toUpperCase();
  const kind: Kind | undefined = kindRaw === "DS" || kindRaw === "DP" ? kindRaw : undefined;
  const pageNum = Number.parseInt(first(sp.page) ?? "", 10);
  return {
    q: (first(sp.q) ?? "").trim().slice(0, 200),
    from: validDate(first(sp.from)) ?? undefined,
    to: validDate(first(sp.to)) ?? undefined,
    kind,
    page: Number.isFinite(pageNum) && pageNum > 0 ? pageNum : 1,
  };
}
