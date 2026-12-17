# Data card

| | |
|---|---|
| Dataset | "All Lending Club loan data", Kaggle `wordsforthewise/lending-club` (current version 3, last updated 2019-04-10) |
| Licence | Labelled **CC0: Public Domain** by the Kaggle uploader. The data was originally downloaded from LendingClub's site, which showed its own terms of use; the uploader does not quote them. The CC0 label is the uploader's, not LendingClub's. |
| Files used | `accepted_2007_to_2018Q4.csv` (2,260,668 loans plus 33 trailing non-loan summary rows with no `issue_d`, 151 columns, listed in `data/columns.txt`). `rejected_2007_to_2018Q4.csv` is downloaded with the archive and not used. |
| Integrity | SHA-256 of the archive and every extracted file in `data/checksums.sha256`. `scripts/fetch_data.py` downloads and verifies them. |
| Snapshot | Latest issue month 2018-12; latest last-payment month 2019-03. `loan_status` is as of the snapshot. |
| Redistribution | Raw data is **never committed**. The repo holds the fetch script, the checksums, the column list and derived outputs only. Test fixtures are synthetic. |
| Uploader's changes | The uploader gzipped the files with pandas and removed the `%` signs from `int_rate` and `revol_util`. |
| Known limits | No monthly payment history, so default timing is approximated from `last_pymnt_d`. Recoveries may include proceeds from charged-off loans sold to debt buyers, and may be incomplete for recent charge-offs. Bureau fields begin in mid-2012, and several begin only after 2013 (see `results/prereg_counts.md`). |
| Scope used | 36-month, individual-applicant loans that meet the credit policy, issued 2013-01 to 2015-12. Details in `docs/preregistration.md`. |
