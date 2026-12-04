import type { Kind } from "@/lib/types";

type Props = { q?: string; from?: string; to?: string; kind?: Kind; advanced?: boolean };

export function SearchForm({ q = "", from, to, kind, advanced = false }: Props) {
  return (
    <form action="/archivo" method="get" role="search" style={{ display: "flex", flexWrap: "wrap", gap: 12, maxWidth: 760 }}>
      <label htmlFor="q" className="sr-only">
        Buscar un decreto
      </label>
      <input
        id="q"
        name="q"
        type="search"
        className="input"
        defaultValue={q}
        placeholder="Número, fecha o palabra clave (ej. 5775, diésel, crédito)"
        style={{ flex: "1 1 280px" }}
      />
      {advanced && (
        <>
          <label style={{ display: "flex", flexDirection: "column", fontSize: 13 }} className="muted">
            Desde
            <input name="from" type="date" className="input" defaultValue={from} />
          </label>
          <label style={{ display: "flex", flexDirection: "column", fontSize: 13 }} className="muted">
            Hasta
            <input name="to" type="date" className="input" defaultValue={to} />
          </label>
          <label style={{ display: "flex", flexDirection: "column", fontSize: 13 }} className="muted">
            Tipo
            <select name="kind" className="input" defaultValue={kind ?? ""}>
              <option value="">Todos</option>
              <option value="DS">Decretos Supremos</option>
              <option value="DP">Decretos Presidenciales</option>
            </select>
          </label>
        </>
      )}
      <button type="submit" className="button" style={{ alignSelf: "flex-end" }}>
        Buscar
      </button>
    </form>
  );
}
