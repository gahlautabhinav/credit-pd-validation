"""README numbers must equal what scripts/render_readme.py writes from committed results (CI drift check)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import render_readme as rr  # noqa: E402


def test_readme_markers_resolve():
    keys = rr.MARK.findall((ROOT / "README.md").read_text(encoding="utf-8"))
    assert len(keys) > 50 and set(keys) <= set(rr.collect())


def test_readme_numbers_match_results():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert rr.render(text, rr.collect()) == text, "README drifted: run scripts/render_readme.py"


def test_render_idempotent_and_strict():
    m = {"a": "1.0%", "b": "x"}
    once = rr.render("<!-- m:a -->old<!-- /m --> and <!-- m:b --><!-- /m -->", m)
    assert once == "<!-- m:a -->1.0%<!-- /m --> and <!-- m:b -->x<!-- /m -->"
    assert rr.render(once, m) == once
    with pytest.raises(KeyError):
        rr.render("<!-- m:zzz --><!-- /m -->", m)


def test_headline_follows_verdicts():
    m = rr.collect()
    verdicts = [v for k, v in m.items() if k.startswith("t") and k.endswith("_v")]
    assert len(verdicts) == 11
    assert (m["headline"].startswith("Both models pass")) == all(v == "PASS" for v in verdicts)


def test_fixed_prose_matches_numbers():
    """README words next to markers ("missed", "cleared by only", "inside the margin", "no worse", "under-predict")."""
    m = rr.collect()
    assert float(m["dev_scorecard_val"]) < 0.66 < float(m["t1_scorecard"])            # missed on val, cleared on test
    assert 0 < float(m["t1_sc_margin"]) < 0.01 and 0 < float(m["sc_gap_sub_grade"]) < 0.02
    assert float(m["t1_gbm"]) >= float(m["dev_gbm_val"])                               # OOT no worse than val
    assert float(m["t4af_scorecard"]) > 1 and float(m["t4af_gbm"]) > 1                  # under-predict 2015
    assert float(m["gE_obs"][:-1]) > max(float(m["gE_sc"][:-1]), float(m["gE_gbm"][:-1]))  # H1: grade E under
    assert float(m["gA_obs"][:-1]) < min(float(m["gA_sc"][:-1]), float(m["gA_gbm"][:-1]))  # grade A over
    assert float(m["psi_top"]) > float(m["psi_top_2014"])                              # drift builds up


def test_a_miss_is_reported_as_a_miss():
    import copy
    import json
    S = json.loads((ROOT / "results" / "test" / "summary.json").read_text(encoding="utf-8"))
    bad = copy.deepcopy(S)
    bad["primary"]["T1"]["pass"]["scorecard"] = False
    bad["sensitivity"]["T4"]["gbm"]["pass"] = False
    m = rr.collect(bad)
    assert m["t1_scorecard_v"] == "MISS"
    assert m["headline"] == "Not every pre-registered target passed"
    assert m["sens_v"].startswith("MISS")
