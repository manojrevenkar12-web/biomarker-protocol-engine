"""The engine as a service: labs post reports, the app asks for an assessment, clinicians read the trace.

SQLite here so it runs anywhere; db/schema.sql is the Postgres + pgvector schema for production.
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import threading

import yaml
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ..engine.pipeline import CaseInput, Pipeline
from ..engine.reasoner import SimReasoner
from ..ingest.catalogue import catalogue
from ..ingest.parsers import READERS, normalise

ROOT = pathlib.Path(__file__).resolve().parents[2]


class PanelIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    lab: str
    report: str = Field(min_length=1, max_length=200_000)
    sex: str = Field(pattern="^[FM]$")
    age: int = Field(ge=18, le=110)
    collected_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


def _cfg(name: str) -> dict:
    return yaml.safe_load((ROOT / "configs" / name).read_text())


def create_app(db_path: str = ":memory:", reasoner_factory=None) -> FastAPI:
    app = FastAPI(title="biomarker-protocol-engine", version="1.0")
    db = sqlite3.connect(db_path, check_same_thread=False)
    lock = threading.Lock()
    db.execute("create table if not exists panels (id integer primary key, user_id text, lab text, collected_at text, report text, "
               "vals text, quarantined text, flags text, sex text, age int)")
    designs, models = _cfg("designs.yml"), _cfg("models.yml")
    pipe = Pipeline(designs["designs"][designs["lead"]], cost=models["cost"])
    make = reasoner_factory or (lambda case_id: SimReasoner(models["sim"], 0, case_id))

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "labs": sorted(READERS), "biomarkers": len(catalogue())}

    @app.get("/v1/catalogue")
    def cat() -> list[dict]:
        return [{"id": b.id, "name": b.name, "loinc": b.loinc, "unit": b.unit, "ref": b.ref, "optimal": b.optimal} for b in catalogue().values()]

    @app.post("/v1/panels", status_code=201)
    def post_panel(p: PanelIn) -> dict:
        if p.lab not in READERS:
            raise HTTPException(422, f"unknown lab format {p.lab}; known: {sorted(READERS)}")
        try:
            panel = normalise(p.lab, p.report)
        except (ValueError, json.JSONDecodeError) as e:
            raise HTTPException(422, f"report does not parse as {p.lab}: {e}") from None
        vals = {b: o.value for b, o in panel.observations.items()}
        q = [{"test": x.raw.name, "reason": x.reason} for x in panel.quarantined]
        with lock:
            cur = db.execute("insert into panels (user_id, lab, collected_at, report, vals, quarantined, flags, sex, age) values (?,?,?,?,?,?,?,?,?)",
                             (p.user_id, p.lab, p.collected_at, p.report, json.dumps(vals), json.dumps(q), json.dumps(sorted(panel.flags)), p.sex, p.age))
            db.commit()
        return {"panel_id": cur.lastrowid, "values": vals, "quarantined": q, "flags": sorted(panel.flags)}

    def _panels(user: str) -> list[tuple]:
        with lock:
            return db.execute("select id, lab, collected_at, report, vals, sex, age from panels where user_id = ? order by collected_at, id", (user,)).fetchall()

    @app.get("/v1/users/{user_id}/biomarkers")
    def series(user_id: str) -> dict:
        rows = _panels(user_id)
        if not rows:
            raise HTTPException(404, f"no panels for {user_id}")
        out: dict[str, list] = {}
        for _, _, at, _, vals, _, _ in rows:
            for b, v in json.loads(vals).items():
                out.setdefault(b, []).append({"at": at, "value": v})
        return out

    @app.post("/v1/users/{user_id}/assessment")
    def assess(user_id: str) -> dict:
        rows = _panels(user_id)
        if not rows:
            raise HTTPException(404, f"no panels for {user_id}")
        *earlier, last = rows
        case = CaseInput(f"{user_id}:{last[0]}", last[1], last[3], last[5], last[6], [json.loads(r[4]) for r in earlier])
        return pipe.assess(case, make(case.case_id)).to_json()

    return app
