# Model validation report: LendingClub 36-month PD models

| | |
|---|---|
| Models | (1) WoE-binned logistic scorecard, 16 features; (2) LightGBM, configuration 21 of 40 |
| Use | Probability of default to maturity for 36-month unsecured consumer loans; input to an ECL illustration |
| Development data | LendingClub accepted loans, issued in 2013 (train) and 2014 (validation) |
| Out-of-time test | 2015 issues, read once on 2026-12-18 at 11:24:47 UTC (`results/test_runs.log`), at commit 52f959e |
| Pre-registration | `docs/preregistration.md`, tag `preregistration`; amendments A1–A3 in `docs/preregistration-amendments.md` |
| Overall rating | **Fit for illustrative use, with conditions** (see section 7) |

This is a portfolio project. It shows how a bank's model-validation team would document a PD model. It does not claim Basel IRB compliance, it is not an IFRS 9 / Ind AS 109 staging model, and no lender uses it.

Each number in this report is copied from `results/test/summary.json` and `results/test/report.md`, which `scripts/test_read.py` produced at commit f4b73b1. Development numbers come from `results/model_dev.md`.

**On independence.** The same developer built and validated these models. The checks were two fresh-context AI code reviews run before the test read, plus the pre-registration. RBI's 2026 guidance defines a model validator as "independent of model development or ownership or use". This report does not meet that standard. Read it as a first-line self-assessment written in second-line form.

---

## 1. Scope

**In scope.** The two PD models above, the intercept-only recalibration fitted on 2014 (§8), and the ECL illustration with its stress scenarios (§12).

**Out of scope:**
- LGD and EAD modelling beyond the single pooled estimates in §12;
- IFRS 9 staging and lifetime-ECL discounting;
- forward-looking macro overlays;
- implementation in production systems;
- fair-lending and bias testing;
- 60-month loans.

**Population:**
- 36-month loans;
- application type Individual;
- loan status not prefixed "Does not meet the credit policy".

**Label (§2):**
- bad = Charged Off or Default;
- good = Fully Paid;
- loans still Current, In Grace Period or Late at the snapshot carry no label.

**Sensitivity view.** Late (31–120 days) counts as bad.

---

## 2. Data

| Split | Issue years | Loans in scope | Labelled | Default rate |
|---|---|---:|---:|---:|
| Train | 2013 | 100,422 | 100,422 | 12.33% |
| Validation | 2014 | 162,570 | 162,570 | 13.73% |
| Out-of-time test | 2015 | 282,934 | 282,787 | 14.88% |

- **Source and integrity.**
  - The source is the Kaggle mirror of the LendingClub file. Its SHA-256 is checked before every build (`data/checksums.sha256`).
  - The raw data is not redistributed.
  - The realised split sizes match the pre-registered counts exactly (`results/data_counts.md`). This was checked again just before the test read.
- **Censoring.**
  - The censoring cut-off is 2015-12. A 36-month loan issued after the snapshot minus 36 months cannot have a final outcome.
  - In 2015, 147 loans were still non-terminal at the snapshot. They are excluded from the primary label. The sensitivity view adds the Late (31–120) loans among them back as bads.
- **Leakage audit (§5).**
  - All 151 columns are classified in `credit_pd/columns.py`.
  - 63 PD features are known at origination.
  - Post-origination fields (payments, recoveries, last-payment dates, settlement and hardship flags) are excluded.
  - `assert_pd_safe` runs on every feature matrix, and `tests/test_leakage.py` fails if a post-origination field comes back.
  - LendingClub's own grade, sub_grade and interest rate are benchmarks only. They are not features.
- **Missingness.** 14 candidates were dropped by a missingness rule fixed before any counts were taken (§5). They are all installment and revolving trade-line bureau fields that are largely missing in the 2013 training vintage.

---

## 3. Conceptual soundness

**Default definition.** Default is judged at maturity, so it is not the Basel 90-days-past-due definition at a 12-month horizon. That is a deliberate choice: the 2013 training data has no payment history beyond the last payment date. The 12-month PD needed for ECL is derived in §12 from the timing of past defaults.

**Scorecard.** The method is standard WoE / IV:
- 20 quantile fine bins, merged until the bad rate is monotone;
- at least 5% of train and 100 bads per bin;
- features kept if IV ≥ 0.02;
- of any pair with |Spearman| > 0.7, only the one with higher IV kept;
- logit pruning, removing wrong-signed coefficients first, then those with p > 0.05.

The 16 features that survive all have the expected sign (all WoE coefficients are negative). The leading features are FICO, income, total credit limit, bankcard open-to-buy and DTI. No feature had IV above 0.5, which was the threshold for a leakage review. The points scale is 600 points at 50:1 odds with a PDO of 20.

**Gradient boosting.**
- 40 random configurations were tried, with seed 42.
- Each used early stopping on validation log-loss.
- The selection rule, the highest validation AUC, was fixed in advance.
- The model was not refit after selection. All 40 configurations are logged in `results/gbm_tuning.csv`.
- **The train AUC of 0.779 against 0.684 on validation shows clear overfitting.** That the out-of-time test AUC (0.687) is no worse than validation suggests the overfitting does not hurt ranking on new vintages.

**Recalibration.** The recalibration is an intercept-only shift fitted on 2014 (scorecard +0.0685, GBM +0.0661). It moves the PD level and leaves the ranking unchanged.

**Assumption to note.** Both models learn from one vintage (2013). Any change between 2013 and 2015 in how LendingClub priced, verified or listed loans is outside what the models saw. Section 4.3 shows where that matters.

---

## 4. Outcomes analysis (out-of-time 2015, single read)

### 4.1 Pre-registered targets

| # | Target | Scorecard | GBM | Result |
|---|---|---|---|---|
| T1 | AUC ≥ 0.66 (scorecard) / ≥ 0.67 (GBM) | 0.6649 | 0.6866 | PASS / PASS |
| T2 | GBM − scorecard AUC ≥ 0 | | +0.0217 (95% CI +0.0200 to +0.0233) | PASS |
| T3 | AUC ≥ LendingClub sub_grade AUC − 0.02 (sub_grade 0.6786) | 0.6649 | 0.6866 | PASS / PASS |
| T4 | Recalibrated: ≥ 8/10 deciles with \|O/E − 1\| ≤ 0.2, overall O/E in [0.90, 1.10] | 10/10, O/E 1.092 | 10/10, O/E 1.076 | PASS / PASS |
| T5 | Score PSI against train < 0.25 | 0.0093 | 0.0102 | PASS / PASS |
| T6 | AUC ≥ 0.60 in every segment level with ≥ 500 bads (23 levels) | min 0.6240 | min 0.6491 | PASS / PASS |

All six targets pass for both models. On validation the scorecard had missed T1 (0.6580). On 2015 it passes by 0.005.

### 4.2 Discrimination and benchmarking

| Model | AUC | Gini | KS |
|---|---:|---:|---:|
| Scorecard | 0.6649 | 0.3297 | 0.2385 |
| GBM | 0.6866 | 0.3732 | 0.2703 |
| LendingClub sub_grade (benchmark) | 0.6786 | 0.3573 | 0.2619 |

- The GBM beats LendingClub's own sub_grade by 0.008 AUC.
- The scorecard falls 0.014 short of the sub_grade and passes T3 only because of the 0.02 margin.
- Both models are in the range published for LendingClub data: Jagtiani & Lemieux (2018) and the Lessmann et al. (2015) benchmark range (see the targets note in `research/`).

### 4.3 Calibration

| | Scorecard | GBM |
|---|---:|---:|
| Overall O/E, as fitted (2013 level) | 1.156 | 1.135 |
| Deciles within 20%, as fitted | 6/10 | 7/10 |
| Overall O/E, recalibrated on 2014 | 1.092 | 1.076 |
| Largest decile \|O/E − 1\|, recalibrated | 0.147 | 0.168 |
| Deciles with binomial p < 0.05, recalibrated | 9/10 | 8/10 |
| Hosmer–Lemeshow (χ², 10 df) | 483.5, p < 0.001 | 447.1, p < 0.001 |
| Brier / Brier skill against the 2015 base rate | 0.1215 / 0.041 | 0.1197 / 0.055 |

- Default rates rose from 12.3% (2013) to 13.7% (2014) to 14.9% (2015). Fitted on 2013, both models under-predict 2015 by 14–16%. The 2014 recalibration closes about 40% of that gap.
- With 283,000 loans, HL and the per-decile binomial tests reject almost any deviation. They are reported, not targeted (amendment A3). The tolerance band in T4 is the pre-registered test.

**By LendingClub grade (recalibrated PD):**

| Grade | n | Observed | Scorecard | GBM |
|---|---:|---:|---:|---:|
| A | 70,100 | 5.4% | 7.7% | 7.0% |
| B | 91,645 | 11.9% | 12.6% | 12.1% |
| C | 77,348 | 19.4% | 16.7% | 17.2% |
| D | 32,668 | 26.2% | 19.2% | 21.3% |
| E | 9,424 | 32.8% | 21.2% | 25.3% |
| F | 1,358 | 42.4% | 24.5% | 28.9% |
| G | 244 | 46.3% | 26.9% | 33.1% |

The models' PD range is compressed: they over-predict grade A and under-predict grades D–G. The T4 deciles, which are built on each model's own PD, do not show this. Grouping by the lender's grade does. The grade appears to carry risk information that the 63 origination features do not: LendingClub's pricing, its own bureau data and its verification decisions. This is finding H1.

### 4.4 Stability

| Score PSI | vs train (2013) | vs validation (2014) |
|---|---:|---:|
| Scorecard | 0.0093 | 0.0010 |
| GBM | 0.0102 | 0.0013 |

Bins are train deciles, with Lewis (1994) bands: below 0.1 stable, 0.1–0.25 monitor, 0.25 or more a significant shift. These bands are a convention, not a regulatory threshold.

Feature PSI of 0.1 or more for 2015 against train. The 2014 column comes from the validation dry run (`results/dryrun_val/psi.csv`), on the same train-decile bins:

| Feature | Used by | 2013 → 2014 | 2013 → 2015 | Band (2015) | 2014 → 2015 |
|---|---|---:|---:|---|---:|
| initial_list_status | GBM | 0.177 | 0.412 | significant shift | 0.049 |
| verification_status | GBM | 0.164 | 0.223 | monitor | 0.023 |
| mths_since_last_record | GBM | 0.111 | 0.160 | monitor | 0.027 |
| num_tl_120dpd_2m | GBM | 0.112 | 0.155 | monitor | ≤ 0.016 |

All 16 scorecard features stay below 0.06 against train. The four shifts were already in the monitor band by 2014, and each grew further in 2015. Each year-on-year step is small (no feature reaches 0.1 from 2014 to 2015), but the drift from the 2013 training base accumulates. The file has no data dictionary, so this report does not explain the business cause of the `initial_list_status` shift. It is a change in the population mix, not an error in the data.

### 4.5 Segments and sensitivity

- Discrimination is weakest in the lower FICO bands for both models:
  - FICO below 680: AUC 0.624 (scorecard) and 0.649 (GBM).
  - FICO 680–699: 0.630 and 0.653.
- Every level with at least 500 bads clears 0.60. The full table is in `results/test/primary/segments.csv`.
- In 2015 one home-ownership level ("other") has a single loan; it is not tested.

**Sensitivity view (Late 31–120 counted as bad):**
- 282,848 labelled loans, 42,150 bads, default rate 14.90%.
- AUC is 0.6647 (scorecard) and 0.6865 (GBM).
- T1–T4 and T6 all pass, with the same conclusions.
- With only 147 non-terminal loans in 2015, censoring does not change the result.

---

## 5. ECL illustration and stress (§12)

This is a simplified illustration. It is not IFRS 9 staging, it applies no lifetime discounting and it has no forward-looking macro overlay.

**Inputs, all calibrated on 2013 train defaulters:**
- **12-month share.** 19.5% of lifetime defaults fall within 12 months. The default month is taken as the last payment plus 4 months, i.e. 90 days past due. As a sensitivity, using the first missed payment (last payment plus 1 month) gives 30.5%.
- **CCF.** Outstanding principal at default is 0.577 × the funded amount.
- **LGD.** Pooled and EAD-weighted, 0.886, from 12,378 charged-off loans.
- **PD12** = 0.195 × recalibrated lifetime PD. ECL = PD12 × LGD × EAD.

| 2015 portfolio, 282,934 loans, EAD $2.09bn | Scorecard | GBM |
|---|---:|---:|
| Baseline ECL, as % of EAD | 2.09% | 2.29% |
| Vasicek 1-in-25 (Basel CRE31.16 other-retail correlation, q = 0.96) | +151.6% | +140.4% |
| PD × 1.5 | +50.0% | +50.0% |
| LGD + 10 pp | +11.3% | +11.3% |

- The Vasicek stress raises low-PD loans the most in relative terms. FICO 750 and above has the largest uplift (+228% scorecard, +225% GBM); FICO below 680 has the smallest (+132%, +123%).
- PD × 1.5 and LGD + 10 pp are linear by construction. Their uplifts are mechanical checks, not findings.
- Because of the grade under-prediction in 4.3, baseline ECL for grades D–G is understated.

Breakdowns by segment and PD decile are in `results/test/ecl_*.csv`.

---

## 6. Limitations

1. **One training vintage (2013).** The level drift (4.3) and the feature shifts (4.4) follow from this. Training on more vintages would have required dropping 52 of the 77 candidate features under the missingness rule (pre-registration, option B).
2. **Default to maturity, not 90 dpd at 12 months.** The 12-month PD rests on one timing ratio from 2013, offset by 4 months for 90 dpd. Under the first-missed-payment reading the ratio is 0.305 instead of 0.195, which moves baseline ECL by about 56%. That reading is the largest single source of model uncertainty in the ECL.
3. **LGD is a single pooled number** from nominal recoveries. It has no discounting, no workout costs beyond the collection fee, and no segmentation.
4. **Selection bias.** Only accepted loans are observed; there is no reject inference.
5. **Unseen-value conventions (amendment A2).**
   - Scorecard: a category not seen in training goes to "other" or the largest bin; a missing value goes to the missing bin when one exists, otherwise to the largest bin.
   - GBM: an unseen category is treated as missing.
   - In 2015 these conventions affect very few loans. One case is home_ownership "other" (1 loan).
6. **Independence.** See the note at the top of this report. The pre-registration, the single read and the logged test access are this project's substitute for an independent validator.
7. **No production checks.** Implementation, data lineage in a production system, override monitoring and change control were not assessed.

---

## 7. Findings

| ID | Rating | Finding | Evidence | Recommendation |
|---|---|---|---|---|
| H1 | **High** | The PD range is compressed. Both models under-predict the riskiest LendingClub grades: grade E is observed at 32.8% against 21.2% (scorecard) and 25.3% (GBM). They also over-predict grade A. | 4.3 grade table | Before any use in loss estimates: recalibrate on a grade-stratified basis or add the lender grade as an overlay, then retest calibration by grade. ECL for grades D–G is understated until then. |
| M1 | Medium | The default rate drifts upward across vintages: as-fitted O/E is 1.16 / 1.14 on 2015. The 2014 recalibration leaves O/E at 1.09 / 1.08, close to the 1.10 tolerance. | 4.3 | Recalibrate the intercept at least once a year on the latest matured vintage; set a monitoring trigger at O/E outside [0.95, 1.05]. |
| M2 | Medium | The scorecard is weaker than the lender's own sub_grade (0.6649 against 0.6786) and passes T1 by only 0.005. | 4.1, 4.2 | Use the scorecard for explanation and challenge, and the GBM for ranking. Revisit the feature set once 2015+ bureau fields can be used. |
| M3 | Medium | `initial_list_status` shows a significant shift (PSI 0.41 against train); `verification_status` is in the monitor band (0.22). Both are GBM inputs. | 4.4 | Monitor feature PSI quarterly. Run a model with `initial_list_status` removed to confirm the GBM does not depend on that mix. |
| L1 | Low | The GBM overfits in development (train AUC 0.779 against 0.684 on validation and 0.687 out of time). | 3 | Ranking on later vintages is unaffected. Next time, tighten regularisation in the search space. |
| L2 | Low | HL and the per-decile binomial tests reject at n = 283k. | 4.3 | No action. These are reported only; the T4 tolerance is the pre-registered test. |
| L3 | Low | The ECL rests on single pooled CCF and LGD values and one 12-month timing ratio. | 5, 6 | Use a segmented LGD and a 12-month PD from a hazard model if the ECL is extended. |

No finding changes a pre-registered pass or miss. No finding was found by reading the test split more than once.

---

## 8. Mapping to supervisory guidance (interpretive)

These mappings are the author's interpretation, not supervisory text.

| This report | Fed SR 11-7 (2011): core validation elements | RBI MRM Guidance 2026 |
|---|---|---|
| 2 Data; 3 Conceptual soundness | Evaluation of conceptual soundness, including developmental evidence | Para 29: inputs (data, assumptions, limitations) and soundness (conceptual and design) |
| 4.1–4.3, 4.5 Outcomes; 5 ECL | Outcomes analysis, including back-testing and benchmarking | Para 29: performance, and the model's alignment with intended use |
| 4.4 Stability; M1, M3 recommendations | Ongoing monitoring | Para 30: validation before and after deployment, after modification, on triggers and periodically |
| 7 Findings | Effective challenge | Para 32: validation findings to the board risk committee or MRMC within three months |
| Independence note | Validation independent of development | Para 7(8) and para 28: independent validation of all models |

**Sources, all checked against primary pages on 2026-12-18:**
- **Federal Reserve SR 26-2**, *Revised Guidance on Model Risk Management* (17 April 2026).
  - It "supersedes and replaces SR letter 11-7".
  - The column above uses SR 11-7's three validation elements because interviewers and older bank policies still use that vocabulary. The mapping has not been checked section by section against the SR 26-2 attachment.
- **RBI**, *Guidance on Regulatory Principles for Model Risk Management, 2026*, DoR.ORG.REC.271/26-01-001/2026-27 (3 December 2026). It applies to commercial banks, NBFCs in the base, middle, upper and top layers, and other regulated entities.
- **RBI**, *Commercial Banks – Asset Classification, Provisioning and Income Recognition Directions, 2026*, RBI/DOR/2026-27/398 (27 April 2026, effective 1 April 2027).
  - Chapter III covers ECL-based provisioning; Chapter V covers principles for model risk management under ECL.
  - This project's ECL is an illustration and does not apply these Directions.
- **BCBS**, Basel Framework CRE31.16. This is the source of the other-retail correlation used only in the Vasicek stress. Nothing here claims IRB compliance.
- **IFRS 9 Financial Instruments, section 5.5 (impairment)**, and its Indian equivalent Ind AS 109. These are cited for context only; no staging is modelled.
