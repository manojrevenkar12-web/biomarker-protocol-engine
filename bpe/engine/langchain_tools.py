"""The engine inside the LangChain ecosystem: its pieces as tools an agent can call, and the whole pipeline as a
Runnable. Tools return plain JSON-able dicts; nothing here bypasses the parser, the rules or the verifier."""
from __future__ import annotations

from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool

from ..ingest.parsers import normalise
from ..knowledge.retrieval import default_index
from ..knowledge.rules import View, critical
from .pipeline import CaseInput, Pipeline


@tool
def normalise_lab_report(lab: str, report: str) -> dict:
    """Parse a lab report (fr_csv, hl7, es_json or de_csv) into canonical values; unusable results are quarantined with a reason."""
    p = normalise(lab, report)
    return {"values": {b: o.value for b, o in p.observations.items()}, "flags": sorted(p.flags),
            "quarantined": [{"test": q.raw.name, "reason": q.reason} for q in p.quarantined]}


@tool
def critical_values(values: dict, sex: str, age: int, haemolysed: bool = False) -> list:
    """Biomarkers at a value a physician must see today, with haemolysis taken into account."""
    return critical(View({k: float(v) for k, v in values.items()}, sex, age, {"haemolysed"} if haemolysed else set()))


@tool
def retrieve_evidence(query: str, topic: str | None = None, k: int = 3) -> list:
    """Hybrid search over the clinical evidence library; `topic` restricts to documents tagged for a finding or protocol item."""
    return [{"id": h.doc.id, "title": h.doc.title, "text": h.doc.text, "score": h.score} for h in default_index().search(query, k, topic)]


def assessment_runnable(design: dict, reasoner_factory):
    """case dict -> assessment dict, as a LangChain Runnable (so it composes with chains, tracing and batching)."""
    pipe = Pipeline(design)

    def run(case: dict) -> dict:
        ci = CaseInput(case["case_id"], case["lab"], case["report"], case["sex"], int(case["age"]), case.get("history", []))
        return pipe.assess(ci, reasoner_factory(ci.case_id)).to_json()

    return RunnableLambda(run)


TOOLS = [normalise_lab_report, critical_values, retrieve_evidence]
