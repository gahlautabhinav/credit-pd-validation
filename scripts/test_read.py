"""The single out-of-time read (preregistration §13), and its dry run on validation.

    .venv/Scripts/python scripts/test_read.py --split val                      # dry run, no log line
    .venv/Scripts/python scripts/test_read.py --split test --purpose "..."    # THE read; logged

Order matters: every guard, model, train/val input and train-derived parameter is prepared BEFORE the test split
is loaded (the load writes the log line). All outputs are computed in memory and written to a temporary folder
that is renamed into place only when everything succeeded.
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from credit_pd import ecl, gbm, scorecard as sc, validation as v  # noqa: E402
from credit_pd.data import CATEGORICAL, FEATURES, feature_matrix, load_split, logged_reads, test_read_refusal  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--split", choices=["val", "test"], required=True)
ap.add_argument("--purpose", default="")
ap.add_argument("--post-hoc", action="store_true")
args = ap.parse_args()

# ---- 1. guards (nothing has touched the test split yet) ----
if args.split == "test":
    git = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT)
    why = test_read_refusal(logged_reads(), args.post_hoc, args.purpose, git.returncode, git.stdout)
    if why:
        sys.exit(f"refusing the test read: {why}")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "results" / (f"test_post_hoc_{stamp}" if args.post_hoc else "test")
else:
    out = ROOT / "results" / "dryrun_val"

# ---- 2. everything that does not need the evaluated split ----
train, val = load_split("train"), load_split("val")
card = sc.load(ROOT / "models/scorecard.json")
booster, meta = gbm.load(ROOT / "models/gbm.txt", ROOT / "models/gbm.json")


def predict(df, recal=True):
    X = feature_matrix(df)
    return {"scorecard": sc.predict_pd(card, X, recal), "gbm": gbm.predict_pd(booster, meta, X, recal)}


top5 = train.purpose[train.bad.notna()].value_counts().index[:5].tolist()
cal = ecl.calibrate(train)
P_train_raw, P_val_raw = predict(train, False), predict(val, False)
score_edges = {k: v.decile_edges(p) for k, p in P_train_raw.items()}               # §10: train deciles
feat_edges = {c: v.decile_edges(train[c]) for c in FEATURES if c not in CATEGORICAL}
train_levels = {c: train[c].astype(str).unique() for c in CATEGORICAL}

# ---- 3. the evaluated split (for test: this line writes the log entry) ----
if args.split == "test":
    ev = load_split("test", purpose=("POST HOC: " if args.post_hoc else "") + args.purpose)
else:
    ev = load_split("val")

# ---- 4. compute everything in memory ----
P_all, P_all_raw = predict(ev), predict(ev, False)
S, files = {}, {}
views = {"primary": "bad", "sensitivity": "bad_sens"}
for view, col in views.items():
    m = ev[col].notna().to_numpy()
    Sv, Tv = v.evaluate(ev[col][m].astype(int).to_numpy(), {k: p[m] for k, p in P_all.items()},
                        {k: p[m] for k, p in P_all_raw.items()}, ev.sub_grade[m], ev.grade[m], ev[m], top5)
    S[view] = Sv
    for name, t in Tv.items():
        files[f"{view}/{name}.csv"] = t

psi_rows = []
for base_name, base, Pb in (("train", train, P_train_raw), ("val", val, P_val_raw)):
    for k in P_all_raw:
        psi_rows.append({"what": f"score:{k}", "base": base_name,
                         "psi": v.psi_numeric(Pb[k], P_all_raw[k], score_edges[k])})
    for c in card["features"]:
        spec = card["bins"][c]
        psi_rows.append({"what": f"scorecard_feature:{c}", "base": base_name,
                         "psi": v.psi_from_bins(sc.bin_index(spec, base[c]), sc.bin_index(spec, ev[c]), len(spec["bins"]))})
    for c in FEATURES:
        psi = (v.psi_categorical(base[c], ev[c], train_levels[c]) if c in CATEGORICAL
               else v.psi_numeric(base[c], ev[c], feat_edges[c]))
        psi_rows.append({"what": f"gbm_feature:{c}", "base": base_name, "psi": psi})
psi = pd.DataFrame(psi_rows)
psi["band"] = psi.psi.map(v.band)
files["psi.csv"] = psi
score_psi = psi[psi.what.str.startswith("score:")]
S["T5"] = {r.what.split(":")[1] + "_vs_" + r.base: r.psi for r in score_psi.itertuples()}
S["T5"]["pass"] = {k: S["T5"][f"{k}_vs_train"] < 0.25 for k in P_all}

segs_all = v.segments(ev, top5)
S["ecl_calibration"], S["ecl"], ecl_tables = cal, {}, {}
for k, p in P_all.items():
    e = ecl.ecl_frame(p, ev.funded_amnt, cal)
    parts = [ecl.summarise(e).assign(breakdown="portfolio")]
    for name, lev in segs_all.items():
        parts.append(ecl.summarise(e, lev.fillna("n/a")).assign(breakdown=name))
    parts.append(ecl.summarise(e, pd.Series(pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False) + 1))
                 .assign(breakdown="pd_decile"))
    ecl_tables[k] = pd.concat(parts, ignore_index=True)
    files[f"ecl_{k}.csv"] = ecl_tables[k]
    port = ecl_tables[k].iloc[0]
    S["ecl"][k] = {c: float(port[c]) for c in port.index if c not in ("group", "breakdown")}
S["meta"] = {"split": args.split, "n_in_scope": int(len(ev)), "post_hoc": bool(args.post_hoc),
             "purpose": args.purpose if args.split == "test" else "dry run"}


# ---- 5. report ----
def yn(b):
    return "PASS" if b else "MISS"


def targets(Sv, t5=None):
    r = [f"| T1 | AUC ≥ 0.66 / ≥ 0.67 | {Sv['T1']['scorecard_auc']:.4f} / {Sv['T1']['gbm_auc']:.4f} | {yn(Sv['T1']['pass']['scorecard'])} | {yn(Sv['T1']['pass']['gbm'])} |",
         f"| T2 | GBM − scorecard AUC ≥ 0 | {Sv['T2']['diff']:+.4f} (95% CI {Sv['T2']['ci_lo']:+.4f} to {Sv['T2']['ci_hi']:+.4f}) | {yn(Sv['T2']['pass'])} | |",
         f"| T3 | AUC ≥ sub_grade AUC − 0.02 (sub_grade {Sv['T3']['sub_grade_auc']:.4f}) | {Sv['T1']['scorecard_auc']:.4f} / {Sv['T1']['gbm_auc']:.4f} | {yn(Sv['T3']['pass']['scorecard'])} | {yn(Sv['T3']['pass']['gbm'])} |",
         f"| T4 | ≥ 8/10 deciles within 20%, overall O/E 0.90–1.10 (recalibrated) | "
         f"{Sv['T4']['scorecard']['deciles_within_20pct']}/10, {Sv['T4']['scorecard']['overall_o_over_e']:.3f} · "
         f"{Sv['T4']['gbm']['deciles_within_20pct']}/10, {Sv['T4']['gbm']['overall_o_over_e']:.3f} | {yn(Sv['T4']['scorecard']['pass'])} | {yn(Sv['T4']['gbm']['pass'])} |"]
    if t5:
        r.append(f"| T5 | score PSI vs train < 0.25 | {t5['scorecard_vs_train']:.4f} / {t5['gbm_vs_train']:.4f} | {yn(t5['pass']['scorecard'])} | {yn(t5['pass']['gbm'])} |")
    mins = Sv["T6"]["min_auc"]
    r.append(f"| T6 | AUC ≥ 0.60 in every segment with ≥ 500 bads ({Sv['T6']['levels_tested']} levels) | "
             f"min {mins['scorecard'] or float('nan'):.4f} / {mins['gbm'] or float('nan'):.4f} | {yn(Sv['T6']['pass']['scorecard'])} | {yn(Sv['T6']['pass']['gbm'])} |")
    return ["| # | Target | Result | Scorecard | GBM |", "|---|---|---|---|---|", *r]


def calib_block(Sv, Tv_prefix):
    k_rows = [{"model": k, "as_fitted_overall_o_over_e": Sv["calibration_as_fitted"][k]["overall_o_over_e"],
               "as_fitted_deciles_within_20pct": Sv["calibration_as_fitted"][k]["deciles_within_20pct"],
               **Sv["hl"][k], **Sv["brier"][k]} for k in ("scorecard", "gbm")]
    out_l = [pd.DataFrame(k_rows).to_markdown(index=False, floatfmt=".4f"), ""]
    for k in ("scorecard", "gbm"):
        out_l += [f"Deciles, {k}, recalibrated:", "", files[f"{Tv_prefix}/calibration_{k}_recalibrated.csv"].to_markdown(index=False, floatfmt=".4f"), ""]
    return out_l


fmt = {"index": False, "floatfmt": ".4f"}
P0, SS = S["primary"], S["sensitivity"]
title = {"val": "DRY RUN on 2014 validation (not a result)", "test": "Out-of-time test, 2015"}[args.split]
title += " — POST HOC read" if args.post_hoc else ""
L = [f"# Validation results: {title}", "",
     f"Generated by `scripts/test_read.py --split {args.split}`. Loans in scope {len(ev):,}; labelled {P0['n']:,}; "
     f"observed default rate {P0['observed_dr']:.4f}. Seeds fixed; every number below is in `summary.json`.", "",
     "## Pre-registered targets (primary label)", "", *targets(P0, S["T5"]), "",
     "## Discrimination", "", files["primary/discrimination.csv"].to_markdown(**fmt),
     f"\nLC sub_grade values not in A1–G5 (skipped for the benchmark): {P0['T3']['sub_grade_unknown']}.", "",
     "## Calibration (no targets beyond T4)", "",
     "Hosmer–Lemeshow uses χ² with 10 df on this independent sample and rejects almost any deviation at this size; "
     "Brier skill is against the evaluated sample's own default rate (amendment A3).", "",
     *calib_block(P0, "primary"),
     "By LendingClub grade (recalibrated PD):", "", files["primary/by_grade.csv"].to_markdown(**fmt), "",
     "## Stability (PSI on train-decile bins; Lewis 1994 bands, not a regulatory threshold)", "",
     score_psi.to_markdown(**fmt), "", "Features with PSI ≥ 0.1 against either base:", "",
     (psi[(psi.psi >= 0.1) & ~psi.what.str.startswith("score:")].sort_values("psi", ascending=False).to_markdown(**fmt)
      if ((psi.psi >= 0.1) & ~psi.what.str.startswith("score:")).any() else "none"), "",
     "All PSI values: `psi.csv`.", "",
     "## Segments (§11)", "", files["primary/segments.csv"].to_markdown(**fmt), "",
     "## Sensitivity view: Late (31–120 days) counted as bad (§2; reported, no target)", "",
     f"Labelled {SS['n']:,}, bads {SS['n_bad']:,}, default rate {SS['observed_dr']:.4f}. Every metric is recomputed; "
     "tables in `sensitivity/`.", "", *targets(SS), "", *calib_block(SS, "sensitivity"),
     "## ECL illustration (§12; simplified, not IFRS 9 staging, not Basel IRB)", "",
     f"From 2013 train defaulters: 12-month share s = {cal['s_dpd90']:.4f} (90 dpd, +4) and {cal['s_first_miss']:.4f} "
     f"(first missed payment, +1, sensitivity); CCF {cal['ccf']:.4f}; pooled LGD {cal['lgd']:.4f} "
     f"({cal['n_lgd']:,} charged-off loans). ECL uses the recalibrated PD on all {len(ev):,} loans in scope.", ""]
for k in P_all:
    t = ecl_tables[k]
    L += [f"### {k}", "", t[t.breakdown.isin(["portfolio", "purpose", "fico_band"])].to_markdown(**fmt), "",
          f"Full breakdown (all segments and PD deciles): `ecl_{k}.csv`.", ""]
files["report.md"] = "\n".join(L)
files["summary.json"] = json.dumps(S, indent=1, default=float)

# ---- 6. write once: temp folder, then rename into place ----
tmp = out.with_name(out.name + ".partial")
shutil.rmtree(tmp, ignore_errors=True)
for name, obj in files.items():
    path = tmp / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(obj, pd.DataFrame):
        obj.to_csv(path, index=False)
    else:
        path.write_text(obj, encoding="utf-8")
shutil.rmtree(out, ignore_errors=True)
tmp.rename(out)
print(json.dumps({"primary": {t: P0[t] for t in ("T1", "T2", "T3", "T4", "T6")}, "T5": S["T5"]}, indent=1, default=float))
