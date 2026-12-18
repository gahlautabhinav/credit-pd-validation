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
    """A1 = 1 ... G5 = 35 (§9 T3)."""
    r = sub_grade.map({s: i + 1 for i, s in enumerate(SUB_GRADES)})
    if r.isna().any():
        raise ValueError(f"unknown sub_grade values: {sorted(sub_grade[r.isna()].unique())}")
    return r.to_numpy(float)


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


def hosmer_lemeshow(y, p, groups: int = 10) -> dict:
    t = calibration_deciles(y, p, groups)
    e = t.n * t.mean_pd
    stat = float((((t.defaults - e) ** 2) / (e * (1 - t.mean_pd))).sum())
    return {"hl_stat": stat, "hl_p": float(chi2.sf(stat, groups - 2))}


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


def psi_numeric(base, other) -> float:
    edges = decile_edges(base)
    return psi_from_bins(numeric_bins(base, edges), numeric_bins(other, edges), len(edges) + 2)


def psi_categorical(base: pd.Series, other: pd.Series) -> float:
    levels = {v: i for i, v in enumerate(sorted(base.astype(str).unique()))}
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
