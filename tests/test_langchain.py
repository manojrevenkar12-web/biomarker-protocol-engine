from bpe.engine.langchain_tools import TOOLS, assessment_runnable, critical_values, normalise_lab_report, retrieve_evidence
from bpe.engine.reasoner import SimReasoner
from bpe.sim.labs import render
from tests.conftest import load


def test_tools_and_runnable():
    report = render("es_json", {"glucose": 2.4, "ldl": 3.0}, "F", set(), ("lc",), messy=False)
    norm = normalise_lab_report.invoke({"lab": "es_json", "report": report})
    assert abs(norm["values"]["glucose"] - 2.4) < 0.1 and norm["quarantined"] == []
    assert critical_values.invoke({"values": norm["values"], "sex": "F", "age": 60}) == ["glucose"]
    assert retrieve_evidence.invoke({"query": "haemolysed potassium", "k": 1})[0]["id"] == "saf-01"
    run = assessment_runnable(load("designs.yml")["designs"]["engine"], lambda cid: SimReasoner(load("models.yml")["sim"], 0, cid))
    out = run.invoke({"case_id": "lc", "lab": "es_json", "report": report, "sex": "F", "age": 60})
    assert out["level"] == "urgent" and len(TOOLS) == 3
