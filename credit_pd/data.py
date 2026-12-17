"""P1 data pipeline: scope, label, censoring, splits and the fixed transformations (preregistration §2-§5).

DuckDB reads only the needed columns and writes one parquet per split, so the 1.6 GB CSV never sits in pandas.
Reading the out-of-time test split goes through `load_split("test", purpose=...)`, which logs the read.
"""
import datetime as dt
import subprocess
from pathlib import Path

import duckdb
import pandas as pd

from .columns import LGD_EAD_ONLY, PD_FEATURES, assert_pd_safe

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CSV = DATA / "raw/accepted_2007_to_2018q4.csv/accepted_2007_to_2018Q4.csv"
TEST_LOG = ROOT / "results/test_runs.log"

SPLIT_YEARS = {"train": 2013, "val": 2014, "test": 2015}
PINNED_N = {"train": 100_422, "val": 162_570, "test": 282_787}  # expected labelled n, preregistration §4

BAD = ("Charged Off", "Default")
GOOD = ("Fully Paid",)
NONTERMINAL = ("Current", "In Grace Period", "Late (16-30 days)", "Late (31-120 days)")
SENS_BAD = BAD + ("Late (31-120 days)",)  # sensitivity view, §2

CATEGORICAL = ("home_ownership", "verification_status", "purpose", "initial_list_status")
DERIVED = {"earliest_cr_line": "earliest_cr_line__months"}
FEATURES = tuple(DERIVED.get(c, c) for c in PD_FEATURES)
NUMERIC = tuple(c for c in PD_FEATURES if c not in CATEGORICAL and c not in DERIVED and c != "emp_length")


def _q(values) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def split_sql(csv: Path, year: int, train: bool) -> str:
    issue = "strptime(issue_d, '%b-%Y')::DATE"
    cols = [
        f"{issue} AS issue_m",
        "loan_status",
        f"CASE WHEN loan_status IN {_q(BAD)} THEN 1 WHEN loan_status IN {_q(GOOD)} THEN 0 END::FLOAT AS bad",
        f"CASE WHEN loan_status IN {_q(SENS_BAD)} THEN 1 WHEN loan_status IN {_q(GOOD)} THEN 0 END::FLOAT AS bad_sens",
        *(f"CAST({c} AS FLOAT) AS {c}" for c in NUMERIC),
        *CATEGORICAL,
        "CASE WHEN emp_length = '< 1 year' THEN 0 WHEN emp_length = '10+ years' THEN 10 "
        r"ELSE CAST(regexp_extract(emp_length, '^(\d+) years?$', 1) AS FLOAT) END::FLOAT AS emp_length",
        f"datediff('month', strptime(earliest_cr_line, '%b-%Y')::DATE, {issue})::FLOAT AS earliest_cr_line__months",
        "grade", "sub_grade", "CAST(int_rate AS FLOAT) AS int_rate",
        "CAST(funded_amnt AS DOUBLE) AS funded_amnt",
    ]
    if train:  # post-origination fields: LGD/EAD and 12-month-PD calibration on train defaulters only (§5, §12)
        cols += [f"CAST({c} AS DOUBLE) AS {c}" for c in LGD_EAD_ONLY if c not in ("funded_amnt", "last_pymnt_d")]
        cols += ["strptime(last_pymnt_d, '%b-%Y')::DATE AS last_pymnt_m"]
    return f"""
SELECT {', '.join(cols)}
FROM read_csv('{csv.as_posix()}', header=true, all_varchar=true)
WHERE issue_d IS NOT NULL AND trim(term) = '36 months' AND application_type = 'Individual'
  AND loan_status NOT LIKE 'Does not meet%' AND year({issue}) = {year}
ORDER BY issue_m"""


def build(csv: Path = CSV, out: Path = DATA) -> pd.DataFrame:
    """Write <out>/<split>.parquet for each split. Returns outcome-blind counts per split and issue month."""
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'; SET threads=2; SET enable_progress_bar=false")
    counts = []
    for name, year in SPLIT_YEARS.items():
        path = out / f"{name}.parquet"
        con.execute(f"COPY ({split_sql(csv, year, name == 'train')}) TO '{path.as_posix()}' (FORMAT parquet)")
        counts.append(con.sql(f"""
            SELECT '{name}' AS split, strftime(issue_m, '%Y-%m') AS issue_month, count(*) AS n_in_scope,
              count(*) FILTER (WHERE loan_status IN {_q(NONTERMINAL)}) AS n_excluded_nonterminal,
              count(bad) AS n_labelled
            FROM '{path.as_posix()}' GROUP BY ALL ORDER BY 2""").df())
    return pd.concat(counts, ignore_index=True)


def load_split(name: str, purpose: str | None = None, data: Path = DATA, log: Path = TEST_LOG) -> pd.DataFrame:
    """Load a split. The out-of-time test split needs a stated purpose and every read is logged (§13)."""
    if name == "test":
        if not purpose:
            raise PermissionError("reading the out-of-time test split needs a purpose; it is logged in results/test_runs.log")
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        with open(log, "a") as f:
            f.write(f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} | {commit or 'no-git'} | {purpose}\n")
    return duckdb.read_parquet(str(data / f"{name}.parquet")).df()


def feature_matrix(df: pd.DataFrame, cols=FEATURES) -> pd.DataFrame:
    """The only way to build a PD feature matrix: every column must pass the leakage allowlist."""
    assert_pd_safe(cols)
    return df[list(cols)]
