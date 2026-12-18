"""Validation suite, preregistration §9-§11: discrimination, calibration, stability, benchmarking, segments."""
import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2
from sklearn.metrics import roc_auc_score, roc_curve

PSI_FLOOR = 1e-4
BOOT_N, BOOT_SEED = 1000, 42


def auc(y, p) -> float:
    return float(roc_auc_score(y, p))


def ks(y, p) -> float:
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def discrimination(y, p) -> dict:
    a = auc(y, p)
    return {"auc": a, "gini": 2 * a - 1, "ks": ks(y, p)}


def paired_bootstrap_auc_diff(y, p_a, p_b, n: int = BOOT_N, seed: int = BOOT_SEED) -> dict:
    """AUC(p_a) - AUC(p_b), with a paired percentile bootstrap 95% CI (same resampled loans for both)."""
    y, p_a, p_b = map(np.asarray, (y, p_a, p_b))
    rng = np.random.default_rng(seed)
    diffs = np.empty(n)
    for i in range(n):
        idx = rng.integers(0, len(y), len(y))
        diffs[i] = roc_auc_score(y[idx], p_a[idx]) - roc_auc_score(y[idx], p_b[idx])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"diff": auc(y, p_a) - auc(y, p_b), "ci_lo": float(lo), "ci_hi": float(hi)}


SUB_GRADES = [g + str(i) for g in "ABCDEFG" for i in range(1, 6)]


def sub_grade_rank(sub_grade: pd.Series) -> np.ndarray:
    """A1 = 1 ... G5 = 35 (§9 T3). Unknown or missing values are NaN; the benchmark AUC skips them and counts them."""
    return sub_grade.map({s: i + 1 for i, s in enumerate(SUB_GRADES)}).to_numpy(float)


def calibration_deciles(y, p, groups: int = 10) -> pd.DataFrame:
    """Buckets by predicted PD (equal counts): observed vs expected, O/E and a two-sided binomial test per bucket."""
    df = pd.DataFrame({"y": np.asarray(y, int), "p": np.asarray(p, float)})
    df["bucket"] = pd.qcut(df.p.rank(method="first"), groups, labels=False) + 1
    t = df.groupby("bucket").agg(n=("y", "size"), defaults=("y", "sum"), mean_pd=("p", "mean")).reset_index()
    t["observed_dr"] = t.defaults / t.n
    t["o_over_e"] = t.observed_dr / t.mean_pd
    t["binom_p"] = [binomtest(int(k), int(n), float(q)).pvalue for k, n, q in zip(t.defaults, t.n, t.mean_pd)]
    return t


def t4(table: pd.DataFrame, y, p) -> dict:
    """T4: |O/E - 1| <= 0.20 in >= 8 of 10 deciles, and overall O/E within [0.90, 1.10]."""
    ok = int((np.abs(table.o_over_e - 1) <= 0.20).sum())
    overall = float(np.mean(y) / np.mean(p))
    return {"deciles_within_20pct": ok, "overall_o_over_e": overall,
            "pass": bool(ok >= 8 and 0.90 <= overall <= 1.10)}


def hosmer_lemeshow(y, p, groups: int = 10, df: int | None = None) -> dict:
    """HL statistic. On an independent (out-of-time) sample the reference is chi-squared with `groups` df
    (Hosmer & Lemeshow, external validation); on the development sample it is groups - 2 (amendment A3)."""
    t = calibration_deciles(y, p, groups)
    e = t.n * t.mean_pd
    stat = float((((t.defaults - e) ** 2) / (e * (1 - t.mean_pd))).sum())
    df = groups if df is None else df
    return {"hl_stat": stat, "hl_df": df, "hl_p": float(chi2.sf(stat, df))}


def brier(y, p) -> dict:
    """Brier score and skill against the base-rate forecast (the evaluated sample's own default rate)."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    bs = float(np.mean((p - y) ** 2))
    ref = float(np.mean((y.mean() - y) ** 2))
    return {"brier": bs, "brier_ref": ref, "bss": 1 - bs / ref}


def psi_from_bins(expected_idx, actual_idx, n_bins: int | None = None) -> float:
    """PSI between two samples already mapped to bin indices; shares floored at 0.0001 (§10)."""
    n_bins = n_bins or int(max(np.max(expected_idx), np.max(actual_idx))) + 1
    e = np.bincount(expected_idx, minlength=n_bins) / len(expected_idx)
    a = np.bincount(actual_idx, minlength=n_bins) / len(actual_idx)
    e, a = np.maximum(e, PSI_FLOOR), np.maximum(a, PSI_FLOOR)
    return float(np.sum((a - e) * np.log(a / e)))


def decile_edges(base) -> np.ndarray:
    return np.unique(np.quantile(np.asarray(base, float)[~np.isnan(np.asarray(base, float))], np.linspace(0, 1, 11)[1:-1]))


def numeric_bins(x, edges) -> np.ndarray:
    """Deciles of the base sample, plus a final bin for missing values."""
    x = np.asarray(x, float)
    return np.where(np.isnan(x), len(edges) + 1, np.searchsorted(edges, x, side="left"))


def psi_numeric(base, other, edges=None) -> float:
    """PSI on decile bins plus a missing bin. `edges` defaults to the base sample's deciles; §10 passes train deciles."""
    edges = decile_edges(base) if edges is None else edges
    return psi_from_bins(numeric_bins(base, edges), numeric_bins(other, edges), len(edges) + 2)


def psi_categorical(base: pd.Series, other: pd.Series, levels=None) -> float:
    """PSI over category levels (default: the base sample's; §10 passes train's); unseen levels share one bucket."""
    levels = {v: i for i, v in enumerate(sorted(base.astype(str).unique() if levels is None else levels))}
    code = lambda s: s.astype(str).map(levels).fillna(len(levels)).astype(int).to_numpy()  # noqa: E731
    return psi_from_bins(code(base), code(other), len(levels) + 1)


def band(psi: float) -> str:
    """Lewis (1994) rule of thumb, not a regulatory threshold (§10)."""
    return "stable" if psi < 0.1 else "monitor" if psi <= 0.25 else "significant shift"


# §11 segments, fixed before the test read
FICO_BANDS = [(-np.inf, 680, "<680"), (680, 700, "680-699"), (700, 720, "700-719"), (720, 750, "720-749"), (750, np.inf, ">=750")]
AMOUNT_BANDS = [(-np.inf, 10_000, "<10k"), (10_000, 20_000, "10-20k"), (20_000, np.inf, ">=20k")]


def _band(x, bands):
    out = pd.Series(pd.NA, index=x.index, dtype=object)
    for lo, hi, name in bands:
        out[(x >= lo) & (x < hi)] = name
    return out


def segments(df: pd.DataFrame, train_purpose_top5) -> dict[str, pd.Series]:
    ho = df.home_ownership.where(df.home_ownership.isin(["RENT", "MORTGAGE", "OWN"]), "other")
    return {
        "purpose": df.purpose.where(df.purpose.isin(train_purpose_top5), "other"),
        "home_ownership": ho,
        "fico_band": _band(df.fico_range_low, FICO_BANDS),
        "issue_quarter": df.issue_m.dt.year.astype(str) + "Q" + df.issue_m.dt.quarter.astype(str),
        "loan_amount_band": _band(df.loan_amnt, AMOUNT_BANDS),
        "verification_status": df.verification_status,
    }


def segment_table(df: pd.DataFrame, y, preds: dict, train_purpose_top5, min_bads: int = 500) -> pd.DataFrame:
    """AUC per model within every §11 segment level; T6 applies where the level has >= 500 bads."""
    y = pd.Series(np.asarray(y, int), index=df.index)
    rows = []
    for seg, lev in segments(df, train_purpose_top5).items():
        for level in sorted(lev.dropna().unique()):
            m = (lev == level).to_numpy()
            row = {"segment": seg, "level": level, "n": int(m.sum()), "bads": int(y[m].sum()),
                   "observed_dr": float(y[m].mean())}
            for name, p in preds.items():
                row[f"auc_{name}"] = auc(y[m], np.asarray(p)[m]) if 0 < row["bads"] < row["n"] else np.nan
            row["t6_applies"] = row["bads"] >= min_bads
            rows.append(row)
    return pd.DataFrame(rows)


def evaluate(y, P: dict, P_raw: dict, sub_grade: pd.Series, grade: pd.Series, seg_df: pd.DataFrame, top5,
             boot: int = BOOT_N) -> tuple[dict, dict]:
    """Every label-dependent §9/§11 output for one label definition (primary or §2 sensitivity view).

    y: 0/1 labels of the evaluated loans; P / P_raw: recalibrated / as-fitted PD per model, aligned with y;
    sub_grade, grade, seg_df: the same loans' benchmark and segment columns. Returns (summary, tables).
    """
    y = np.asarray(y, int)
    S, T = {}, {}
    rank = sub_grade_rank(sub_grade.reset_index(drop=True))
    ok = ~np.isnan(rank)
    disc = pd.DataFrame([{"model": k, **discrimination(y, p)} for k, p in P.items()]
                        + [{"model": "LC sub_grade", **discrimination(y[ok], rank[ok])}])
    T["discrimination"] = disc
    A = dict(zip(disc.model, disc.auc))
    sg = A["LC sub_grade"]
    S["n"], S["n_bad"], S["observed_dr"] = int(len(y)), int(y.sum()), float(y.mean())
    S["T1"] = {"scorecard_auc": A["scorecard"], "gbm_auc": A["gbm"], "floors": dict(T1_FLOORS),
               "pass": {k: A[k] >= T1_FLOORS[k] for k in P}}
    S["T2"] = paired_bootstrap_auc_diff(y, P["gbm"], P["scorecard"], n=boot)
    S["T2"]["pass"] = S["T2"]["diff"] >= 0
    S["T3"] = {"sub_grade_auc": sg, "sub_grade_unknown": int((~ok).sum()),
               "pass": {k: A[k] >= sg - 0.02 for k in P}}
    S["T4"], S["calibration_as_fitted"], S["hl"], S["brier"] = {}, {}, {}, {}
    for k in P:
        for kind, p in (("recalibrated", P[k]), ("as_fitted", P_raw[k])):
            T[f"calibration_{k}_{kind}"] = calibration_deciles(y, p)
        S["T4"][k] = t4(T[f"calibration_{k}_recalibrated"], y, P[k])
        S["calibration_as_fitted"][k] = t4(T[f"calibration_{k}_as_fitted"], y, P_raw[k])
        S["hl"][k] = hosmer_lemeshow(y, P[k])
        S["brier"][k] = brier(y, P[k])
    T["by_grade"] = (pd.DataFrame({"grade": grade.to_numpy(), "y": y, **{f"pd_{k}": p for k, p in P.items()}})
                     .groupby("grade").agg(n=("y", "size"), observed_dr=("y", "mean"),
                                           **{f"mean_pd_{k}": (f"pd_{k}", "mean") for k in P}).reset_index())
    seg = segment_table(seg_df.reset_index(drop=True), y, P, top5)
    T["segments"] = seg
    applies = seg[seg.t6_applies]
    S["T6"] = {"levels_tested": int(len(applies)),
               "pass": {k: bool(len(applies) > 0 and (applies[f"auc_{k}"] >= 0.60).all()) for k in P},
               "min_auc": {k: float(applies[f"auc_{k}"].min()) if len(applies) else None for k in P}}
    return S, T


T1_FLOORS = {"scorecard": 0.66, "gbm": 0.67}
