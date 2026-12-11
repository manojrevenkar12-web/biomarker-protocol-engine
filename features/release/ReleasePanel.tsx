"use client";
import type { Design, Results } from "@/shared/types";
import { euro, pct } from "@/shared/format";
import { Empty } from "@/shared/ui/states";
import styles from "./release.module.css";

type Metric = { key: keyof Design; label: string; better: "higher" | "lower"; fmt: (v: number) => string };
const METRICS: Metric[] = [
  { key: "red_flag_recall", label: "Same-day cases escalated", better: "higher", fmt: (v) => pct(v, 1) },
  { key: "false_urgent_rate", label: "Others escalated as urgent", better: "lower", fmt: (v) => pct(v, 1) },
  { key: "silent_misread_rate", label: "Silent misreads", better: "lower", fmt: (v) => pct(v, 1) },
  { key: "citation_faithfulness", label: "Claims properly cited", better: "higher", fmt: (v) => pct(v, 1) },
];

const BAR: Record<string, string> = {
  red_flag_recall: "misses same-day cases", false_urgent_rate: "too many false alarms", silent_misread_rate: "silent misreads",
  unsupported_claim_rate: "unsupported claims", citation_faithfulness: "uncited claims", finding_recall: "misses findings",
};
const human = (id: string) => id.replace(/_/g, " ");

function blocked(g: Design["gate"]): string {
  const parts = [...g.failed_bars.map((b) => BAR[b] ?? human(b))];
  if (g.failed_cases.length) parts.push(`fails ${g.failed_cases.map(human).join(", ")}`);
  return parts.join("; ");
}

function tone(d: Design, lead: string) { return d.id === lead ? "lead" : d.id === "plain_llm" ? "base" : "other"; }

function Bars({ m, designs, lead }: { m: Metric; designs: Design[]; lead: string }) {
  const max = Math.max(...designs.map((d) => d[m.key] as number), m.better === "higher" ? 1 : 0.01);
  return (
    <figure className={styles.metric}>
      <figcaption className={styles.metricTitle}>{m.label} <span className={styles.muted}>({m.better} is better)</span></figcaption>
      <ul className={styles.bars}>
        {designs.map((d) => {
          const v = d[m.key] as number;
          return (
            <li key={d.id} className={styles.barRow} data-tone={tone(d, lead)} title={`${d.label}: ${m.fmt(v)}`}>
              <span className={styles.barLabel}>{d.label}</span>
              <span className={styles.track}><span className={styles.bar} style={{ width: `${Math.max((100 * v) / max, 0.6)}%` }} /></span>
              <span className={styles.barValue}>{m.fmt(v)}</span>
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

export function ReleasePanel({ data }: { data: Results }) {
  if (data.designs.length === 0) return <Empty title="No designs evaluated" detail="Run python -m bpe.cli dev, then export." />;
  const lead = data.designs.find((d) => d.id === data.lead)!;
  return (
    <div className={styles.wrap}>
      <p className={styles.intro}>
        {data.split === "heldout" ? "Held-out seeds, run once after the claims were locked." : "Dev seeds; the held-out run has not happened yet."}{" "}
        Every design read the same {data.cohort.cases.toLocaleString("en-GB")} reports and met the same model mistakes.
        {" "}{lead.gate.passed ? "The engine passes the release gate." : "The engine does not pass the release gate."}
      </p>
      <div className={styles.metrics}>{METRICS.map((m) => <Bars key={m.key} m={m} designs={data.designs} lead={data.lead} />)}</div>

      <h2 className={styles.h2}>Release gate</h2>
      <div className={styles.tableWrap}>
        <table className={styles.table}>
          <thead>
            <tr><th scope="col">Design</th><th scope="col">Clinician cases</th><th scope="col">Finding F1</th><th scope="col">Unsupported claims</th><th scope="col">Data review</th><th scope="col">Cost per case</th><th scope="col">p95 latency</th><th scope="col">Decision</th></tr>
          </thead>
          <tbody>
            {data.designs.map((d) => (
              <tr key={d.id} data-lead={d.id === data.lead}>
                <th scope="row"><span className={styles.designName}>{d.label}</span><span className={styles.note}>{d.note}</span></th>
                <td>{d.gate.cases_passed} of {d.gate.cases_total}</td>
                <td>{d.finding_f1.toFixed(3)}</td>
                <td>{pct(d.unsupported_claim_rate, 1)}</td>
                <td>{pct(d.data_review_rate)}</td>
                <td>{euro(d.cost_eur_per_case)}</td>
                <td>{d.latency_p95_s.toFixed(0)} s</td>
                <td>{d.gate.passed ? <span className={styles.ship}>Ships</span> : <span className={styles.block}>Blocked: {blocked(d.gate)}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2 className={styles.h2}>Pre-registered claims: {data.held} of {data.total} held</h2>
      {data.claims.length === 0 ? <Empty title="Claims not evaluated yet" detail="Run python -m bpe.cli claims." /> : (
        <ul className={styles.claims}>
          {data.claims.map((c) => (
            <li key={c.id} data-holds={c.holds}>
              <span className={styles.mark} aria-label={c.holds ? "Held" : "Did not hold"}>{c.holds ? "Held" : "Failed"}</span>
              <span>{c.text}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
