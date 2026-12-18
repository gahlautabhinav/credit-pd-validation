"""Fill every <!-- m:KEY -->...<!-- /m --> marker in README.md from committed result files. Idempotent.

    .venv/Scripts/python scripts/render_readme.py

Sources: results/test/summary.json and results/test/primary/by_grade.csv + psi.csv (the single out-of-time read),
results/model_dev.md (train/validation figures from scripts/fit_models.py), results/data_counts.md. Needs no data/,
so CI can run it; tests/test_readme.py fails if README.md differs from what this would write.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
MARK = re.compile(r"<!-- m:(\w+) -->.*?<!-- /m -->", re.S)


def _md_rows(path: Path, first_cells: int) -> dict:
    """Rows of every markdown table in `path`, keyed by the tuple of their first `first_cells` cells."""
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) > first_cells and not set(cells[0]) <= set(":-"):
            rows.setdefault(tuple(cells[:first_cells]), cells[first_cells:])   # first table wins
    return rows


def collect() -> dict:
    S = json.loads((RES / "test" / "summary.json").read_text(encoding="utf-8"))
    P, Q = S["primary"], S["sensitivity"]
    yn = lambda b: "PASS" if b else "MISS"
    f4, pct = (lambda x: f"{x:.4f}"), (lambda x: f"{100 * x:.1f}%")
    m = {}
    m["n_test"] = f"{P['n']:,}"
    m["dr_test"] = f"{100 * P['observed_dr']:.2f}%"
    for k in ("scorecard", "gbm"):
        m[f"t1_{k}"] = f4(P["T1"][f"{k}_auc"])
        m[f"t1_{k}_v"] = yn(P["T1"]["pass"][k])
        m[f"t3_{k}_v"] = yn(P["T3"]["pass"][k])
        t4 = P["T4"][k]
        m[f"t4_{k}"] = f"{t4['deciles_within_20pct']}/10, O/E {t4['overall_o_over_e']:.3f}"
        m[f"t4_{k}_v"] = yn(t4["pass"])
        m[f"t4af_{k}"] = f"{P['calibration_as_fitted'][k]['overall_o_over_e']:.3f}"
        m[f"t5_{k}"] = f4(S["T5"][f"{k}_vs_train"])
        m[f"t5_{k}_v"] = yn(S["T5"]["pass"][k])
        m[f"psi_val_{k}"] = f4(S["T5"][f"{k}_vs_val"])
        m[f"t6_{k}"] = f4(P["T6"]["min_auc"][k])
        m[f"t6_{k}_v"] = yn(P["T6"]["pass"][k])
        m[f"sens_{k}"] = f4(Q["T1"][f"{k}_auc"])
        m[f"hl_p_{k}"] = f"{P['hl'][k]['hl_p']:.0e}"
        m[f"bss_{k}"] = f"{P['brier'][k]['bss']:.3f}"
        e = S["ecl"][k]
        m[f"ecl_rate_{k}"] = f"{e['baseline_ecl_rate_pct']:.2f}%"
        for sc in ("vasicek_1in25", "pd_x1.5", "lgd_+10pp"):
            m[f"up_{re.sub(r'[^a-z0-9]', '', sc)}_{k}"] = f"+{e[f'{sc}_uplift_pct']:.1f}%"
    m["t2"] = f"{P['T2']['diff']:+.4f}"
    m["t2_ci"] = f"{P['T2']['ci_lo']:+.4f} to {P['T2']['ci_hi']:+.4f}"
    m["t2_v"] = yn(P["T2"]["pass"])
    m["sub_grade"] = f4(P["T3"]["sub_grade_auc"])
    m["sc_gap_sub_grade"] = f"{P['T3']['sub_grade_auc'] - P['T1']['scorecard_auc']:.3f}"
    m["t1_sc_margin"] = f"{P['T1']['scorecard_auc'] - 0.66:.3f}"
    m["t6_levels"] = str(P["T6"]["levels_tested"])
    m["sens_v"] = "PASS" if all(all(Q[t]["pass"].values()) for t in ("T1", "T3", "T6")) and Q["T2"]["pass"] \
        and all(Q["T4"][k]["pass"] for k in ("scorecard", "gbm")) else "MISS on at least one"
    all_pass = all(v == "PASS" for kk, v in m.items() if re.fullmatch(r"t\d(_\w+)?_v", kk))
    m["headline"] = "Both models pass all six pre-registered targets" if all_pass else "Not every pre-registered target passed"
    c = S["ecl_calibration"]
    m["s_dpd90"], m["s_first"] = f"{c['s_dpd90']:.3f}", f"{c['s_first_miss']:.3f}"
    m["ccf"], m["lgd"], m["n_lgd"] = f"{c['ccf']:.3f}", f"{c['lgd']:.3f}", f"{c['n_lgd']:,}"

    g = pd.read_csv(RES / "test" / "primary" / "by_grade.csv").set_index("grade")
    for gr in ("A", "E"):
        m[f"g{gr}_obs"] = pct(g.loc[gr, "observed_dr"])
        m[f"g{gr}_sc"] = pct(g.loc[gr, "mean_pd_scorecard"])
        m[f"g{gr}_gbm"] = pct(g.loc[gr, "mean_pd_gbm"])
    psi = pd.read_csv(RES / "test" / "psi.csv")
    top = psi[(psi.base == "train") & ~psi.what.str.startswith("score:")].sort_values("psi").iloc[-1]
    m["psi_top_feat"], m["psi_top"] = top.what.split(":")[1], f"{top.psi:.2f}"

    dev = _md_rows(RES / "model_dev.md", 2)
    for k in ("scorecard", "gbm"):
        for split in ("train", "val"):
            m[f"dev_{k}_{split}"] = f"{float(dev[(k, split)][1]):.3f}"
    cnt = _md_rows(RES / "data_counts.md", 1)
    for split in ("train", "val", "test"):
        m[f"n_{split}"] = f"{int(cnt[(split,)][2]):,}"
    m["n_nonterminal"] = f"{int(cnt[('test',)][1]):,}"
    return m


def render(text: str, m: dict) -> str:
    missing = sorted({k for k in MARK.findall(text) if k not in m})
    if missing:
        raise KeyError(f"README markers with no metric: {missing}")
    return MARK.sub(lambda g: f"<!-- m:{g[1]} -->{m[g[1]]}<!-- /m -->", text)


if __name__ == "__main__":
    readme = ROOT / "README.md"
    old = readme.read_text(encoding="utf-8")
    new = render(old, collect())
    readme.write_text(new, encoding="utf-8", newline="\n")
    print("README.md unchanged" if new == old else "README.md updated")
    sys.exit(0)
