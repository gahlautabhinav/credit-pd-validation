# credit-pd-validation

Probability-of-default models on LendingClub 36-month loans: a WoE logistic scorecard and LightGBM. Both are validated the way a bank's model-validation team would do it:
- discrimination;
- calibration;
- stability;
- benchmarking against the lender's own grade;
- segment sensitivity.

The project also includes a simplified ECL illustration with stress scenarios.

The whole study was pre-registered and tagged `preregistration` before any model code was written or any default rate was looked at. The 2015 out-of-time test split was read once, and that read is logged in `results/test_runs.log`. Misses are reported as misses.

Every number between `<!-- m:… -->` markers in this file is written by `scripts/render_readme.py` from committed result files. CI fails if any of them drifts.

## Result

**<!-- m:headline -->Both models pass all six pre-registered targets<!-- /m --> on the 2015 out-of-time test (<!-- m:n_test -->282,787<!-- /m --> loans, default rate <!-- m:dr_test -->14.88%<!-- /m -->).** Two caveats come with that headline:
- **The scorecard is marginal.** It missed its AUC floor on 2014 validation (<!-- m:dev_scorecard_val -->0.658<!-- /m -->). It cleared the floor on 2015 by only <!-- m:t1_sc_margin -->0.005<!-- /m -->. It also sits <!-- m:sc_gap_sub_grade -->0.014<!-- /m --> AUC below LendingClub's own sub_grade, which is inside the pre-registered 0.02 margin.
- **The main model-risk finding (High, H1): the PD range is compressed.**
  - Grade E loans defaulted at <!-- m:gE_obs -->32.8%<!-- /m -->, but the models predicted <!-- m:gE_sc -->21.2%<!-- /m --> (scorecard) and <!-- m:gE_gbm -->25.3%<!-- /m --> (GBM).
  - Grade A loans defaulted at <!-- m:gA_obs -->5.4%<!-- /m -->, against <!-- m:gA_sc -->7.7%<!-- /m --> and <!-- m:gA_gbm -->7.0%<!-- /m --> predicted.
  - The decile calibration target T4 cannot see this, because it groups loans by each model's own PD. Grouping by the lender's grade shows it.
  - As a result, ECL for the riskiest grades is understated.

| # | Pre-registered target | Scorecard | GBM | Result |
|---|---|---|---|---|
| T1 | AUC ≥ 0.66 (scorecard) / ≥ 0.67 (GBM) | <!-- m:t1_scorecard -->0.6649<!-- /m --> | <!-- m:t1_gbm -->0.6866<!-- /m --> | <!-- m:t1_scorecard_v -->PASS<!-- /m --> / <!-- m:t1_gbm_v -->PASS<!-- /m --> |
| T2 | GBM − scorecard AUC ≥ 0 (paired bootstrap) | | <!-- m:t2 -->+0.0217<!-- /m --> (95% CI <!-- m:t2_ci -->+0.0200 to +0.0233<!-- /m -->) | <!-- m:t2_v -->PASS<!-- /m --> |
| T3 | AUC ≥ LendingClub sub_grade AUC − 0.02 (sub_grade <!-- m:sub_grade -->0.6786<!-- /m -->) | <!-- m:t1_scorecard -->0.6649<!-- /m --> | <!-- m:t1_gbm -->0.6866<!-- /m --> | <!-- m:t3_scorecard_v -->PASS<!-- /m --> / <!-- m:t3_gbm_v -->PASS<!-- /m --> |
| T4 | Recalibrated: ≥ 8/10 deciles within 20%, overall O/E in [0.90, 1.10] | <!-- m:t4_scorecard -->10/10, O/E 1.092<!-- /m --> | <!-- m:t4_gbm -->10/10, O/E 1.076<!-- /m --> | <!-- m:t4_scorecard_v -->PASS<!-- /m --> / <!-- m:t4_gbm_v -->PASS<!-- /m --> |
| T5 | Score PSI vs train < 0.25 | <!-- m:t5_scorecard -->0.0093<!-- /m --> | <!-- m:t5_gbm -->0.0102<!-- /m --> | <!-- m:t5_scorecard_v -->PASS<!-- /m --> / <!-- m:t5_gbm_v -->PASS<!-- /m --> |
| T6 | AUC ≥ 0.60 in every segment level with ≥ 500 bads (<!-- m:t6_levels -->23<!-- /m --> levels) | min <!-- m:t6_scorecard -->0.6240<!-- /m --> | min <!-- m:t6_gbm -->0.6491<!-- /m --> | <!-- m:t6_scorecard_v -->PASS<!-- /m --> / <!-- m:t6_gbm_v -->PASS<!-- /m --> |

**More results:**
- **Sensitivity view** (loans 31–120 days late at the snapshot counted as bad): AUC <!-- m:sens_scorecard -->0.6647<!-- /m --> / <!-- m:sens_gbm -->0.6865<!-- /m -->. T1–T4 and T6: <!-- m:sens_v -->PASS<!-- /m -->. Only <!-- m:n_nonterminal -->147<!-- /m --> test loans were still unresolved.
- **Stability.** Score PSI from validation to test is <!-- m:psi_val_scorecard -->0.0010<!-- /m --> / <!-- m:psi_val_gbm -->0.0013<!-- /m -->. The largest feature shift against train is `<!-- m:psi_top_feat -->initial_list_status<!-- /m -->` at PSI <!-- m:psi_top -->0.41<!-- /m -->, up from <!-- m:psi_top_2014 -->0.18<!-- /m --> for 2014 (validation dry run). The drift from 2013 builds up year by year.
- **Level drift.** Fitted on 2013, the models under-predict 2015, with as-fitted O/E of <!-- m:t4af_scorecard -->1.156<!-- /m --> / <!-- m:t4af_gbm -->1.135<!-- /m -->. The intercept recalibration on 2014 brings that to the T4 values above.
- **ECL illustration.** Baseline ECL is <!-- m:ecl_rate_scorecard -->2.09%<!-- /m --> / <!-- m:ecl_rate_gbm -->2.29%<!-- /m --> of EAD. Stress uplifts:
  - Vasicek 1-in-25 (Basel CRE31.16 other-retail correlation): <!-- m:up_vasicek1in25_scorecard -->+151.6%<!-- /m --> / <!-- m:up_vasicek1in25_gbm -->+140.4%<!-- /m -->;
  - PD × 1.5: <!-- m:up_pdx15_scorecard -->+50.0%<!-- /m --> and LGD + 10 pp: <!-- m:up_lgd10pp_scorecard -->+11.3%<!-- /m --> (linear by construction, so these are mechanical checks rather than findings).

The full write-up is in [`docs/validation_report.md`](docs/validation_report.md). It covers:
- scope, data and conceptual soundness;
- outcomes and limitations;
- findings rated High/Medium/Low;
- an interpretive mapping to supervisory guidance.

## Disclosures

- **The GBM overfits in development.** Train AUC is <!-- m:dev_gbm_train -->0.779<!-- /m -->, against <!-- m:dev_gbm_val -->0.684<!-- /m --> on validation. Its out-of-time AUC (<!-- m:t1_gbm -->0.6866<!-- /m -->) is no worse than its validation AUC, which suggests the overfitting does not hurt ranking on new vintages.
- **Hosmer–Lemeshow rejects both models.** p ≈ <!-- m:hl_p_scorecard -->1e-97<!-- /m --> / <!-- m:hl_p_gbm -->9e-90<!-- /m -->. At this sample size it rejects almost any deviation, so it is reported but not targeted. The pre-registered calibration test is the T4 tolerance band. Brier skill is <!-- m:bss_scorecard -->0.041<!-- /m --> / <!-- m:bss_gbm -->0.055<!-- /m -->.
- **The ECL is an illustration.** It is not an IFRS 9 / Ind AS 109 staging model: there is no lifetime discounting and no forward-looking overlay. Nothing here claims Basel IRB compliance.
- **Inputs to the ECL**, all from 2013 defaulters:
  - PD12 = <!-- m:s_dpd90 -->0.195<!-- /m --> × lifetime PD. With the first-missed-payment reading the multiplier is <!-- m:s_first -->0.305<!-- /m -->.
  - CCF is <!-- m:ccf -->0.577<!-- /m -->.
  - LGD is <!-- m:lgd -->0.886<!-- /m -->, from <!-- m:n_lgd -->12,378<!-- /m --> charged-off loans.
- **The LGD is high.** It counts only recoveries recorded in the file, at nominal value, with no discounting. The file does not show how LendingClub worked out or sold its charged-off loans, so recoveries may be partial. This has not been checked against LendingClub's disclosures.
- **Independence.** The same author built and validated the models. Two fresh-context AI code reviews ran before the test read; the fixes from the first are listed in commit b6d74e5 and amendment A3. This is a self-assessment written in validation form, not an independent validation.
- **Supervisory guidance.** Federal Reserve SR 26-2 (17 April 2026) supersedes and replaces SR 11-7. The report's mapping uses SR 11-7's validation elements and has not been checked section by section against the SR 26-2 attachment. The mapping to the RBI *Guidance on Regulatory Principles for Model Risk Management, 2026* (paragraphs 7(8), 28–30 and 32) is the author's interpretation.
- **Reproducibility of the test results.** The test read was not re-run, because a second run would be a second test read. Reproducibility rests on two things:
  - on refit in P2 (commit 423515a), the GBM was byte-identical and the scorecard's features, bins, coefficients and recalibration were identical;
  - scoring is deterministic with fixed seeds.
- **Data.** LendingClub accepted loans 2007–2018, from a Kaggle mirror. Raw data is never committed. The licence and provenance caveats are in [`docs/data_card.md`](docs/data_card.md).

## Design

| Choice | Why |
|---|---|
| Train 2013 (<!-- m:n_train -->100,422<!-- /m -->), validation 2014 (<!-- m:n_val -->162,570<!-- /m -->), test 2015 | Out-of-time by issue date. Training on earlier years would have dropped 52 of 77 candidate features under the pre-registered missingness rule. |
| 36-month loans, default judged at maturity | Every loan issued up to the 2015-12 censoring cut-off has reached its 36-month maturity by the 2019 snapshot; loans not yet resolved there are counted and excluded. |
| 63 origination-time features, leakage tests | Every one of the 151 columns is classified in `credit_pd/columns.py`. `tests/test_leakage.py` fails if a post-origination field comes back. LendingClub's grade, sub_grade and interest rate are benchmarks only. |
| WoE scorecard: monotone bins, IV and correlation filters, 600 points at 50:1 odds, PDO 20 | The standard bank scorecard, so the GBM has a transparent challenger to beat. |
| LightGBM: 40 random configurations, validation early stopping, no refit | The tuning budget was fixed before the data was seen. All 40 configurations are in `results/gbm_tuning.csv`. |
| Intercept-only recalibration on validation | Corrects the level without touching the ranking. Both as-fitted and recalibrated calibration are reported. |
| One guarded test read | `scripts/test_read.py` refuses to run on a dirty git tree, refuses a second read, and prepares everything before loading test. It writes all outputs at once. |

## Repository

| Path | What |
|---|---|
| `docs/preregistration.md`, `docs/preregistration-amendments.md` | The frozen study design (tag `preregistration`) and dated amendments A1–A3 |
| `docs/validation_report.md` | The model-validation report |
| `credit_pd/` | Data build (DuckDB), leakage audit, scorecard, GBM, validation metrics, ECL |
| `scripts/` | Fetch, build, fit, the single read, README rendering |
| `models/` | Frozen model parameters (no loan-level data) |
| `results/` | Development figures, the validation dry run, the out-of-time results, the test-read log |
| `tests/` | Leakage, data-build, model, validation and README-drift tests (synthetic fixtures; CI needs no data) |
| `data/` | Column list and raw-file checksums only; the data itself is fetched, never committed |
| `research/notes/` | Cited notes behind the targets and the supervisory-guidance mapping |

## Amendments to the pre-registration

- A1 (2026-12-17): `funded_amnt` is kept on validation and test as the EAD base, clarifying §5 against §12. No effect on results. See `docs/preregistration-amendments.md`.
- A2 (2026-12-18): scorecard binning readings (the monotone-merge rule, the missing bin counting as a bin, categorical missing values) and how each model scores values unseen in training. No effect on the frozen models.
- A3 (2026-12-18): the Hosmer–Lemeshow degrees of freedom on the out-of-time sample, the Brier-skill reference, unknown sub_grades in the benchmark, and the scope of the sensitivity view. These cover reported-only metrics; no pass/miss condition is affected.

## Reproduce

Paths below are for Windows; on Linux or macOS use `.venv/bin/python`.

```bash
py -3.10 -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python scripts/fetch_data.py      # needs a Kaggle API token; verifies data/checksums.sha256
.venv/Scripts/python scripts/build_data.py      # DuckDB → data/{train,val,test}.parquet; checks pinned counts
.venv/Scripts/python scripts/fit_models.py      # train/validation only; writes models/ and results/model_dev.md
.venv/Scripts/python scripts/test_read.py --split val   # dry run of the full suite on validation
.venv/Scripts/python scripts/render_readme.py   # README numbers from results/
.venv/Scripts/python -m pytest                  # CI runs this without data/; data tests are skipped
```

`scripts/test_read.py --split test` has already been run, once. Running it again is refused unless it is labelled `--post-hoc`, and any such run is logged. A local data test counts test-split rows (no outcomes) to confirm n; it is not a test read.

## AI assistance

Claude (Anthropic) helped write code and drafts. Abhinav Gahlaut made the design decisions and reviews all work.

## Licence

MIT, for the code. The data is not part of this repository.
