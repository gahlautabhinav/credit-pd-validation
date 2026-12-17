"""LightGBM PD model, preregistration §7: 40 random configurations (seed 42), early stopping and selection on validation."""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

N_CONFIGS, SEED, MAX_ROUNDS, PATIENCE = 40, 42, 5000, 100
BASE = {"objective": "binary", "metric": "binary_logloss", "bagging_freq": 1, "seed": SEED,
        "deterministic": True, "force_row_wise": True, "num_threads": 2, "verbose": -1,
        "feature_pre_filter": False}  # one Dataset is reused across configs with different min_child_samples


def configs(n: int = N_CONFIGS, seed: int = SEED) -> list[dict]:
    rng = np.random.default_rng(seed)
    return [{
        "num_leaves": int(rng.choice([15, 31, 63, 127])),
        "learning_rate": float(10 ** rng.uniform(-2, -1)),
        "min_child_samples": int(rng.choice([50, 100, 200, 500])),
        "feature_fraction": float(rng.uniform(0.5, 1.0)),
        "bagging_fraction": float(rng.uniform(0.5, 1.0)),
        "lambda_l2": float(10 ** rng.uniform(-3, 1)),
    } for _ in range(n)]


def prepare(X: pd.DataFrame, categories: dict) -> pd.DataFrame:
    """Categoricals as pandas categories with the train level set fixed (unseen levels become missing)."""
    X = X.copy()
    for c, levels in categories.items():
        X[c] = pd.Categorical(X[c], categories=levels)
    return X


def tune(Xtr, ytr, Xva, yva, categorical, n: int = N_CONFIGS, max_rounds: int = MAX_ROUNDS):
    """Train every configuration; return (best booster, its config, a table of all configs with validation AUC)."""
    categories = {c: sorted(Xtr[c].dropna().unique().tolist()) for c in categorical}
    Xtr, Xva = prepare(Xtr, categories), prepare(Xva, categories)
    dtr = lgb.Dataset(Xtr, ytr, categorical_feature=list(categorical), free_raw_data=False,
                      params={"feature_pre_filter": False})
    dva = lgb.Dataset(Xva, yva, reference=dtr)
    rows, best = [], None
    for i, cfg in enumerate(configs(n)):
        booster = lgb.train({**BASE, **cfg}, dtr, num_boost_round=max_rounds, valid_sets=[dva],
                            callbacks=[lgb.early_stopping(PATIENCE, verbose=False)])
        auc = roc_auc_score(yva, booster.predict(Xva, num_iteration=booster.best_iteration))
        rows.append({"config": i, **cfg, "best_iteration": booster.best_iteration,
                     "val_logloss": booster.best_score["valid_0"]["binary_logloss"], "val_auc": auc})
        if best is None or auc > best[2]:
            best = (booster, cfg, auc)
    table = pd.DataFrame(rows)
    booster, cfg, _ = best
    meta = {"config": cfg, "base_params": BASE, "best_iteration": booster.best_iteration,
            "categories": categories, "features": list(Xtr.columns), "recal": 0.0}
    return booster, meta, table


def raw_score(booster, meta: dict, X: pd.DataFrame) -> np.ndarray:
    """Log-odds of default from the frozen booster."""
    return booster.predict(prepare(X[meta["features"]], meta["categories"]),
                           num_iteration=meta["best_iteration"], raw_score=True)


def predict_pd(booster, meta: dict, X: pd.DataFrame, recalibrated: bool = True) -> np.ndarray:
    z = raw_score(booster, meta, X) + (meta["recal"] if recalibrated else 0.0)
    return 1 / (1 + np.exp(-z))


def save(booster, meta: dict, model_path, meta_path) -> None:
    booster.save_model(str(model_path), num_iteration=meta["best_iteration"])
    meta_path.write_text(json.dumps(meta, indent=1))


def load(model_path, meta_path):
    meta = json.loads(meta_path.read_text())
    return lgb.Booster(model_file=str(model_path)), meta
