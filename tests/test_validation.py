import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from credit_pd import ecl
from credit_pd import validation as v


def test_ks_and_gini_on_perfect_and_random():
    y = np.array([0, 0, 1, 1])
    assert v.discrimination(y, [0.1, 0.2, 0.8, 0.9]) == {"auc": 1.0, "gini": 1.0, "ks": 1.0}
    rng = np.random.default_rng(0)
    yr = rng.integers(0, 2, 50_000)
    assert abs(v.auc(yr, rng.uniform(size=yr.size)) - 0.5) < 0.01


def test_paired_bootstrap_reproducible_and_brackets():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 4000)
    a = y + rng.normal(0, 1.0, y.size)
    b = y + rng.normal(0, 1.5, y.size)
    r1, r2 = v.paired_bootstrap_auc_diff(y, a, b, n=200), v.paired_bootstrap_auc_diff(y, a, b, n=200)
    assert r1 == r2 and r1["ci_lo"] < r1["diff"] < r1["ci_hi"] and r1["diff"] > 0


def test_sub_grade_rank():
    assert v.sub_grade_rank(pd.Series(["A1", "A5", "B1", "G5"])).tolist() == [1, 5, 6, 35]
    assert np.isnan(v.sub_grade_rank(pd.Series(["H1", None]))).all()   # skipped by the benchmark, counted


def test_calibration_and_t4():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.02, 0.4, 200_000)
    y = (rng.uniform(size=p.size) < p).astype(int)
    t = v.calibration_deciles(y, p)
    assert len(t) == 10 and t.n.sum() == p.size and (t.n.max() - t.n.min()) <= 1
    assert v.t4(t, y, p)["pass"]
    assert not v.t4(v.calibration_deciles(y, p * 1.5), y, p * 1.5)["pass"]   # 50% too high everywhere
    assert v.hosmer_lemeshow(y, p)["hl_p"] > 0.001


def test_brier_skill():
    y = np.array([0, 0, 0, 1])
    assert v.brier(y, np.full(4, 0.25))["bss"] == pytest.approx(0)
    assert v.brier(y, y.astype(float))["bss"] == pytest.approx(1)


def test_psi():
    rng = np.random.default_rng(3)
    a = rng.normal(size=100_000)
    assert v.psi_numeric(a, a) == pytest.approx(0)
    assert v.psi_numeric(a, rng.normal(size=100_000)) < 0.01
    assert v.psi_numeric(a, rng.normal(1, 1, 100_000)) > 0.25
    # hand-checked: shares (.5,.5) -> (.6,.4): .1*ln(1.2) + .1*ln(1.25)
    assert v.psi_from_bins(np.array([0] * 5 + [1] * 5), np.array([0] * 6 + [1] * 4)) == pytest.approx(
        0.1 * math.log(1.2) + 0.1 * math.log(1.25))
    # empty bin floored at 0.0001, not infinite
    assert np.isfinite(v.psi_from_bins(np.array([0, 1]), np.array([0, 0]), 2))
    base = pd.Series(["A", "B"] * 50)
    assert v.psi_categorical(base, base) == pytest.approx(0)
    assert v.psi_categorical(base, pd.Series(["C"] * 100)) > 1      # unseen level gets its own bucket
    with_nan = np.r_[a[:1000], [np.nan] * 100]
    assert v.psi_numeric(with_nan, a[:1000]) > 0                     # missing share is a bin


def test_bands():
    assert [v.band(x) for x in (0.05, 0.1, 0.25, 0.26)] == ["stable", "monitor", "monitor", "significant shift"]


def test_segments_definitions():
    df = pd.DataFrame({
        "purpose": ["debt_consolidation", "wedding"], "home_ownership": ["ANY", "OWN"],
        "fico_range_low": [679.0, 680.0], "issue_m": pd.to_datetime(["2015-03-01", "2015-04-01"]),
        "loan_amnt": [9999.0, 20000.0], "verification_status": ["Verified", "Not Verified"]})
    s = v.segments(df, ["debt_consolidation"])
    assert s["purpose"].tolist() == ["debt_consolidation", "other"]
    assert s["home_ownership"].tolist() == ["other", "OWN"]
    assert s["fico_band"].tolist() == ["<680", "680-699"]
    assert s["issue_quarter"].tolist() == ["2015Q1", "2015Q2"]
    assert s["loan_amount_band"].tolist() == ["<10k", ">=20k"]


def test_default_month_offsets():
    issue = pd.to_datetime(pd.Series(["2013-01-01", "2013-01-01", "2013-06-01"]))
    last = pd.to_datetime(pd.Series(["2013-09-01", None, "2014-06-01"]))
    assert ecl.default_month(issue, last, 4).tolist() == [12, 4, 16]   # 90 dpd
    assert ecl.default_month(issue, last, 1).tolist() == [9, 1, 13]    # first missed payment


def test_calibrate_hand_example():
    t = pd.DataFrame({
        "bad": [1, 1, 1, 0], "loan_status": ["Charged Off", "Charged Off", "Default", "Fully Paid"],
        "issue_m": pd.to_datetime(["2013-01-01"] * 4),
        "last_pymnt_d__month": pd.to_datetime(["2013-06-01", "2014-01-01", None, None]),
        "funded_amnt": [1000.0, 2000.0, 1000.0, 1000.0], "total_rec_prncp": [500.0, 1000.0, np.nan, np.nan],
        "recoveries": [100.0, 300.0, np.nan, np.nan], "collection_recovery_fee": [0.0, 100.0, np.nan, np.nan]})
    c = ecl.calibrate(t)
    assert c["s_dpd90"] == pytest.approx(2 / 3)          # months 9, 16, 4 -> 9 and 4 within 12
    assert c["s_first_miss"] == pytest.approx(2 / 3)     # months 6, 13, 1
    assert c["ccf"] == pytest.approx(0.5)
    # LGD: loan 1 ead 500, lgd .8; loan 2 ead 1000, lgd .8 -> .8
    assert c["lgd"] == pytest.approx(0.8)


def test_basel_correlation_and_vasicek():
    assert ecl.basel_other_retail_r(0.0) == pytest.approx(0.16)
    assert ecl.basel_other_retail_r(1.0) == pytest.approx(0.03, abs=1e-9)
    pd12 = np.array([0.01, 0.05, 0.2])
    s = ecl.vasicek(pd12)
    assert np.all(s > pd12) and np.all(s < 1)
    r = ecl.basel_other_retail_r(0.05)
    assert s[1] == pytest.approx(norm.cdf((norm.ppf(0.05) + math.sqrt(r) * norm.ppf(0.96)) / math.sqrt(1 - r)))
    assert ecl.vasicek(np.array([0.05]), q=0.5)[0] < 0.05 + 0.01        # median draw stays near PD


def test_ecl_frame_and_summary():
    cal = {"s_dpd90": 0.5, "ccf": 0.6, "lgd": 0.85}
    e = ecl.ecl_frame([0.1, 0.8], [1000.0, 2000.0], cal)
    assert e.baseline.tolist() == pytest.approx([0.05 * 0.85 * 600, 0.4 * 0.85 * 1200])
    assert e["pd_x1.5"].tolist() == pytest.approx([0.075 * 0.85 * 600, 0.6 * 0.85 * 1200])
    assert e["lgd_+10pp"].tolist() == pytest.approx([0.05 * 0.95 * 600, 0.4 * 0.95 * 1200])
    t = ecl.summarise(e)
    assert t["pd_x1.5_uplift_pct"].iloc[0] == pytest.approx(50)
    assert t["lgd_+10pp_uplift_pct"].iloc[0] == pytest.approx(100 * (0.95 / 0.85 - 1))


def _eval_frame(n=6000, seed=7):
    rng = np.random.default_rng(seed)
    risk = rng.normal(size=n)
    pdv = 1 / (1 + np.exp(-(-1.8 + risk)))
    status = np.where(rng.uniform(size=n) < pdv, "Charged Off", "Fully Paid").astype(object)
    late = rng.uniform(size=n) < 0.03
    status[late] = rng.choice(["Late (31-120 days)", "Current", "In Grace Period"], size=late.sum())
    df = pd.DataFrame({
        "loan_status": status,
        "bad": pd.Series(status).map({"Charged Off": 1.0, "Fully Paid": 0.0}),
        "bad_sens": pd.Series(status).map({"Charged Off": 1.0, "Fully Paid": 0.0, "Late (31-120 days)": 1.0}),
        "sub_grade": rng.choice(v.SUB_GRADES + ["Z9"], size=n), "grade": rng.choice(list("ABC"), size=n),
        "purpose": rng.choice(["debt_consolidation", "credit_card", "car"], size=n),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "ANY"], size=n),
        "fico_range_low": rng.choice([670.0, 690.0, 760.0], size=n),
        "issue_m": pd.to_datetime(rng.choice(["2015-02-01", "2015-08-01"], size=n)),
        "loan_amnt": rng.choice([5000.0, 15000.0], size=n), "verification_status": rng.choice(["Verified", "Not Verified"], size=n)})
    return df, {"scorecard": pdv * 0.9, "gbm": pdv}


def test_evaluate_partial_labels_and_sensitivity_view():
    df, P = _eval_frame()
    for col in ("bad", "bad_sens"):
        m = df[col].notna().to_numpy()
        assert not m.all()                                         # NaN labels present, as in test
        S, T = v.evaluate(df[col][m].astype(int).to_numpy(), {k: p[m] for k, p in P.items()},
                          {k: p[m] for k, p in P.items()}, df.sub_grade[m], df.grade[m], df[m],
                          ["debt_consolidation"], boot=50)
        assert S["n"] == int(m.sum()) and S["T3"]["sub_grade_unknown"] > 0
        assert S["T2"]["diff"] == pytest.approx(0, abs=1e-12)     # same ranking -> no AUC gap
        assert set(T) >= {"discrimination", "segments", "by_grade", "calibration_gbm_recalibrated"}
        assert S["hl"]["gbm"]["hl_df"] == 10
    sens_n = int(df.bad_sens.notna().sum())
    assert sens_n > int(df.bad.notna().sum())                     # Late (31-120) added as bad


def test_psi_uses_given_edges_and_levels():
    rng = np.random.default_rng(8)
    train, val, test = rng.normal(0, 1, 50_000), rng.normal(0.5, 1, 50_000), rng.normal(0.5, 1, 50_000)
    edges = v.decile_edges(train)
    assert v.psi_numeric(val, test, edges) < 0.01                   # same shape, judged on train bins
    assert v.psi_numeric(val, test) < 0.01
    lv = ["A", "B"]
    assert v.psi_categorical(pd.Series(["A", "C"] * 50), pd.Series(["A", "C"] * 50), lv) == pytest.approx(0)


def test_segment_table_t6_flag():
    df, P = _eval_frame(n=20_000)
    m = df.bad.notna().to_numpy()
    seg = v.segment_table(df[m].reset_index(drop=True), df.bad[m].astype(int).to_numpy(),
                          {k: p[m] for k, p in P.items()}, ["debt_consolidation"], min_bads=500)
    assert (seg.t6_applies == (seg.bads >= 500)).all()
    assert set(seg.segment) == {"purpose", "home_ownership", "fico_band", "issue_quarter", "loan_amount_band", "verification_status"}
