# Pre-registration amendments

Each entry is dated and committed separately from `docs/preregistration.md` (tag `preregistration`), and says what changed and why. The README lists every entry.

## A1 — 2026-12-17: `funded_amnt` on validation and test (clarification, before any model was fitted)

**What.** In §5, the sentence "`funded_amnt`, `total_rec_prncp`, `recoveries`, `collection_recovery_fee` and `last_pymnt_d` may be read only for train-set defaulters" contradicts §12, which sets the test portfolio's EAD as c × `funded_amnt`. §12 governs `funded_amnt`:
- it is kept for every loan in train, validation and test, as the EAD base;
- it remains excluded from PD features, and the allowlist test still rejects it.

The other four fields are stored only for train defaulters; their values are NULL for every other loan. They do not appear in the validation or test files at all.

**Why.** The P1 code review found the contradiction. `funded_amnt` is the amount set at issuance, so it is known at origination and carries no outcome information. The restriction was written for the post-origination fields.

**Effect on results.** None. No model had been fitted and no outcome had been read when this was written.

## A2 — 2026-12-18: scorecard binning readings and unseen values (clarification, before the test read)

These are choices the §6 text leaves open. They are recorded before the single test read. Each was fixed when the code was written, before any model was fitted, except where noted.

1. **Monotone merge (§6 step 3).** "Merge the adjacent pair with the smallest bad-rate difference" is read as: among the adjacent pairs that break the monotone direction, merge the one with the smallest bad-rate gap. This is the standard reading.
   - The literal alternative merges the smallest gap among all adjacent pairs. The P2 reviewer re-binned train under that alternative: bin counts differ for 35 numeric features (for example annual_inc would have 9 bins instead of 12), and no feature's IV crosses 0.02 either way.
   - The alternative's validation performance was not computed, so this choice was not made by comparing results.
2. **Two-bin minimum (§6).** An own missing bin counts as a bin.
   - The first P2 fit did not count it, and dropped `mths_since_last_record` and `mths_since_recent_revol_delinq` as "fewer than 2 bins".
   - Counting it is the literal reading, and the code now does so. Both features then have IV below 0.02 and are dropped on IV instead. The frozen model is unchanged.
3. **Categorical missing values.** These now follow the same §6 missing rule as numeric features: an own bin if they make up at least 1% of train and contain at least 100 bads, otherwise merged into the bin with the closest bad rate.
   - The first P2 fit treated missing as a level subject to the 1% pooling.
   - The question was latent: no categorical feature has a missing value in train or validation.
4. **Values not seen in train, at scoring time.**
   - **Scorecard, numeric feature with no missing values in train:** a missing value goes to the bin with the most train loans. This applies to 7 of the 16 selected features.
   - **Scorecard, categorical level not seen in train:** it goes to the "other" bin, or to the largest bin if there is no "other" bin.
   - **LightGBM:** a categorical level not seen in train is treated as missing; numeric missing values use LightGBM's learned missing direction.
   - Consequence: the two models can treat the same loan differently. For example, `home_ownership = ANY`, which is absent from 2013 train, appears once in validation.
5. **Correlation tie (§6 step 3 of selection).** `fico_range_high` and `fico_range_low` have identical bins and IV. On an exact IV tie, the feature earlier in column order (`fico_range_low`) is kept.
6. **Points after recalibration.** Points use the as-fitted logit, so 600 points means 50:1 odds on the 2013 fit. After the validation intercept shift (+0.0685), the calibrated odds at 600 points are slightly lower. Ranking and PSI are unaffected.

**Effect on results:** none on the frozen scorecard's features, bins, coefficients or IV-based selection, and none on the GBM, which is byte-identical. No outcome from the test split had been read when this was written.

## A3 — 2026-12-18: reported-only calibration metrics and the grade benchmark (clarification, before the test read)

These are choices §9 leaves open, recorded before the single test read. None of them affects a pass/miss condition.

1. **Hosmer–Lemeshow degrees of freedom.** On the out-of-time test, an independent sample, the statistic is referred to χ² with g = 10 degrees of freedom. This is Hosmer and Lemeshow's convention for external validation. The g − 2 = 8 convention applies only to the development sample. HL is reported, not targeted.
2. **Brier skill reference.** The "base-rate forecast" is the evaluated sample's own observed default rate (the standard climatological reference). BSS is reported, not targeted.
3. **LendingClub sub_grade outside A1–G5.** Such values, or missing ones, are left out of the sub_grade benchmark AUC only, and their count is reported. T3 compares each model's AUC on all labelled loans against the benchmark AUC on the loans that have a valid sub_grade.
4. **Sensitivity view scope.** As §9 says, "every metric" is recomputed under the §2 sensitivity label: T1–T4 and T6, the calibration tables, HL, Brier and the segments. Only PSI and ECL are left out: neither uses labels, so they are the same under both views.

**Effect on results:** none. No outcome from the test split had been read. The review that prompted A3 also moved the validation-vs-test PSI onto train-decile bins and train category levels, as §10 already required. That is a code fix to match the spec, not an amendment.
