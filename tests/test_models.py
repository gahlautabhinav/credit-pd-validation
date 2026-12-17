import math

import numpy as np
import pandas as pd
import pytest

from credit_pd import gbm
from credit_pd import scorecard as sc


@pytest.fixture(scope="module")
def synth():
    rng = np.random.default_rng(0)
    n = 20_000
    risk = rng.normal(size=n)                                   # strong driver: higher = riskier
    noise = rng.normal(size=n)                                  # no signal
    hump = rng.uniform(0, 10, size=n)                           # non-monotone signal
    cat = rng.choice(["A", "B", "C", "D", "rare1"], p=[0.4, 0.3, 0.2, 0.095, 0.005], size=n)
    z = -1.8 + 0.9 * risk + 0.3 * np.abs(hump - 5) + pd.Series(cat).map({"A": -0.4, "B": 0, "C": 0.3, "D": 0.6, "rare1": 0}).to_numpy()
    y = pd.Series((rng.uniform(size=n) < 1 / (1 + np.exp(-z))).astype(int))
    X = pd.DataFrame({"risk": risk, "noise": noise, "hump": hump, "cat": cat})
    X.loc[rng.uniform(size=n) < 0.10, "risk"] = np.nan          # 10% missing -> own bin
    X.loc[rng.uniform(size=n) < 0.002, "hump"] = np.nan         # 0.2% missing -> merged
    return X, y


def _rates(spec):
    return [b["b"] / b["n"] for b in spec["bins"] if b.get("hi", 0) is not None]


def test_numeric_bins_monotone_and_sized(synth):
    X, y = synth
    s = sc.bin_numeric(X["risk"], y)
    r = _rates(s)
    assert s["direction"] == 1 and all(b >= a for a, b in zip(r, r[1:]))
    assert all(b["n"] >= sc.MIN_SHARE * len(y) and b["b"] >= sc.MIN_BADS for b in s["bins"])
    assert s["bins"][s["missing_to"]]["hi"] is None              # own missing bin
    woe = [b["woe"] for b in s["bins"] if b["hi"] is not None]
    assert all(b <= a for a, b in zip(woe, woe[1:]))             # WoE falls as risk rises


def test_small_missing_merged_and_nonmonotone_forced(synth):
    X, y = synth
    s = sc.bin_numeric(X["hump"], y)
    assert all(b["hi"] is not None for b in s["bins"])           # 0.2% missing has no bin of its own
    r = _rates(s)
    assert all(s["direction"] * (b - a) >= 0 for a, b in zip(r, r[1:]))


def test_transform_matches_bins(synth):
    X, y = synth
    s = sc.bin_numeric(X["risk"], y)
    w = sc.woe_transform(s, X["risk"])
    assert np.all(w[X["risk"].isna().to_numpy()] == s["bins"][s["missing_to"]]["woe"])
    edge = s["bins"][0]["hi"]
    assert sc.woe_transform(s, pd.Series([edge, np.nextafter(edge, math.inf)]))[0] == s["bins"][0]["woe"]
    assert sc.woe_transform(s, pd.Series([edge, np.nextafter(edge, math.inf)]))[1] == s["bins"][1]["woe"]


def test_categorical_pooling_and_unseen(synth):
    X, y = synth
    s = sc.bin_categorical(X["cat"], y)
    assert "rare1" in s["rare"]
    assert all(b["n"] >= sc.MIN_SHARE * len(y) and b["b"] >= sc.MIN_BADS for b in s["bins"])
    w = sc.woe_transform(s, pd.Series(["rare1", "never_seen"]))
    other = next(b for b in s["bins"] if sc.OTHER in b["levels"])
    assert w[0] == other["woe"] and w[1] == s["bins"][s["unseen_to"]]["woe"]


def test_fit_selects_signal_and_signs(synth):
    X, y = synth
    m = sc.fit(X, y, categorical=["cat"])
    assert "risk" in m["features"] and "noise" not in m["features"]
    assert all(v < 0 for v in m["coef"].values())
    assert "noise" in m["dropped"]


def test_points_scale():
    m = {"intercept": 0.0, "features": [], "coef": {}, "bins": {}}
    X = pd.DataFrame(index=range(1))
    m["intercept"] = -math.log(50)                               # odds good:bad = 50 -> 600 points
    assert sc.points(m, X)[0] == pytest.approx(600)
    m["intercept"] = -math.log(100)                              # double the odds -> +PDO
    assert sc.points(m, X)[0] == pytest.approx(620)


def test_intercept_shift_recovers_offset():
    rng = np.random.default_rng(1)
    z = rng.normal(-2, 1, 200_000)
    y = rng.uniform(size=z.size) < 1 / (1 + np.exp(-(z + 0.4)))
    assert sc.fit_intercept_shift(z, y) == pytest.approx(0.4, abs=0.03)


def test_save_load_roundtrip(synth, tmp_path):
    X, y = synth
    m = sc.fit(X, y, categorical=["cat"])
    m["recal"] = 0.25
    sc.save(m, tmp_path / "m.json")
    m2 = sc.load(tmp_path / "m.json")
    np.testing.assert_allclose(sc.predict_pd(m, X), sc.predict_pd(m2, X))


def test_gbm_configs_fixed_and_in_space():
    a, b = gbm.configs(), gbm.configs()
    assert a == b and len(a) == 40
    for c in a:
        assert c["num_leaves"] in (15, 31, 63, 127) and c["min_child_samples"] in (50, 100, 200, 500)
        assert 0.01 <= c["learning_rate"] <= 0.1 and 1e-3 <= c["lambda_l2"] <= 10
        assert 0.5 <= c["feature_fraction"] <= 1 and 0.5 <= c["bagging_fraction"] <= 1


def test_gbm_tune_logs_every_config_and_roundtrips(synth, tmp_path):
    X, y = synth
    tr, va = slice(0, 14_000), slice(14_000, None)
    booster, meta, table = gbm.tune(X[tr], y[tr], X[va], y[va], categorical=["cat"], n=3, max_rounds=200)
    assert len(table) == 3 and table.val_auc.notna().all()
    assert meta["config"] == gbm.configs()[int(table.val_auc.idxmax())]
    gbm.save(booster, meta, tmp_path / "g.txt", tmp_path / "g.json")
    b2, m2 = gbm.load(tmp_path / "g.txt", tmp_path / "g.json")
    np.testing.assert_allclose(gbm.predict_pd(booster, meta, X[va]), gbm.predict_pd(b2, m2, X[va]))


def _b(n, b, hi):
    return {"n": n, "b": b, "hi": hi}


def test_monotone_merge_picks_smallest_gap_among_violating_pairs():
    # rates .10 .30 .28 .20 .40 (rising): violating pairs (1,2) gap .02 and (2,3) gap .08; (0,1) gap .20 is fine.
    bins = [_b(1000, 100, 1), _b(1000, 300, 2), _b(1000, 280, 3), _b(1000, 200, 4), _b(1000, 400, math.inf)]
    sc._enforce(bins, total=5000, direction=1)
    assert [b["hi"] for b in bins] == [1, 4, math.inf]          # (1,2) merged first, then the new (1,2) pair
    r = [b["b"] / b["n"] for b in bins]
    assert r == sorted(r)


def test_size_rule_merges_into_closer_neighbour():
    # middle bin too small (n=100 < 5% of 10,000): neighbours at .10 and .30, its own rate .28 -> merge right.
    bins = [_b(4000, 400, 1), _b(100, 28, 2), _b(5900, 1770, math.inf)]
    sc._enforce(bins, total=10_000, direction=1)
    assert [b["hi"] for b in bins] == [1, math.inf] and bins[1]["n"] == 6000


def test_missing_merges_into_closest_rate_bin():
    bins = [_b(5000, 500, 1), _b(5000, 1500, math.inf)]        # rates .10 and .30
    i, own = sc._place_missing(bins, n_m=50, b_m=14, total=10_050, own_bin={"hi": None})  # rate .28, too small
    assert (i, own) == (1, False) and bins[1]["n"] == 5050
    i, own = sc._place_missing(bins, n_m=0, b_m=0, total=10_050, own_bin={"hi": None})
    assert (i, own) == (1, False)                                # none in train: largest bin


def test_numeric_missing_unseen_in_train_and_empty_top_bin():
    rng = np.random.default_rng(3)
    x = pd.Series(np.minimum(rng.uniform(0, 120, 20_000), 100.0))  # capped at 100: no value above the last edge
    y = pd.Series((rng.uniform(size=x.size) < 0.05 + 0.002 * x).astype(int))
    s = sc.bin_numeric(x, y)
    assert all(b["hi"] is not None for b in s["bins"])
    w = sc.woe_transform(s, pd.Series([np.nan, 100.0, 1e9]))
    assert w[0] == s["bins"][s["missing_to"]]["woe"]           # unseen missing -> largest bin
    assert w[1] == w[2] == s["bins"][-1]["woe"]                 # above every edge -> top bin


def test_own_missing_bin_counts_toward_two_bins():
    rng = np.random.default_rng(4)
    n = 10_000
    x = pd.Series(np.where(rng.uniform(size=n) < 0.5, np.nan, 1.0))  # one value plus 50% missing
    y = pd.Series((rng.uniform(size=n) < np.where(x.isna(), 0.2, 0.1)).astype(int))
    s = sc.bin_numeric(x, y)
    assert s is not None and len(s["bins"]) == 2 and s["bins"][s["missing_to"]]["hi"] is None


def test_categorical_missing_follows_missing_rule():
    rng = np.random.default_rng(5)
    n = 20_000
    x = pd.Series(rng.choice(["A", "B", "C"], size=n), dtype=object)
    x[rng.uniform(size=n) < 0.10] = None                         # 10% missing, riskier
    y = pd.Series((rng.uniform(size=n) < np.where(x.isna(), 0.3, 0.1)).astype(int))
    s = sc.bin_categorical(x, y)
    own = [b for b in s["bins"] if b["levels"] == [sc.MISSING]]
    assert len(own) == 1 and sc.woe_transform(s, pd.Series([None]))[0] == own[0]["woe"]
    x2 = x.copy()
    x2[x2.isna()] = "A"
    x2[:30] = None                                               # 0.15% missing -> merged, not its own bin
    s2 = sc.bin_categorical(x2, y)
    assert not any(b["levels"] == [sc.MISSING] for b in s2["bins"])
    assert sum(sc.MISSING in b["levels"] for b in s2["bins"]) == 1


def test_neg_inf_roundtrip(tmp_path):
    m = {"bins": {"f": {"bins": [{"hi": -math.inf}, {"hi": math.inf}]}}}
    sc.save(m, tmp_path / "m.json")
    assert [b["hi"] for b in sc.load(tmp_path / "m.json")["bins"]["f"]["bins"]] == [-math.inf, math.inf]
