"use client";
import type { Case, Results } from "@/shared/types";
import { LAB, LEVEL, person, value } from "@/shared/format";
import { LevelBadge } from "@/shared/ui/LevelBadge";
import { BiomarkerStrip, status } from "./BiomarkerStrip";
import { ClaimList } from "./Protocol";
import { Trace } from "./Trace";
import styles from "./case.module.css";

const ORDER = { out: 0, suboptimal: 1, ok: 2, missing: 3 } as const;

export function CaseView({ c, docs }: { c: Case; docs: Results["docs"] }) {
  const a = c.assessment;
  const markers = [...c.biomarkers].sort((x, y) => ORDER[status(x)] - ORDER[status(y)] || x.name.localeCompare(y.name));
  const byId = Object.fromEntries(c.biomarkers.map((b) => [b.id, b]));
  const agrees = a.level === c.truth.level;
  const review = a.quarantined.length + a.disagreements.length + a.fallbacks.length > 0;
  return (
    <article className={styles.case} aria-labelledby="case-title">
      <header className={styles.caseHead}>
        <div>
          <h2 id="case-title" className={styles.h2}>{person(c.sex, c.age)}</h2>
          <p className={styles.muted}>{LAB[c.lab]}{c.flags.length ? `, sample ${c.flags.join(", ")}` : ""}. Case {c.case}.</p>
        </div>
        <div className={styles.verdict}>
          <LevelBadge level={a.level} />
          <span className={styles.muted}>{agrees ? "Matches the clinical rules" : `Clinical rules say: ${LEVEL[c.truth.level]}`}</span>
        </div>
      </header>

      {a.level === "urgent" && (
        <div className={styles.banner} role="alert">
          <strong>Call today.</strong> {a.urgent_reasons.map((r) => byId[r] ? `${byId[r].name} ${value(byId[r].series.at(-1) ?? 0)} ${byId[r].unit}` : r.replace(/_/g, " ")).join("; ")}.
          Decided by the safety rules, not by the model.
        </div>
      )}

      {review && (
        <div className={styles.review}>
          <h3 className={styles.h3}>Needs a person</h3>
          <ul>
            {a.quarantined.map((q) => <li key={q}>Put aside, not guessed: {q}.</li>)}
            {a.disagreements.map((d) => <li key={d}>The model disagreed with the rules on {d.replace(/_/g, " ")}; kept for a clinician.</li>)}
            {a.fallbacks.includes("data_review") && <li>Data team: confirm the lab&apos;s test names before go-live.</li>}
          </ul>
        </div>
      )}

      <div className={styles.columns}>
        <section aria-label="Biomarkers">
          <h3 className={styles.h3}>Biomarkers <span className={styles.legend}><i className={styles.kRef} /> reference <i className={styles.kOpt} /> optimal <i className={styles.kDot} /> this panel <i className={styles.kRing} /> earlier</span></h3>
          {markers.length === 0 ? <p className={styles.muted}>This report had no results the engine could read.</p> : (
            <ul className={styles.strips}>{markers.map((b) => <BiomarkerStrip key={b.id} b={b} />)}</ul>
          )}
        </section>
        <div className={styles.side}>
          <ClaimList claims={a.findings} docs={docs} title="Findings" empty="No findings: every result is where it should be." />
          <ClaimList claims={a.items} docs={docs} title="Protocol" empty="No changes to suggest." />
          <Trace a={a} names={Object.fromEntries(c.biomarkers.map((b) => [b.id, b.name]))} />
        </div>
      </div>
    </article>
  );
}
