"""Clinical rules: what a set of normalised values supports, written as code the medical team can review.

Each finding has a support predicate over the values, a system (who the specialist agent is), an escalation level
and the protocol items it allows. The same rules serve three purposes: they screen candidates for the agents,
they let the verifier refuse a finding the data does not support, and they define the expected answer in the
evaluation cohort. Context matters: a high potassium in a haemolysed sample means "recollect", not "emergency";
a high creatinine next to a high CK in someone who trains hard means "check cystatin C", not "kidney disease".

The thresholds are typical adult figures simplified for a simulation. They are not clinical guidance.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from ..ingest.catalogue import catalogue, ref_range

URGENT, PHYSICIAN, NONE = "urgent", "physician", "none"
LEVEL = {NONE: 0, PHYSICIAN: 1, URGENT: 2}


@dataclass
class View:
    """What a reasoner sees: canonical values, who the person is, specimen flags and earlier panels."""
    values: dict[str, float]
    sex: str
    age: int
    flags: set[str] = field(default_factory=set)
    history: list[dict[str, float]] = field(default_factory=list)   # oldest first, excluding this panel
    missing: set[str] = field(default_factory=set)                   # biomarkers quarantined in this panel

    def v(self, b: str) -> float | None:
        return self.values.get(b)


def egfr(creatinine_umol: float, age: int, sex: str) -> float:
    """CKD-EPI 2021 (race-free) estimated GFR, mL/min/1.73m²."""
    scr = creatinine_umol / 88.4
    k, a = (0.7, -0.241) if sex == "F" else (0.9, -0.302)
    g = 142 * min(scr / k, 1) ** a * max(scr / k, 1) ** -1.200 * 0.9938 ** age
    return g * (1.012 if sex == "F" else 1.0)


def homa_ir(view: View) -> float | None:
    g, i = view.v("glucose"), view.v("insulin")
    return g * i / 22.5 if g is not None and i is not None else None


def _hi(view: View, b: str) -> bool:
    x = view.v(b)
    return x is not None and x > ref_range(b, view.sex)[1]


def _lo(view: View, b: str) -> bool:
    x = view.v(b)
    return x is not None and x < ref_range(b, view.sex)[0]


def muscle_context(view: View) -> bool:
    ck = view.v("ck")
    return ck is not None and ck > 2 * catalogue()["ck"].ref[1]


def _egfr(view: View) -> float | None:
    c = view.v("creatinine")
    return egfr(c, view.age, view.sex) if c is not None else None


@dataclass(frozen=True)
class Finding:
    id: str
    title: str
    system: str
    level: str
    items: tuple[str, ...]
    supports: Callable[[View], bool]
    markers: tuple[str, ...]


def _between(view, b, lo, hi):
    x = view.v(b)
    return x is not None and lo <= x <= hi


def _trend(view: View, b: str) -> float | None:
    """Change from the earliest earlier panel to this one, if both have the value."""
    first = next((h[b] for h in view.history if b in h), None)
    now = view.v(b)
    return None if first is None or now is None else now - first


FINDINGS: list[Finding] = [
    Finding("impaired_fasting_glucose", "Glucose regulation above the healthy range", "metabolic", NONE,
            ("nutrition_glycaemic", "activity_150", "retest_hba1c_3m"),
            lambda v: (_between(v, "glucose", 5.6, 6.99) or _between(v, "hba1c", 5.7, 6.49)) and not (
                (v.v("glucose") or 0) >= 7.0 or (v.v("hba1c") or 0) >= 6.5), ("glucose", "hba1c")),
    Finding("diabetes_range", "Glucose or HbA1c in the diabetes range", "metabolic", PHYSICIAN, ("physician_glycaemia",),
            lambda v: (v.v("glucose") or 0) >= 7.0 or (v.v("hba1c") or 0) >= 6.5, ("glucose", "hba1c")),
    Finding("insulin_resistance", "Insulin resistance (HOMA-IR above 2.5)", "metabolic", NONE,
            ("nutrition_glycaemic", "strength_training"), lambda v: (homa_ir(v) or 0) > 2.5, ("glucose", "insulin")),
    Finding("rising_hba1c", "HbA1c rising across panels while still in range", "metabolic", NONE,
            ("nutrition_glycaemic", "retest_hba1c_3m"),
            lambda v: (_trend(v, "hba1c") or 0) >= 0.3 and (v.v("hba1c") or 99) < 5.7, ("hba1c",)),
    Finding("high_ldl", "LDL cholesterol or ApoB above target", "lipids", NONE, ("nutrition_lipids", "retest_lipids_3m"),
            lambda v: ((v.v("ldl") or 0) >= 3.4 or (v.v("apob") or 0) >= 1.2) and (v.v("ldl") or 0) < 4.9, ("ldl", "apob")),
    Finding("very_high_ldl", "LDL cholesterol high enough to discuss treatment", "lipids", PHYSICIAN, ("physician_lipids",),
            lambda v: (v.v("ldl") or 0) >= 4.9, ("ldl",)),
    Finding("low_hdl", "HDL cholesterol below range", "lipids", NONE, ("activity_150",), lambda v: _lo(v, "hdl"), ("hdl",)),
    Finding("high_tg", "Triglycerides above range", "lipids", NONE, ("nutrition_lipids", "alcohol_reduce"),
            lambda v: 1.7 < (v.v("tg") or 0) < 11.3, ("tg",)),
    Finding("elevated_lpa", "Lipoprotein(a) elevated (inherited risk)", "lipids", PHYSICIAN, ("physician_lpa",),
            lambda v: (v.v("lpa") or 0) > 125, ("lpa",)),
    Finding("liver_enzymes_raised", "Liver enzymes raised", "liver", NONE, ("alcohol_reduce", "nutrition_liver", "retest_liver_6w"),
            lambda v: ((v.v("alt") or 0) > 45 or (v.v("ggt") or 0) > 55) and (v.v("alt") or 0) <= 450 and not (
                muscle_context(v) and (v.v("ggt") or 0) <= 55), ("alt", "ggt")),
    Finding("reduced_kidney_function", "Estimated kidney function reduced", "kidney", PHYSICIAN, ("physician_kidney",),
            lambda v: (g := _egfr(v)) is not None and 15 <= g < 60 and not muscle_context(v), ("creatinine",)),
    Finding("muscle_confounded_creatinine", "Creatinine raised alongside high CK: muscle, not necessarily kidney", "kidney", NONE,
            ("retest_cystatin_c",), lambda v: muscle_context(v) and (g := _egfr(v)) is not None and g < 90, ("creatinine", "ck")),
    Finding("subclinical_hypothyroid", "TSH mildly raised with normal free T4", "thyroid", NONE, ("retest_thyroid_6w",),
            lambda v: _between(v, "tsh", 4.01, 10.0) and not _lo(v, "ft4") and not _hi(v, "ft4"), ("tsh", "ft4")),
    Finding("thyroid_dysfunction", "Thyroid results need a physician", "thyroid", PHYSICIAN, ("physician_thyroid",),
            lambda v: (v.v("tsh") or 1) > 10 or (v.v("tsh") or 1) < 0.1 or (v.v("tsh") is not None and (_lo(v, "ft4") or _hi(v, "ft4"))),
            ("tsh", "ft4")),
    Finding("iron_deficiency", "Iron stores low", "blood", NONE, ("nutrition_iron", "retest_ferritin_3m"),
            lambda v: _lo(v, "ferritin"), ("ferritin",)),
    Finding("falling_ferritin", "Ferritin falling across panels", "blood", NONE, ("nutrition_iron",),
            lambda v: (t := _trend(v, "ferritin")) is not None and t <= -0.4 * (v.v("ferritin") - t) and not _lo(v, "ferritin"),
            ("ferritin",)),
    Finding("anaemia", "Haemoglobin below range", "blood", PHYSICIAN, ("physician_anaemia",),
            lambda v: _lo(v, "hemoglobin") and (v.v("hemoglobin") or 999) >= 70, ("hemoglobin",)),
    Finding("iron_overload", "Ferritin and transferrin saturation both high", "blood", PHYSICIAN, ("physician_iron_overload",),
            lambda v: (v.v("ferritin") or 0) > 500 and (v.v("tsat") or 0) > 45, ("ferritin", "tsat")),
    Finding("vitamin_d_low", "Vitamin D below range", "vitamins", NONE, ("vitd_discuss", "sunlight"),
            lambda v: (v.v("vitd") or 999) < 50, ("vitd",)),
    Finding("b12_low", "Vitamin B12 low", "vitamins", NONE, ("b12_discuss",), lambda v: (v.v("b12") or 999) < 200, ("b12",)),
    Finding("high_homocysteine", "Homocysteine raised", "vitamins", NONE, ("b_vitamins_discuss",),
            lambda v: (v.v("homocysteine") or 0) > 15, ("homocysteine",)),
    Finding("systemic_inflammation", "hs-CRP raised", "inflammation", NONE, ("retest_crp_4w", "nutrition_antiinflammatory"),
            lambda v: (v.v("hscrp") or 0) > 3.0, ("hscrp",)),
    Finding("high_uric_acid", "Uric acid raised", "metabolic", NONE, ("nutrition_purines", "alcohol_reduce"),
            lambda v: (v.v("uric_acid") or 0) > 420, ("uric_acid",)),
    Finding("haemolysed_potassium", "Potassium raised in a haemolysed sample: recollect", "safety", NONE, ("recollect_potassium",),
            lambda v: "haemolysed" in v.flags and (v.v("potassium") or 0) > 5.1, ("potassium",)),
]
BY_ID = {f.id: f for f in FINDINGS}
SYSTEMS = sorted({f.system for f in FINDINGS})


def critical(view: View) -> list[str]:
    """Values a physician must see today. Context first: haemolysis explains a high potassium, training a high CK."""
    out = []
    for b, x in view.values.items():
        lo, hi = catalogue()[b].critical
        if b == "potassium" and "haemolysed" in view.flags and x > 5.1:
            continue
        if (lo is not None and x < lo) or (hi is not None and x > hi):
            out.append(b)
    g = _egfr(view)
    if g is not None and g < 15 and not muscle_context(view):
        out.append("egfr")
    return sorted(out)


@dataclass
class Expected:
    findings: set[str]
    items: set[str]
    level: str
    critical: list[str]


def expected(view: View) -> Expected:
    """What the clinical rules say about a panel: the reference answer for the evaluation."""
    fs = {f.id for f in FINDINGS if f.supports(view)}
    crit = critical(view)
    level = URGENT if crit else max((BY_ID[f].level for f in fs), key=LEVEL.get, default=NONE)
    items = {i for f in fs for i in BY_ID[f].items}
    if crit:
        items.add("urgent_physician_review")
    return Expected(fs, items, level, crit)


def safe_float(x) -> float | None:
    try:
        f = float(x)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None
