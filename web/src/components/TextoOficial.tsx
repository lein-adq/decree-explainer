import { articleLabel } from "@/lib/labels";
import type { ArticleView } from "@/lib/types";

function title(a: ArticleView): string {
  if (a.kind === "considerando") return "Considerando";
  const label = (articleLabel(a.key) ?? a.key).replace(/^Art\. /, "Artículo ");
  if (!a.heading) return label;
  const h = a.heading.toLocaleLowerCase("es");
  return `${label} · ${h.charAt(0).toLocaleUpperCase("es")}${h.slice(1)}`;
}

/** The decree's own text. Each article has id="art-{key}"; citation chips link here and :target highlights it. */
export function TextoOficial({ articles }: { articles: ArticleView[] }) {
  let chapter: string | null = null;
  return (
    <section className="card texto-oficial">
      <h2 style={{ margin: "0 0 14px", fontSize: 22 }}>Texto oficial</h2>
      {articles.length === 0 && <p className="muted">El texto no está disponible; consulte el PDF oficial.</p>}
      <div style={{ display: "flex", flexDirection: "column", gap: 14, fontSize: 14.5, lineHeight: 1.6, color: "var(--ink-soft)" }}>
        {articles.map((a) => {
          const showChapter = a.chapter && a.chapter !== chapter;
          chapter = a.chapter;
          return (
            <div key={a.key}>
              {showChapter && <h3 className="texto-chapter">{a.chapter}</h3>}
              <div id={`art-${a.key}`} className="texto-article" tabIndex={-1}>
                <div className="texto-label">{title(a)}</div>
                <div style={{ whiteSpace: "pre-line" }}>{a.text}</div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
