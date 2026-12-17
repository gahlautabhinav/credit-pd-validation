# Pre-registration

Written and committed on 2026-12-17, before any modelling code existed, and tagged `preregistration`. No default rate, bad count or good/bad split of any loan subset had been computed when it was tagged.

**Data inspected before the tag**, all by scripts in this repo:
- the CSV column header (`data/columns.txt`);
- the distinct values of `loan_status`, `application_type` and `term`;
- the outputs of `scripts/prereg_counts.py`, written to `results/prereg_counts.md`:
  - loans by issue year and term;
  - the share of loans still Current, In Grace or Late, by issue month;
  - the missing share of each candidate feature, by issue year.

None of these separates good loans from bad.

**Rules.** A target that is missed is reported as a miss. A rule that proves unworkable is changed only in a later, separately committed and dated amendment in `docs/preregistration-amendments.md`, which says what changed and why. The README lists every amendment. Anything decided after the test read is labelled post hoc.

## 1. Data

- **Source.** Kaggle dataset `wordsforthewise/lending-club`, "All Lending Club loan data". The uploader labels it **CC0: Public Domain**. Kaggle shows current version 3, last updated 2019-04-10.
- **Provenance.** The data was originally downloaded from LendingClub's site, which showed its own terms of use. The uploader does not quote those terms, so the CC0 label is the uploader's, not LendingClub's.
- **Raw data is never committed.** `scripts/fetch_data.py` downloads the archive, and `data/checksums.sha256` pins it. The file used is `accepted_2007_to_2018Q4.csv`, SHA-256 `3eae03c2…1f36a` (full hash in the checksum file). It has 151 columns, listed in `data/columns.txt`.
- **Snapshot.** The latest issue month is 2018-12; the latest `last_pymnt_d` is 2019-03. Loan status is as of that snapshot.

## 2. Scope and default definition

- **In scope:**
  - `term` = 36 months;
  - `application_type` = Individual;
  - `loan_status` does not start with "Does not meet the credit policy".
- **Bad (default):** `loan_status` ∈ {Charged Off, Default}.
- **Good:** `loan_status` = Fully Paid.
- **Excluded as unobservable:** Current, In Grace Period, Late (16-30 days), Late (31-120 days). These are counted and reported per issue month.
- **Performance window:** the loan's full 36-month life, up to the snapshot (a lifetime default flag).
- **Sensitivity view** (reported, no target): Late (31-120 days) is counted as bad; In Grace, Late (16-30) and Current stay excluded. T1, T3 and T4 are reported under this view as well. The reason: loans still late at the snapshot are disproportionately future defaults, so dropping them can bias the latest vintages' default rate down. In this data the effect is small, because only 147 test loans are non-terminal.

## 3. Censoring cut-off

- **Rule, fixed before the count was run.** The test window ends at the last 2015 issue month before the first 2015 month in which more than 2% of in-scope loans are non-terminal at the snapshot. The script prints only that share.
- **Result: 2015-12.** No 2015 month exceeds 2%. The cut-off removes 147 non-terminal loans from the test set, and none from train or validation.
- **Reasoning check.** A 36-month loan issued in December 2015 has its last scheduled payment in December 2018, before the March 2019 snapshot.

## 4. Splits (by `issue_d`)

| Split | Issue months | Loans in scope | Excluded non-terminal | Expected labelled n |
|---|---|---:|---:|---:|
| Train | 2013-01 to 2013-12 | 100,422 | 0 | 100,422 |
| Validation | 2014-01 to 2014-12 | 162,570 | 0 | 162,570 |
| Out-of-time test | 2015-01 to 2015-12 | 282,934 | 147 | 282,787 |

**Why train starts in 2013.** Most credit-bureau fields first appear in LendingClub's data in mid-2012. Examples are `acc_open_past_24mths`, `mort_acc`, `bc_util`, `tot_cur_bal` and the `num_*` and `mo_sin_*` counts. They are 100% missing for 2009–2011 issues, partly missing in 2012, and complete in 2013. Keeping 2009–2012 would have dropped 52 of 77 candidate features under the missingness rule in §5. So the 70,753 in-scope loans issued in 2009–2012 were dropped, and train is the 2013 calendar year.

This decision used missing-field counts only. It was taken before any default rate was computed. Issues from 2007–2008 were already out on other grounds: tiny volume, LendingClub's SEC quiet period from April to October 2008, and the relaunch under a new credit policy on 13 October 2008.

**How the splits are used:**
- Train fits both models.
- Validation tunes the GBM, fits the intercept recalibration (§8) and is reported.
- The test set is read once (§12).

## 5. Leakage audit and features

`credit_pd/columns.py` classifies every one of the 151 columns. `tests/test_leakage.py` fails if:
- any column is left unclassified;
- the feature counts differ from the numbers in this section;
- any excluded column, or a feature derived from one (named `<source>__<suffix>`), passes the PD allowlist check `assert_pd_safe`.

Every PD feature matrix goes through `assert_pd_safe`.

### Excluded from PD features
- **Post-origination:**
  - payments: `pymnt_plan`, `out_prncp*`, `total_pymnt*`, `total_rec_*`, `last_pymnt_*`, `next_pymnt_d`;
  - recoveries: `recoveries`, `collection_recovery_fee`;
  - later bureau pulls: `last_credit_pull_d`, `last_fico_range_*`;
  - hardship: `hardship_*`, `deferral_term`, `payment_plan_start_date`, `orig_projected_additional_accrued_interest`;
  - settlement: `debt_settlement_*`, `settlement_*`.
- **LendingClub's own risk price, used as benchmark only:** `grade`, `sub_grade`, `int_rate`.
- **Derived from the risk price or from funding:**
  - `installment`: with `loan_amnt` and `term` it recovers `int_rate`;
  - `funded_amnt_inv`: investor uptake follows the grade;
  - `funded_amnt`: set at issuance, used only as the EAD base.
- **Fair-lending proxies:** `zip_code` and `addr_state`. Excluding them is our interpretation of fair-lending practice, not a cited rule.
- **Joint applications:** `*_joint` and `sec_app_*`. Joint applications are out of scope.
- **Identifiers, free text, filters, constants:**
  - `id`, `member_id`, `url`;
  - `desc`, `title`, `emp_title`;
  - `policy_code`, `term`, `application_type`, `issue_d`, `loan_status`;
  - `disbursement_method`: introduced in 2017, constant in scope.

### LGD, EAD and 12-month-PD calibration only
`funded_amnt`, `total_rec_prncp`, `recoveries`, `collection_recovery_fee` and `last_pymnt_d` may be read **only** for train-set defaulters, and only by the LGD, EAD and 12-month-PD calibration (§10). They are never PD features. The test suite asserts that none of them is in the allowlist.

### Missingness rule (fixed before the counts)
Computed on the train year, 2013:
- drop a feature that is more than 90% missing in any train issue year;
- drop a feature that is more than 50% missing over train, except for "months since" fields (`mths_since_*`, `mo_sin_*`). In those, missing means the event never happened, and missing becomes its own bin.

This drops **14 features**, all 100% missing in 2013 because LendingClub added them later: `open_acc_6m`, `open_act_il`, `open_il_12m`, `open_il_24m`, `mths_since_rcnt_il`, `total_bal_il`, `il_util`, `open_rv_12m`, `open_rv_24m`, `max_bal_bc`, `all_util`, `inq_fi`, `total_cu_tl`, `inq_last_12m`.

### PD features: 63
Origination-time application and bureau fields:
- `loan_amnt`, `emp_length`, `home_ownership`, `annual_inc`, `verification_status`, `purpose`, `dti`;
- `delinq_2yrs`, `earliest_cr_line`, `fico_range_low`, `fico_range_high`, `inq_last_6mths`;
- `mths_since_last_delinq`, `mths_since_last_record`, `open_acc`, `pub_rec`, `revol_bal`, `revol_util`, `total_acc`, `initial_list_status`;
- `collections_12_mths_ex_med`, `mths_since_last_major_derog`, `acc_now_delinq`, `tot_coll_amt`, `tot_cur_bal`, `total_rev_hi_lim`;
- `acc_open_past_24mths`, `avg_cur_bal`, `bc_open_to_buy`, `bc_util`, `chargeoff_within_12_mths`, `delinq_amnt`;
- `mo_sin_old_il_acct`, `mo_sin_old_rev_tl_op`, `mo_sin_rcnt_rev_tl_op`, `mo_sin_rcnt_tl`, `mort_acc`;
- `mths_since_recent_bc`, `mths_since_recent_bc_dlq`, `mths_since_recent_inq`, `mths_since_recent_revol_delinq`;
- `num_accts_ever_120_pd`, `num_actv_bc_tl`, `num_actv_rev_tl`, `num_bc_sats`, `num_bc_tl`, `num_il_tl`, `num_op_rev_tl`, `num_rev_accts`, `num_rev_tl_bal_gt_0`, `num_sats`;
- `num_tl_120dpd_2m`, `num_tl_30dpd`, `num_tl_90g_dpd_24m`, `num_tl_op_past_12m`;
- `pct_tl_nvr_dlq`, `percent_bc_gt_75`, `pub_rec_bankruptcies`, `tax_liens`, `tot_hi_cred_lim`, `total_bal_ex_mort`, `total_bc_limit`, `total_il_high_credit_limit`.

### Fixed transformations
- `earliest_cr_line` becomes months from `earliest_cr_line` to `issue_d` (`earliest_cr_line__months`).
- `emp_length` is parsed: "< 1 year" is 0, "10+ years" is 10, n/a is missing.
- Percent strings are made numeric.
- No other engineered features.

## 6. Scorecard (WoE logistic)

### Weight of evidence
WoE = ln(%good / %bad) per bin, on train only. Higher WoE means lower risk.

### Numeric binning
1. Fine-class into 20 train quantile bins.
2. Set the direction from the sign of the train Spearman correlation between the feature and the bad flag.
3. While the bins are not monotone in bad rate, merge the adjacent pair with the smallest bad-rate difference.
4. Then merge any bin with less than 5% of train or fewer than 100 bads into the neighbour with the closer bad rate.
5. Repeat steps 3 and 4 until both rules hold.

A feature left with fewer than 2 bins is dropped.

### Categorical binning
- Levels below 1% of train are pooled into "other".
- Levels are ordered by train bad rate, then adjacent levels are merged until each bin has at least 5% of train and at least 100 bads.

### Missing values
Missing values get their own bin if they make up at least 1% of train and contain at least 100 bads. Otherwise they are merged into the bin with the closest bad rate. The missing bin is exempt from the monotone rule.

### Selection
1. Keep features with train IV ≥ 0.02.
2. A feature with IV > 0.5 triggers a written leakage review. It is kept if its classification holds.
3. For each pair with |Spearman| > 0.7 between their WoE values, keep the one with the higher IV.
4. Fit an unpenalised logistic regression (statsmodels) of bad on the WoE values.
5. Repeatedly drop one feature and refit, until none qualifies:
   - first, any feature with a wrong-sign (positive) coefficient;
   - otherwise, the feature with the largest p-value above 0.05.

### Points
Score = offset + factor × ln(odds good:bad).
- factor = 20 / ln 2 (PDO 20);
- offset = 600 − factor × ln 50, so 600 points corresponds to 50:1 odds.

## 7. Gradient boosting (LightGBM)

- **Inputs:** the same 63 features in raw form, after the §5 transformations. Categoricals use LightGBM's native handling, and missing values stay native.
- **Tuning budget:** 40 random configurations drawn with seed 42 from this space:

  | Parameter | Range |
  |---|---|
  | `num_leaves` | {15, 31, 63, 127} |
  | `learning_rate` | log-uniform on [0.01, 0.1] |
  | `min_child_samples` | {50, 100, 200, 500} |
  | `feature_fraction` | uniform on [0.5, 1.0] |
  | `bagging_fraction` | uniform on [0.5, 1.0], with `bagging_freq` 1 |
  | `lambda_l2` | log-uniform on [1e-3, 10] |

- **Training:** up to 5,000 rounds, with early stopping after 100 rounds on validation log-loss.
- **Selection:** the configuration with the best validation AUC.
- **No refit on train + validation.** The test set is never used for tuning.

## 8. Calibration approach

Each model is reported two ways:
1. **As fitted on 2013.** It is expected to drift on 2015 because of the change in vintage mix. That drift is a finding, not a bug.
2. **Intercept-only recalibration:** logit(p′) = logit(p) + a, with a fitted by maximum likelihood on the 2014 validation set. This is the primary calibration result.

## 9. Targets (single out-of-time read, 2015 test)

**Anchors:**
- Jagtiani & Lemieux, Philadelphia Fed WP 18-15R, Fig. 10. In-sample logit on 2014–15 LendingClub credit-card and debt-consolidation loans, default defined as 60+ days past due within 24 months: LendingClub grade AUC 0.669; FICO plus controls 0.657; FICO alone 0.587.
- Lessmann et al. (2015) and Gunnarsson et al. (2021): gradient boosting vs logistic regression gaps of roughly +0.01 to +0.05 AUC.

**Not used as anchors:** while setting targets we saw two unaudited GitHub READMEs that report results on this same 2015 split, with AUC around 0.68–0.70. They were not used. Sources: `research/notes/credit-pd-targets/lending-club-benchmarks.md`.

| # | Target | Pass condition |
|---|---|---|
| T1 | Discrimination floor | Scorecard AUC ≥ 0.66 (Gini ≥ 0.32); GBM AUC ≥ 0.67 (Gini ≥ 0.34) |
| T2 | GBM vs scorecard | GBM AUC − scorecard AUC ≥ 0. Reported with a paired bootstrap 95% CI (1,000 resamples, seed 42). The literature expectation, +0.01 to +0.05, is not a pass condition. |
| T3 | vs LendingClub's grade | Each model's AUC ≥ (AUC of `sub_grade`, ranked A1 = 1 … G5 = 35) − 0.02. Beating the grade is not expected, since LendingClub sees more information. |
| T4 | Calibration (recalibrated model) | Test deciles by predicted PD: \|O/E − 1\| ≤ 0.20 in at least 8 of 10 deciles, and overall O/E between 0.90 and 1.10 |
| T5 | Score stability | Score PSI between train and test < 0.25 |
| T6 | Segments | In every segment listed in §11 with at least 500 test bads, each model's AUC ≥ 0.60 |

**Caveat on T1.** The anchor has several differences from this study:
- it does not state a term filter, so it may pool 36- and 60-month loans, and term on its own predicts default well;
- it covers only the credit-card and debt-consolidation purposes;
- its AUCs are in-sample, and were read from a figure.

A 36-month-only, out-of-time model may score lower, so T1 can be missed for these reasons alone.

**Reported, with no target:**
- KS;
- Brier score and Brier skill score against the base-rate forecast; a BSS above 0 is the expectation;
- Hosmer–Lemeshow and per-decile binomial tests (with n near 280k, these reject almost any deviation);
- the as-fitted calibration;
- calibration by LendingClub grade;
- every metric under the §2 sensitivity view.

## 10. Stability (PSI)

- **Score PSI:** computed for each model on train-decile score bins, for train vs test and for validation vs test.
- **Feature PSI:** computed for every selected feature, on WoE bins for the scorecard and on train deciles plus a missing bin for the GBM; levels are used for categoricals.
- Bin shares are floored at 0.0001.
- **Bands:** below 0.1 is stable, 0.1 to 0.25 is monitor, above 0.25 is a significant shift. These bands are reported as the Lewis (1994) rule of thumb, not as a regulatory threshold.
- LendingClub's applicant mix shifted over 2014–15, so a train-vs-test shift is a finding.

## 11. Segments (fixed)

Segments are defined on test loans, and each model is evaluated within every segment:

| Segment | Levels |
|---|---|
| `purpose` | the 5 most common in train, plus other |
| `home_ownership` | RENT, MORTGAGE, OWN, other |
| Origination FICO (`fico_range_low`) | < 680, 680–699, 700–719, 720–749, ≥ 750 |
| Issue quarter | 2015 Q1, Q2, Q3, Q4 |
| `loan_amnt` | < $10k, $10–20k, ≥ $20k |
| `verification_status` | its levels |

## 12. ECL illustration and stress scenario

This is a simplified illustration of expected credit loss, **not** an IFRS 9 staging model and not Basel IRB. Inputs come from train only; the result is applied to the test portfolio at origination.

- **12-month PD.** PD12 = s × lifetime PD, using the recalibrated model.
  - s is the share of 2013 train defaults whose default month falls within 12 months of issue.
  - Default month = months from `issue_d` to `last_pymnt_d`, plus 4. This is when the loan reaches 90 days past due: the first missed payment falls one month after the last payment, and 90 days past due comes about three months later. That matches the 90-days-past-due default point used in this ECL framing (IFRS 9's rebuttable presumption). A defaulter with no `last_pymnt_d` gets month 4.
  - Sensitivity, reported with no target: s under the first-missed-payment convention (plus 1; month 1 when there is no `last_pymnt_d`). That convention moves defaults earlier and makes PD12 higher.
  - This is disclosed as an approximation, because LendingClub publishes no monthly delinquency history.
- **EAD.** EAD = c × `funded_amnt`, where c is the mean over train Charged Off loans of (`funded_amnt` − `total_rec_prncp`) / `funded_amnt`.
- **LGD.** Pooled over train Charged Off loans, EAD-weighted: LGD_i = 1 − (`recoveries` − `collection_recovery_fee`) / (`funded_amnt` − `total_rec_prncp`), clipped to [0, 1].
  - Disclosure: LendingClub sold some charged-off loans to debt buyers, so recoveries can include sale proceeds and may be incomplete. Using only the 2013 vintage limits the incompleteness.
- **ECL.** ECL = PD12 × LGD × EAD, summed per §11 segment and per score decile.
- **Stress scenarios** (each reported as stressed ECL and percentage uplift over baseline):
  1. **Vasicek one-factor.** PD_s = Φ((Φ⁻¹(PD12) + √R · Φ⁻¹(0.96)) / √(1 − R)). This is a 1-in-25-year systematic draw. R is the Basel "other retail" correlation, BCBS Basel Framework CRE31.16: R = 0.03 · w + 0.16 · (1 − w), where w = (1 − e^(−35·PD)) / (1 − e^(−35)).
  2. **PD shock.** PD12 × 1.5, capped at 1.
  3. **LGD shock.** LGD + 0.10, capped at 1.

## 13. Test-read protocol

- One script scores the 2015 test set once with both frozen models and writes every §9–§12 output.
- Each run of it is appended to `results/test_runs.log` with a UTC timestamp, the git commit and its purpose.
- The single pre-registered read is the first entry. Any later read is logged and labelled post hoc.
- Seeds are fixed. Every README number is written by a script, and CI fails if a regenerated number differs.

## Sources

- Jagtiani, J. & Lemieux, C. (2018). *The roles of alternative data and machine learning in fintech lending: evidence from the LendingClub consumer platform.* Federal Reserve Bank of Philadelphia WP 18-15R, Fig. 10; published in *Financial Management* 48(4), 2019.
- Lessmann, S., Baesens, B., Seow, H.-V. & Thomas, L. C. (2015). Benchmarking state-of-the-art classification algorithms for credit scoring: an update of research. *EJOR* 247(1).
- Gunnarsson, B. R., vanden Broucke, S., Baesens, B., Óskarsdóttir, M. & Lemahieu, W. (2021). Deep learning for credit scoring: do or don't? *EJOR* 295(1).
- Lewis, E. M. (1994). *An Introduction to Credit Scoring.* Athena Press. Origin of the PSI bands, as attributed by du Pisanie et al. (2023), arXiv:2303.01227.
- BCBS, Basel Framework, CRE31.16 (retail risk-weight function, other retail exposures).
- LendingClub Corp. 10-K for fiscal 2010 (36-month-only loans before May 2010; relaunch on 13 October 2008).
