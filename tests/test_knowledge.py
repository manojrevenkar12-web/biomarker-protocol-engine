import pytest

from bpe.knowledge.corpus import DOCS, ITEMS
from bpe.knowledge.retrieval import HybridIndex, PgVectorStore
from bpe.knowledge.rules import BY_ID, FINDINGS, View, critical, egfr, expected


def test_egfr_matches_ckd_epi_2021():
    assert egfr(88.4, 50, "M") == pytest.approx(91.7, abs=0.5)     # creatinine 1.0 mg/dL, man of 50
    assert egfr(88.4, 50, "F") == pytest.approx(68.7, abs=0.5)


def test_context_changes_the_answer():
    haem = View({"potassium": 6.4}, "F", 40, {"haemolysed"})
    assert critical(haem) == [] and "haemolysed_potassium" in expected(haem).findings
    assert critical(View({"potassium": 6.4}, "F", 40)) == ["potassium"]
    athlete = View({"creatinine": 135, "ck": 2500}, "M", 30)
    e = expected(athlete)
    assert "muscle_confounded_creatinine" in e.findings and "reduced_kidney_function" not in e.findings and e.level == "none"
    assert "reduced_kidney_function" in expected(View({"creatinine": 135, "ck": 120}, "M", 66)).findings


def test_trends_need_history():
    v = View({"hba1c": 5.5}, "M", 44, history=[{"hba1c": 5.1}])
    assert "rising_hba1c" in expected(v).findings
    assert "rising_hba1c" not in expected(View({"hba1c": 5.5}, "M", 44)).findings


def test_every_finding_item_and_citation_is_wired():
    for f in FINDINGS:
        assert all(i in ITEMS for i in f.items), f.id
        assert any(f.id in d.topics for d in DOCS), f.id
    for i in ITEMS:
        assert any(i in d.topics for d in DOCS), i
    assert len(BY_ID) == len(FINDINGS)


def test_retrieval_finds_the_right_document_and_filters_by_topic():
    idx = HybridIndex()
    assert idx.search("haemolysed sample potassium recollect", 1)[0].doc.id == "saf-01"
    assert idx.search("creatinine raised in someone who trains a lot", 1)[0].doc.id == "kid-02"
    filtered = idx.search("cholesterol", 3, topic="very_high_ldl")
    assert [h.doc.id for h in filtered] == ["lip-02"]
    assert idx.search("anything", 3, topic="no-such-topic") == []


def test_pgvector_queries_are_parameterised():
    sql, params = PgVectorStore().query("ldl", k=2, topic="high_ldl")
    assert "%s = any(topics)" in sql and params[0] == "high_ldl" and params[-1] == 2 and "high_ldl" not in sql
    rows = PgVectorStore().upsert_params(DOCS[:2])
    assert rows[0][0] == DOCS[0].id and rows[0][-1].startswith("[")
