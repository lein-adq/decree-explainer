import type { Claim, Ficha } from "@/lib/types";
import { Cites } from "./Cite";
import styles from "./FichaView.module.css";

function Swatch({ color }: { color: string }) {
  return <span className={styles.swatch} style={{ background: color }} aria-hidden="true" />;
}

function ClaimText({ claim }: { claim: Claim }) {
  return (
    <>
      {claim.text}
      <Cites citations={claim.citations} showFragments={false} />
    </>
  );
}

const NOT_SAID = <span className="muted">El texto no lo indica.</span>;

export function FichaView({ ficha }: { ficha: Ficha }) {
  const p = ficha.purpose_and_mechanisms;
  const rows: [string, Claim | null][] = [
    ["Finalidad declarada", p.purpose],
    ["Carácter", p.character],
    ["Alcance", p.scope],
    ["Quién ejecuta", p.executor],
    ["Plazo", p.term],
  ];

  return (
    <div className={styles.stack}>
      <section className={styles.section}>
        <h2 className={styles.h2}>
          <Swatch color="var(--teal)" />
          Qué dice
        </h2>
        <ul className={styles.list}>
          {ficha.what_it_says.map((c, i) => (
            <li key={i}>
              {c.text}
              <Cites citations={c.citations} />
            </li>
          ))}
        </ul>
      </section>

      <section className={styles.section}>
        <h2 className={styles.h2}>
          <Swatch color="var(--teal)" />
          Finalidad declarada y mecanismos
        </h2>
        <dl className={styles.grid}>
          {rows.map(([label, claim]) => (
            <div key={label} className={styles.row}>
              <dt>{label}</dt>
              <dd>{claim ? <ClaimText claim={claim} /> : NOT_SAID}</dd>
            </div>
          ))}
          <div className={styles.row}>
            <dt>Marco legal citado</dt>
            <dd>
              {p.legal_framework.length === 0
                ? NOT_SAID
                : p.legal_framework.map((c, i) => (
                    <div key={i}>
                      <ClaimText claim={c} />
                    </div>
                  ))}
            </dd>
          </div>
        </dl>
      </section>

      <section className={styles.section}>
        <h2 className={styles.h2}>
          <Swatch color="var(--teal)" />
          Qué cambia, cuándo rige y qué falta
        </h2>
        <div className={styles.flow}>
          <div>
            <strong>Quién queda afectado según el texto:</strong>{" "}
            {ficha.affected.length === 0
              ? NOT_SAID
              : ficha.affected.map((c, i) => (
                  <span key={i}>
                    {i > 0 && " "}
                    <ClaimText claim={c} />
                  </span>
                ))}
          </div>
          <div>
            <strong>Cuándo rige:</strong> {ficha.in_force ? <ClaimText claim={ficha.in_force} /> : NOT_SAID}
          </div>
          <div>
            <strong>Depende de reglamentación:</strong>{" "}
            {ficha.needs_regulation.length === 0 ? (
              <span className="muted">El texto no remite a una reglamentación posterior.</span>
            ) : (
              ficha.needs_regulation.map((c, i) => (
                <span key={i}>
                  {i > 0 && " "}
                  <ClaimText claim={c} />
                </span>
              ))
            )}
          </div>
          {ficha.changes.map((ch, i) => (
            <div key={i} className={styles.diff}>
              <div className={styles.diffHead}>Comparación de texto: {ch.target}</div>
              {ch.comparable ? (
                <>
                  <div className={styles.minus}>− {ch.before}</div>
                  <div className={styles.plus}>+ {ch.after}</div>
                </>
              ) : (
                <div className={styles.notice}>No se pudo comparar el texto con la norma anterior.</div>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className={`${styles.section} ${styles.scenarios}`}>
        <h2 className={styles.h2}>
          <Swatch color="var(--amber)" />
          Lo que podría ocurrir
        </h2>
        <p className={styles.caption}>Supuestos que dependen de cómo se aplique el decreto. No son predicciones.</p>
        {ficha.scenarios.length === 0 ? (
          <p className={styles.scenarioText}>El texto no permite plantear supuestos.</p>
        ) : (
          <ul className={`${styles.list} ${styles.scenarioText}`}>
            {ficha.scenarios.map((s, i) => (
              <li key={i}>
                {s.condition} {s.consequence}
                <Cites citations={s.citations} showFragments={false} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className={styles.section}>
        <h2 className={styles.h2}>
          <Swatch color="var(--stone)" />
          Lo que el texto no permite saber
        </h2>
        {ficha.limits.length === 0 ? (
          <p className="muted">Sin observaciones.</p>
        ) : (
          <ul className={styles.list}>
            {ficha.limits.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
