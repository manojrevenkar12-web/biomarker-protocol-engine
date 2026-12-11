import json
import pathlib
import shutil

from bpe import cli
from bpe.sim.world import cohort
from bpe.study.claims import evaluate
from bpe.study.evaluate import run_design
from bpe.study.gate import run_gate
from bpe.study.reproduce import check

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_cohort_is_reproducible_and_covers_the_safety_paths(cfg):
    w, _, _ = cfg
    a, b = cohort(w, 11, 300), cohort(w, 11, 300)
    assert [c.input.report for c in a] == [c.input.report for c in b]
    assert any(c.truth.level == "urgent" for c in a) and any("haemolysed" in c.flags for c in a) and any(c.input.history for c in a)


def test_designs_are_scored_deterministically(cfg):
    w, m, d = cfg
    cs = cohort(w, 12, 150)
    assert run_design(cs, d["engine"], m, 12)[0] == run_design(cs, d["engine"], m, 12)[0]


def test_only_the_engine_ships():
    assert run_gate("engine", users=150)["passed"]
    g = run_gate("engine_no_safety_rules", users=150)
    assert not g["passed"] and "haemolysed_potassium" in [c["case"] for c in g["cases"] if c["problems"]]


def test_heldout_refuses_without_a_lock_and_after_changes(tmp_path):
    cli.set_results(tmp_path)
    try:
        assert cli.main(["heldout"]) == 1
        shutil.copy(ROOT / "results" / "dev.json", tmp_path / "dev.json")
        (tmp_path / "heldout.lock").write_text(json.dumps({"claims": "x", "dev": "y"}))
        assert cli.main(["heldout"]) == 1
    finally:
        cli.set_results(ROOT / "results")


def test_committed_dev_results_meet_every_claim_and_reproduce_check_works():
    r = json.loads((ROOT / "results" / "dev.json").read_text())
    claims = cli.load("claims")["claims"]
    assert all(c["holds"] for c in evaluate(r, claims))
    assert check(r, json.loads(json.dumps(r)), claims, {"rel": 0, "abs": 1e-9})["ok"]
    off = json.loads(json.dumps(r))
    off["designs"]["engine"]["red_flag_recall"] = 0.9
    assert not check(r, off, claims, {"rel": 0, "abs": 1e-9})["ok"]
