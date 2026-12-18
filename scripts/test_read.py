"""The single out-of-time read (preregistration §13), and its dry run on validation.

    .venv/Scripts/python scripts/test_read.py --split val                      # dry run, no log line
    .venv/Scripts/python scripts/test_read.py --split test --purpose "..."    # THE read; logged

For --split test it refuses a dirty git tree (the log line must name the commit that produced the results) and
refuses a second read unless --post-hoc is given (that read is then labelled post hoc everywhere).
Writes results/<test|dryrun_val>/{report.md, summary.json, *.csv}.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from credit_pd import ecl, gbm, scorecard as sc, validation as v  # noqa: E402
from credit_pd.data import CATEGORICAL, FEATURES, TEST_LOG, feature_matrix, load_split  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--split", choices=["val", "test"], required=True)
ap.add_argument("--purpose", default="")
ap.add_argument("--post-hoc", action="store_true")
args = ap.parse_args()

reads = [l for l in TEST_LOG.read_text().splitlines() if l and not l.startswith("#")]
if args.split == "test":
    if subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip():
        sys.exit("refusing the test read: commit everything first, so the log names the code that ran")
    if reads and not args.post_hoc:
        sys.exit(f"the pre-registered test read already happened ({reads[0]}); a further read needs --post-hoc")
    if not args.purpose:
        sys.exit("--purpose is required for the test read")
    purpose = ("POST HOC: " if args.post_hoc else "") + args.purpose
    ev = load_split("test", purpose=purpose)
    out = ROOT / "results" / ("test_post_hoc" if args.post_hoc else "test")
else:
    ev = load_split("val")
    out = ROOT / "results" / "dryrun_val"
out.mkdir(parents=True, exist_ok=True)

train, val = load_split("train"), load_split("val")
card = sc.load(ROOT / "models/scorecard.json")
booster, meta = gbm.load(ROOT / "models/gbm.txt", ROOT / "models/gbm.json")


def predict(df, recal=True):
    X = feature_matrix(df)
    return {"scorecard": sc.predict_pd(card, X, recal), "gbm": gbm.predict_pd(booster, meta, X, recal)}


P_all, P_all_raw = predict(ev), predict(ev, False)
lab = ev.bad.notna().to_numpy()
y = ev.bad[lab].astype(int).to_numpy()
P = {k: p[lab] for k, p in P_all.items()}
P_raw = {k: p[lab] for k, p in P_all_raw.items()}
grade_rank = v.sub_grade_rank(ev.sub_grade[lab])
S = {}  # summary.json

# T1, T3: discrimination and the LendingClub-grade benchmark
disc = pd.DataFrame([{"model": k, **v.discrimination(y, p)} for k, p in P.items()]
                    + [{"model": "LC sub_grade", **v.discrimination(y, grade_rank)}])
sg_auc = float(disc.loc[disc.model == "LC sub_grade", "auc"].iloc[0])
A = dict(zip(disc.model, disc.auc))
S["T1"] = {"scorecard_auc": A["scorecard"], "gbm_auc": A["gbm"], "floors": {"scorecard": 0.66, "gbm": 0.67},
           "pass": {"scorecard": A["scorecard"] >= 0.66, "gbm": A["gbm"] >= 0.67}}
S["T3"] = {"sub_grade_auc": sg_auc, "pass": {k: A[k] >= sg_auc - 0.02 for k in P}}

# T2: GBM vs scorecard, paired bootstrap
S["T2"] = v.paired_bootstrap_auc_diff(y, P["gbm"], P["scorecard"])
S["T2"]["pass"] = S["T2"]["diff"] >= 0

# T4 and the rest of calibration
cal_tables, S["T4"], S["calibration_as_fitted"], S["hl"], S["brier"] = {}, {}, {}, {}, {}
for k in P:
    for kind, p in (("recalibrated", P[k]), ("as_fitted", P_raw[k])):
        t = v.calibration_deciles(y, p)
        cal_tables[(k, kind)] = t
        t.to_csv(out / f"calibration_{k}_{kind}.csv", index=False)
    S["T4"][k] = v.t4(cal_tables[(k, "recalibrated")], y, P[k])
    S["calibration_as_fitted"][k] = v.t4(cal_tables[(k, "as_fitted")], y, P_raw[k])
    S["hl"][k] = v.hosmer_lemeshow(y, P[k])
    S["brier"][k] = v.brier(y, P[k])
by_grade = (pd.DataFrame({"grade": ev.grade[lab].to_numpy(), "y": y, **{f"pd_{k}": p for k, p in P.items()}})
            .groupby("grade").agg(n=("y", "size"), observed_dr=("y", "mean"),
                                  **{f"mean_pd_{k}": (f"pd_{k}", "mean") for k in P}).reset_index())

# T5: stability (PSI) against train and against validation
psi_rows = []
for base_name, base in (("train", train), ("val", val)):
    Pb = predict(base, False)
    for k in P:
        psi_rows.append({"what": f"score:{k}", "base": base_name,
                         "psi": v.psi_numeric(Pb[k], P_all_raw[k])})
    for c in card["features"]:
        spec = card["bins"][c]
        psi_rows.append({"what": f"scorecard_feature:{c}", "base": base_name,
                         "psi": v.psi_from_bins(sc.bin_index(spec, base[c]), sc.bin_index(spec, ev[c]), len(spec["bins"]))})
    for c in FEATURES:
        f = v.psi_categorical if c in CATEGORICAL else v.psi_numeric
        psi_rows.append({"what": f"gbm_feature:{c}", "base": base_name, "psi": f(base[c], ev[c])})
psi = pd.DataFrame(psi_rows)
psi["band"] = psi.psi.map(v.band)
psi.to_csv(out / "psi.csv", index=False)
score_psi = psi[psi.what.str.startswith("score:")]
S["T5"] = {r.what.split(":")[1] + "_vs_" + r.base: r.psi for r in score_psi.itertuples()}
S["T5"]["pass"] = {k: S["T5"][f"{k}_vs_train"] < 0.25 for k in P}

# T6: segments
top5 = train.purpose[train.bad.notna()].value_counts().index[:5].tolist()
seg = v.segment_table(ev[lab].reset_index(drop=True), y, P, top5)
seg.to_csv(out / "segments.csv", index=False)
applies = seg[seg.t6_applies]
S["T6"] = {"levels_tested": int(len(applies)),
           "pass": {k: bool((applies[f"auc_{k}"] >= 0.60).all()) for k in P},
           "min_auc": {k: float(applies[f"auc_{k}"].min()) for k in P}}

# Sensitivity view (§2): Late (31-120) counted as bad; T1, T3, T4 reported, no target
sm = ev.bad_sens.notna().to_numpy()
ys = ev.bad_sens[sm].astype(int).to_numpy()
Ps = {k: p[sm] for k, p in P_all.items()}
sg_s = v.auc(ys, v.sub_grade_rank(ev.sub_grade[sm]))
S["sensitivity"] = {"n": int(sm.sum()), "n_bad": int(ys.sum()), "sub_grade_auc": sg_s,
                    **{k: {"auc": v.auc(ys, p), "T1_pass": v.auc(ys, p) >= S["T1"]["floors"][k],
                           "T3_pass": v.auc(ys, p) >= sg_s - 0.02,
                           "T4": v.t4(v.calibration_deciles(ys, p), ys, p)} for k, p in Ps.items()}}

# ECL illustration (§12), on every in-scope loan of the evaluated split
cal = ecl.calibrate(train)
S["ecl_calibration"] = cal
segs_all = v.segments(ev, top5)
ecl_tables = {}
for k, p in P_all.items():
    e = ecl.ecl_frame(p, ev.funded_amnt, cal)
    parts = [ecl.summarise(e).assign(breakdown="portfolio")]
    for name, lev in segs_all.items():
        parts.append(ecl.summarise(e, lev.fillna("n/a")).assign(breakdown=name))
    dec = pd.Series(pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False) + 1)
    parts.append(ecl.summarise(e, dec).assign(breakdown="pd_decile"))
    ecl_tables[k] = pd.concat(parts, ignore_index=True)
    ecl_tables[k].to_csv(out / f"ecl_{k}.csv", index=False)
    port = ecl_tables[k].iloc[0]
    S.setdefault("ecl", {})[k] = {c: float(port[c]) for c in port.index if c not in ("group", "breakdown")}

S["meta"] = {"split": args.split, "n_in_scope": int(len(ev)), "n_labelled": int(lab.sum()),
             "observed_dr": float(y.mean()), "purpose": args.purpose if args.split == "test" else "dry run",
             "post_hoc": bool(args.post_hoc)}
(out / "summary.json").write_text(json.dumps(S, indent=1, default=float))


# ---- report ----
def yn(b):
    return "PASS" if b else "MISS"


fmt = {"index": False, "floatfmt": ".4f"}
title = {"val": "DRY RUN on 2014 validation (not a result)", "test": "Out-of-time test, 2015"}[args.split]
if args.post_hoc:
    title += " — POST HOC read"
L = [f"# Validation results: {title}", "",
     f"Generated by `scripts/test_read.py --split {args.split}`. Loans in scope {len(ev):,}; labelled {lab.sum():,}; "
     f"observed default rate {y.mean():.4f}.", "",
     "## Pre-registered targets", "",
     "| # | Target | Result | Scorecard | GBM |", "|---|---|---|---|---|",
     f"| T1 | AUC ≥ 0.66 / ≥ 0.67 | {A['scorecard']:.4f} / {A['gbm']:.4f} | {yn(S['T1']['pass']['scorecard'])} | {yn(S['T1']['pass']['gbm'])} |",
     f"| T2 | GBM − scorecard AUC ≥ 0 | {S['T2']['diff']:+.4f} (95% CI {S['T2']['ci_lo']:+.4f} to {S['T2']['ci_hi']:+.4f}) | {yn(S['T2']['pass'])} | |",
     f"| T3 | AUC ≥ sub_grade AUC − 0.02 (sub_grade {sg_auc:.4f}) | {A['scorecard']:.4f} / {A['gbm']:.4f} | {yn(S['T3']['pass']['scorecard'])} | {yn(S['T3']['pass']['gbm'])} |",
     f"| T4 | ≥ 8/10 deciles within 20%, overall O/E 0.90-1.10 (recalibrated) | "
     f"{S['T4']['scorecard']['deciles_within_20pct']}/10, {S['T4']['scorecard']['overall_o_over_e']:.3f} · "
     f"{S['T4']['gbm']['deciles_within_20pct']}/10, {S['T4']['gbm']['overall_o_over_e']:.3f} | {yn(S['T4']['scorecard']['pass'])} | {yn(S['T4']['gbm']['pass'])} |",
     f"| T5 | score PSI vs train < 0.25 | {S['T5']['scorecard_vs_train']:.4f} / {S['T5']['gbm_vs_train']:.4f} | {yn(S['T5']['pass']['scorecard'])} | {yn(S['T5']['pass']['gbm'])} |",
     f"| T6 | AUC ≥ 0.60 in every segment with ≥ 500 bads ({S['T6']['levels_tested']} levels) | min {S['T6']['min_auc']['scorecard']:.4f} / {S['T6']['min_auc']['gbm']:.4f} | {yn(S['T6']['pass']['scorecard'])} | {yn(S['T6']['pass']['gbm'])} |",
     "", "## Discrimination", "", disc.to_markdown(**fmt), "",
     "## Calibration (no targets beyond T4)", "",
     pd.DataFrame([{"model": k, "as_fitted_overall_o_over_e": S["calibration_as_fitted"][k]["overall_o_over_e"],
                    "as_fitted_deciles_within_20pct": S["calibration_as_fitted"][k]["deciles_within_20pct"],
                    **S["hl"][k], **S["brier"][k]} for k in P]).to_markdown(**fmt), "",
     "Hosmer–Lemeshow rejects almost any deviation at this sample size; it is reported, not targeted.", ""]
for k in P:
    L += [f"### Deciles, {k}, recalibrated", "", cal_tables[(k, "recalibrated")].to_markdown(**fmt), ""]
L += ["### By LendingClub grade (recalibrated PD)", "", by_grade.to_markdown(**fmt), "",
      "## Stability (PSI; bands are the Lewis 1994 rule of thumb, not a regulatory threshold)", "",
      score_psi.to_markdown(**fmt), "",
      "Features with PSI ≥ 0.1 against either base:", "",
      psi[(psi.psi >= 0.1) & ~psi.what.str.startswith("score:")].sort_values("psi", ascending=False).to_markdown(**fmt)
      if ((psi.psi >= 0.1) & ~psi.what.str.startswith("score:")).any() else "none", "",
      "All PSI values: `psi.csv`.", "",
      "## Segments (§11)", "", seg.to_markdown(**fmt), "",
      "## Sensitivity view: Late (31-120 days) counted as bad (no target)", "",
      pd.DataFrame([{"model": k, "auc": S["sensitivity"][k]["auc"], "T1": yn(S["sensitivity"][k]["T1_pass"]),
                     "T3": yn(S["sensitivity"][k]["T3_pass"]),
                     "T4_deciles": S["sensitivity"][k]["T4"]["deciles_within_20pct"],
                     "T4_overall_o_over_e": S["sensitivity"][k]["T4"]["overall_o_over_e"],
                     "T4": yn(S["sensitivity"][k]["T4"]["pass"])} for k in P]).to_markdown(**fmt),
      f"\n\nn {S['sensitivity']['n']:,}, bads {S['sensitivity']['n_bad']:,}, sub_grade AUC {sg_s:.4f}.", "",
      "## ECL illustration (§12; simplified, not IFRS 9 staging, not Basel IRB)", "",
      f"From 2013 train defaulters: 12-month share s = {cal['s_dpd90']:.4f} (90 dpd, +4) and {cal['s_first_miss']:.4f} "
      f"(first missed payment, +1, sensitivity); CCF {cal['ccf']:.4f}; pooled LGD {cal['lgd']:.4f} "
      f"({cal['n_lgd']:,} charged-off loans). ECL uses the recalibrated PD.", ""]
for k in P:
    t = ecl_tables[k]
    L += [f"### {k}", "", t[t.breakdown.isin(["portfolio", "purpose", "fico_band"])].to_markdown(**fmt), "",
          f"Full breakdown (all segments and PD deciles): `ecl_{k}.csv`.", ""]
(out / "report.md").write_text("\n".join(L), encoding="utf-8")
print(json.dumps({k: S[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6")}, indent=1, default=float))
