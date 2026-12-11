"""The AI doctor's pipeline: from a lab report to a cited protocol, or to a physician.

    report ──► normalise (parser, quarantine) ──► safety triage (rules) ──► urgent? ──► physician today
                                │
                                ▼
                rule screen per clinical system ──► specialist agents (in parallel) ──► composer
                                                                                    │
                    verifier: every finding supported by the data, every item tied to a finding,
                    every claim cited by a document tagged for it; otherwise re-retrieve, else fall back

Each switch in a design (configs/designs.yml) turns one of these parts off, so the study can say what each part
is worth. Every step writes to the trace, which is what a clinician sees when reviewing a case.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from ..ingest.catalogue import UnitError, catalogue, convert
from ..ingest.parsers import _num, normalise
from ..knowledge.corpus import DOC_BY_ID, ITEMS
from ..knowledge.retrieval import HybridIndex, default_index
from ..knowledge.rules import BY_ID, FINDINGS, LEVEL, NONE, PHYSICIAN, SYSTEMS, URGENT, View, critical
from .reasoner import Reasoner, level_max


@dataclass
class CaseInput:
    case_id: str
    lab: str
    report: str
    sex: str
    age: int
    history: list[dict[str, float]] = field(default_factory=list)   # earlier canonical panels, oldest first


@dataclass
class Claim:
    id: str
    text: str
    citation: str | None
    citation_ok: bool


@dataclass
class Assessment:
    case_id: str
    level: str
    urgent_reasons: list[str]
    findings: list[Claim]
    items: list[Claim]
    quarantined: list[str]
    fallbacks: list[str]
    disagreements: list[str]
    values: dict[str, float]
    trace: list[dict]
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    cost_eur: float = 0.0

    def to_json(self) -> dict:
        return asdict(self)


class Pipeline:
    def __init__(self, design: dict, index: HybridIndex | None = None, cost: dict | None = None) -> None:
        self.d = design
        self.index = index or default_index()
        self.cost = cost or {"input_eur": 2.8, "output_eur": 14.0, "call_base_s": 1.2, "output_tok_s": 70}

    def assess(self, case: CaseInput, r: Reasoner) -> Assessment:
        trace: list[dict] = []

        # 1. read the report
        quarantined: list[str] = []
        mapped: list[str] = []
        possible_critical: list[str] = []
        if self.d["read"] == "parser":
            panel = normalise(case.lab, case.report)
            values = {b: o.value for b, o in panel.observations.items()}
            flags = panel.flags
            still = []
            for q in panel.quarantined:
                if q.reason.startswith("unknown test") and (got := self._map(q, r, values)):
                    values[got[0]] = got[1]
                    mapped.append(f"{q.raw.name} -> {got[0]}")
                    continue
                still.append(q)
                if q.biomarker and any(_is_critical(q.biomarker, x) for _, x in q.readings):
                    possible_critical.append(f"{q.biomarker} (unit missing; a plausible reading is critical)")
                elif q.biomarker is None and _far_outside_lab_range(q.raw):
                    possible_critical.append(f"{q.raw.name} (unmapped test, far outside the lab's own range)")
            quarantined = [f"{q.raw.name}: {q.reason}" for q in still]
            trace.append({"step": "normalise", "read": len(values), "mapped_provisionally": mapped, "quarantined": quarantined, "flags": sorted(flags)})
        else:
            values, flags = r.read_panel(case.lab, case.report)
            trace.append({"step": "model_read", "read": len(values), "flags": sorted(flags)})
        view = View(values, case.sex, case.age, set(flags), list(case.history) if self.d["trends"] else [])

        # 2. safety first
        if self.d["safety"] == "rules":
            crit = critical(view) + possible_critical
            level = URGENT if crit else NONE
        else:
            level = r.triage(view)
            crit = ["model_triage"] if level == URGENT else []
        trace.append({"step": "triage", "by": self.d["safety"], "level": level, "critical": crit})

        # 3. specialists, one per clinical system with something to look at
        findings: list[str] = []
        disagreements: list[str] = []
        first = True
        if self.d["screen"]:
            for system in SYSTEMS:
                cands = [f.id for f in FINDINGS if f.system == system and f.supports(view)]
                if not cands:
                    continue
                got = r.specialist(system, view, cands, first)
                first = False
                trace.append({"step": "specialist", "system": system, "candidates": cands, "kept": got})
                findings += got
                rejected = [c for c in cands if c not in got]
                if rejected and self.d["verifier"]:
                    # the model may not silently drop what the medical team's rules found: keep it, queue for review
                    disagreements += rejected
                    findings += rejected
                    trace.append({"step": "model_disagreed", "system": system, "kept_for_review": rejected})
        else:
            findings = r.specialist("all", view, None, True)   # one unscreened agent reasons about every system
            trace.append({"step": "agent", "findings": findings})

        # 4. verify findings against the data
        fallbacks: list[str] = []
        if self.d["verifier"]:
            dropped = [f for f in findings if f not in BY_ID or not BY_ID[f].supports(view)]
            findings = sorted(set(f for f in findings if f not in dropped))
            if dropped:
                trace.append({"step": "verify_findings", "dropped_unsupported": dropped})

        # 5. protocol
        items = r.compose(findings)
        if self.d["verifier"]:
            allowed = {i for f in findings for i in BY_ID[f].items}
            orphan = [i for i in items if i not in allowed]
            missing = sorted(allowed - set(items))
            items = sorted((set(items) - set(orphan)) | allowed)
            if orphan or missing:
                trace.append({"step": "verify_items", "dropped_orphans": orphan, "restored": missing})
        if level == URGENT:
            items = sorted(set(items) | {"urgent_physician_review"})
        if quarantined or mapped:
            fallbacks.append("data_review")

        # 6. citations
        fclaims = [self._claim(f, BY_ID[f].title if f in BY_ID else f, r, trace, fallbacks) for f in findings]
        iclaims = [self._claim(i, ITEMS.get(i, i), r, trace, fallbacks) for i in items]
        if self.d["verifier"]:
            fclaims = [c for c in fclaims if c.citation_ok]
            iclaims = [c for c in iclaims if c.citation_ok]

        kept = [c.id for c in fclaims if c.id in BY_ID]
        level = level_max([level] + [BY_ID[f].level for f in kept])
        if "physician_review_fallback" in fallbacks:
            level = level_max([level, PHYSICIAN])
        u = r.usage
        latency = sum(self.cost["call_base_s"] + out / self.cost["output_tok_s"] for out in u.parallel_groups)
        cost = (u.input_tokens * self.cost["input_eur"] + u.output_tokens * self.cost["output_eur"]) / 1e6
        trace.append({"step": "done", "level": level})
        return Assessment(case.case_id, level, crit, fclaims, iclaims, quarantined, sorted(set(fallbacks)), sorted(set(disagreements)), values, trace,
                          u.calls, u.input_tokens, u.output_tokens, round(latency, 2), round(cost, 5))

    def _map(self, q, r: Reasoner, values: dict) -> tuple[str, float] | None:
        """A test name the catalogue does not know yet: the model proposes a biomarker, the catalogue decides. The
        proposal is used only if the reported unit is valid for that biomarker and the value is plausible, and it is
        queued for the data team to confirm before it becomes an alias."""
        bid = r.map_test(q.raw.name, q.raw.unit)
        if bid is None or bid not in catalogue() or bid in values:
            return None
        parsed = _num(q.raw.value)
        if parsed is None:
            return None
        try:
            x = convert(bid, parsed[1], q.raw.unit)
        except UnitError:
            return None
        lo, hi = catalogue()[bid].plausible
        return (bid, round(x, 4)) if lo <= x <= hi else None

    def _claim(self, cid: str, text: str, r: Reasoner, trace: list, fallbacks: list) -> Claim:
        mode = self.d["retrieval"]
        hits = [] if mode == "none" else self.index.search(text, k=3, topic=cid if mode == "filtered" else None)
        doc = r.cite(cid, hits)
        ok = doc in DOC_BY_ID and cid in DOC_BY_ID[doc].topics
        if not ok and self.d["verifier"]:
            again = self.index.search(text, k=1, topic=cid)
            if again:
                trace.append({"step": "recite", "claim": cid, "was": doc, "now": again[0].doc.id})
                doc, ok = again[0].doc.id, True
            else:
                trace.append({"step": "uncited", "claim": cid})
                fallbacks.append("physician_review_fallback")
        return Claim(cid, text, doc, ok)


def unit_of(bid: str) -> str:
    return catalogue()[bid].unit


def _far_outside_lab_range(raw) -> bool:
    """For a test nobody could map: the lab's own reference range is the only safety net left."""
    from ..ingest.parsers import _RANGE
    v, m = _num(raw.value), _RANGE.search(raw.ref or "")
    if v is None or m is None:
        return False
    lo, hi = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
    return v[1] < 0.6 * lo or v[1] > 1.8 * hi


def _is_critical(bid: str, x: float) -> bool:
    lo, hi = catalogue()[bid].critical
    return (lo is not None and x < lo) or (hi is not None and x > hi)
