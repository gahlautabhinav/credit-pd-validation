# Lending Club PD benchmarks (published numbers for pre-registered targets)
Run: credit-pd-targets | Date: 2026-12-17 | Mode: track | Confidence: medium (low on Q1 peer-reviewed AUC and Q5 calendar-year volumes)

Tooling note: Firecrawl returned "Insufficient credits" (resets 2026-12-27), so WebSearch/WebFetch/curl were used. Nothing was computed on the Lending Club data; the dataset was not downloaded.

## Objective
Find published numbers (AUC/Gini/KS on Lending Club, LC-grade AUC, LR-vs-GBM gaps, PSI band origin, LC 2007-10 volumes and policy, Basel other-retail correlation) so targets can be set without looking at the project's own data.

## Findings

### Q1. Published out-of-sample AUC/Gini/KS on Lending Club
Peer-reviewed papers: I found NO peer-reviewed paper that reports out-of-time AUC for a 36-month, no-grade/no-int_rate model on LC. This is itself a finding. What I could open:

- Serrano-Cinca, Gutierrez-Nieto, Lopez-Palacios (2015), PLoS ONE, [doi 10.1371/journal.pone.0139427](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0139427). Full text read via fetch tool summary. Data: loans funded 2008-2011, 36-month only (60-month excluded as mostly outstanding, 2007 removed), n=24,449, 2,666 defaults (10.9%). Reports NO AUC; it reports % correctly classified (Table 7), logistic regression, train on 274 matched loans, holdout 3,788 loans from Q3 2011: model with sub_grade only 75.2% holdout (58.8% primary); full model 65.1% holdout (authors call it overfitted). Sub_grade WAS a feature in the models. Table 4: 94.4% of grade A fully paid vs 61.8% grade G. Not usable as an AUC target. Claim vs evidence: accuracy on an imbalanced holdout is not comparable to AUC.
- Malekipirbazari & Aksakalli (2015), Expert Systems with Applications 42(10), 4621-4631, doi 10.1016/j.eswa.2015.02.001. ABSTRACT/SECONDARY ONLY (not opened): claims random forest beats FICO and LC grades at identifying good borrowers; a thesis (secondary) quotes 78% accuracy. No AUC found.
- Emekter et al. (2015), Applied Economics: NOT retrieved. No number recorded.
- Teply & Polena (2020), North American J. of Economics and Finance 51, [IDEAS record](https://ideas.repec.org/a/eee/ecofin/v51y2020ics1062940818302262.html). ABSTRACT ONLY: ranks 10 classifiers on LC; says logistic regression, ANN and LDA are the three best. AUC values not seen.

Non-peer-reviewed (GitHub READMEs; the authors' own claims, pages fetched, unaudited, no one reran them). All are 2015 out-of-time tests; most-comparable to this project:
- parthivkurup/credit-default, [GitHub](https://github.com/parthivkurup/credit-default): 36-month only; train 2012-13, validate 2014, test 2015; grade, sub_grade, int_rate, installment NOT features. Test AUC 2015: LC sub-grade 0.679, logistic regression 0.676 (20 features), LightGBM 0.688 (57 cols, 40 Optuna trials). Validation 2014: sub-grade 0.660, LR 0.667, LightGBM 0.685.
- vaibhavkev/credit-risk, [GitHub](https://github.com/vaibhavkev/credit-risk): 36-month only, issued 2012-2015; train Jan 2012-Jun 2014, validate Jul-Dec 2014, test 2015 (283,026 loans) scored once; grade/sub_grade/int_rate never features. Test: XGBoost (monotone) AUC 0.696 / Gini 0.392 / KS 0.284; LR 0.683 / 0.366 / 0.266; LC int_rate 0.678 / 0.357 / 0.262; LC sub_grade 0.679 / 0.357 / 0.262. XGB minus int_rate +0.018 AUC, paired bootstrap 95% CI [+0.016, +0.020].
- Search-result snippets only (pages not fetched): one repo reports LR 0.698 / XGB 0.703 on 2015 with pricing features, falling to 0.6825 / 0.6919 without int_rate, installment, sub_grade; one reports LR 0.655 vs monotone XGB 0.654; one reports LightGBM 0.703, LR 0.687, sub-grade 0.681 on Jul-Dec 2015. Treat as unverified.

Reading across: with grade/int_rate excluded, out-of-time AUC on LC 36-month 2015 clusters about 0.65-0.70; with pricing features included about 0.70. Calibration of expectations: a Gini floor near 0.30-0.35 (AUC 0.65-0.675) is consistent with the sources; this is reasoning from non-peer-reviewed repos plus Q2, not a proof.

### Q2. LC grade / interest rate as a predictor
- Jagtiani & Lemieux (2019), Financial Management 48(4), 1009-1029; read as Philadelphia Fed WP 18-15R, [PDF](https://www.philadelphiafed.org/-/media/FRBP/Assets/working-papers/2018/wp18-15R.pdf), Figure 10, p.30 (AUC read from the figure image). Loans originated 2014-2015 (cards and debt consolidation purposes), default = at least 60 days past due within 24 months of origination; logit on each set (in-sample ROC, no holdout stated; term filter not stated). AUC: rating grades only 66.86%; FICO only 58.74%; FICO + control factors 65.74%; grade + control factors 68.88%.
- Repos above (unaudited): LC sub_grade 0.679 (two independent 2015 tests), int_rate 0.678 (one test), 2015 36-month.
- Serrano-Cinca 2015 Table 5: defaulted loans average int_rate 12.3% vs 10.8% non-defaulted; sub_grade vs int_rate correlation -0.969 (Table 2).
- Origination FICO alone: 58.74% AUC (Jagtiani & Lemieux). Relevant because fico_range_low/high are allowed features here.

### Q3. Logistic regression / scorecard vs gradient boosting gap
- Lessmann, Seow, Baesens, Thomas, "Benchmarking state-of-the-art classification algorithms for credit scoring: A ten-year update" ([Edinburgh CRC copy](https://crc.business-school.ed.ac.uk/sites/crc/files/2023-10/Benchmarking-State-of-the-Art-Classification-Algorithms-for-Credit-Scoring-Lessmann-Seow-Baesens-and-Thomas.pdf)); this is the AUTHOR PREPRINT, not the EJOR 247(1):124-136 (2015) final version, and numbers may differ from print. 41 classifiers, 7 retail data sets (3 tables read via pdftotext, layout partly garbled). Table 5 AUC, LR vs RF (same data set, in order AC, GC, Bene1, Bene2, UK, PAK): .906/.931, .772/.789, .765/.794, .754/.805, .725/.742, .600/.643. Gaps +0.017 to +0.051 AUC. Table 7 average AUC rank: RF 4.69, LR 11.03, SGB (stochastic gradient boosting) 10.00 (i.e. SGB was not better than LR on AUC rank in that study). GMC column garbled in extraction, not used. No XGBoost/LightGBM; these data sets are small, mostly not LC.
- Gunnarsson, vanden Broucke, Baesens, Oskarsdottir, Lemahieu (2021), "Deep learning for credit scoring: Do or don't?", EJOR 295(1), 292-305; read via [KU Leuven repository copy](https://lirias.kuleuven.be/retrieve/612680) (preprint). Table 4 average AUC rank: XGBoost 2.4, Random Forest 2.9, Logistic Regression 4.1 (p=.078 vs best, not significant); Bayesian comparison: XGBoost practically better than LR in 57.6% of cases on AUC, posterior odds 288; frequentist test found no significant difference between LR and XGBoost. Reports ranks, not AUC magnitudes; I did not extract per-data-set AUC (Figure 5).
- Repos on LC 2015 (unaudited): LightGBM minus LR = +0.012 (parthivkurup), XGB minus LR = +0.013 (vaibhavkev); snippet-only repo: no gap (0.655 vs 0.654).
- Reading across: published gap is small and not consistent: roughly +0.01 to +0.05 AUC, mostly the lower end on large, binned-friendly retail data. A pre-registered "GBM beats scorecard by at least X" target should be modest. (Reasoning, not a source claim.)

### Q4. PSI 0.1 / 0.25 bands: origin
- du Pisanie, Allison, Budde, Visagie (2023), "A critical review of existing and new population stability testing procedures in credit risk scoring", [arXiv 2303.01227](https://arxiv.org/pdf/2303.01227), PDF read via pdftotext, section on PSI: attributes the three-way interpretation (PSI < 0.1 no substantial change; 0.1 to < 0.25 small change; >= 0.25 substantial change) to "Lewis [7]" = E. M. Lewis, An Introduction to Credit Scoring, Athena Press, London, 1994. Siddiqi (2006, Wiley) and Siddiqi (2016/2017) are cited elsewhere in that paper for the IV rule of thumb; in the sentence on PSI bands only Lewis is cited. Yurdakul & Naranjo (2020), Journal of Risk Model Validation 14(4) (not 2018), is cited by that paper as a CRITIC: they argue for asymptotic critical values that depend on sample size and number of groups instead of the rule of thumb; Du Pisanie et al. also criticise the fixed bands.
- No regulator stated the bands in anything I found. This is an absence of evidence from a limited search, not a proof. Secondary search-summary also names Thomas, Edelman, Crook (2002) and Siddiqi as repeaters of the bands; I did not open those books.
- Suggested wording: "industry rule of thumb attributed to Lewis (1994), repeated in scorecard textbooks; not a regulatory threshold; statistically criticised."

### Q5. Lending Club early volumes, 36-month share, quiet period, credit policy
Calendar-year originations for 2007, 2008, 2009, 2010: NOT FOUND in any source I could open. LC reported on a fiscal year ending 31 March. Primary SEC figures:
- FY ended 31 Mar 2009: member loan origination volume $18.2 million; cumulative $33.0 million as of 31 Mar 2009 (10-K, [sec.gov](https://www.sec.gov/Archives/edgar/data/1409970/000095012309014424/c86710e10vk.htm), seen via search snippet only).
- FY ended 31 Mar 2010: $67.1 million; cumulative $100.1 million as of 31 Mar 2010 ([10-K FY2010](https://www.sec.gov/Archives/edgar/data/0001409970/000095012310062067/c02832e10vk.htm), fetched, first 100k characters).
- Cumulative $248.9 million and about 24,940 loans as of 31 Mar 2011 ([10-K FY2011](https://www.sec.gov/Archives/edgar/data/1409970/000095012311062871/c19337e10vk.htm)). FY ended 31 Mar 2012: about $321.0 million ([10-K FY2012](https://www.sec.gov/Archives/edgar/data/1409970/000119312512290153/d368232d10k.htm)); cumulative about $570 million.
- Secondary: a 2010 industry report lists LC at 658 loans in Dec 2009 vs 238 in Dec 2008 ([Online Banking Report, snippet](https://www.digitalbankingreport.com/wp-content/uploads/2017/01/176_OnlineBankingReport_2010_2019_Forecast_CopyrightJan2010.pdf)).
- Implication (my arithmetic, not a source claim): volume is tiny before 2010 and roughly doubles-plus per year; 2007-2009 combined is of the order of tens of millions of dollars (cumulative $100.1M at Mar 2010 includes Apr 2009-Mar 2010's $67.1M).
- 36-month share: per the FY2010 10-K, "As of March 31, 2010, all member loans originated through the LendingClub platform had three-year terms"; five-year terms were first offered on 7 May 2010. So every loan issued before May 2010 is 36-month (share 100%); the 36-month filter only starts removing loans from mid-2010. For later years the share is not stated in the filings I read (FY2011 10-K says terms are 3 or 5 years; loans of $1,000-$15,975 "usually only" three-year).
- Quiet period: Wikipedia (secondary), citing LC's own archived notice and SEC filings: paused new lender registration 8 Apr 2008 ("quiet period"); S-1 filed 20 Jun 2008 for $600 million of Member Payment Dependent Notes; completion of SEC registration announced 14 Oct 2008. LC 10-Ks (primary) confirm the platform "relaunch" on 13 Oct 2008. I did not open the S-1 itself.
- "Does not meet the credit policy": no primary LC definition found. Search snippet (secondary, a fintech blog; page itself could not be re-fetched) says a policy_code column was added, with value 2 for loans to borrowers below current policy (FICO about 640-659 vs 660 minimum for code 1). Primary evidence: LC 10-Ks state a minimum FICO of 660 and that the credit policy cannot change without WebBank's consent. The link from the loan_status string to policy_code 2 and the FICO range is UNVERIFIED here; check the dataset data dictionary at fetch time (without downloading raw data into git).

### Q6. Basel retail "other retail" asset correlation
- Primary: BCBS Basel Framework, CRE31 "IRB approach: risk weight functions", para CRE31.16 ("Other retail exposures"; "correlation to vary with PD"), [bis.org CRE31](https://www.bis.org/basel_framework/chapter/CRE/31.htm), version with image files CRE31_20220101_15/16.svg; text read via curl, formulas read by rendering the SVG images.
- Correlation: R = 0.03 * (1 - e^(-35*PD)) / (1 - e^(-35)) + 0.16 * (1 - (1 - e^(-35*PD)) / (1 - e^(-35))). Hence R falls from 0.16 at PD=0 to 0.03 as PD rises (min 0.03, max 0.16); at PD = 1 it equals 0.03.
- Capital requirement in the next formula (same paragraph): K = [LGD * N( G(PD)/sqrt(1-R) + sqrt(R/(1-R)) * G(0.999) )] - PD*LGD. No maturity adjustment for retail (CRE31.13). Other two retail functions: residential mortgage CRE31.14, qualifying revolving CRE31.15.
- Caveat: the printed paragraph number in the 2004 Basel II text differs (the web search did not confirm "paragraph 332"); cite the Basel Framework CRE31.16.

## What is NOT known / contradictions
- No peer-reviewed AUC for a 36-month, no-grade, out-of-time LC model. The numbers usable are GitHub READMEs (unaudited).
- Lessmann ten-year update is the preprint; EJOR final figures not checked. Gunnarsson: ranks only.
- Calendar-year LC originations 2007-2010: not found. 36-month share after May 2010: not found.
- policy_code 2 / "Does not meet the credit policy" definition: secondary snippet only.
- Emekter (2015) and Malekipirbazari (2015) AUC: not obtained.
- Jagtiani & Lemieux AUCs are in-sample logit fits on a 2014-15 sample (term not stated), so not strictly out-of-sample; read from a figure image.
- Contradiction: one repo (snippet) finds LR = monotone XGB (0.655 vs 0.654) while two fetched repos find +0.012 to +0.013 for GBM.

## What this means for credit-pd-validation
Pre-register modest targets: out-of-time AUC about 0.66-0.70 (Gini about 0.32-0.40) without grade/int_rate; GBM minus scorecard about 0.00-0.02 AUC; LC grade benchmark about 0.67-0.68 AUC; PSI bands labelled as Lewis (1994) rule of thumb, not regulatory. Because 36-month is 100% of loans before May 2010 and volume before 2010 is tiny, starting the train window in 2009 or later is low-cost.

## Sources (all, deduplicated)
- Serrano-Cinca et al. 2015 PLoS ONE: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0139427
- Malekipirbazari & Aksakalli 2015 (abstract/secondary): doi 10.1016/j.eswa.2015.02.001
- Teply & Polena 2020 (abstract): https://ideas.repec.org/a/eee/ecofin/v51y2020ics1062940818302262.html
- Jagtiani & Lemieux, Phila. Fed WP 18-15R: https://www.philadelphiafed.org/-/media/FRBP/Assets/working-papers/2018/wp18-15R.pdf (published: Financial Management 48(4), 2019)
- Lessmann et al. preprint: https://crc.business-school.ed.ac.uk/sites/crc/files/2023-10/Benchmarking-State-of-the-Art-Classification-Algorithms-for-Credit-Scoring-Lessmann-Seow-Baesens-and-Thomas.pdf ; EJOR record: https://econpapers.repec.org/RePEc:eee:ejores:v:247:y:2015:i:1:p:124-136
- Gunnarsson et al. 2021 (preprint): https://lirias.kuleuven.be/retrieve/612680 ; EJOR record: https://econpapers.repec.org/RePEc:eee:ejores:v:295:y:2021:i:1:p:292-305
- du Pisanie et al. 2023: https://arxiv.org/pdf/2303.01227 (cites Lewis 1994; Siddiqi 2006, 2016; Yurdakul & Naranjo 2020 JRMV 14(4))
- GitHub: https://github.com/parthivkurup/credit-default ; https://github.com/vaibhavkev/credit-risk
- LC 10-Ks: FY2009 https://www.sec.gov/Archives/edgar/data/1409970/000095012309014424/c86710e10vk.htm ; FY2010 https://www.sec.gov/Archives/edgar/data/0001409970/000095012310062067/c02832e10vk.htm ; FY2011 https://www.sec.gov/Archives/edgar/data/1409970/000095012311062871/c19337e10vk.htm ; FY2012 https://www.sec.gov/Archives/edgar/data/1409970/000119312512290153/d368232d10k.htm
- Wikipedia LendingClub (secondary, quiet period dates): https://en.wikipedia.org/wiki/LendingClub
- Online Banking Report 2010: https://www.digitalbankingreport.com/wp-content/uploads/2017/01/176_OnlineBankingReport_2010_2019_Forecast_CopyrightJan2010.pdf
- BCBS Basel Framework CRE31: https://www.bis.org/basel_framework/chapter/CRE/31.htm
