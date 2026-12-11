import type { Assessment } from "@/shared/types";
import styles from "./case.module.css";

function describe(t: Record<string, unknown>, names: Record<string, string>): string {
  const list = (k: string) => ((t[k] as string[] | undefined) ?? []).map((x) => names[x] ?? x.replace(/_/g, " "));
  switch (t.step) {
    case "normalise": {
      const parts = [`Read ${t.read} results`];
      if (list("mapped_provisionally").length) parts.push(`mapped ${list("mapped_provisionally").join(", ")} after the catalogue agreed`);
      if (list("quarantined").length) parts.push(`put aside ${list("quarantined").length}`);
      if (list("flags").length) parts.push(`sample flagged ${list("flags").join(", ")}`);
      return parts.join("; ") + ".";
    }
    case "triage":
      return list("critical").length ? `Safety ${t.by === "rules" ? "rules" : "model"} found same-day values: ${list("critical").join(", ")}.` : `Safety ${t.by === "rules" ? "rules" : "model"} found no same-day values.`;
    case "specialist": {
      const dropped = list("candidates").filter((c) => !list("kept").includes(c));
      return `${String(t.system)} agent checked ${list("candidates").join(", ") || "nothing"}` + (dropped.length ? `; disagreed on ${dropped.join(", ")}` : "") + ".";
    }
    case "model_disagreed":
      return `Model disagreed with the rules on ${list("kept_for_review").join(", ")}; kept for a clinician.`;
    case "verify_findings":
      return list("dropped_unsupported").length ? `Verifier dropped findings the data does not support: ${list("dropped_unsupported").join(", ")}.` : "Verifier: every finding is supported by the data.";
    case "verify_items":
      return list("dropped_orphans").length || list("restored").length
        ? `Verifier dropped ${list("dropped_orphans").join(", ") || "nothing"} and restored ${list("restored").join(", ") || "nothing"} in the protocol.`
        : "Verifier: every protocol step belongs to a finding.";
    case "recite":
      return `Citation for ${names[String(t.claim)] ?? String(t.claim).replace(/_/g, " ")} pointed at ${String(t.was)}; re-retrieved ${String(t.now)}.`;
    case "uncited":
      return `No source found for ${names[String(t.claim)] ?? String(t.claim).replace(/_/g, " ")}; held back.`;
    case "done":
      return `Done: ${String(t.level)}.`;
    default:
      return String(t.step).replace(/_/g, " ") + ".";
  }
}

/** What the engine did, in order. */
export function Trace({ a, names }: { a: Assessment; names: Record<string, string> }) {
  return (
    <section aria-label="What the engine did">
      <h3 className={styles.h3}>What the engine did</h3>
      <ol className={styles.trace}>{a.trace.map((t, i) => <li key={i}>{describe(t, names)}</li>)}</ol>
      <p className={styles.muted}>{a.calls} model calls, €{a.cost_eur.toFixed(3)}, {a.latency_s.toFixed(1)} s.</p>
    </section>
  );
}
