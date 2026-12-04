import type { Metadata } from "next";
import { NormCard } from "@/components/NormCard";
import { Pagination } from "@/components/Pagination";
import { SearchForm } from "@/components/SearchForm";
import { readParams, type RawParams } from "@/lib/params";
import { searchNorms } from "@/lib/queries";

export const revalidate = 600;
export const metadata: Metadata = { title: "Archivo" };

export default async function ArchivePage({ searchParams }: { searchParams: Promise<RawParams> }) {
  const params = readParams(await searchParams);
  const result = await searchNorms(params);
  const filters = { q: params.q || undefined, kind: params.kind, from: params.from, to: params.to };

  return (
    <div className="page">
      <h1 style={{ margin: "0 0 20px", fontSize: 36 }}>Archivo</h1>
      <SearchForm q={params.q} from={params.from} to={params.to} kind={params.kind} advanced />
      <p className="muted" style={{ margin: "20px 0" }} aria-live="polite">
        {result.total === 1 ? "1 decreto" : `${result.total} decretos`}
      </p>
      {result.items.length === 0 ? (
        <p>No se encontraron decretos.</p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {result.items.map((n) => (
            <NormCard key={n.slug} norm={n} />
          ))}
        </div>
      )}
      <Pagination page={params.page} total={result.total} pageSize={result.pageSize} params={filters} />
    </div>
  );
}
