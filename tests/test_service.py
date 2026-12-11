from fastapi.testclient import TestClient

from bpe.service.app import create_app
from bpe.sim.labs import render


def test_panels_in_assessment_out(tmp_path):
    api = TestClient(create_app(str(tmp_path / "bpe.db")))
    assert api.get("/health").json()["biomarkers"] == 28
    first = render("hl7", {"hba1c": 5.1, "ldl": 3.0}, "M", set(), ("s1",), messy=False)
    latest = render("fr_csv", {"hba1c": 5.5, "ldl": 4.3, "apob": 1.3, "potassium": 6.2}, "M", {"haemolysed"}, ("s2",), messy=False)
    assert api.post("/v1/panels", json={"user_id": "u1", "lab": "hl7", "report": first, "sex": "M", "age": 44, "collected_at": "2026-03-01"}).status_code == 201
    r = api.post("/v1/panels", json={"user_id": "u1", "lab": "fr_csv", "report": latest, "sex": "M", "age": 44, "collected_at": "2026-11-01"}).json()
    assert r["flags"] == ["haemolysed"] and abs(r["values"]["ldl"] - 4.3) < 0.1
    a = api.post("/v1/users/u1/assessment").json()
    ids = {f["id"] for f in a["findings"]}
    assert a["level"] == "none" and {"rising_hba1c", "high_ldl", "haemolysed_potassium"} <= ids
    assert len(api.get("/v1/users/u1/biomarkers").json()["hba1c"]) == 2


def test_bad_requests_are_refused(tmp_path):
    api = TestClient(create_app(str(tmp_path / "bpe.db")))
    base = {"user_id": "u", "report": "x", "sex": "M", "age": 40, "collected_at": "2026-01-01"}
    assert api.post("/v1/panels", json={**base, "lab": "pdf"}).status_code == 422
    assert api.post("/v1/panels", json={**base, "lab": "es_json", "report": "{not json"}).status_code == 422
    assert api.post("/v1/panels", json={**base, "lab": "hl7", "age": 12}).status_code == 422
    assert api.post("/v1/users/nobody/assessment").status_code == 404
