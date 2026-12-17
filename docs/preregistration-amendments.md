# Pre-registration amendments

Each entry is dated and committed separately from `docs/preregistration.md` (tag `preregistration`), and says what changed and why. The README lists every entry.

## A1 — 2026-12-17: `funded_amnt` on validation and test (clarification, before any model was fitted)

**What.** In §5, the sentence "`funded_amnt`, `total_rec_prncp`, `recoveries`, `collection_recovery_fee` and `last_pymnt_d` may be read only for train-set defaulters" contradicts §12, which sets the test portfolio's EAD as c × `funded_amnt`. §12 governs `funded_amnt`:
- it is kept for every loan in train, validation and test, as the EAD base;
- it remains excluded from PD features, and the allowlist test still rejects it.

The other four fields are stored only for train defaulters; their values are NULL for every other loan. They do not appear in the validation or test files at all.

**Why.** The P1 code review found the contradiction. `funded_amnt` is the amount set at issuance, so it is known at origination and carries no outcome information. The restriction was written for the post-origination fields.

**Effect on results.** None. No model had been fitted and no outcome had been read when this was written.
