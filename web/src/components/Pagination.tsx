import Link from "next/link";

type Props = { page: number; total: number; pageSize: number; params: Record<string, string | undefined> };

function href(params: Props["params"], page: number): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) qs.set(k, v);
  qs.set("page", String(page));
  return `/archivo?${qs.toString()}`;
}

export function Pagination({ page, total, pageSize, params }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <nav aria-label="Paginación" style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 24 }}>
      {page > 1 && (
        <Link className="pill" href={href(params, page - 1)} rel="prev">
          ← Anterior
        </Link>
      )}
      <span className="muted">
        Página {page} de {pages}
      </span>
      {page < pages && (
        <Link className="pill" href={href(params, page + 1)} rel="next">
          Siguiente →
        </Link>
      )}
    </nav>
  );
}
