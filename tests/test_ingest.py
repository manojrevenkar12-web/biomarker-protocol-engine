import pytest

from bpe.ingest.catalogue import UnitError, convert, fold, ref_range, resolve_unit
from bpe.ingest.parsers import normalise
from bpe.sim.labs import render


def test_units_convert_and_refuse():
    assert convert("glucose", 99, "mg/dL") == pytest.approx(5.49, abs=0.01)
    assert convert("glucose", 0.95, "g/l") == pytest.approx(5.27, abs=0.01)
    assert convert("hba1c", 48, "mmol/mol") == pytest.approx(6.54, abs=0.01)
    assert convert("vitd", 30, "ng/mL") == pytest.approx(74.9, abs=0.1)
    with pytest.raises(UnitError):
        convert("potassium", 4.0, "mg/dL")
    with pytest.raises(UnitError):
        convert("ldl", 3.0, "")


def test_giga_per_litre_is_not_grams_per_litre():
    assert resolve_unit("platelets", "G/l") == "G/L"
    assert resolve_unit("glucose", "g/l") == "g/L"
    assert convert("platelets", 250, "G/l") == 250


def test_names_fold_across_languages():
    assert fold("  Hémoglobine  Glyquée ") == "hemoglobine glyquee"
    assert ref_range("hemoglobin", "F") == (120, 155) and ref_range("hemoglobin", "M") == (130, 170)


@pytest.mark.parametrize("lab", ["fr_csv", "hl7", "es_json", "de_csv"])
def test_every_lab_round_trips(lab):
    values = {"glucose": 5.9, "ldl": 4.1, "potassium": 4.4, "vitd": 40.0, "hemoglobin": 141.0, "platelets": 250.0, "tsh": 2.1, "b12": 300.0}
    p = normalise(lab, render(lab, values, "M", set(), ("t", lab), messy=False))
    for b, v in values.items():
        if lab == "de_csv" and b == "glucose":
            assert any(q.raw.name == "Glucose nüchtern" for q in p.quarantined)        # unmapped name: put aside, not guessed
            continue
        assert p.observations[b].value == pytest.approx(v, rel=0.03), (lab, b)


def test_haemolysis_is_read_from_every_lab():
    for lab in ("fr_csv", "hl7", "es_json", "de_csv"):
        assert "haemolysed" in normalise(lab, render(lab, {"potassium": 6.1}, "F", {"haemolysed"}, ("h", lab), messy=False)).flags


def test_bad_results_are_quarantined_with_reasons():
    report = "\n".join(["Analyse;Résultat;Unité;Valeurs de référence;Commentaire", "Kaliémie;4,4;;3,5 - 5,1;", "Ferritine;12,,;ng/mL;30 - 300;",
                        "Mystery marker;7;U/L;1 - 9;", "Glycémie à jeun;95;g/L;0,70 - 1,10;", "Kaliémie;4,5;mmol/L;3,5 - 5,1;"])
    p = normalise("fr_csv", report)
    reasons = " | ".join(q.reason for q in p.quarantined)
    assert "no unit given" in reasons and "does not parse" in reasons and "unknown test" in reasons and "outside plausible" in reasons
    assert p.observations["potassium"].value == 4.5
    unitless = next(q for q in p.quarantined if "no unit" in q.reason)
    assert unitless.biomarker == "potassium" and ("mmol/L", 4.4) in unitless.readings


def test_detection_limits_keep_their_qualifier():
    p = normalise("hl7", render("hl7", {"hscrp": 0.1}, "F", set(), ("q",), messy=False))
    assert p.observations["hscrp"].qualifier == "<" and p.observations["hscrp"].value == 0.3
