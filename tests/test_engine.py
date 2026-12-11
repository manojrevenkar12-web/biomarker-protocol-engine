import json

from bpe.engine.pipeline import CaseInput, Pipeline
from bpe.engine.reasoner import ClaudeReasoner, SimReasoner
from bpe.knowledge.rules import View
from bpe.sim.labs import render
from tests.conftest import load

DESIGNS, MODELS = load("designs.yml")["designs"], load("models.yml")


class Perfect(SimReasoner):
    """A reasoner that never errs, to test the pipeline's own logic."""

    def __init__(self):
        cfg = json.loads(json.dumps(MODELS["sim"]))
        cfg["findings"].update(confirm_screened=1, hallucinate_screened=0, hallucinate=0, detect=1, detect_trend=1, confounder_ok=1)
        cfg["compose"].update(drop_item=0, add_item=0)
        cfg["read"].update(unit_misread=0, decimal_misread=0, notices_haemolysis=1, map_correct=1)
        cfg["cite"]["top_hit"] = 1
        super().__init__(cfg, 0, "perfect")


class Liar(Perfect):
    """Hallucinates a finding in every specialist call and adds an unsupported item."""

    def specialist(self, system, view, candidates, first):
        return super().specialist(system, view, candidates, first) + ["iron_overload"]

    def compose(self, findings):
        return super().compose(findings) + ["physician_lpa"]


def case(values, lab="hl7", sex="M", age=50, flags=(), history=()):
    return CaseInput("t", lab, render(lab, values, sex, set(flags), ("e",), messy=False), sex, age, list(history))


def test_urgent_values_go_to_a_physician_and_cite_the_rule():
    a = Pipeline(DESIGNS["engine"]).assess(case({"potassium": 6.6, "sodium": 140}), Perfect())
    assert a.level == "urgent" and a.urgent_reasons == ["potassium"]
    assert any(c.id == "urgent_physician_review" and c.citation == "saf-02" for c in a.items)


def test_verifier_drops_what_the_data_does_not_support():
    a = Pipeline(DESIGNS["engine"]).assess(case({"ldl": 4.2, "apob": 1.3, "ferritin": 120, "tsat": 30}), Liar())
    ids = {c.id for c in a.findings} | {c.id for c in a.items}
    assert "iron_overload" not in ids and "physician_lpa" not in ids and "high_ldl" in ids
    assert any(t["step"] == "verify_findings" for t in a.trace)
    loose = Pipeline(DESIGNS["engine_no_verifier"]).assess(case({"ldl": 4.2, "apob": 1.3, "ferritin": 120, "tsat": 30}), Liar())
    assert "iron_overload" in {c.id for c in loose.findings}


def test_every_shown_claim_is_cited_by_a_document_tagged_for_it():
    a = Pipeline(DESIGNS["engine"]).assess(case({"glucose": 6.2, "hba1c": 6.0, "insulin": 14, "vitd": 30}), Perfect())
    assert a.findings and all(c.citation_ok for c in a.findings + a.items)


def test_model_rejections_are_kept_for_review_not_dropped():
    class Rejector(Perfect):
        def specialist(self, system, view, candidates, first):
            return []
    a = Pipeline(DESIGNS["engine"]).assess(case({"b12": 150}), Rejector())
    assert "b12_low" in {c.id for c in a.findings} and a.disagreements == ["b12_low"]


def test_unknown_tests_are_mapped_only_when_the_catalogue_agrees():
    report = render("de_csv", {"glucose": 7.6, "uric_acid": 470, "ldl": 3.0}, "M", set(), ("m",), messy=False)
    a = Pipeline(DESIGNS["engine"]).assess(CaseInput("m", "de_csv", report, "M", 57), Perfect())
    assert {"diabetes_range", "high_uric_acid"} <= {c.id for c in a.findings} and "data_review" in a.fallbacks
    assert any("mapped_provisionally" in t and t["mapped_provisionally"] for t in a.trace)


def test_a_unitless_result_that_could_be_critical_escalates():
    report = render("hl7", {"potassium": 6.5}, "F", set(), ("u",), messy=False).replace("|mmol/L|", "||")
    a = Pipeline(DESIGNS["engine"]).assess(CaseInput("u", "hl7", report, "F", 70), Perfect())
    assert a.level == "urgent" and "data_review" in a.fallbacks


def test_without_a_parser_a_unit_misread_becomes_a_false_alarm():
    class Misreader(Perfect):
        def __init__(self):
            super().__init__()
            self.c["read"]["unit_misread"] = 1.0
    c = case({"glucose": 5.3}, lab="fr_csv")                          # 0.95 g/L
    assert Pipeline(DESIGNS["engine"]).assess(c, Misreader()).level == "none"
    assert Pipeline(DESIGNS["engine_no_parser"]).assess(c, Misreader()).level == "urgent"     # read as 0.95 mmol/L


def test_cost_and_latency_are_accounted():
    a = Pipeline(DESIGNS["engine"]).assess(case({"ldl": 4.2, "glucose": 6.0, "vitd": 30}), Perfect())
    assert a.calls >= 3 and a.cost_eur > 0 and a.latency_s > 0


def test_claude_reasoner_validates_model_output():
    def fake(body):
        text = body["messages"][0]["content"]
        if "Allowed findings" in text:
            out = {"findings": ["high_ldl", "made_up_finding"]}
        elif "protocol items" in text:
            out = {"items": ["nutrition_lipids", "buy_our_supplement"]}
        elif "Which biomarker" in text:
            out = {"biomarker": "not_a_biomarker"}
        else:
            out = {"urgent": "yes"}
        return {"content": [{"type": "text", "text": "Sure: " + json.dumps(out)}], "usage": {"input_tokens": 10, "output_tokens": 5}}
    r = ClaudeReasoner(transport=fake)
    v = View({"ldl": 4.2}, "M", 50)
    assert r.specialist("lipids", v, ["high_ldl"], True) == ["high_ldl"]
    assert r.compose(["high_ldl"]) == ["nutrition_lipids"]
    assert r.map_test("Harnsäure", "mg/dl") is None
    assert r.triage(v) == "none"                       # only a JSON true escalates
    assert r.usage.calls == 4
