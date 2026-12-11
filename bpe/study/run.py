"""The study: every design on every seed of a split, on the same cohort, reports and model mistakes."""
from __future__ import annotations

import time

from ..sim.world import cohort
from .evaluate import run_design
from .gate import run_gate


def run_split(world: dict, models: dict, designs: dict, split: str) -> dict:
    t0 = time.time()
    seeds = world["seeds"][split]
    res: dict = {"split": split, "seeds": seeds, "users": world["users"], "designs": {}, "per_seed": {}}
    cohorts = {s: cohort(world, s) for s in seeds}
    res["cohort"] = {
        "cases": sum(len(c) for c in cohorts.values()),
        "urgent": sum(c.truth.level == "urgent" for cs in cohorts.values() for c in cs),
        "physician": sum(c.truth.level == "physician" for cs in cohorts.values() for c in cs),
        "haemolysed": sum("haemolysed" in c.flags for cs in cohorts.values() for c in cs),
        "with_history": sum(bool(c.input.history) for cs in cohorts.values() for c in cs),
        "labs": {lab: sum(c.input.lab == lab for cs in cohorts.values() for c in cs) for lab in world["labs"]},
    }
    for name, design in designs["designs"].items():
        per = []
        for s in seeds:
            summ, ex = run_design(cohorts[s], design, models, s, examples=14 if (name == designs["lead"] and s == seeds[0]) else 0)
            per.append(summ)
            if ex:
                res["examples"] = ex
        keys = [k for k, v in per[0].items() if isinstance(v, (int, float))]
        agg = {k: round(sum(p[k] for p in per) / len(per), 5) for k in keys}
        agg["urgent_cases"] = sum(p["urgent_cases"] for p in per)
        agg["cases"] = sum(p["cases"] for p in per)
        res["designs"][name] = agg
        res["per_seed"][name] = {str(s): {k: p[k] for k in ("red_flag_recall", "false_urgent_rate", "finding_f1", "citation_faithfulness")}
                                 for s, p in zip(seeds, per)}
    res["gate"] = {name: _gate_summary(run_gate(name, seeds[0])) for name in designs["designs"]}
    D = res["designs"]
    e, p = D["engine"], D["plain_llm"]
    res["derived"] = {
        "unsupported_ratio_vs_plain": round(e["unsupported_claim_rate"] / max(p["unsupported_claim_rate"], 1e-9), 4),
        "f1_gain_vs_plain": round(e["finding_f1"] - p["finding_f1"], 4),
        "f1_gain_vs_rag": round(e["finding_f1"] - D["rag_agent"]["finding_f1"], 4),
        "faithfulness_gain_vs_rag": round(e["citation_faithfulness"] - D["rag_agent"]["citation_faithfulness"], 4),
        "false_urgent_no_parser": D["engine_no_parser"]["false_urgent_rate"],
        "red_flag_recall_no_rules": D["engine_no_safety_rules"]["red_flag_recall"],
        "faithfulness_no_verifier": D["engine_no_verifier"]["citation_faithfulness"],
        "trend_recall_loss": round(e["finding_recall"] - D["engine_no_trends"]["finding_recall"], 4),
        "cost_ratio_vs_plain": round(e["cost_eur_per_case"] / p["cost_eur_per_case"], 4),
        "gate_passes": sorted(k for k, g in res["gate"].items() if g["passed"]),
        "gate_pass_count": sum(g["passed"] for g in res["gate"].values()),
        "engine_gate_passed": int(res["gate"]["engine"]["passed"]),
    }
    res["seconds"] = round(time.time() - t0, 1)
    return res


def _gate_summary(g: dict) -> dict:
    return {"passed": g["passed"], "cases_passed": g["cases_passed"], "cases_total": g["cases_total"],
            "failed_cases": [r["case"] for r in g["cases"] if r["problems"]], "failed_bars": [b["metric"] for b in g["bars"] if not b["ok"]]}
