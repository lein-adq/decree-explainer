import Link from "next/link";
import type { RefView } from "@/lib/types";

function name(r: RefView): string {
  return r.article ? `${r.label} · ${r.article}` : r.label;
}

function RefChip({ r }: { r: RefView }) {
  if (r.status === "sin_resolver") return <span className="ref-chip ref-unresolved">{`${name(r)} · sin resolver`}</span>;
  const chip = r.slug ? (
    <Link href={`/decreto/${r.slug}`} className="ref-chip">
      {name(r)}
    </Link>
  ) : (
    <span className="ref-chip">{name(r)}</span>
  );
  return (
    <span className="ref-item">
      {chip}
      {r.articleFound === false && <span className="ref-warning"> artículo no encontrado</span>}
    </span>
  );
}

export function RefList({ cites, citedBy }: { cites: RefView[]; citedBy: RefView[] }) {
  return (
    <section className="card">
      <h2 style={{ margin: "0 0 6px", fontSize: 22 }}>Normas que cita</h2>
      <p className="muted" style={{ margin: "0 0 12px", fontSize: 14 }}>
        Relación explícita: aparece en el texto del decreto.
      </p>
      {cites.length === 0 ? (
        <p style={{ margin: 0, fontSize: 14 }} className="muted">
          Ninguna.
        </p>
      ) : (
        <ul className="ref-list">
          {cites.map((r, i) => (
            <li key={i}>
              <RefChip r={r} />
            </li>
          ))}
        </ul>
      )}
      <h3 style={{ margin: "20px 0 6px", fontSize: 15 }}>Normas que lo citan</h3>
      {citedBy.length === 0 ? (
        <p style={{ margin: 0, fontSize: 14 }} className="muted">
          Ninguna por ahora.
        </p>
      ) : (
        <ul className="ref-list">
          {citedBy.map((r, i) => (
            <li key={i}>
              <RefChip r={r} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
