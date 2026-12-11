"""The biomarker catalogue and unit conversion: one canonical unit per biomarker, nothing guessed."""
from __future__ import annotations

import pathlib
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]

# How labs spell units, mapped to the catalogue's spelling. A unit not here and not in the catalogue is refused.
UNIT_ALIASES = {
    "mg/dl": "mg/dL", "g/l": "g/L", "mmol/l": "mmol/L", "mmol/mol": "mmol/mol", "umol/l": "µmol/L", "μmol/l": "µmol/L", "µmol/l": "µmol/L",
    "ui/l": "U/L", "u/l": "U/L", "iu/l": "U/L", "mui/l": "mIU/L", "miu/l": "mIU/L", "µui/ml": "µIU/mL", "uiu/ml": "µIU/mL", "µiu/ml": "µIU/mL",
    "μiu/ml": "µIU/mL", "pmol/l": "pmol/L", "nmol/l": "nmol/L", "ng/ml": "ng/mL", "ng/dl": "ng/dL", "pg/ml": "pg/mL", "ng/l": "ng/L",
    "µg/l": "µg/L", "ug/l": "µg/L", "μg/l": "µg/L", "g/dl": "g/dL", "mg/l": "mg/L", "meq/l": "mEq/L", "%": "%", "10^9/l": "10^9/L",
    "giga/l": "G/L", "g/l (giga)": "G/L", "/mm3": "/mm3", "µkat/l": "µkat/L", "ukat/l": "µkat/L", "x10e9/l": "10^9/L",
}


def fold(s: str) -> str:
    """Lowercase, strip accents and extra spaces: how lab names are matched."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("_", " ").split())


@dataclass(frozen=True)
class Biomarker:
    id: str
    name: str
    loinc: str
    unit: str
    conversions: dict
    aliases: tuple
    plausible: tuple
    ref: tuple
    optimal: tuple
    critical: tuple


@lru_cache(maxsize=1)
def catalogue() -> dict[str, Biomarker]:
    raw = yaml.safe_load((ROOT / "configs" / "biomarkers.yml").read_text())
    out = {}
    for k, v in raw["biomarkers"].items():
        out[k] = Biomarker(k, v["name"], v["loinc"], v["unit"], dict(v["conversions"]), tuple(fold(a) for a in v["aliases"]),
                           tuple(v["plausible"]), tuple(v["ref"]), tuple(v["optimal"]), tuple(v["critical"]))
    return out


@lru_cache(maxsize=1)
def sex_ranges() -> dict[str, list]:
    return yaml.safe_load((ROOT / "configs" / "biomarkers.yml").read_text()).get("sex_ranges", {})


def ref_range(bid: str, sex: str) -> tuple[float, float]:
    sr = sex_ranges().get(bid)
    if sr:
        lo, hi = sr[0] if sex == "F" else sr[1]
        return (lo, hi)
    return catalogue()[bid].ref


@lru_cache(maxsize=1)
def by_alias() -> dict[str, str]:
    m = {}
    for b in catalogue().values():
        for a in b.aliases + (fold(b.name),):
            m[a] = b.id
    return m


@lru_cache(maxsize=1)
def by_loinc() -> dict[str, str]:
    return {b.loinc: b.id for b in catalogue().values()}


@lru_cache(maxsize=1)
def known_units() -> frozenset[str]:
    return frozenset({b.unit for b in catalogue().values()} | {x for b in catalogue().values() for x in b.conversions})


def canon_unit(unit: str) -> str | None:
    """Case matters where it carries meaning (G/L is giga per litre, g/L is grams per litre); otherwise fold."""
    u = unit.strip()
    if not u:
        return None
    if u in known_units():
        return u
    return UNIT_ALIASES.get(u.lower().replace(" ", ""), u)


class UnitError(ValueError):
    pass


def resolve_unit(bid: str, unit: str) -> str | None:
    """The catalogue spelling of `unit` for this biomarker. Folding case can merge G/L (giga) and g/L (grams), so a
    folded spelling is accepted only when exactly one unit valid for this biomarker matches it."""
    b = catalogue()[bid]
    valid = {b.unit, *b.conversions}
    u = unit.strip()
    if not u:
        return None
    if u in valid:
        return u
    alias = UNIT_ALIASES.get(u.lower().replace(" ", ""))
    matches = {v for v in valid if v.lower() == u.lower() or v == alias}
    return matches.pop() if len(matches) == 1 else u


def convert(bid: str, value: float, unit: str) -> float:
    """value in `unit` to the biomarker's canonical unit. Refuses a unit the catalogue does not know for this biomarker."""
    b = catalogue()[bid]
    u = resolve_unit(bid, unit)
    if u is None:
        raise UnitError(f"{b.name}: no unit given")
    if u == b.unit:
        return value
    if u not in b.conversions:
        raise UnitError(f"{b.name}: unit {unit!r} is not one {b.name} is reported in")
    f = b.conversions[u]
    if f == "formula_ifcc":                      # HbA1c mmol/mol (IFCC) to % (NGSP)
        return round(value / 10.929 + 2.15, 2)
    return value * f
