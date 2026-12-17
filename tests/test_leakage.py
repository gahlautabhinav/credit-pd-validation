from pathlib import Path

import pytest

from credit_pd import columns as c

HEADER = (Path(__file__).resolve().parents[1] / "data" / "columns.txt").read_text().split()

TRAPS = (
    "last_fico_range_high", "last_fico_range_low", "last_credit_pull_d", "total_rec_prncp", "total_rec_int",
    "total_rec_late_fee", "total_pymnt", "total_pymnt_inv", "recoveries", "collection_recovery_fee",
    "out_prncp", "out_prncp_inv", "next_pymnt_d", "last_pymnt_d", "last_pymnt_amnt", "debt_settlement_flag",
    "debt_settlement_flag_date", "hardship_flag", "hardship_status", "settlement_status", "settlement_amount",
    "pymnt_plan", "grade", "sub_grade", "int_rate", "installment", "funded_amnt_inv", "zip_code", "addr_state",
)


def test_every_column_classified_exactly_once():
    assert len(HEADER) == 151
    assert sorted(c.ALL_COLUMNS) == sorted(HEADER)


def test_feature_counts_match_preregistration():
    assert len(c.ORIGINATION_CANDIDATES) == 77
    assert len(c.DROPPED_MISSINGNESS) == 14
    assert len(c.PD_FEATURES) == 63
    assert set(c.DROPPED_MISSINGNESS) <= set(c.ORIGINATION_CANDIDATES)


@pytest.mark.parametrize("col", TRAPS + c.LGD_EAD_ONLY + c.DROPPED_MISSINGNESS)
def test_excluded_column_rejected(col):
    assert col not in c.PD_FEATURES
    with pytest.raises(ValueError):
        c.assert_pd_safe(["loan_amnt", col])
    with pytest.raises(ValueError):
        c.assert_pd_safe([f"{col}__woe"])


def test_allowlist_and_derived_features_pass():
    c.assert_pd_safe(list(c.PD_FEATURES) + ["earliest_cr_line__months", "dti__woe"])


def test_lgd_ead_fields_are_not_pd_features():
    assert not set(c.LGD_EAD_ONLY) & set(c.PD_FEATURES)
    assert all(f in c.EXCLUDED for f in c.LGD_EAD_ONLY)
