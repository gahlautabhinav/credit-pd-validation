"""WoE logistic scorecard, exactly as preregistration §6. Fit on train only; the recalibration intercept on validation (§8).

WoE = ln(%good / %bad), so a higher WoE means lower risk and a well-signed logit coefficient (on P(bad)) is negative.
"""
import json
import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize_scalar
from scipy.stats import spearmanr

FINE_BINS = 20
MIN_SHARE, MIN_BADS = 0.05, 100          # every final bin
MISSING_SHARE = 0.01                     # own missing bin needs >= 1% of train (and >= MIN_BADS)
RARE_LEVEL = 0.01                        # categorical levels below 1% pooled into "other"
IV_MIN, IV_REVIEW, CORR_MAX, P_MAX = 0.02, 0.5, 0.7, 0.05
PDO, BASE_SCORE, BASE_ODDS = 20.0, 600.0, 50.0
FACTOR = PDO / math.log(2)
OFFSET = BASE_SCORE - FACTOR * math.log(BASE_ODDS)
OTHER, MISSING = "__other__", "__missing__"


def _rate(n, b):
    return b / n if n else 0.0


def _merge(bins, i):
    """Merge bin i+1 into bin i. bins: list of dicts with n, b and (numeric) hi or (categorical) levels."""
    a, z = bins[i], bins.pop(i + 1)
    a["n"] += z["n"]
    a["b"] += z["b"]
    if "levels" in a:
        a["levels"] += z["levels"]
    else:
        a["hi"] = z["hi"]


def _enforce(bins, total, direction):
    """Monotone bad rate in `direction` (+1 rising, -1 falling), then min size; repeat until both hold (§6 steps 3-5).

    Monotone step: among adjacent pairs that break the direction, merge the one with the smallest bad-rate gap.
    Size step: a bin under 5% of train or under 100 bads merges into the neighbour with the closer bad rate.
    """
    while len(bins) > 1:
        r = [_rate(x["n"], x["b"]) for x in bins]
        bad_pairs = [i for i in range(len(bins) - 1) if direction * (r[i + 1] - r[i]) < 0]
        if bad_pairs:
            _merge(bins, min(bad_pairs, key=lambda i: abs(r[i + 1] - r[i])))
            continue
        small = [i for i, x in enumerate(bins) if x["n"] < MIN_SHARE * total or x["b"] < MIN_BADS]
        if not small:
            break
        i = min(small, key=lambda i: bins[i]["n"])
        if i == 0:
            j = 0
        elif i == len(bins) - 1:
            j = i - 1
        else:
            j = i - 1 if abs(r[i - 1] - r[i]) <= abs(r[i + 1] - r[i]) else i
        _merge(bins, j)
    return bins


def _place_missing(bins, n_m, b_m, total, own_bin):
    """§6 missing rule, numeric and categorical alike. Returns (bin index for missing values, own bin?).

    Own bin if missing holds >= 1% of train and >= 100 bads; else merged into the bin with the closest bad rate.
    With no missing value in train, a missing value at scoring time goes to the largest bin.
    """
    if n_m >= MISSING_SHARE * total and b_m >= MIN_BADS:
        bins.append({**own_bin, "n": n_m, "b": b_m})
        return len(bins) - 1, True
    if not n_m:
        return max(range(len(bins)), key=lambda i: bins[i]["n"]), False
    r_m = _rate(n_m, b_m)
    i = min(range(len(bins)), key=lambda i: abs(_rate(bins[i]["n"], bins[i]["b"]) - r_m))
    bins[i]["n"] += n_m
    bins[i]["b"] += b_m
    if "levels" in bins[i]:
        bins[i]["levels"].append(MISSING)
    return i, False


def _woe(bins, G, B):
    for x in bins:
        g = x["n"] - x["b"]
        x["woe"] = math.log((g / G) / (x["b"] / B))
        x["iv"] = (g / G - x["b"] / B) * x["woe"]


def bin_numeric(x: pd.Series, y: pd.Series) -> dict | None:
    total, B = len(y), int(y.sum())
    G = total - B
    miss = x.isna()
    xv, yv = x[~miss].to_numpy(float), y[~miss].to_numpy(int)
    edges = np.unique(np.quantile(xv, np.linspace(0, 1, FINE_BINS + 1)[1:-1])) if len(xv) else np.array([])
    idx = np.searchsorted(edges, xv, side="left")  # bin i holds edges[i-1] < x <= edges[i]
    his = list(edges) + [math.inf]
    bins = [{"hi": his[i], "n": int((idx == i).sum()), "b": int(yv[idx == i].sum())} for i in range(len(his))]
    bins = [b for b in bins if b["n"]]
    rho = spearmanr(xv, yv).statistic if len(set(xv)) > 1 else 0.0
    direction = -1 if rho < 0 else 1
    bins = _enforce(bins, total, direction)
    if not bins:
        return None
    missing_to, _ = _place_missing(bins, int(miss.sum()), int(y[miss].sum()), total, {"hi": None})
    if len(bins) < 2:  # an own missing bin counts as a bin
        return None
    _woe(bins, G, B)
    return {"kind": "numeric", "direction": direction, "bins": bins, "missing_to": missing_to,
            "iv": sum(b["iv"] for b in bins)}


def bin_categorical(x: pd.Series, y: pd.Series) -> dict | None:
    total, B = len(y), int(y.sum())
    G = total - B
    miss = x.isna().to_numpy()
    lev = x[~miss].astype(str)
    counts = lev.value_counts()
    rare = set(counts[counts < RARE_LEVEL * total].index)
    lev = lev.where(~lev.isin(rare), OTHER)
    grp = pd.DataFrame({"l": lev.to_numpy(), "y": y.to_numpy()[~miss]}).groupby("l")["y"].agg(["size", "sum"])
    bins = [{"levels": [k], "n": int(r["size"]), "b": int(r["sum"])} for k, r in grp.iterrows()]
    if not bins:
        return None
    while True:  # order by bad rate (so monotone by construction), then enforce size
        bins.sort(key=lambda x: _rate(x["n"], x["b"]))
        before = len(bins)
        bins = _enforce(bins, total, 1)
        if len(bins) == before:
            break
    largest = max(range(len(bins)), key=lambda i: bins[i]["n"])
    unseen_to = next((i for i, b in enumerate(bins) if OTHER in b["levels"]), largest)
    _place_missing(bins, int(miss.sum()), int(y.to_numpy()[miss].sum()), total, {"levels": [MISSING]})
    if len(bins) < 2:
        return None
    _woe(bins, G, B)
    return {"kind": "categorical", "bins": bins, "rare": sorted(rare), "unseen_to": unseen_to,
            "iv": sum(b["iv"] for b in bins)}


def bin_index(spec: dict, x: pd.Series) -> np.ndarray:
    """Index of the frozen bin each value falls in (numeric: edges; categorical: levels; missing/unseen per A2)."""
    if spec["kind"] == "numeric":
        his = [b["hi"] for b in spec["bins"] if b["hi"] is not None]
        idx = np.searchsorted(np.array(his[:-1], float), x.to_numpy(float), side="left")
        return np.where(x.isna().to_numpy(), spec["missing_to"], idx)
    where = {lvl: i for i, b in enumerate(spec["bins"]) for lvl in b["levels"]}
    lev = x.astype(object).where(x.notna(), MISSING).astype(str)
    lev = lev.where(~lev.isin(spec["rare"]), OTHER)
    return lev.map(where).fillna(spec["unseen_to"]).astype(int).to_numpy()


def woe_transform(spec: dict, x: pd.Series) -> np.ndarray:
    return np.array([b["woe"] for b in spec["bins"]])[bin_index(spec, x)]


def fit(X: pd.DataFrame, y: pd.Series, categorical) -> dict:
    """Bin every feature, select (IV, leakage review, correlation, sign/p-value pruning) and fit the logit (§6)."""
    y = y.astype(int).reset_index(drop=True)
    X = X.reset_index(drop=True)
    specs, dropped, iv_all = {}, {}, {}
    for c in X.columns:
        s = (bin_categorical if c in categorical else bin_numeric)(X[c], y)
        if s is not None:
            iv_all[c] = s["iv"]
        if s is None:
            dropped[c] = "fewer than 2 bins after merging"
        elif s["iv"] < IV_MIN:
            dropped[c] = f"IV {s['iv']:.4f} < {IV_MIN}"
        else:
            specs[c] = s
    review = sorted(c for c, s in specs.items() if s["iv"] > IV_REVIEW)
    W = pd.DataFrame({c: woe_transform(s, X[c]) for c, s in specs.items()})
    corr = W.corr(method="spearman").abs()
    keep = []
    for c in sorted(specs, key=lambda c: -specs[c]["iv"]):
        hit = next((k for k in keep if corr.loc[c, k] > CORR_MAX), None)
        if hit:
            why = "higher IV" if specs[hit]["iv"] > specs[c]["iv"] else "equal IV, earlier column kept"
            dropped[c] = f"|spearman| {corr.loc[c, hit]:.3f} > {CORR_MAX} with {hit} ({why})"
        else:
            keep.append(c)
    while True:
        res = sm.Logit(y, sm.add_constant(W[keep])).fit(disp=0, maxiter=200)
        if not res.mle_retvals["converged"]:
            raise RuntimeError(f"logit did not converge with {len(keep)} features")
        coef, p = res.params.drop("const"), res.pvalues.drop("const")
        wrong = coef[coef > 0].index
        if len(wrong):
            c = p[wrong].idxmax()
            dropped[c] = f"wrong sign (coef {coef[c]:+.3f})"
        elif p.max() > P_MAX:
            c = p.idxmax()
            dropped[c] = f"p-value {p[c]:.3f} > {P_MAX}"
        else:
            break
        keep.remove(c)
    return {
        "features": keep,
        "intercept": float(res.params["const"]),
        "coef": {c: float(coef[c]) for c in keep},
        "pvalue": {c: float(p[c]) for c in keep},
        "bins": {c: specs[c] for c in keep},
        "iv": {c: float(v) for c, v in iv_all.items()},
        "leakage_review": review,
        "dropped": dropped,
        "recal": 0.0,
    }


def logit(model: dict, X: pd.DataFrame) -> np.ndarray:
    z = np.full(len(X), model["intercept"])
    for c in model["features"]:
        z += model["coef"][c] * woe_transform(model["bins"][c], X[c].reset_index(drop=True))
    return z


def predict_pd(model: dict, X: pd.DataFrame, recalibrated: bool = True) -> np.ndarray:
    z = logit(model, X) + (model["recal"] if recalibrated else 0.0)
    return 1 / (1 + np.exp(-z))


def points(model: dict, X: pd.DataFrame) -> np.ndarray:
    """Score = OFFSET + FACTOR * ln(odds good:bad); uses the as-fitted (not recalibrated) logit."""
    return OFFSET - FACTOR * logit(model, X)


def fit_intercept_shift(z: np.ndarray, y: np.ndarray) -> float:
    """Intercept-only recalibration a: maximise the likelihood of y under logit(p') = z + a (§8)."""
    y = np.asarray(y, float)

    def nll(a):
        t = z + a
        return float(np.sum(np.logaddexp(0, t) - y * t))

    return float(minimize_scalar(nll, bounds=(-5, 5), method="bounded", options={"xatol": 1e-8}).x)


def save(model: dict, path) -> None:
    def clean(o):
        if isinstance(o, float) and math.isinf(o):
            return "inf" if o > 0 else "-inf"
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list):
            return [clean(v) for v in o]
        return o

    path.write_text(json.dumps(clean(model), indent=1))


def load(path) -> dict:
    m = json.loads(path.read_text())
    for spec in m["bins"].values():
        for b in spec["bins"]:
            if b.get("hi") in ("inf", "-inf"):
                b["hi"] = float(b["hi"])
    return m
