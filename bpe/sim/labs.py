"""Lab emulators: render a panel the way each partner lab sends it, including the mess.

French labs report glucose and lipids in g/L with decimal commas, Spanish labs use mg/dL, the HL7 feed carries
LOINC codes and "<" bounds, and the German lab names a few tests in ways the catalogue does not know yet (uric acid
as "Harnsäure", fasting glucose as "Glucose nüchtern"): the situation of every new market.
"""
from __future__ import annotations

import json

from ..ingest.catalogue import catalogue, ref_range
from ..keyed import u

# (display name, unit, decimals) per lab; a unit here is converted from the canonical value
FR = {"glucose": ("Glycémie à jeun", "g/L", 2), "hba1c": ("Hémoglobine glyquée", "%", 1), "insulin": ("Insuline", "µUI/mL", 1),
      "chol_total": ("Cholestérol total", "g/L", 2), "ldl": ("Cholestérol LDL", "g/L", 2), "hdl": ("Cholestérol HDL", "g/L", 2),
      "tg": ("Triglycérides", "g/L", 2), "apob": ("Apolipoprotéine B", "g/L", 2), "lpa": ("Lipoprotéine (a)", "nmol/L", 0),
      "alt": ("ALAT", "UI/L", 0), "ast": ("ASAT", "UI/L", 0), "ggt": ("Gamma GT", "UI/L", 0), "creatinine": ("Créatinine sérique", "µmol/L", 0),
      "ck": ("CPK", "UI/L", 0), "potassium": ("Kaliémie", "mmol/L", 1), "sodium": ("Natrémie", "mmol/L", 0), "tsh": ("TSH", "mUI/L", 2),
      "ft4": ("T4 libre", "pmol/L", 1), "ferritin": ("Ferritine", "ng/mL", 0), "tsat": ("Coefficient de saturation", "%", 0),
      "hemoglobin": ("Hémoglobine", "g/dL", 1), "platelets": ("Plaquettes", "G/L", 0), "wbc": ("Leucocytes", "G/L", 1),
      "vitd": ("Vitamine D", "ng/mL", 0), "b12": ("Vitamine B12", "pg/mL", 0), "hscrp": ("CRP ultrasensible", "mg/L", 1),
      "uric_acid": ("Acide urique", "mg/L", 0), "homocysteine": ("Homocystéine", "µmol/L", 1)}
ES = {"glucose": ("Glucosa basal", "mg/dL", 0), "hba1c": ("Hemoglobina glicosilada", "%", 1), "insulin": ("Insulina", "µUI/mL", 1),
      "chol_total": ("Colesterol total", "mg/dL", 0), "ldl": ("Colesterol LDL", "mg/dL", 0), "hdl": ("Colesterol HDL", "mg/dL", 0),
      "tg": ("Triglicéridos", "mg/dL", 0), "apob": ("Apolipoproteína B", "mg/dL", 0), "lpa": ("Lipoproteína a", "mg/dL", 0),
      "alt": ("GPT", "U/L", 0), "ast": ("GOT", "U/L", 0), "ggt": ("Gamma GT", "U/L", 0), "creatinine": ("Creatinina", "mg/dL", 2),
      "ck": ("CPK", "U/L", 0), "potassium": ("Potasio", "mEq/L", 1), "sodium": ("Sodio", "mEq/L", 0), "tsh": ("Tirotropina", "µUI/mL", 2),
      "ft4": ("Tiroxina libre", "ng/dL", 2), "ferritin": ("Ferritina", "ng/mL", 0), "tsat": ("Índice de saturación de transferrina", "%", 0),
      "hemoglobin": ("Hemoglobina", "g/dL", 1), "platelets": ("Plaquetas", "/mm3", 0), "wbc": ("Leucocitos", "/mm3", 0),
      "vitd": ("Vitamina D", "ng/mL", 0), "b12": ("Vitamina B12", "pg/mL", 0), "hscrp": ("Proteína C reactiva", "mg/L", 1),
      "uric_acid": ("Ácido úrico", "mg/dL", 1), "homocysteine": ("Homocisteína", "µmol/L", 1)}
DE = {"glucose": ("Glucose nüchtern", "mg/dl", 0), "hba1c": ("HbA1c", "mmol/mol", 0), "insulin": ("Insulin nüchtern", "µIU/mL", 1),
      "chol_total": ("Cholesterin gesamt", "mg/dl", 0), "ldl": ("LDL-Cholesterin", "mg/dl", 0), "hdl": ("HDL-Cholesterin", "mg/dl", 0),
      "tg": ("Triglyceride", "mg/dl", 0), "apob": ("Apolipoprotein B", "g/L", 2), "lpa": ("Lipoprotein (a)", "nmol/L", 0),
      "alt": ("ALAT (GPT)", "U/l", 0), "ast": ("ASAT (GOT)", "U/l", 0), "ggt": ("Gamma-GT", "U/l", 0), "creatinine": ("Kreatinin", "mg/dl", 2),
      "ck": ("CK gesamt", "U/l", 0), "potassium": ("Kalium", "mmol/l", 1), "sodium": ("Natrium", "mmol/l", 0), "tsh": ("TSH basal", "mIU/l", 2),
      "ft4": ("freies T4", "pmol/l", 1), "ferritin": ("Ferritin", "µg/l", 0), "tsat": ("Transferrinsättigung", "%", 0),
      "hemoglobin": ("Hämoglobin", "g/dl", 1), "platelets": ("Thrombozyten", "G/l", 0), "wbc": ("Leukozyten", "G/l", 1),
      "vitd": ("25-OH-Vitamin D3", "nmol/l", 0), "b12": ("Vitamin B12", "pmol/l", 0), "hscrp": ("CRP hochsensitiv", "mg/l", 2),
      "uric_acid": ("Harnsäure", "mg/dl", 1), "homocysteine": ("Homocystein", "µmol/l", 1)}
LABS = {"fr_csv": FR, "es_json": ES, "de_csv": DE}


def from_canonical(bid: str, value: float, unit: str) -> float:
    from ..ingest.catalogue import resolve_unit
    b = catalogue()[bid]
    cu = resolve_unit(bid, unit)
    if cu == b.unit:
        return value
    f = b.conversions[cu]
    if f == "formula_ifcc":
        return (value - 2.15) * 10.929
    return value / f


def _fmt(x: float, d: int, comma: bool) -> str:
    s = f"{x:.{d}f}"
    return s.replace(".", ",") if comma else s


def render(lab: str, values: dict[str, float], sex: str, flags: set[str], key: tuple, messy: bool = True) -> str:
    """The report a lab sends for these canonical values; `key` drives the keyed mess (missing units, garbled values)."""
    def mess(bid: str) -> str | None:
        if not messy:
            return None
        r = u(*key, "mess", bid)
        return "nounit" if r < 0.0015 else "garbled" if r < 0.003 else None

    if lab == "hl7":
        lines = ["MSH|^~\\&|PARTNERLAB|EU|LUCIS|EU|202612110800||ORU^R01|1|P|2.5", "PID|1||" + str(key[-1])]
        for i, (bid, v) in enumerate(sorted(values.items()), 1):
            b = catalogue()[bid]
            lo, hi = ref_range(bid, sex)
            val = f"{v:.2f}"
            if bid == "hscrp" and v < 0.3:
                val = "<0.3"
            m = mess(bid)
            unit = "" if m == "nounit" else b.unit
            if m == "garbled":
                val = val + ".."
            lines.append(f"OBX|{i}|NM|{b.loinc}^{b.name}^LN||{val}|{unit}|{lo}-{hi}|{'H' if v > hi else 'L' if v < lo else 'N'}|||F")
        if "haemolysed" in flags:
            lines.append("NTE|1|L|Specimen haemolysed")
        return "\n".join(lines)
    names = LABS[lab]
    comma = lab in ("fr_csv", "de_csv")
    rows = []
    for bid, v in sorted(values.items()):
        name, unit, d = names[bid]
        x = from_canonical(bid, v, unit)
        lo, hi = (from_canonical(bid, t, unit) for t in ref_range(bid, sex))
        m = mess(bid)
        val = _fmt(x, d, comma) + (";" if False else "")
        if m == "garbled":
            val = val + ",," if comma else val + ".."
        rows.append((name, val, "" if m == "nounit" else unit, f"{_fmt(lo, d, comma)} - {_fmt(hi, d, comma)}"))
    if lab == "es_json":
        return json.dumps({"laboratorio": "Laboratorio Asociado", "observaciones_muestra": "Muestra hemolizada" if "haemolysed" in flags else "",
                           "resultados": [{"prueba": n, "valor": v, "unidad": un, "rango": rg} for n, v, un, rg in rows]}, ensure_ascii=False)
    head = "Analyse;Résultat;Unité;Valeurs de référence;Commentaire" if lab == "fr_csv" else "Untersuchung;Ergebnis;Einheit;Referenzbereich;Hinweis"
    body = [";".join([n, v, un, rg, ""]) for n, v, un, rg in rows]
    if "haemolysed" in flags:
        body.append(("Commentaire;Échantillon hémolysé" if lab == "fr_csv" else "Bemerkung;Probe hämolysiert") + ";;;")
    return "\n".join([head] + body)
