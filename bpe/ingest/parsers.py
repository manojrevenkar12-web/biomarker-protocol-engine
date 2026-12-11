"""Lab payloads in, normalised observations out, and everything that cannot be trusted put aside with a reason.

Four formats from partner labs: a French CSV (decimal commas, lipids and glucose in g/L, "Hémolyse" in comments),
HL7 v2 OBX segments with LOINC codes and NTE specimen comments, a Spanish JSON feed, and a German CSV. A result is
quarantined, never guessed, when its name or LOINC is unknown, its unit is not one the biomarker is reported in,
its value does not parse, or the converted value is physiologically implausible. Quarantined results are visible
to the agents and to the clinician; they are never silently dropped or silently used.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field

from .catalogue import UnitError, by_alias, by_loinc, catalogue, convert, fold

_NUM = re.compile(r"^\s*([<>]=?)?\s*(-?\d+(?:[.,]\d+)?)\s*$")
_RANGE = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*[-–àa]\s*(-?\d+(?:[.,]\d+)?)")
HAEMOLYSIS = ("hemolys", "haemolys", "hemolis", "hemoliz", "hamolys")


@dataclass
class RawResult:
    lab: str
    name: str
    value: str
    unit: str
    ref: str = ""
    loinc: str = ""
    comment: str = ""


@dataclass
class Observation:
    biomarker: str
    value: float
    qualifier: str | None          # "<" or ">" when the lab reported a bound, not a value
    lab_ref: tuple[float, float] | None
    raw: RawResult


@dataclass
class Quarantined:
    raw: RawResult
    reason: str
    biomarker: str | None = None                 # when the test is known but the result is not usable
    readings: list[tuple[str, float]] = field(default_factory=list)   # (unit, value) readings that would be plausible


@dataclass
class Panel:
    lab: str
    observations: dict[str, Observation] = field(default_factory=dict)
    quarantined: list[Quarantined] = field(default_factory=list)
    flags: set[str] = field(default_factory=set)

    def value(self, bid: str) -> float | None:
        o = self.observations.get(bid)
        return o.value if o else None


# ------------------------------------------------------------------ format readers
def read_fr_csv(text: str) -> tuple[list[RawResult], set[str]]:
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    out, flags = [], set()
    for r in rows[1:]:
        if not r or not any(c.strip() for c in r):
            continue
        r = (r + [""] * 5)[:5]
        if r[0].strip().lower().startswith("commentaire"):
            flags |= _specimen_flags(r[1])
            continue
        out.append(RawResult("fr_csv", r[0], r[1], r[2], r[3], comment=r[4]))
        flags |= _specimen_flags(r[4])
    return out, flags


def read_hl7(text: str) -> tuple[list[RawResult], set[str]]:
    out, flags = [], set()
    for line in text.replace("\r", "\n").splitlines():
        f = line.split("|")
        if f[0] == "OBX" and len(f) > 7:
            code, _, name = (f[3].split("^") + ["", ""])[:3]
            out.append(RawResult("hl7", name or code, f[5], f[6], f[7], loinc=code))
        elif f[0] == "NTE" and len(f) > 3:
            flags |= _specimen_flags(f[3])
    return out, flags


def read_es_json(text: str) -> tuple[list[RawResult], set[str]]:
    doc = json.loads(text)
    flags = _specimen_flags(doc.get("observaciones_muestra", ""))
    return [RawResult("es_json", r.get("prueba", ""), str(r.get("valor", "")), r.get("unidad", ""), r.get("rango", ""))
            for r in doc.get("resultados", [])], flags


def read_de_csv(text: str) -> tuple[list[RawResult], set[str]]:
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    out, flags = [], set()
    for r in rows[1:]:
        if not r:
            continue
        r = (r + [""] * 5)[:5]
        if r[0].strip().lower().startswith("bemerkung"):
            flags |= _specimen_flags(r[1])
            continue
        out.append(RawResult("de_csv", r[0], r[1], r[2], r[3], comment=r[4]))
    return out, flags


READERS = {"fr_csv": read_fr_csv, "hl7": read_hl7, "es_json": read_es_json, "de_csv": read_de_csv}


def _specimen_flags(text: str) -> set[str]:
    t = fold(text or "")
    return {"haemolysed"} if any(h in t for h in HAEMOLYSIS) else set()


# ------------------------------------------------------------------ normalisation
def _num(s: str) -> tuple[str | None, float] | None:
    m = _NUM.match((s or "").replace(" ", " "))
    if not m:
        return None
    return (m.group(1)[0] if m.group(1) else None), float(m.group(2).replace(",", "."))


def plausible_readings(bid: str, v: float) -> list[tuple[str, float]]:
    """Every way to read a unitless number for this biomarker that lands in plausible bounds."""
    b = catalogue()[bid]
    out = []
    for unit in [b.unit, *b.conversions]:
        try:
            x = convert(bid, v, unit)
        except UnitError:
            continue
        if b.plausible[0] <= x <= b.plausible[1]:
            out.append((unit, round(x, 4)))
    return out


def identify(r: RawResult) -> str | None:
    if r.loinc and r.loinc in by_loinc():
        return by_loinc()[r.loinc]
    return by_alias().get(fold(r.name))


def normalise(lab: str, text: str) -> Panel:
    if lab not in READERS:
        raise ValueError(f"unknown lab format {lab!r}; known: {sorted(READERS)}")
    raws, flags = READERS[lab](text)
    panel = Panel(lab=lab, flags=set(flags))
    for r in raws:
        bid = identify(r)
        if bid is None:
            panel.quarantined.append(Quarantined(r, f"unknown test {r.name!r}"))
            continue
        parsed = _num(r.value)
        if parsed is None:
            panel.quarantined.append(Quarantined(r, f"value {r.value!r} does not parse"))
            continue
        qual, v = parsed
        try:
            value = convert(bid, v, r.unit)
        except UnitError as e:
            panel.quarantined.append(Quarantined(r, str(e), bid, plausible_readings(bid, v)))
            continue
        lo, hi = catalogue()[bid].plausible
        if not lo <= value <= hi:
            panel.quarantined.append(Quarantined(r, f"{catalogue()[bid].name} {value:g} {catalogue()[bid].unit} is outside plausible bounds"))
            continue
        ref = None
        m = _RANGE.search(r.ref or "")
        if m:
            try:
                ref = (convert(bid, float(m.group(1).replace(",", ".")), r.unit), convert(bid, float(m.group(2).replace(",", ".")), r.unit))
            except UnitError:
                ref = None
        prev = panel.observations.get(bid)
        if prev and abs(prev.value - value) > 0.1 * max(abs(prev.value), 1e-9):
            panel.quarantined.append(Quarantined(r, f"{catalogue()[bid].name} reported twice with different values"))
            del panel.observations[bid]
            continue
        panel.observations[bid] = Observation(bid, round(value, 4), qual, ref, r)
    return panel
