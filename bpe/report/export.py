"""Write the dashboard's data file from results/. The dashboard never computes a number itself."""
from __future__ import annotations

import json
import pathlib

from ..ingest.catalogue import catalogue, ref_range
from ..knowledge.corpus import DOC_BY_ID
from .readme import LABEL, NOTE, ORDER


def export(root: pathlib.Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else {"claims": [], "held": 0, "total": 0}
    keep = ("red_flag_recall", "false_urgent_rate", "physician_recall", "physician_load", "finding_f1", "finding_precision", "finding_recall",
            "item_recall", "unsupported_claim_rate", "citation_faithfulness", "silent_misread_rate", "data_review_rate", "review_queue_rate",
            "haemolysed_false_urgent", "athlete_called_kidney_disease", "cost_eur_per_case", "latency_p95_s")
    cases = []
    for ex in r.get("examples", []):
        a = ex["assessment"]
        sex = ex["sex"]
        read = a["values"]  # what the engine read from this report, not the simulated truth: a quarantined result shows as missing
        markers = sorted(set(read) | set(ex["values"]) | {b for h in ex["history"] for b in h})
        cases.append({**{k: ex[k] for k in ("case", "kind", "lab", "sex", "age", "flags", "truth", "report")},
                      "biomarkers": [{"id": b, "name": catalogue()[b].name, "unit": catalogue()[b].unit, "ref": list(ref_range(b, sex)),
                                      "optimal": list(catalogue()[b].optimal), "series": [h.get(b) for h in ex["history"]] + [read.get(b)]}
                                     for b in markers],
                      "assessment": {k: a[k] for k in ("level", "urgent_reasons", "quarantined", "fallbacks", "disagreements", "trace", "calls", "cost_eur", "latency_s")}
                      | {"findings": a["findings"], "items": a["items"]}})
    data = {
        "split": split, "seeds": r["seeds"], "cohort": r["cohort"], "lead": "engine",
        "designs": [{"id": k, "label": LABEL[k], "note": NOTE.get(k, "The engine with this one part taken out."), **{x: r["designs"][k][x] for x in keep},
                     "gate": r["gate"][k]} for k in ORDER],
        "cases": cases, "docs": {d.id: {"title": d.title, "text": d.text} for d in DOC_BY_ID.values()},
        "claims": cl["claims"], "held": cl["held"], "total": cl["total"],
    }
    out = root / "public" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n")
