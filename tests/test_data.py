import csv
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from credit_pd import data as d

HEADER = (Path(__file__).resolve().parents[1] / "data" / "columns.txt").read_text().split()
POST_ORIGINATION_TRAIN = {"total_rec_prncp", "recoveries", "collection_recovery_fee", "last_pymnt_d__month"}
VAL_TEST_SCHEMA = set(d.FEATURES) | {"issue_m", "loan_status", "bad", "bad_sens", "grade", "sub_grade", "int_rate", "funded_amnt"}


def rp(path):
    return duckdb.read_parquet(str(path)).df()


def row(**kw):
    base = {"term": " 36 months", "application_type": "Individual", "issue_d": "Mar-2013", "loan_status": "Fully Paid",
            "earliest_cr_line": "Mar-2003", "emp_length": "3 years", "loan_amnt": "10000.0", "funded_amnt": "10000.0",
            "int_rate": "11.5", "grade": "B", "sub_grade": "B3", "home_ownership": "RENT", "purpose": "credit_card",
            "total_rec_prncp": "4000.0", "recoveries": "500.0", "collection_recovery_fee": "50.0", "last_pymnt_d": "Sep-2014"}
    base.update(kw)
    return [base.get(c, "") for c in HEADER]


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
        w.writerow(["Total amount funded in policy code 1: 1"] + [""] * (len(HEADER) - 1))  # LC trailer row
    return path


@pytest.fixture
def built(tmp_path):
    rows = [
        row(id="good"),
        row(id="co", loan_status="Charged Off"),
        row(id="dflt", loan_status="Default"),
        row(id="late31", loan_status="Late (31-120 days)"),
        row(id="late16", loan_status="Late (16-30 days)"),
        row(id="grace", loan_status="In Grace Period"),
        row(id="cur", loan_status="Current"),
        row(id="ecl", earliest_cr_line="Nov-2003"),
        row(id="t60", term=" 60 months"),
        row(id="joint", application_type="Joint App"),
        row(id="policy", loan_status="Does not meet the credit policy. Status:Fully Paid"),
        row(id="y2012", issue_d="Dec-2012"),
        row(id="y2016", issue_d="Jan-2016"),
        row(id="emp0", emp_length="< 1 year", issue_d="Jun-2014"),
        row(id="emp10", emp_length="10+ years", issue_d="Jun-2015"),
        row(id="empblank", emp_length="", issue_d="Jun-2015"),
        row(id="empna", emp_length="n/a", issue_d="Jun-2015"),
        row(id="emp1", emp_length="1 year", issue_d="Jun-2015"),
    ]
    counts = d.build(csv=write_csv(tmp_path / "loans.csv", rows), out=tmp_path)
    return tmp_path, counts


def test_scope_label_and_censoring(built):
    out, counts = built
    train = rp(out / "train.parquet")
    assert len(train) == 8  # 60-month, joint, policy, 2012, 2016 rows and the trailer are out of scope
    lab = {s: (b, bs) for s, b, bs in zip(train.loan_status, train.bad, train.bad_sens)}
    assert lab["Fully Paid"] == (0, 0)
    assert lab["Charged Off"] == (1, 1) and lab["Default"] == (1, 1)
    assert pd.isna(lab["Late (31-120 days)"][0]) and lab["Late (31-120 days)"][1] == 1
    for s in ("In Grace Period", "Current", "Late (16-30 days)"):
        assert pd.isna(lab[s][0]) and pd.isna(lab[s][1]), s
    t = counts[counts.split == "train"].iloc[0]
    assert (t.n_in_scope, t.n_excluded_nonterminal, t.n_labelled) == (8, 4, 4)


def test_splits_by_issue_year(built):
    out, _ = built
    assert len(rp(out / "val.parquet")) == 1
    assert len(rp(out / "test.parquet")) == 4
    for name, year in d.SPLIT_YEARS.items():
        assert (rp(out / f"{name}.parquet").issue_m.dt.year == year).all()


def test_transformations(built):
    out, _ = built
    train, test = rp(out / "train.parquet"), rp(out / "test.parquet")
    assert sorted(train.earliest_cr_line__months.unique()) == [112, 120]  # Nov-2003 -> Mar-2013 is 112 months
    assert (train.emp_length == 3).all()
    assert rp(out / "val.parquet").emp_length.tolist() == [0]
    assert test.emp_length.isna().sum() == 2 and set(test.emp_length.dropna()) == {1.0, 10.0}  # blank and n/a
    assert train.loan_amnt.dtype == "float32"


@pytest.mark.parametrize("field,value", [("emp_length", "bogus"), ("emp_length", "11 years"),
                                         ("earliest_cr_line", "2003-03"), ("loan_amnt", "10k")])
def test_unexpected_values_fail_loudly(tmp_path, field, value):
    with pytest.raises(Exception):
        d.build(csv=write_csv(tmp_path / "bad.csv", [row(**{field: value})]), out=tmp_path)


def test_unknown_status_fails(tmp_path):
    with pytest.raises(ValueError, match="loan_status"):
        d.build(csv=write_csv(tmp_path / "bad.csv", [row(loan_status="Sold")]), out=tmp_path)
    assert not (tmp_path / "train.parquet").exists()


def test_post_origination_fields_train_defaulters_only(built):
    out, _ = built
    train = rp(out / "train.parquet")
    assert set(train.columns) == VAL_TEST_SCHEMA | POST_ORIGINATION_TRAIN
    defaulter = train.loan_status.isin(d.BAD)
    for c in POST_ORIGINATION_TRAIN:
        assert train.loc[defaulter, c].notna().all() and train.loc[~defaulter, c].isna().all(), c
    for name in ("val", "test"):
        assert set(rp(out / f"{name}.parquet").columns) == VAL_TEST_SCHEMA, name


def test_feature_matrix_is_gated(built):
    out, _ = built
    train = rp(out / "train.parquet")
    X = d.feature_matrix(train)
    assert list(X.columns) == list(d.FEATURES) and len(d.FEATURES) == 63
    for leak in ("grade", "int_rate", "recoveries", "funded_amnt", "bad", "last_pymnt_d__month"):
        with pytest.raises(ValueError):
            d.feature_matrix(train, cols=list(d.FEATURES) + [leak])


def test_test_split_read_is_logged(built, tmp_path):
    out, _ = built
    log = tmp_path / "test_runs.log"
    with pytest.raises(PermissionError):
        d.load_split("test", data=out, log=log)
    for alias in ("TEST", "Test", "./test", "test.parquet"):
        with pytest.raises(ValueError):
            d.load_split(alias, purpose="x", data=out, log=log)
    with pytest.raises(Exception):
        d.load_split("test", purpose="missing file", data=out / "nowhere", log=log)
    assert not log.exists()
    d.load_split("val", data=out, log=log)
    assert not log.exists()
    df = d.load_split("test", purpose="unit test", data=out, log=log)
    assert len(df) == 4 and log.read_text().count("\n") == 1 and log.read_text().strip().endswith("| unit test")


real = pytest.mark.skipif(not (d.DATA / "train.parquet").exists(), reason="needs data/*.parquet from scripts/build_data.py")


@real
def test_realised_n_matches_preregistration():
    """Outcome-blind: rows minus non-terminal statuses. Never reads the label columns, so it is not a test read."""
    nonterminal = ", ".join(f"'{x}'" for x in d.NONTERMINAL)
    for name, n in d.PINNED_N.items():
        got = duckdb.sql(f"SELECT count(*) FILTER (WHERE loan_status NOT IN ({nonterminal})) "
                         f"FROM '{(d.DATA / f'{name}.parquet').as_posix()}'").fetchone()[0]
        assert got == n, name


def test_test_read_refusals():
    ok = dict(reads=[], post_hoc=False, purpose="the read", git_rc=0, git_status="")
    assert d.test_read_refusal(**ok) is None
    assert "git status failed" in d.test_read_refusal(**{**ok, "git_rc": 128})
    assert "dirty" in d.test_read_refusal(**{**ok, "git_status": " M x.py"})
    assert "purpose" in d.test_read_refusal(**{**ok, "purpose": ""})
    assert "cannot be post hoc" in d.test_read_refusal(**{**ok, "post_hoc": True})
    first = ["2027-01-01T00:00:00Z | abc1234 | the read"]
    assert "already happened" in d.test_read_refusal(**{**ok, "reads": first})
    assert d.test_read_refusal(**{**ok, "reads": first, "post_hoc": True}) is None


def test_logged_reads_utf8(tmp_path):
    log = tmp_path / "log"
    log.write_text("# header\n", encoding="utf-8")
    assert d.logged_reads(log) == []
    df_dir = tmp_path / "x"
    df_dir.mkdir()
    duckdb.sql(f"COPY (SELECT 1 AS a) TO '{(df_dir / 'test.parquet').as_posix()}' (FORMAT parquet)")
    d.load_split("test", purpose="AUC ≥ 0.66 → read", data=df_dir, log=log)
    assert d.logged_reads(log)[0].endswith("AUC ≥ 0.66 → read")
