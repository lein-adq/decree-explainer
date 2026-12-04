import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { FichaView } from "@/components/FichaView";
import { RefList } from "@/components/RefList";
import { TextoOficial } from "@/components/TextoOficial";
import { KIND_LABEL, longDate, parseSlug } from "@/lib/labels";
import { getNorm } from "@/lib/queries";
import styles from "./decree.module.css";

export const revalidate = 600;

type Props = { params: Promise<{ slug: string }> };

async function load(slug: string) {
  const parsed = parseSlug(slug);
  const norm = parsed ? await getNorm(parsed.kind, parsed.number) : null;
  if (!norm) notFound();
  return norm!;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const parsed = parseSlug((await params).slug);
  return { title: parsed ? `${KIND_LABEL[parsed.kind]} N.º ${parsed.number}` : "Decreto" };
}

export default async function DecreePage({ params }: Props) {
  const norm = await load((await params).slug);
  const isDS = norm.kind === "DS";

  return (
    <div className="page">
      <Link href="/" className={styles.back}>
        ← Volver a los últimos decretos
      </Link>
      <div className={styles.meta}>
        <span className="chip chip-kind">{KIND_LABEL[norm.kind]}</span>{" "}
        <span className="muted">
          {longDate(norm.decreeDate)} · Edición {norm.edition}
        </span>
      </div>
      <h1 className={styles.title}>
        {KIND_LABEL[norm.kind]} N.º {norm.number}
      </h1>
      <p className={styles.summary}>{norm.summary}</p>

      <div className={styles.status}>
        {isDS && norm.ficha && norm.fichaMeta && (
          <>
            <span className={styles.verified}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
                <circle cx="9" cy="9" r="8" stroke="#0B5C63" strokeWidth="1.6" />
                <path d="M5.5 9.2l2.4 2.3 4.6-5" stroke="#0B5C63" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Ficha verificada: las citas coinciden con el texto
            </span>{" "}
            <span>
              Generada el {longDate(norm.fichaMeta.generatedAt)} · Versión de prompt {norm.fichaMeta.promptVersion}
            </span>{" "}
          </>
        )}
        {isDS && !norm.ficha && norm.fichaStatus === "pendiente" && (
          <>
            <span className="chip chip-pending">Ficha pendiente de verificación</span>{" "}
          </>
        )}
        {!isDS && (
          <>
            <span className="chip chip-kind">Decreto presidencial: sin análisis de IA</span>{" "}
          </>
        )}
        <a href={norm.pdfUrl} className={styles.pdf}>
          Ver PDF oficial en la Gaceta
        </a>
      </div>

      <div className={styles.columns}>
        <div className={styles.main}>
          {norm.ficha ? (
            <FichaView ficha={norm.ficha} />
          ) : (
            <section className="card">
              {!isDS ? (
                <p style={{ margin: 0 }}>
                  Los decretos presidenciales (designaciones y similares) no llevan ficha de IA. Arriba está el resumen
                  publicado por la Gaceta y el enlace al PDF oficial.
                </p>
              ) : norm.fichaStatus === "pendiente" ? (
                <p style={{ margin: 0 }}>
                  La ficha generada para este decreto no pasó la verificación automática de citas, por eso no se
                  publica. Puede leer el texto oficial al lado.
                </p>
              ) : (
                <p style={{ margin: 0 }}>Este decreto todavía no tiene ficha. Puede leer el texto oficial al lado.</p>
              )}
            </section>
          )}
        </div>
        <aside className={styles.aside}>
          <TextoOficial articles={norm.articles} />
          <RefList cites={norm.cites} citedBy={norm.citedBy} />
        </aside>
      </div>
    </div>
  );
}
