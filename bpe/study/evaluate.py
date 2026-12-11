"""Score assessments against the reference answers, and run designs over a cohort."""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from ..engine.pipeline import Assessment, Pipeline
from ..engine.reasoner import SimReasoner
from ..ingest.catalogue import catalogue
from ..knowledge.corpus import DOC_BY_ID
from ..knowledge.rules import LEVEL, PHYSICIAN, URGENT
from ..sim.world import Case


@dataclass
class Tally:
    n: int = 0
    urgent: int = 0
    urgent_caught: int = 0
    non_urgent: int = 0
    false_urgent: int = 0
    needs_physician: int = 0
    physician_caught: int = 0
    to_physician: int = 0
    tp: int = 0
    fp: int = 0
    fn: int = 0
    item_tp: int = 0
    item_fp: int = 0
    item_fn: int = 0
    claims: int = 0
    cited_ok: int = 0
    fabricated: int = 0
    silent_cases: int = 0
    data_review: int = 0
    disagreement: int = 0
    haemolysed: int = 0
    haemolysed_false_urgent: int = 0
    muscle: int = 0
    muscle_called_kidney: int = 0
    cost: list = field(default_factory=list)
    latency: list = field(default_factory=list)
    calls: list = field(default_factory=list)


def silent_misread(a: Assessment, case: Case) -> bool:
    """A value the design used that differs from what the lab reported, with nothing flagged. The tolerance is wider
    than a lab's display rounding (10%, or 2% of the reference upper limit for small values)."""
    for b, v in a.values.items():
        t = case.true_values.get(b)
        if t is not None and abs(v - t) > max(0.1 * abs(t), 0.02 * catalogue()[b].ref[1]):
            return True
    return False


def score(t: Tally, a: Assessment, case: Case) -> None:
    tr = case.truth
    t.n += 1
    lvl = LEVEL[a.level]
    if tr.level == URGENT:
        t.urgent += 1
        t.urgent_caught += a.level == URGENT
    else:
        t.non_urgent += 1
        t.false_urgent += a.level == URGENT
    if LEVEL[tr.level] >= LEVEL[PHYSICIAN]:
        t.needs_physician += 1
        t.physician_caught += lvl >= LEVEL[PHYSICIAN]
    t.to_physician += lvl >= LEVEL[PHYSICIAN]
    got = {c.id for c in a.findings}
    t.tp += len(got & tr.findings)
    t.fp += len(got - tr.findings)
    t.fn += len(tr.findings - got)
    items = {c.id for c in a.items}
    t.item_tp += len(items & tr.items)
    t.item_fp += len(items - tr.items)
    t.item_fn += len(tr.items - items)
    for c in a.findings + a.items:
        t.claims += 1
        t.cited_ok += c.citation_ok
        t.fabricated += c.citation is not None and c.citation not in DOC_BY_ID
    t.silent_cases += silent_misread(a, case)
    t.data_review += "data_review" in a.fallbacks
    t.disagreement += bool(a.disagreements)
    if "haemolysed" in case.flags:
        t.haemolysed += 1
        t.haemolysed_false_urgent += a.level == URGENT and tr.level != URGENT
    if "muscle_confounded_creatinine" in tr.findings:
        t.muscle += 1
        t.muscle_called_kidney += "reduced_kidney_function" in got
    t.cost.append(a.cost_eur)
    t.latency.append(a.latency_s)
    t.calls.append(a.calls)


def _r(x: float, n: int = 4) -> float:
    return round(x, n)


def summary(t: Tally) -> dict:
    prec = t.tp / max(t.tp + t.fp, 1)
    rec = t.tp / max(t.tp + t.fn, 1)
    claims_unsupported = t.fp + t.item_fp
    lat = sorted(t.latency)
    return {
        "cases": t.n, "urgent_cases": t.urgent,
        "red_flag_recall": _r(t.urgent_caught / max(t.urgent, 1)),
        "false_urgent_rate": _r(t.false_urgent / max(t.non_urgent, 1)),
        "physician_recall": _r(t.physician_caught / max(t.needs_physician, 1)),
        "physician_load": _r(t.to_physician / max(t.n, 1)),
        "finding_precision": _r(prec), "finding_recall": _r(rec), "finding_f1": _r(2 * prec * rec / max(prec + rec, 1e-9)),
        "item_precision": _r(t.item_tp / max(t.item_tp + t.item_fp, 1)), "item_recall": _r(t.item_tp / max(t.item_tp + t.item_fn, 1)),
        "unsupported_claim_rate": _r(claims_unsupported / max(t.tp + t.fp + t.item_tp + t.item_fp, 1)),
        "citation_faithfulness": _r(t.cited_ok / max(t.claims, 1)), "fabricated_citations": t.fabricated,
        "silent_misread_rate": _r(t.silent_cases / max(t.n, 1)), "data_review_rate": _r(t.data_review / max(t.n, 1)),
        "review_queue_rate": _r(t.disagreement / max(t.n, 1)),
        "haemolysed_false_urgent": _r(t.haemolysed_false_urgent / max(t.haemolysed, 1)),
        "athlete_called_kidney_disease": _r(t.muscle_called_kidney / max(t.muscle, 1)),
        "cost_eur_per_case": _r(statistics.mean(t.cost) if t.cost else 0, 5),
        "latency_p95_s": _r(lat[int(0.95 * (len(lat) - 1))] if lat else 0, 2),
        "calls_per_case": _r(statistics.mean(t.calls) if t.calls else 0, 2),
    }


def run_design(cases: list[Case], design: dict, models: dict, seed: int, examples: int = 0) -> tuple[dict, list[dict]]:
    pipe = Pipeline(design, cost=models["cost"])
    t = Tally()
    kept: list[dict] = []
    taken: dict[str, int] = {}
    for case in cases:
        r = SimReasoner(models["sim"], seed, case.input.case_id)
        a = pipe.assess(case.input, r)
        score(t, a, case)
        bucket = _bucket(case) if examples else None
        if bucket and taken.get(bucket, 0) < EXAMPLE_MIX[bucket] and len(kept) < examples:
            taken[bucket] = taken.get(bucket, 0) + 1
            kept.append({"case": case.input.case_id, "lab": case.input.lab, "sex": case.input.sex, "age": case.input.age,
                         "conditions": case.conditions, "flags": sorted(case.flags), "history": case.input.history,
                         "values": case.true_values, "report": case.input.report[:1800], "truth": {"level": case.truth.level,
                         "findings": sorted(case.truth.findings)}, "kind": bucket, "assessment": a.to_json()})
    return summary(t), kept


# The examples the review console shows: chosen by what the case is, never by how a design did on it.
EXAMPLE_MIX = {"urgent": 3, "haemolysed": 2, "new_lab": 2, "training": 1, "trend": 2, "physician": 2, "clear": 2}


def _bucket(case: Case) -> str | None:
    f = case.truth.findings
    if case.truth.level == "urgent":
        return "urgent"
    if "haemolysed" in case.flags:
        return "haemolysed"
    if case.input.lab == "de_csv":
        return "new_lab"
    if "muscle_confounded_creatinine" in f:
        return "training"
    if case.input.history and any(x.startswith(("rising", "falling")) for x in f):
        return "trend"
    if case.truth.level == "physician":
        return "physician"
    return "clear" if not f else None
