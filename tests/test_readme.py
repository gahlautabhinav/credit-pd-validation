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
