"""ECL illustration and stress, preregistration §12. Simplified: not IFRS 9 staging, not Basel IRB.

Calibration inputs (12-month share s, CCF, LGD) come from TRAIN defaulters only and are the only code that reads
the post-origination fields (funded_amnt, total_rec_prncp, recoveries, collection_recovery_fee, last_pymnt_d).
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

DPD90_OFFSET, FIRST_MISS_OFFSET = 4, 1     # default month = months(issue -> last payment) + offset (§12)
STRESS_QUANTILE = 0.96                      # 1-in-25-year systematic draw
PD_SHOCK, LGD_SHOCK = 1.5, 0.10


def default_month(issue_m: pd.Series, last_pymnt: pd.Series, offset: int) -> pd.Series:
    """Months from issue to the default event; a defaulter with no payment defaults in month `offset`."""
    months = (last_pymnt.dt.year - issue_m.dt.year) * 12 + (last_pymnt.dt.month - issue_m.dt.month)
    return (months + offset).fillna(offset)


def calibrate(train: pd.DataFrame) -> dict:
    """s (12-month share of lifetime defaults), CCF and pooled LGD from train defaulters (§12)."""
    d = train[train.bad == 1]
    s = {off: float((default_month(d.issue_m, d.last_pymnt_d__month, off) <= 12).mean())
         for off in (DPD90_OFFSET, FIRST_MISS_OFFSET)}
    co = train[train.loan_status == "Charged Off"]
    ead = co.funded_amnt - co.total_rec_prncp
    ccf = float((ead / co.funded_amnt).mean())
    ok = ead > 0  # a charge-off with no principal outstanding carries no loss weight
    lgd_i = (1 - (co.recoveries - co.collection_recovery_fee)[ok] / ead[ok]).clip(0, 1)
    lgd = float((lgd_i * ead[ok]).sum() / ead[ok].sum())
    return {"s_dpd90": s[DPD90_OFFSET], "s_first_miss": s[FIRST_MISS_OFFSET], "ccf": ccf, "lgd": lgd,
            "n_defaulters": int(len(d)), "n_charged_off": int(len(co)), "n_lgd": int(ok.sum())}


def basel_other_retail_r(pd12) -> np.ndarray:
    """BCBS Basel Framework CRE31.16: R = 0.03 w + 0.16 (1 - w), w = (1 - e^(-35 PD)) / (1 - e^(-35))."""
    w = (1 - np.exp(-35 * np.asarray(pd12))) / (1 - np.exp(-35))
    return 0.03 * w + 0.16 * (1 - w)


def vasicek(pd12, q: float = STRESS_QUANTILE) -> np.ndarray:
    pd12 = np.clip(np.asarray(pd12, float), 1e-12, 1 - 1e-12)
    r = basel_other_retail_r(pd12)
    return norm.cdf((norm.ppf(pd12) + np.sqrt(r) * norm.ppf(q)) / np.sqrt(1 - r))


def ecl_frame(pd_lifetime, funded_amnt, cal: dict) -> pd.DataFrame:
    """Per-loan ECL under baseline and the three §12 scenarios."""
    pd12 = cal["s_dpd90"] * np.asarray(pd_lifetime, float)
    ead = cal["ccf"] * np.asarray(funded_amnt, float)
    lgd = cal["lgd"]
    return pd.DataFrame({
        "pd12": pd12, "ead": ead,
        "baseline": pd12 * lgd * ead,
        "vasicek_1in25": vasicek(pd12) * lgd * ead,
        "pd_x1.5": np.minimum(pd12 * PD_SHOCK, 1) * lgd * ead,
        "lgd_+10pp": pd12 * min(lgd + LGD_SHOCK, 1) * ead,
    })


SCENARIOS = ["baseline", "vasicek_1in25", "pd_x1.5", "lgd_+10pp"]


def summarise(e: pd.DataFrame, by: pd.Series | None = None) -> pd.DataFrame:
    g = e.groupby(by.to_numpy()) if by is not None else e.groupby(np.full(len(e), "all"))
    t = g[["ead"] + SCENARIOS].sum()
    t.insert(0, "n", g.size())
    for s in SCENARIOS[1:]:
        t[f"{s}_uplift_pct"] = 100 * (t[s] / t["baseline"] - 1)
    t["baseline_ecl_rate_pct"] = 100 * t["baseline"] / t["ead"]
    return t.reset_index(names="group")
