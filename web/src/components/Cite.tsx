import { articleLabel } from "@/lib/labels";
import type { Cita } from "@/lib/types";

/** Chip linking to the cited article in the official text, plus the literal fragment. */
export function Cites({ citations, showFragments = true }: { citations: Cita[]; showFragments?: boolean }) {
  return (
    <>
      {citations.map((c, i) => (
        <span key={`${c.article_key}-${i}`}>
          {" "}
          <a href={`#art-${c.article_key}`} className="cite-chip">
            {articleLabel(c.article_key)}
          </a>
        </span>
      ))}
      {showFragments &&
        citations.map((c, i) => (
          <blockquote key={`f-${c.article_key}-${i}`} className="cite-fragment">
            «{c.fragment}»
          </blockquote>
        ))}
    </>
  );
}
