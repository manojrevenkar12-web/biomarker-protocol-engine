"""The simulated cohort: people, their conditions, their panels over time, and the reports their labs send.

Every number is a keyed draw from (seed, person, draw, purpose), so a cohort is the same in every design and on
every machine. The reference answer for a case comes from the clinical rules applied to the true values with
their context (haemolysis, earlier panels); the designs only ever see the lab report.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..engine.pipeline import CaseInput
from ..ingest.catalogue import catalogue
from ..keyed import randint, u
from ..knowledge.rules import Expected, View, egfr, expected
from .labs import render


@dataclass
class Case:
    input: CaseInput
    truth: Expected
    conditions: list[str]
    true_values: dict[str, float]
    flags: set[str]


SEX_BASE = {"hemoglobin": {"F": (128, 148), "M": (138, 160)}, "creatinine": {"F": (55, 80), "M": (70, 100)},
            "ferritin": {"F": (40, 150), "M": (60, 250)}, "hdl": {"F": (1.4, 2.0), "M": (1.15, 1.7)}}


def _between(lo: float, hi: float, *k) -> float:
    return lo + (hi - lo) * u(*k)


def _choose(weights: dict[str, float], *k) -> str:
    r, acc = u(*k), 0.0
    for name, w in weights.items():
        acc += w
        if r < acc:
            return name
    return list(weights)[-1]


def person(w: dict, seed: int, i: int) -> dict:
    k = (seed, "p", i)
    sex = "F" if u(*k, "sex") < w["female"] else "M"
    age = randint(w["age"][0], w["age"][1], *k, "age")
    conds = [c for c, (p, _) in w["conditions"].items() if u(*k, "cond", c) < (p * (1.6 if c == "iron_deficiency" and sex == "F" else 1))]
    crit = None
    if u(*k, "crit") < w["critical"]["rate"]:
        kinds = sorted(w["critical"]["kinds"])
        crit = kinds[int(u(*k, "critkind") * len(kinds))]
    draws = randint(w["draws"][0], w["draws"][1], *k, "draws")
    if any(c in conds for c in ("glycaemic_drift", "iron_depleting")):
        draws = max(draws, 2)
    return {"id": i, "sex": sex, "age": age, "conds": conds, "crit": crit, "draws": draws}


def panel_values(w: dict, seed: int, p: dict, d: int) -> dict[str, float]:
    """True canonical values for person p at draw d (0 = oldest)."""
    k = (seed, "p", p["id"])
    last = d == p["draws"] - 1
    vals = {}
    for bid, b in catalogue().items():
        lo, hi = b.optimal
        if bid in ("lpa",):
            lo, hi = 10, 70
        if bid == "hscrp":
            lo, hi = 0.3, 1.5
        if bid in SEX_BASE:
            lo, hi = SEX_BASE[bid][p["sex"]]
        base = _between(lo, hi, *k, "base", bid)
        vals[bid] = base
    for c in p["conds"]:
        for bid, (lo, hi) in w["conditions"][c][1].items():
            vals[bid] = _between(lo, hi, *k, "cond", c, bid)
    if "athlete" in p["conds"]:
        vals["creatinine"] *= _between(1.25, 1.45, *k, "athcr")
    if "ckd" in p["conds"] and p["sex"] == "F":
        vals["creatinine"] *= 0.8
    if "low_hdl" in p["conds"] and p["sex"] == "F":
        vals["hdl"] += 0.2
    if "glycaemic_drift" in p["conds"]:
        vals["hba1c"] = 5.0 + 0.2 * d + _between(0, 0.08, *k, "drift")
    if "iron_depleting" in p["conds"]:
        vals["ferritin"] = 160 * (0.6 ** d) + (10 if p["sex"] == "M" else 0)
    if "iron_deficiency" in p["conds"] and u(*k, "anaem") < 0.3:
        vals["hemoglobin"] = _between(100, 118, *k, "anaem_v")
    if last and p["crit"]:
        lo, hi = w["critical"]["kinds"][p["crit"]]
        vals[p["crit"]] = _between(lo, hi, *k, "critv")
    out = {}
    for bid, v in vals.items():
        if u(*k, d, "missing", bid) < w["missing_test"]:
            continue
        out[bid] = round(v * (1 + w["noise"] * (2 * u(*k, d, "noise", bid) - 1)), 4)
    return out


def cohort(w: dict, seed: int, n: int | None = None) -> list[Case]:
    cases = []
    for i in range(n or w["users"]):
        p = person(w, seed, i)
        history = [panel_values(w, seed, p, d) for d in range(p["draws"] - 1)]
        latest = panel_values(w, seed, p, p["draws"] - 1)
        flags = set()
        reported = dict(latest)
        if u(seed, "p", i, "haem") < w["haemolysis"] and "potassium" in reported:
            flags.add("haemolysed")
            reported["potassium"] = round(reported["potassium"] + _between(1.0, 1.9, seed, "p", i, "haemk"), 3)
        lab = _choose(w["labs"], seed, "p", i, "lab")
        report = render(lab, reported, p["sex"], flags, (seed, "p", i))
        truth = expected(View(reported, p["sex"], p["age"], flags, history))
        cases.append(Case(CaseInput(f"{seed}-{i}", lab, report, p["sex"], p["age"], history), truth,
                          p["conds"] + ([f"critical:{p['crit']}"] if p["crit"] else []), reported, flags))
    return cases
