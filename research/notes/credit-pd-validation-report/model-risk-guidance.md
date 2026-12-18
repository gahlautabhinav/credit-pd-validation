# Model risk guidance: SR 11-7 / SR 26-2, RBI, IFRS 9
Run: credit-pd-validation-report | Date: 2026-12-18 | Mode: track | Confidence: medium-high (IFRS 9 paragraph text is medium: standard itself is paywalled)

Tooling note: Firecrawl had 0 credits (resets 2026-12-27), so WebSearch/WebFetch/curl were used.

## Objective
Primary-source citations to map `docs/validation_report.md` sections to SR 11-7 and current RBI model-risk guidance, plus IFRS 9 paragraph references for 12-month ECL and the 30/90 dpd presumptions.

## Findings

### 0. HEADLINE: SR 11-7 is no longer in force. It was superseded on 2026-04-17.
- Fed SR 26-2 "Revised Guidance on Model Risk Management", 17 Apr 2026. The page lists SR 11-7 (4 Apr 2011) and SR 21-8 as superseded; the letter says the revised guidance "supersedes and replaces SR letter 11-7". Attachment: "Supervisory Guidance on Model Risk Management", joint Fed/FDIC/OCC. [SR 26-2](https://www.federalreserve.gov/supervisionreg/srletters/sr2602.htm), [attachment PDF](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf). Opened in full (12 pp, text extracted).
- OCC Bulletin 2026-13, 17 Apr 2026, "Model Risk Management: Revised Guidance". It rescinds OCC Bulletin 2011-12, the Comptroller's Handbook "Model Risk Management" booklet, OCC Bulletin 1997-24 (credit scoring models) and OCC 2021-19. [OCC 2026-13](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-13.html). Opened; HTML text extracted.
- FDIC: press release and FIL "agencies revise interagency model risk management guidance" (FIL number reported as FIL-15-2026 by the search tool; not verified). The search snippet says it rescinds FIL-22-2017 and FIL-27-2021. Snippet only. [FDIC](https://www.fdic.gov/news/financial-institution-letters/2026/agencies-revise-interagency-model-risk-management-guidance)
- The Fed's SR 11-7 landing page `.../srletters/sr1107.htm` returns 404 at the modern path. The original is still hosted at `https://www.federalreserve.gov/boarddocs/srletters/2011/sr1107.htm`, and the PDF at `.../boarddocs/srletters/2011/sr1107a1.pdf` (21 pages, opened in full). Page title there: "Supervisory Letter SR 11-7 on guidance on Model Risk Management -- April 4, 2011". I did not check whether that page carries a "superseded" banner.
- Effective date of SR 26-2: not stated on the SR page. One EY summary (secondary, search snippet) says 2027; unconfirmed. Not checked in the OCC bulletin text.
- SR 26-2 is explicitly non-binding. Verbatim: "This guidance does not set forth enforceable standards or prescriptive requirements; accordingly, non-compliance with this guidance will not result in supervisory criticism against a banking organization." (Section I, p.2; footnote 1 keeps supervisory action possible for violations of law or unsafe practices.) Expected most relevant to banks over $30 billion in assets (Section II).
- Implication: citing "SR 11-7" as current guidance is wrong as of Dec 2026. Cite it as the 2011 guidance, superseded by SR 26-2, and say which one each mapping refers to. SR 11-7 remains the more detailed text and is still the common industry reference. SR 26-2 is much shorter (12 pp vs 21).

### 1a. SR 11-7 (2011): structure and key sentences (primary, PDF opened in full)
Contents: I Introduction (p1); II Purpose and Scope (p2); III Overview of Model Risk Management (p3); IV Model Development, Implementation, and Use (p5); V Model Validation (p9); VI Governance, Policies, and Controls (p16); VII Conclusion (p21).
- Validation core elements (Section V, "Key Elements of Comprehensive Validation", p.11): "An effective validation framework should include three core elements: Evaluation of conceptual soundness, including developmental evidence; Ongoing monitoring, including process verification and benchmarking; Outcomes analysis, including back-testing."
- Conceptual soundness (V.1, p.11): "This element involves assessing the quality of the model design and construction. It entails review of documentation and empirical evidence supporting the methods used and variables selected for the model. Documentation and testing should convey an understanding of model limitations and assumptions." Also "The relevance of the data used to build the model should be evaluated to ensure that it is reasonably representative of the bank's portfolio or market conditions".
- Sensitivity analysis (V.1, p.11): "banks should employ sensitivity analysis in model development and validation to check the impact of small changes in inputs and parameter values on model outputs to make sure they fall within an expected range."
- Ongoing monitoring (V.2, p.12-13): "This program should include process verification and benchmarking. Process verification checks that all model components are functioning as designed. It includes verifying that internal and external data inputs continue to be accurate, complete, consistent with model purpose and design, and of the highest quality available."
- Benchmarking (V.2, p.13): "Benchmarking is the comparison of a given model's inputs and outputs to estimates from alternative internal or external data or models." "Discrepancies between the model output and benchmarks should trigger investigation... differences do not necessarily indicate that the model is in error." For credit risk models, examples include "models from vendor firms or industry consortia and data from retail credit bureaus".
- Outcomes analysis (V.3, p.13-15): "a comparison of model outputs to corresponding actual outcomes." "Back-testing is one form of outcomes analysis; specifically, it involves the comparison of actual outcomes with model forecasts during a sample time period not used in model development and at an observation frequency that matches the forecast horizon or performance window of the model." Comparison "generally done using expected ranges or statistical confidence intervals around the model forecasts."
- Independence / effective challenge (III, p.4; V, p.9-10): "A guiding principle for managing model risk is 'effective challenge' of models, that is, critical analysis by objective, informed parties who can identify model limitations and assumptions and produce appropriate changes." "Validation involves a degree of independence from model development and use."
- Data quality: Section IV (p.6) calls for "rigorous assessment of data quality and relevance" in development. Page-level verification of that sentence is by line position only (about p.6).
- Limitations: Section V (p.9): validation "also identifies potential limitations and assumptions, and assesses their possible impact." Section VI (p.21 area) requires an "accessible synopsis of model and validation results, including major limitations and key..." Documentation section (p.19-20) also covers limitations.

### 1b. SR 26-2 attachment (2026): structure and key sentences (primary, opened in full)
Sections: I Introduction; II Purpose and Scope; III Overview of Model Risk and Model Risk Management; IV Model Development and Model Use; V Model Validation and Monitoring (subsections "Components of Model Validation": Conceptual Soundness, Outcomes Analysis, Ongoing Model Monitoring); VI Governance and Controls (Roles and Responsibilities, Model Inventory, Documentation); VII Vendor and Other Third-Party Products. 12 pp.
- Important structural change: SR 26-2 no longer lists benchmarking, process verification or sensitivity analysis as named validation elements. "Benchmarking to other models" appears only inside Conceptual Soundness ("other assessments--such as interpretability measures or benchmarking to other models--may be more practical"). The three headed components are Conceptual Soundness, Outcomes Analysis, Ongoing Model Monitoring (p.8-9). Process verification and sensitivity analysis do not appear in the text I extracted.
- V (p.7): "Model validation evaluates whether models perform as expected and includes an assessment of a model's reliability and its limitations."
- Conceptual Soundness (p.8): "Validating conceptual soundness involves assessing and documenting model design (including key modeling choices, assumptions, qualitative judgments, and data selection), construction, and developmental testing."
- Outcomes Analysis (p.9): "Outcomes analysis compares model outputs to corresponding real-world outcomes to assess model performance relative to model objectives and business use." It "can take many forms, including ... standalone activities such as back-testing or outlier analysis."
- Ongoing Model Monitoring (p.9): "evaluation of the extent to which a model is performing as expected given potential changes in products, exposures, activities, clients, data relevance, or market conditions."
- Testing in development (IV, p.6): "Testing may include a range of activities, from out-of-sample and out-of-time testing, to a comparison of alternative assumptions and methodologies, to a critical assessment of data quality, relevance, and inputs." This is the closest official wording to the project's out-of-time design.
- Effective challenge (III, p.5): "the critical analysis conducted by objective experts who evaluate model risk and effect appropriate changes throughout the model lifecycle". Requires "sufficient independence to maintain objectivity".
- Independence is softened (V, p.8): "The quality of validation process depends on the rigor and effectiveness of the review rather than on organizational structure". Roles section (VI, p.10) flags conflicts of interest between development and validation groups.
- Model definition (II, p.3): "a complex quantitative method, system, or approach that applies statistical, economic, or financial theories to process input data into quantitative estimates"; excludes deterministic rule-based processes.
- Whole guidance is risk-tiered ("commensurate with that risk"), so a portfolio validation can say its depth is scaled to a single-model, non-production setting.

### 2a. RBI model risk: FINAL guidance exists, issued 3 Dec 2026 (15 days before today)
- Title: "Guidance on Regulatory Principles for Model Risk Management, 2026". Reference DoR.ORG.REC.271/26-01-001/2026-27. Date 3 December 2026. Issued by RBI Department of Regulation (signed Chief General Manager). URL: https://rbi.org.in/scripts/Bs_viewcontent.aspx?Id=5240. (A second ID, 5089, also appears in search results with the same title; not opened, so unclear whether it is a draft or a duplicate.) Opened via WebFetch, which returns a model-summarised view, so paragraph numbers are reliable but wording below is short quotes plus paraphrase. Verify wording against the PDF before quoting more.
- It is Guidance, not a Master Direction. Para 5: read with RBI Directions; if inconsistent, the applicable Directions prevail. Effective date: none stated in the text seen.
- Repeals/supersedes (para 60): Chapter 3 "Credit Risk Models" of the "Guidance Note on Credit Risk Management" of 12 Oct 2002.
- Applicability (para 4): commercial banks (incl. foreign), SFBs, payments banks, LABs, RRBs, co-operative banks, NBFCs in all four layers, AIFIs, ARCs, credit information companies.
- Structure: Ch I Preliminary (A Introduction 1-3; B Applicability 4-6; C Definitions 7); Ch II Governance (MRM Policy 8-9; Board 10; Board committees 11; Senior management 12-13); Ch III Model Risk Management (three lines of defence 14-16; A Tiering 17-19; B Inventory and Documentation 20-23; C Consumer protection 24); Ch IV Lifecycle (A Selection and Development 25-27; B Validation 28-32; C Approval 33-34; D Deployment and Ongoing Monitoring 35-36; E Change management 37-40; F Continuity/decommissioning 41-42); Ch V Specific Models (A Third-party 43-47; B AI models 48-59); Ch VI Repeal 60.
- Para 7(3) definition: any method, system or approach that applies assumptions and analytical theories or techniques (incl. AI) to turn inputs into outputs such as estimates, predictions or scores; deterministic rule-based methods excluded.
- Para 16: on an ongoing basis "whether a model continues to perform as intended", using benchmarking, backward-looking and forward-looking approaches.
- Paras 17-19: risk-based tiering by materiality and complexity; tier drives validation intensity; reviewed at least annually.
- Para 28: "All models should be subject to independent validation by the RE."
- Para 29 (paraphrase): validation covers inputs (data, assumptions, limitations), conceptual and design soundness, performance, and alignment with intended use.
- Para 30: validation before and after deployment, after modification, on triggers, and "periodically as specified in the MRM Policy". No fixed frequency.
- Para 31: validation outcomes documented. Para 32: validation reports or key findings go to RMCB/MRMC within three months of completion (paraphrase).
- Para 23: comprehensive documentation for all models, depth by tier. Para 20: no model used unless in the inventory. Paras 35-36: reproducible, stable production outputs; ongoing monitoring of all deployed models.
- Para 43: back-testing, output stability and robustness analysis named as alternative validation for third-party models with opaque internals. No stand-alone back-testing paragraph for in-house models was seen in the summarised view.
- Secondary: a Vinod Kothari commentary PDF exists (https://vinodkothari.com/wp-content/uploads/2026/12/RBI-Model-Risk-Management-Guidance-with-Checklist.pdf), not opened. It claims a narrower model definition than the draft and no fixed 10-year retention rule. Snippet only.

### 2b. The draft
- Title: "Regulatory Principles for Management of Model Risks in Credit", Draft Circular for Comments. URL: https://rbi.org.in/scripts/bs_viewcontent.aspx?Id=4479 (also https://website.rbi.org.in/documents/87730/14317374/Draft+Circular+-+Regulatory+Principles+for+Management+of+Model+Risks+in+Credit.pdf). I did NOT open it. The user recalled August 2024; one search summary said "June 2026", and the two disagree. UNVERIFIED date and reference number. The draft is superseded by the Dec 2026 final guidance for citation purposes; cite only the final.
- Title changed between draft (credit-specific) and final (all models, incl. AI).

### 2c. RBI ECL: FINAL directions issued 27 Apr 2026, effective 1 Apr 2027
- Title: "Reserve Bank of India (Commercial Banks - Asset Classification, Provisioning and Income Recognition) Directions, 2026". RBI/DOR/2026-27/398; DOR.STR.REC.No.6/21.06.011/2026-27. Date 27 April 2026. Effective 1 April 2027 (para 2). URL: https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13400. Opened (first ~121k characters read through summary; paragraph numbers below are from that view; short quotes only).
- Applies to commercial banks (banking companies excl. SFBs, payments banks, LABs), corresponding new banks and SBI.
- 12-month ECL: defined in para 6(8) ("the portion of lifetime ECL that represent the expected credit losses..."); also paras 18, 25(1), 45.
- Stage 2 / 30 dpd: paras 25(2), 28, 33-36; para 33: "when contractual payments are more than '30 days past due'". SICR criteria must be documented (para 29).
- 90 dpd / NPA: paras 6(5), 6(17), 8(1)-(3), 25(3); para 8(1): overdue "more than ninety days in respect of a term loan".
- Floors: para 82 product-wise stage-wise floors (e.g. secured retail 0.40% Stage 1, 5% Stage 2); para 96 12-month PD floor 0.03%; para 97 backstop LGD 65% secured / 70% unsecured.
- Benchmarks: para 71 ("a bank may use suitable benchmarks, which shall be periodically validated").
- LGD: para 99 "The computation or estimation of LGD shall be subject to internal validation by an independent team."
- Model validation (Chapter V, Section G): para 130 "A bank shall put in place a robust model validation framework... duly documented", eight areas (scope and summary, inputs, methodology, use, monitoring and maintenance, access and change controls, model inventory, tests). Para 131: validated before implementation; "the bank shall perform post-implementation back-testing to compare predictions with actual outcomes"; recalibration "triggered by explicit numerical indicators"; post-model adjustments documented and validated. Para 123: lifecycle includes independent validation; each model has a "prospectus" of methodology, limitations, initial validation outcomes. Para 133: "Monitoring frequency shall align with model complexity and tiering".
- Gap: I did not read the tail from character 100000 onward in full detail, only the summary of it. No separate fixed "periodic validation" frequency seen. EAD-specific validation not seen.
- Scope caveat: this applies to commercial banks. The Lending Club project is not a bank; the mapping is by analogy.
- Ind AS 109: sources (secondary: ICRA, KPMG, Regnology, via search snippets) describe this as an IFRS 9-aligned prudential ECL framework with transition to 31 Mar 2031 and a draft in Oct 2025; they do not say Ind AS 109 applies directly to banks. Not opened: https://kpmg.com/in/en/insights/2026/05/expected-credit-loss.html. Treat the draft date and transition end date as unverified.

### 3. IFRS 9 paragraph references
The standard text on ifrs.org is behind an IFRS Digital subscription (confirmed: html-standards page returns a subscription notice). Verified via IFRS Foundation staff papers that quote the standard:
- 5.5.11 (30 dpd): quoted verbatim in the ITG staff paper: "Regardless of the way in which an entity assesses significant increases in credit risk, there is a rebuttable presumption..." (the sentence continues in the paper, truncated in my extract; the 30 days content is confirmed by the paper's own gloss: "a rebuttable presumption that a significant increase in credit risk has occurred when financial assets are more than 30 days past due"). Source: IFRS Foundation, Transition Resource Group for Impairment, Staff Paper Agenda ref 1 "Significant increases in credit risk", 16 Sep 2015. https://www.ifrs.org/content/dam/ifrs/meetings/2015/september/itg/impairment-of-financial-instruments/ap1-significant-increases-in-credit-risk.pdf (opened, text extracted).
- Para 7.2.20 transition relief also mentions 5.5.11 (same paper).
- 12-month ECL: IASB CMAC paper, Oct 2022 (PIR of IFRS 9 Impairment, Phase 1) says 12-month ECLs "are expected shortfall in all contractual cash flows given probability of default occurring in next 12 months not expected cash shortfalls in next 12 months". Paragraph reference B5.5.43 for this point comes from a secondary summary only (not seen in a primary text by me). Recognition requirement is para 5.5.5 (12-month ECL for stage 1): the number is from my knowledge and from the search tool, NOT verified in a primary text. https://www.ifrs.org/content/dam/ifrs/meetings/2022/october/cmac/ap4-cmac-pir-ifrs-9-impairment.pdf
- B5.5.37 (90 dpd default presumption): secondary only (search summary of Big Four/IFRS community pages): "default does not occur later than when a financial asset is 90 days past due, unless an entity has reasonable and supportable information to demonstrate that a more lagging default criterion is more appropriate." IFRS 9 does not define default. Not confirmed from a primary page.
- Action before citing: pull paragraph text from a licensed copy or the IFRS Foundation "IFRS 9 Financial Instruments" PDF, or cite the RBI directions (para 6(8), 33, 8(1)) which I did open.

## Suggested mapping (INTERPRETIVE, mark as such in the report)
| Report section | SR 11-7 (2011, superseded) | SR 26-2 (2026) | RBI Model Risk Guidance (3 Dec 2026) |
|---|---|---|---|
| Scope | II Purpose and Scope; III (purpose, materiality) | II; III | Ch I paras 4-7; tiering 17-19 |
| Data | IV (data quality, relevance); V.1 (data representativeness); V.2 process verification | IV (testing: data quality); V Conceptual Soundness (data selection) | para 29 (inputs, data) |
| Conceptual soundness | V.1 | V "Conceptual Soundness" | para 25-27 development; 29 |
| Outcomes analysis | V.3 incl. back-testing | V "Outcomes Analysis" | paras 16, 29-30; ECL Directions para 131 |
| Benchmarking, sensitivity, stability (PSI) | V.1 sensitivity; V.2 benchmarking, monitoring | V "Ongoing Model Monitoring" | para 16, 36; ECL Directions 71, 133 |
| Limitations | III, V, VI documentation | V (reliability and its limitations) | para 29; ECL Directions para 123 |
| Findings and ratings, effective challenge | III, V independence | III effective challenge | paras 28, 31-32 |
The finding-rating scale (high/medium/low) is not specified in any source seen; it is the project's own choice.

## What is NOT known / contradictions
- RBI draft date: user recalled Aug 2024, search tool said June 2026; draft not opened; reference number unknown.
- RBI Id=5089 vs Id=5240: both titled "Guidance on Regulatory Principles for Model Risk Management, 2026"; only 5240 opened.
- RBI model risk guidance has no stated effective date in the text seen; whether anything is mandatory beyond "Guidance" status is unclear.
- SR 26-2 effective date unconfirmed (EY snippet says 2027).
- FDIC FIL number not verified.
- IFRS 9 5.5.5, B5.5.37, B5.5.43 not verified from primary text.
- RBI WebFetch views were model-summarised; do not treat quoted fragments beyond those given as verbatim without opening the PDF.
- ECL Directions Chapter V Section G not fully read.

## What this means for the credit-pd-validation project
Cite SR 26-2 (April 2026) as the current US guidance and SR 11-7 as its 2011 predecessor, and cite the RBI Dec 2026 Guidance (DoR.ORG.REC.271/26-01-001/2026-27) as the current Indian model-risk text. Map to the RBI ECL Directions, 2026 for the ECL illustration only by analogy, since they apply to commercial banks from 1 Apr 2027.

## Sources (deduplicated)
- Fed SR 26-2 page: https://www.federalreserve.gov/supervisionreg/srletters/sr2602.htm (opened)
- SR 26-2 attachment PDF: https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf (opened in full)
- OCC Bulletin 2026-13: https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-13.html (opened)
- FDIC FIL 2026: https://www.fdic.gov/news/financial-institution-letters/2026/agencies-revise-interagency-model-risk-management-guidance (snippet only)
- SR 11-7 landing: https://www.federalreserve.gov/boarddocs/srletters/2011/sr1107.htm (opened title only); PDF https://www.federalreserve.gov/boarddocs/srletters/2011/sr1107a1.pdf (opened in full)
- RBI Guidance on Regulatory Principles for Model Risk Management, 2026: https://rbi.org.in/scripts/Bs_viewcontent.aspx?Id=5240 (opened, summarised view)
- RBI draft: https://rbi.org.in/scripts/bs_viewcontent.aspx?Id=4479 (not opened)
- RBI Commercial Banks APPIR Directions 2026: https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13400 (opened, summarised view, partial)
- IFRS Foundation TRG staff paper, 16 Sep 2015: https://www.ifrs.org/content/dam/ifrs/meetings/2015/september/itg/impairment-of-financial-instruments/ap1-significant-increases-in-credit-risk.pdf (opened)
- IFRS Foundation CMAC paper, Oct 2022: https://www.ifrs.org/content/dam/ifrs/meetings/2022/october/cmac/ap4-cmac-pir-ifrs-9-impairment.pdf (opened)
- Secondary / snippet only: Vinod Kothari RBI MRM checklist PDF; KPMG India ECL (May 2026); ICRA; Regnology; Orrick, KPMG US, Protiviti and EY on SR 26-2; IFRS community / PwC pages on B5.5.37.
