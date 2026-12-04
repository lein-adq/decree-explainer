import Link from "next/link";
import { NormCard } from "@/components/NormCard";
import { SearchForm } from "@/components/SearchForm";
import { dayMonth, longDate } from "@/lib/labels";
import { readParams, type RawParams } from "@/lib/params";
import { getFreshness, getLatestNorms, getRecentPresidential } from "@/lib/queries";
import styles from "./home.module.css";

export const revalidate = 600;

const FILTERS = [
  { kind: undefined, label: "Todos", href: "/" },
  { kind: "DS", label: "Decretos Supremos", href: "/?kind=DS" },
  { kind: "DP", label: "Decretos Presidenciales", href: "/?kind=DP" },
] as const;

const HEADINGS = { all: "Últimos decretos", DS: "Últimos decretos supremos", DP: "Últimos decretos presidenciales" };

function presidentialText(p: { count: number; from: string | null; to: string | null }): string {
  if (p.count === 0 || !p.from || !p.to) return "En los últimos 14 días no se publicaron decretos presidenciales.";
  const noun = p.count === 1 ? "decreto presidencial" : "decretos presidenciales";
  const verb = p.count === 1 ? "se publicó" : "se publicaron";
  const when = p.from === p.to ? `El ${dayMonth(p.from)}` : `Entre el ${dayMonth(p.from)} y el ${dayMonth(p.to)}`;
  return `${when} ${verb} ${p.count} ${noun}. No llevan análisis de IA.`;
}

export default async function HomePage({ searchParams }: { searchParams: Promise<RawParams> }) {
  const { kind } = readParams(await searchParams);
  const [norms, freshness, presidential] = await Promise.all([
    getLatestNorms({ kind, limit: 20 }),
    getFreshness(),
    getRecentPresidential(14),
  ]);

  return (
    <>
      <section className={styles.hero}>
        <h1 className={styles.title}>Qué dice cada decreto, con el texto a la vista</h1>
        <p className={styles.lead}>
          Recopilamos los decretos de la Gaceta Oficial de Bolivia y explicamos qué establecen, citando cada artículo.
          Sin opiniones y sin predicciones.
        </p>
        <SearchForm />
        {freshness.lastPublished && (
          <p className={styles.fresh}>
            Última actualización: {longDate(freshness.lastPublished)} · Edición {freshness.edition}
          </p>
        )}
        <nav className={styles.filters} aria-label="Filtrar por tipo">
          {FILTERS.map((f) => (
            <Link key={f.label} href={f.href} className="pill" aria-current={f.kind === kind ? "page" : undefined}>
              {f.label}
            </Link>
          ))}
        </nav>
      </section>

      <div className={styles.columns}>
        <section className={styles.list}>
          <h2 className={styles.h2}>{HEADINGS[kind ?? "all"]}</h2>
          {norms.length === 0 ? (
            <p className="muted">Todavía no hay decretos cargados.</p>
          ) : (
            <div className={styles.stack}>
              {norms.map((n) => (
                <NormCard key={n.slug} norm={n} />
              ))}
            </div>
          )}
          <p style={{ marginTop: 20 }}>
            <Link href={kind ? `/archivo?kind=${kind}` : "/archivo"}>Ver el archivo completo</Link>
          </p>
        </section>

        <aside className={styles.aside}>
          <div className="card">
            <h3 className={styles.h3}>Cómo leer cada ficha</h3>
            <ul className={styles.legend}>
              <li>
                <span className={styles.swatch} style={{ background: "var(--teal)" }} />
                <span><strong>Lo que dice el texto.</strong> Cada punto cita el artículo y el fragmento literal.</span>
              </li>
              <li>
                <span className={styles.swatch} style={{ background: "var(--amber)" }} />
                <span><strong>Lo que podría ocurrir.</strong> Siempre como supuesto condicional, nunca como predicción.</span>
              </li>
              <li>
                <span className={styles.swatch} style={{ background: "var(--stone)" }} />
                <span><strong>Lo que el texto no permite saber.</strong> Lo que depende de reglamentos u otras decisiones.</span>
              </li>
            </ul>
          </div>
          <div className="card">
            <h3 className={styles.h3}>Decretos presidenciales</h3>
            <p className={styles.panelText}>{presidentialText(presidential)}</p>
            <Link href="/archivo?kind=DP" className={styles.panelLink}>
              Ver decretos presidenciales
            </Link>
          </div>
        </aside>
      </div>
    </>
  );
}
