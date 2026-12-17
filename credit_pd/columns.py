"""Leakage audit: every column of accepted_2007_to_2018Q4.csv, classified once, before the preregistration tag.

Only PD_FEATURES may reach a PD feature matrix. The post-origination fields in LGD_EAD_ONLY may be read
by the LGD/EAD calibration (train defaulters only), never by a PD model. `assert_pd_safe` enforces it.
"""

# Fields known at origination: application data and the credit-bureau pull made at application.
ORIGINATION_CANDIDATES = (
    "loan_amnt", "emp_length", "home_ownership", "annual_inc", "verification_status", "purpose", "dti",
    "delinq_2yrs", "earliest_cr_line", "fico_range_low", "fico_range_high", "inq_last_6mths",
    "mths_since_last_delinq", "mths_since_last_record", "open_acc", "pub_rec", "revol_bal", "revol_util",
    "total_acc", "initial_list_status", "collections_12_mths_ex_med", "mths_since_last_major_derog",
    "acc_now_delinq", "tot_coll_amt", "tot_cur_bal", "open_acc_6m", "open_act_il", "open_il_12m",
    "open_il_24m", "mths_since_rcnt_il", "total_bal_il", "il_util", "open_rv_12m", "open_rv_24m",
    "max_bal_bc", "all_util", "total_rev_hi_lim", "inq_fi", "total_cu_tl", "inq_last_12m",
    "acc_open_past_24mths", "avg_cur_bal", "bc_open_to_buy", "bc_util", "chargeoff_within_12_mths",
    "delinq_amnt", "mo_sin_old_il_acct", "mo_sin_old_rev_tl_op", "mo_sin_rcnt_rev_tl_op", "mo_sin_rcnt_tl",
    "mort_acc", "mths_since_recent_bc", "mths_since_recent_bc_dlq", "mths_since_recent_inq",
    "mths_since_recent_revol_delinq", "num_accts_ever_120_pd", "num_actv_bc_tl", "num_actv_rev_tl",
    "num_bc_sats", "num_bc_tl", "num_il_tl", "num_op_rev_tl", "num_rev_accts", "num_rev_tl_bal_gt_0",
    "num_sats", "num_tl_120dpd_2m", "num_tl_30dpd", "num_tl_90g_dpd_24m", "num_tl_op_past_12m",
    "pct_tl_nvr_dlq", "percent_bc_gt_75", "pub_rec_bankruptcies", "tax_liens", "tot_hi_cred_lim",
    "total_bal_ex_mort", "total_bc_limit", "total_il_high_credit_limit",
)

# Dropped by the pre-registered missingness rule on the 2013 train year (outcome-blind; results/prereg_counts.md):
# all 14 are 100% missing in 2013 (LC added them later).
DROPPED_MISSINGNESS = (
    "open_acc_6m", "open_act_il", "open_il_12m", "open_il_24m", "mths_since_rcnt_il", "total_bal_il", "il_util",
    "open_rv_12m", "open_rv_24m", "max_bal_bc", "all_util", "inq_fi", "total_cu_tl", "inq_last_12m",
)

PD_FEATURES = tuple(c for c in ORIGINATION_CANDIDATES if c not in DROPPED_MISSINGNESS)

# Lending Club's own risk price: benchmark only.
BENCHMARK = ("grade", "sub_grade", "int_rate")

# Not features, each for a stated reason.
EXCLUDED = {
    # identifiers, free text, constants within scope
    "id": "identifier", "member_id": "identifier (empty)", "url": "identifier",
    "desc": "free text", "title": "free text", "emp_title": "free text, high cardinality",
    "policy_code": "filter only", "term": "filter only (36 months)", "application_type": "filter only (Individual)",
    "issue_d": "split key", "loan_status": "label",
    "disbursement_method": "introduced 2017, constant in scope",
    # derived from the benchmark or from funding
    "installment": "with loan_amnt and term it recovers int_rate",
    "funded_amnt_inv": "investor uptake, follows the grade",
    "funded_amnt": "set at issuance; EAD base only (loan_amnt is the application amount)",
    # fair-lending proxies (interpretive)
    "zip_code": "geography: fair-lending proxy", "addr_state": "geography: fair-lending proxy",
    # joint applications (excluded from scope)
    "annual_inc_joint": "joint application", "dti_joint": "joint application",
    "verification_status_joint": "joint application", "revol_bal_joint": "joint application",
    **{c: "joint application (secondary applicant)" for c in (
        "sec_app_fico_range_low", "sec_app_fico_range_high", "sec_app_earliest_cr_line",
        "sec_app_inq_last_6mths", "sec_app_mort_acc", "sec_app_open_acc", "sec_app_revol_util",
        "sec_app_open_act_il", "sec_app_num_rev_accts", "sec_app_chargeoff_within_12_mths",
        "sec_app_collections_12_mths_ex_med", "sec_app_mths_since_last_major_derog")},
    # post-origination: payments, balances, later bureau pulls, collections, hardship, settlement
    **{c: "post-origination" for c in (
        "pymnt_plan", "out_prncp", "out_prncp_inv", "total_pymnt", "total_pymnt_inv", "total_rec_prncp",
        "total_rec_int", "total_rec_late_fee", "recoveries", "collection_recovery_fee", "last_pymnt_d",
        "last_pymnt_amnt", "next_pymnt_d", "last_credit_pull_d", "last_fico_range_high",
        "last_fico_range_low", "hardship_flag", "hardship_type", "hardship_reason", "hardship_status",
        "deferral_term", "hardship_amount", "hardship_start_date", "hardship_end_date",
        "payment_plan_start_date", "hardship_length", "hardship_dpd", "hardship_loan_status",
        "orig_projected_additional_accrued_interest", "hardship_payoff_balance_amount",
        "hardship_last_payment_amount", "debt_settlement_flag", "debt_settlement_flag_date",
        "settlement_status", "settlement_date", "settlement_amount", "settlement_percentage",
        "settlement_term")},
}

# The only post-origination fields the LGD/EAD and 12-month-PD calibration may read (train defaulters only).
LGD_EAD_ONLY = ("funded_amnt", "total_rec_prncp", "recoveries", "collection_recovery_fee", "last_pymnt_d")

ALL_COLUMNS = ORIGINATION_CANDIDATES + BENCHMARK + tuple(EXCLUDED)


def assert_pd_safe(columns) -> None:
    """Raise if any column outside the PD allowlist reaches a PD feature matrix.

    Derived features are named `<source>__<suffix>` (e.g. `earliest_cr_line__months`) and are checked by source.
    """
    bad = sorted(c for c in columns if c.split("__")[0] not in PD_FEATURES)
    if bad:
        raise ValueError(f"not in the PD feature allowlist: {bad}")
