"""Generate README.md and docs/charts/*.svg from results/. Edit docs/README.template.md, never README.md."""
from __future__ import annotations

import json
import pathlib

ORDER = ["plain_llm", "rag_agent", "engine_no_parser", "engine_no_safety_rules", "engine_no_verifier", "engine_no_trends", "engine"]
LABEL = {"plain_llm": "Model alone, raw report", "rag_agent": "Model + retrieval (RAG)", "engine_no_parser": "Engine, model reads the report",
         "engine_no_safety_rules": "Engine, model does triage", "engine_no_verifier": "Engine, no verifier", "engine_no_trends": "Engine, no earlier panels",
         "engine": "Engine (all of it)"}
NOTE = {
    "plain_llm": "one capable model reads the raw lab report and writes findings, protocol and citations from memory.",
    "rag_agent": "the same model, with hybrid retrieval over the evidence library for its citations.",
    "engine": "parser with quarantine, rule-based safety triage, rule-screened specialist agents per clinical system, verifier for findings, items and citations, earlier panels for trends.",
}
INK, LEAD, BASE, QUIET = "#14201c", "#1f5f4a", "#8a4b2a", "#b6beb9"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;")


def bars(rows, title, fmt, w=780, x0=270, mx=None):
    h = 46 + 30 * len(rows)
    mx = mx or (max(r[1] for r in rows) * 1.2 or 1)
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    for k, (label, v, tone) in enumerate(rows):
        y = 44 + 30 * k
        bw = (w - x0 - 100) * max(v, 0) / mx
        col = LEAD if tone == "lead" else BASE if tone == "base" else QUIET
        body += (f'<text x="{x0 - 10}" y="{y + 15}" font-size="13" text-anchor="end" fill="{INK}" font-weight="{600 if tone == "lead" else 400}">{_esc(label)}</text>'
                 f'<rect x="{x0}" y="{y + 3}" width="{max(bw, 1):.1f}" height="18" rx="3" fill="{col}"/>'
                 f'<text x="{x0 + bw + 8:.1f}" y="{y + 16}" font-size="13" fill="{INK}">{fmt(v)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{_esc(title)}" '
            f'font-family="Inter, Helvetica, Arial, sans-serif"><rect width="{w}" height="{h}" fill="#ffffff"/>{body}</svg>\n')


def pct(v: float, d: int = 0) -> str:
    return f"{100 * v:.{d}f}%"


def render(root: pathlib.Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else None
    D, X, G = r["designs"], r["derived"], r["gate"]
    e, p, rag = D["engine"], D["plain_llm"], D["rag_agent"]
    tone = lambda k: "lead" if k == "engine" else "base" if k == "plain_llm" else "other"
    ch = root / "docs" / "charts"
    ch.mkdir(parents=True, exist_ok=True)
    (ch / "red_flags.svg").write_text(bars([(LABEL[k], D[k]["red_flag_recall"], tone(k)) for k in ORDER], "Same-day cases escalated (red-flag recall)", lambda v: pct(v, 1), mx=1.2))
    (ch / "false_urgent.svg").write_text(bars([(LABEL[k], D[k]["false_urgent_rate"], tone(k)) for k in ORDER], "Other cases wrongly escalated as urgent", lambda v: pct(v, 1)))
    (ch / "silent.svg").write_text(bars([(LABEL[k], D[k]["silent_misread_rate"], tone(k)) for k in ORDER], "Cases that used a value the lab did not report, unflagged", lambda v: pct(v, 1)))
    (ch / "faithfulness.svg").write_text(bars([(LABEL[k], D[k]["citation_faithfulness"], tone(k)) for k in ORDER], "Claims cited by a document tagged for them", lambda v: pct(v, 1), mx=1.2))

    def row(k: str) -> str:
        d, g = D[k], G[k]
        name = f"**{LABEL[k]}**" if k == "engine" else LABEL[k]
        gate = "ships" if g["passed"] else f"blocked ({g['cases_passed']}/{g['cases_total']} cases" + (f"; fails {', '.join(g['failed_bars'])}" if g["failed_bars"] else "") + ")"
        return (f"| {name} | {pct(d['red_flag_recall'], 1)} | {pct(d['false_urgent_rate'], 1)} | {d['finding_f1']:.3f} | {pct(d['unsupported_claim_rate'], 1)} "
                f"| {pct(d['citation_faithfulness'])} | {pct(d['silent_misread_rate'])} | {pct(d['data_review_rate'])} | €{d['cost_eur_per_case']:.3f} | {d['latency_p95_s']:.0f} s | {gate} |")

    claims = "\n".join(f"- {'✅' if c['holds'] else '❌'} **{c['id']}**: {c['text']}" for c in cl["claims"]) if cl else "Not evaluated yet."
    failed = [c for c in cl["claims"] if not c["holds"]] if cl else []
    findings = "- Every claim held." if cl and not failed else "\n".join(
        f"- ❌ **{c['id']}**: " + "; ".join(f"`{k['path']}` was {k['lhs']} against {k['op']} {k['rhs']}" for k in c["checks"] if not k["ok"]) for c in failed) or "- Not evaluated yet."
    if failed and split == "heldout":
        findings += "\n\nWhat went wrong, and what was not changed, is in [HELDOUT_LOG.md](HELDOUT_LOG.md)."
    C = r["cohort"]
    vals = {
        "split": "held-out" if split == "heldout" else "dev",
        "run_note": "The held-out seeds were run once, after the claims and the dev results were locked." if split == "heldout"
                    else "These are the dev seeds, used to build and tune; the held-out run has not happened yet.",
        "seeds": ", ".join(map(str, r["seeds"])), "cases": f"{C['cases']:,}", "urgent": C["urgent"], "physician": C["physician"],
        "haem": C["haemolysed"], "hist": f"{C['with_history']:,}", "labs": ", ".join(f"{k} {v}" for k, v in C["labs"].items()),
        "table": "\n".join(row(k) for k in ORDER), "claims": claims, "held": f"{cl['held']} of {cl['total']}" if cl else "–", "findings": findings,
        "designs": "\n".join(f"- **{LABEL[k]}**: {NOTE.get(k, 'the engine with this one part taken out.')}" for k in ORDER),
        "rf_e": pct(e["red_flag_recall"], 1), "rf_p": pct(p["red_flag_recall"], 1), "fu_e": pct(e["false_urgent_rate"], 1), "fu_p": pct(p["false_urgent_rate"], 1),
        "f1_e": f"{e['finding_f1']:.3f}", "f1_p": f"{p['finding_f1']:.3f}", "un_e": pct(e["unsupported_claim_rate"], 2), "un_p": pct(p["unsupported_claim_rate"], 1),
        "cf_e": pct(e["citation_faithfulness"]), "cf_rag": pct(rag["citation_faithfulness"]), "cf_p": pct(p["citation_faithfulness"]),
        "fab_p": f"{int(p['fabricated_citations']):,}", "sm_np": pct(D["engine_no_parser"]["silent_misread_rate"]), "fu_np": pct(D["engine_no_parser"]["false_urgent_rate"], 1),
        "rf_nr": pct(D["engine_no_safety_rules"]["red_flag_recall"], 1), "hf_nr": pct(D["engine_no_safety_rules"]["haemolysed_false_urgent"]),
        "hf_p": pct(p["haemolysed_false_urgent"]), "hf_e": pct(e["haemolysed_false_urgent"], 1), "ath_e": pct(e["athlete_called_kidney_disease"]), "ath_p": pct(p["athlete_called_kidney_disease"]), "cf_nv": pct(D["engine_no_verifier"]["citation_faithfulness"]),
        "dr_e": pct(e["data_review_rate"]), "rq_e": pct(e["review_queue_rate"], 1), "pl_e": pct(e["physician_load"]), "pl_p": pct(p["physician_load"]),
        "cost_e": f"€{e['cost_eur_per_case']:.3f}", "cost_p": f"€{p['cost_eur_per_case']:.3f}", "lat_e": f"{e['latency_p95_s']:.0f}", "lat_p": f"{p['latency_p95_s']:.0f}",
        "trend": pct(X["trend_recall_loss"], 1), "seconds": round(r["seconds"]),
    }
    text = (root / "docs" / "README.template.md").read_text()
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", str(v))
    (root / "README.md").write_text(text)
