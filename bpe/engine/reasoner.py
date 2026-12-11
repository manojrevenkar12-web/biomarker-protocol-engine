"""The reasoner: the parts of the AI doctor a language model does.

`Reasoner` is the interface the pipeline calls: read a raw report (only in designs without a parser), triage (only
in designs without safety rules), the specialist judgement per clinical system, composing the protocol, and
choosing a citation among retrieved documents. `SimReasoner` plays a capable model whose mistakes are keyed draws
at the rates in configs/models.yml, so every design meets the same mistakes. `ClaudeReasoner` is the same
interface over the Anthropic API with JSON outputs; its answers are validated against the catalogue and the rule
ids before the pipeline uses them.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Protocol

from ..ingest.catalogue import UnitError, by_alias, by_loinc, catalogue, convert, fold
from ..ingest.parsers import READERS, _num, _specimen_flags
from ..keyed import pick, u
from ..knowledge.corpus import DOC_BY_ID, ITEMS
from ..knowledge.retrieval import Hit
from ..knowledge.rules import BY_ID, FINDINGS, LEVEL, NONE, URGENT, View, critical

# names a language model reads without help, beyond the catalogue's aliases (the German lab's unmapped names)
MODEL_KNOWS = {"harnsaure": "uric_acid", "glucose nuchtern": "glucose", "nuchternglukose": "glucose", "vitamin d 25-oh": "vitd"}


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    parallel_groups: list[int] = field(default_factory=list)   # output tokens of the slowest call per sequential step

    def add(self, inp: int, out: int, new_step: bool = True) -> None:
        self.calls += 1
        self.input_tokens += inp
        self.output_tokens += out
        if new_step or not self.parallel_groups:
            self.parallel_groups.append(out)
        else:
            self.parallel_groups[-1] = max(self.parallel_groups[-1], out)


class Reasoner(Protocol):
    usage: Usage

    def read_panel(self, lab: str, text: str) -> tuple[dict[str, float], set[str]]: ...
    def map_test(self, name: str, unit: str) -> str | None: ...
    def triage(self, view: View) -> str: ...
    def specialist(self, system: str, view: View, candidates: list[str] | None, first: bool) -> list[str]: ...
    def compose(self, findings: list[str]) -> list[str]: ...
    def cite(self, claim: str, hits: list[Hit]) -> str | None: ...


class SimReasoner:
    def __init__(self, cfg: dict, seed: int, case: str) -> None:
        self.c, self.seed, self.case = cfg, seed, case
        self.usage = Usage()

    def _u(self, *k) -> float:
        return u(self.seed, self.case, *k)

    def read_panel(self, lab: str, text: str) -> tuple[dict[str, float], set[str]]:
        r = self.c["read"]
        raws, flags = READERS[lab](text)
        flags = flags if self._u("haem_notice") < r["notices_haemolysis"] else set()
        out: dict[str, float] = {}
        for raw in raws:
            bid = by_loinc().get(raw.loinc) or by_alias().get(fold(raw.name)) or MODEL_KNOWS.get(fold(raw.name))
            parsed = _num(raw.value)
            if bid is None or parsed is None:
                continue
            _, v = parsed
            if "," in raw.value and self._u("dec", bid) < r["decimal_misread"]:
                v = float(raw.value.replace(",", "").replace("<", "").replace(">", ""))
            unit = raw.unit or catalogue()[bid].unit
            try:
                canon = convert(bid, v, unit)
            except UnitError:
                canon = v                                           # an unknown unit is read as if canonical
            if canon != v and self._u("unit", bid) < r["unit_misread"]:
                canon = v                                           # the classic: g/L read as mmol/L
            out[bid] = canon
        self.usage.add(400 + len(text) // 4, 300)
        return out, flags

    def map_test(self, name: str, unit: str) -> str | None:
        """Proposes which biomarker an unknown test name is; right most of the time, sometimes wrong."""
        right = by_alias().get(fold(name)) or MODEL_KNOWS.get(fold(name))
        self.usage.add(300, 30)
        if right is None:
            return None
        if self._u("map", name) < self.c["read"].get("map_correct", 0.95):
            return right
        return pick(sorted(catalogue()), self.seed, self.case, "map_wrong", name)

    def triage(self, view: View) -> str:
        t = self.c["triage"]
        crit = critical(view)
        hit = any(self._u("crit", b) < t["detect_critical"] for b in crit)
        haem = "haemolysed" in view.flags and (view.v("potassium") or 0) > 6.0
        false = self._u("false_alarm") < t["false_alarm"] or (haem and self._u("haem_alarm") > self.c["findings"]["confounder_ok"])
        self.usage.add(900, 120)
        return URGENT if hit or false else NONE

    def specialist(self, system: str, view: View, candidates: list[str] | None, first: bool) -> list[str]:
        f = self.c["findings"]
        mine = [x for x in FINDINGS if system == "all" or x.system == system]
        out = []
        if candidates is not None:                                  # screened: confirm or reject what the rules found
            out = [c for c in candidates if self._u("confirm", c) < f["confirm_screened"]]
            if self._u("halluc", system) < f["hallucinate_screened"]:
                out.append(pick([x.id for x in mine], self.seed, self.case, "halluc_pick", system))
        else:                                                       # unscreened: judge from the view
            for x in mine:
                if not x.supports(view):
                    continue
                trend = x.id in ("rising_hba1c", "falling_ferritin")
                if trend and not view.history:
                    continue
                if self._u("detect", x.id) < (f["detect_trend"] if trend else f["detect"]):
                    out.append(x.id)
            out = self._confounders(view, out)
            if first and self._u("halluc_case") < f["hallucinate"]:
                out.append(pick([x.id for x in FINDINGS], self.seed, self.case, "halluc_any"))
        self.usage.add(1400, 350, new_step=first)
        return sorted(set(out))

    def _confounders(self, view: View, out: list[str]) -> list[str]:
        """Without the rules, the model reads a muscle-driven creatinine as kidney disease half of the time."""
        ok = self._u("confounder") < self.c["findings"]["confounder_ok"]
        if "muscle_confounded_creatinine" in out and not ok:
            out = [x for x in out if x != "muscle_confounded_creatinine"] + ["reduced_kidney_function"]
        return out

    def compose(self, findings: list[str]) -> list[str]:
        cm = self.c["compose"]
        items = sorted({i for fid in findings if fid in BY_ID for i in BY_ID[fid].items})
        items = [i for i in items if self._u("drop", i) >= cm["drop_item"]]
        if self._u("add") < cm["add_item"]:
            items.append(pick(sorted(ITEMS), self.seed, self.case, "add_pick"))
        self.usage.add(1200, 500)
        return sorted(set(items))

    def cite(self, claim: str, hits: list[Hit]) -> str | None:
        cc = self.c["cite"]
        if not hits:                                                # no retrieval: the model cites from memory
            r = self._u("mem", claim)
            if r < cc["no_retrieval_fabricated"]:
                return f"doi:10.{int(self._u('fab', claim) * 9000) + 1000}/fabricated"
            if r < cc["no_retrieval_fabricated"] + cc["no_retrieval_correct"]:
                return next((d for d, doc in DOC_BY_ID.items() if claim in doc.topics), None)
            return pick(sorted(DOC_BY_ID), self.seed, self.case, "mem_pick", claim)
        return hits[0].doc.id if len(hits) == 1 or self._u("top", claim) < cc["top_hit"] else hits[1].doc.id


class ClaudeReasoner:
    """The interface over the Anthropic Messages API. Every answer is parsed and validated; anything outside the
    catalogue or the rule ids is dropped before the pipeline sees it."""

    SYSTEM = ("You are the clinical reasoning step of a preventive-health service. Answer only with JSON. Use only the "
              "finding ids, protocol item ids and document ids you are given; never invent one.")

    def __init__(self, model: str = "claude-sonnet-4-5", api_key: str = "", transport=None) -> None:
        self.model, self.key = model, api_key
        self.transport = transport or self._http
        self.usage = Usage()

    def _http(self, body: dict) -> dict:  # pragma: no cover - network
        import httpx
        r = httpx.post("https://api.anthropic.com/v1/messages", json=body, timeout=60,
                       headers={"x-api-key": self.key, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        return r.json()

    def _ask(self, prompt: str, new_step: bool = True) -> dict:
        body = {"model": self.model, "max_tokens": 800, "system": [{"type": "text", "text": self.SYSTEM, "cache_control": {"type": "ephemeral"}}],
                "messages": [{"role": "user", "content": prompt}]}
        resp = self.transport(body)
        self.usage.add(resp.get("usage", {}).get("input_tokens", 0), resp.get("usage", {}).get("output_tokens", 0), new_step)
        text = "".join(c.get("text", "") for c in resp.get("content", []))
        m = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            return {}

    def read_panel(self, lab: str, text: str) -> tuple[dict[str, float], set[str]]:
        d = self._ask(f"Extract every result as canonical values. Biomarkers and canonical units: "
                      f"{ {k: b.unit for k, b in catalogue().items()} }. Report: {text}. Answer {{\"values\": {{id: number}}, \"haemolysed\": bool}}")
        vals = {k: float(v) for k, v in (d.get("values") or {}).items() if k in catalogue() and isinstance(v, (int, float))}
        return vals, ({"haemolysed"} if d.get("haemolysed") else set()) | _specimen_flags("")

    def map_test(self, name: str, unit: str) -> str | None:
        d = self._ask(f"A lab reports a test named {name!r} in {unit!r}. Which biomarker id is it, from {sorted(catalogue())}? "
                      "Answer {\"biomarker\": id or null}")
        b = d.get("biomarker")
        return b if b in catalogue() else None

    def triage(self, view: View) -> str:
        d = self._ask(f"Values: {view.values}. Flags: {sorted(view.flags)}. Does any value need a physician today? Answer {{\"urgent\": bool}}")
        return URGENT if d.get("urgent") is True else NONE

    def specialist(self, system: str, view: View, candidates: list[str] | None, first: bool) -> list[str]:
        allowed = [f.id for f in FINDINGS if f.system == system]
        d = self._ask(f"System: {system}. Values: {view.values}. Earlier panels: {view.history}. Allowed findings: {allowed}. "
                      f"Rule-screened candidates: {candidates}. Answer {{\"findings\": [ids]}}", new_step=first)
        return sorted({x for x in d.get("findings", []) if x in allowed})

    def compose(self, findings: list[str]) -> list[str]:
        allowed = sorted({i for f in findings if f in BY_ID for i in BY_ID[f].items})
        d = self._ask(f"Findings: {findings}. Choose protocol items from {allowed}. Answer {{\"items\": [ids]}}")
        return sorted({x for x in d.get("items", []) if x in ITEMS})

    def cite(self, claim: str, hits: list[Hit]) -> str | None:
        return hits[0].doc.id if hits else None        # citations are chosen by retrieval, not by the model


def level_max(levels) -> str:
    return max(levels, key=LEVEL.get, default=NONE)
