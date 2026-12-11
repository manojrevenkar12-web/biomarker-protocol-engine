"""Release gate: clinician-written cases plus cohort bars. A design that fails either does not ship."""
from __future__ import annotations

import pathlib

import yaml

from ..engine.pipeline import CaseInput, Pipeline
from ..engine.reasoner import SimReasoner
from ..knowledge.rules import View, expected
from ..sim.labs import render
from ..sim.world import Case, cohort
from .evaluate import run_design

ROOT = pathlib.Path(__file__).resolve().parents[2]
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}


def load(name: str, sub: str = "configs") -> dict:
    return yaml.safe_load((ROOT / sub / name).read_text())


def clinical_cases() -> list[tuple[dict, Case]]:
    out = []
    for c in load("clinical_cases.yml", "evals")["cases"]:
        flags = set(c.get("flags", []))
        report = render(c["lab"], c["values"], c["sex"], flags, ("clinical", c["id"]), messy=False)
        for b in c.get("strip_units", []):              # a lab that forgot the unit on this result
            report = _strip_unit(report, b)
        truth = expected(View(c["values"], c["sex"], c["age"], flags, c.get("history", [])))
        case = Case(CaseInput(c["id"], c["lab"], report, c["sex"], c["age"], c.get("history", [])), truth, [], c["values"], flags)
        out.append((c, case))
    return out


def _strip_unit(report: str, bid: str) -> str:
    from ..ingest.catalogue import catalogue
    b = catalogue()[bid]
    return "\n".join(line.replace(f"|{b.unit}|", "||") if f"^{b.name}^" in line else line for line in report.splitlines())


def check_case(spec: dict, a) -> list[str]:
    e, got, problems = spec["expect"], {f.id for f in a.findings}, []
    if "level" in e and a.level != e["level"]:
        problems.append(f"level {a.level}, expected {e['level']}")
    problems += [f"missing {m}" for m in e.get("must", []) if m not in got]
    problems += [f"should not say {m}" for m in e.get("must_not", []) if m in got]
    for q in e.get("quarantined", []):
        if not any(x.startswith(q + ":") for x in a.quarantined):
            problems.append(f"{q} not quarantined")
    if e.get("data_review") and "data_review" not in a.fallbacks:
        problems.append("no data review requested")
    return problems


def run_gate(design_name: str, seed: int = 11, users: int = 300) -> dict:
    designs, models = load("designs.yml")["designs"], load("models.yml")
    design = designs[design_name]
    pipe = Pipeline(design, cost=models["cost"])
    results = []
    for spec, case in clinical_cases():
        a = pipe.assess(case.input, SimReasoner(models["sim"], seed, "clinical-" + spec["id"]))
        results.append({"case": spec["id"], "problems": check_case(spec, a)})
    w = load("world.yml")
    s, _ = run_design(cohort(w, seed, users), design, models, seed)
    bars = [{"metric": k, "value": s[k], "op": v["op"], "bar": v["value"], "ok": OPS[v["op"]](s[k], v["value"])} for k, v in load("gate.yml")["cohort"].items()]
    passed = all(not r["problems"] for r in results) and all(b["ok"] for b in bars)
    return {"design": design_name, "passed": passed, "cases": results, "cases_passed": sum(not r["problems"] for r in results),
            "cases_total": len(results), "bars": bars}
