# credit-pd-validation

Probability-of-default models on Lending Club 36-month loans: a WoE logistic scorecard and LightGBM, validated the way a bank model-validation team would. The validation covers discrimination, calibration, stability, benchmarking against the lender's own grade, and segment sensitivity. It also includes a simplified ECL illustration with a stress scenario.

**Status: pre-registration only.** Everything about the study was fixed before any model code was written or any default rate was looked at, and tagged `preregistration`:
- the default definition and the censoring cut-off;
- the splits (train 2013, validation 2014, out-of-time test 2015);
- the leakage exclusions;
- the binning rules and the GBM tuning budget;
- the targets and the stress scenario.

See `docs/preregistration.md` and `docs/data_card.md`. Results will be added once the single out-of-time test read is done; misses will be reported as misses.

## Amendments to the pre-registration

- A1 (2026-12-17): `funded_amnt` is kept on validation and test as the EAD base (§5 vs §12 clarification). No effect on results. See `docs/preregistration-amendments.md`.
- A2 (2026-12-18): scorecard binning readings (monotone-merge rule, missing bin counts as a bin, categorical missing values) and how each model scores values unseen in training. No effect on the frozen models.
- A3 (2026-12-18): Hosmer–Lemeshow df on the out-of-time sample, the Brier-skill reference, unknown sub_grades in the benchmark, and the scope of the sensitivity view. Reported-only metrics; no pass/miss condition affected.

## Reproduce

```bash
py -3.10 -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python scripts/fetch_data.py      # needs a Kaggle API token; verifies data/checksums.sha256
.venv/Scripts/python scripts/prereg_counts.py   # outcome-blind counts behind the pre-registration
.venv/Scripts/python -m pytest
```

The raw data is never committed (see `docs/data_card.md` for licence and provenance).

## AI assistance

Claude (Anthropic) helped write code and drafts. Abhinav Gahlaut made the design decisions and reviews all work.

## Licence

MIT, for the code. The data is not part of this repository.
