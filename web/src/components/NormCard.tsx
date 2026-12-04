import Link from "next/link";
import { KIND_LABEL, longDate } from "@/lib/labels";
import type { NormSummary } from "@/lib/types";
import styles from "./NormCard.module.css";

export function FichaChip({ status }: { status: NormSummary["fichaStatus"] }) {
  if (status === "verificada") return <span className="chip chip-verified">Ficha verificada</span>;
  if (status === "pendiente") return <span className="chip chip-pending">Ficha pendiente de verificación</span>;
  return null;
}

export function NormCard({ norm }: { norm: NormSummary }) {
  return (
    <article>
      <Link href={`/decreto/${norm.slug}`} className={`card ${styles.card}`}>
        <div className={styles.top}>
          <span className="chip chip-kind">{KIND_LABEL[norm.kind]}</span>{" "}
          <strong className={styles.number}>N.º {norm.number}</strong>{" "}
          <span className="muted">{longDate(norm.decreeDate)}</span>{" "}
          <span className={styles.status}>
            <FichaChip status={norm.fichaStatus} />
          </span>
        </div>
        <p className={styles.summary}>{norm.summary}</p>
        {norm.modifies.length > 0 && (
          <div className={styles.rel}>
            <span>Modifica:</span>
            {norm.modifies.map((m) => (
              <span key={m}>
                {" "}
                <span className="code-chip">{m}</span>
              </span>
            ))}
          </div>
        )}
      </Link>
    </article>
  );
}
