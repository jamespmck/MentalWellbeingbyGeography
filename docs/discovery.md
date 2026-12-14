# What did the earlier data add?

Good Measure • Australian community evidence • December 2026

Open [the offline tool](../outputs/community/CommunityEvidence.html) and choose **Wellbeing & investment**. Select an outcome, then compare the local model with the original benchmark. The local model is the default because it leaves service activity out of the expected share. A difference is a question to investigate. It cannot tell you which service to fund.

## Results of the rebuild

These are mean absolute errors in percentage points, with whole Primary Health Networks (PHNs) held out. Lower values indicate closer agreement with the historical reference. The two ridge columns compare the effect of expanding local inputs while keeping the method fixed. The two combined columns compare the old and full sets using an average of three models.

| Reference | Eligible SA2s | 25 ridge | Local ridge | 25 combined | Full combined |
|---|---:|---:|---:|---:|---:|
| High or very high adult K10 distress | 2,271 | 0.801 | 0.655 | 0.811 | 0.591 |
| Census long-term mental health condition | 2,345 | 0.749 | 0.581 | 0.692 | 0.607 |
| Any 12-month disorder | 2,270 | 1.702 | 1.261 | 1.488 | 1.190 |
| Anxiety disorder | 2,269 | 1.455 | 1.251 | 1.382 | 1.191 |
| Affective disorder | 2,223 | 0.707 | 0.707 | 0.664 | 0.639 |
| Mental and physical comorbidity | 2,269 | 0.559 | 0.329 | 0.489 | 0.370 |
| Moderate severity | 2,243 | 0.642 | 0.347 | 0.529 | 0.385 |
| Severe severity | 2,260 | 0.444 | 0.361 | 0.400 | 0.355 |

The effect of adding regional data varied. For distress, adding SA3 context to the local model lowered error to 0.646. Adding SA4 context as well raised it to 0.670. The wider structural model averaged 0.698. Adding SA3 activity to that model reduced error to 0.551. Service use can reflect need, service supply and barriers to access simultaneously. It is unsuitable as independent evidence of need or of a program's effect.

Check the [remoteness results](../outputs/wellbeing/discovery_remoteness.csv) for the selected model. For example, local distress error averaged 0.65 across 1,396 Major Cities SA2s and 1.26 across just six Very Remote SA2s. Source exclusions limit generalisation. Lower errors on an ABS modelled outcome can reflect reconstruction of the original model. Shared Census inputs and physical conditions in the comorbidity definition are particular concerns.

## Which earlier work was recovered?

The December v02 selection register contained 477 retained entries. A duplicate remoteness field left 476 distinct columns, including 15 missingness indicators. The original analysis had already filtered areas for its binary outcome. This rebuild starts with all 2,454 geographic 2021 SA2s, reconstructs comparable measures and selects a separate cohort for each outcome. The old R analysis remains available for replication.

Filter [the source register](../outputs/wellbeing/source_register.csv) on a populated v02_family for all 476 earlier columns. It records the disposition of fields from the working tables. The [feature catalogue](../outputs/wellbeing/feature_catalogue.csv) records the 502 public candidate measures, their periods, sources, construction and availability. The new set is a reconstruction with additional variables and exclusions. It is not the old count plus 26.

| Candidate block | Count | Interpretation |
|---|---:|---|
| Earlier compact benchmark | 25 | Geography, population, economic circumstances, housing, social factors and physical health |
| Additional local measures | 307 | Census tables and QuickStats, care, disability, language, mobility, education, family structure, housing, SEIFA, population change, employment and incomes |
| Regional context | 45 | Nine measures for each SA3, SA4, council area, PHN and linked local health district or equivalent |
| AIHW activity | 101 | Eleven 2021–22 SA3 rates and 45 each for SA4s and PHNs across 2018–19 to 2020–21 |
| Allocated data sensitivity test | 24 | December 2021 social security and NDIS measures on converted boundaries |

Regional context averages at least two other SA2s with data, excluding the focal area. Dominant links approximate overlapping boundaries. Regional activity retains the parent rate for each linked area. Do not sum those rates or infer local receipts. LHD links are incomplete. The matched local and LHD ridge comparisons in the download use the same linked subset. The national screen drops low-coverage fields. Selected PHIDU measures were examined separately in a local analysis. The public model and downloads omit those values.

The research excludes direct outcome fields, later releases outside the reference window, benefits and fees as predictors. Migration in 2022 enters only the distress analysis. The Census analysis also excludes 2021–22 SA3 activity and December 2021 allocations. Identity and birthplace measures were excluded. Other measures, including language and geography, can proxy identity. Never interpret a ranking as a judgement about a group.

## What was tested?

The [outcome audit](../outputs/wellbeing/outcomes.csv) covers the Census, the National Health Survey and eight series from the [ABS National Study of Mental Health and Wellbeing](https://www.abs.gov.au/statistics/health/mental-health/national-study-mental-health-and-wellbeing/2020-2022). The study series cover people aged 16–85 in scope in 2020–22. Workbook checks cover counts, proportions, bases, flags, relative errors and source intervals. Estimates need a base of at least 100, relative error below 25% and no caution flag. The project requires 300 eligible areas per model. Substance use had zero and mild severity had one. This describes estimate quality and says nothing about actual prevalence. See the [benchmark and investment guide](wellbeing.md) for Census and K10 definitions.

Each eligible SA2 is predicted once per validation design. Five groups hold out whole dominant PHNs. A second five-group exercise holds out whole SA4s for ridge and Elastic Net. These tests ask about transfer across areas in the same historical period. They cannot validate forecasts. Regional inputs may be shared across folds when geography systems overlap.

Within each training fold, keep columns observed in at least 75% of areas with at least three distinct values. Impute training medians, standardise and remove near-duplicates at absolute correlation 0.995 in source order. Ridge uses penalty 25. Elastic Net uses a 75% L1 mix and 2.5% of the fold's zero-solution penalty. The reduced model uses its nonzero terms. The combined models average ridge, random forest and gradient boosting. The full model includes activity and excludes the allocated block. A separate model tests penalised regional intercepts. New groups receive no fitted intercept adjustment.

* [Model comparisons](../outputs/wellbeing/experiments.csv) give fold and pooled errors. Bias is expected minus reference. Mean inputs on pooled rows average the fold counts. Elastic Net reports active terms.
* [Area results](../outputs/wellbeing/held_out.csv) give fold, held-out group, reference and predictions. A blank can indicate an untested method or an unmatched area. In the tool, difference is reference minus expected. Catchments require all component areas and use outcome-specific bases.
* [Screening](../outputs/wellbeing/screening.csv) gives each period-eligible variable's status in each PHN fold. [Stability](../outputs/wellbeing/stability.csv) reports selection frequency, mean standardised coefficient and change in held-out error over three shuffles per fold. The tool lists at most 20 positive changes for variables selected in at least three folds. Correlated variables can substitute for each other. These exploratory rankings have no causal interpretation.
* [Run metadata](../outputs/wellbeing/discovery.json) records settings and checksums. The [release manifest](../outputs/wellbeing/manifest.json) also covers the original benchmark.

## Decisions for a board or advocacy group

1. Start with the dated source estimate, denominator, quality and coverage. Check whether local disability, housing and mental health experience is represented. Seek lived experience and evidence on waits, referrals, travel, eligibility and unmet requests.
2. Compare the local expectation and typical validation error. The average error is neither a confidence interval nor a significance threshold. Check sensitivity to model choice before investigating an apparent difference.
3. Compare whole-SA3 public benefits with regions experiencing similar distress. Medicare and prescription benefits cover only part of investment. They omit many community, hospital, disability and housing supports. A lower amount cannot establish a funding shortfall.
4. Test program options with documented incremental costs and outcomes under conservative and optimistic assumptions. The planner optimises only among the proposals entered. True return requires evidence of what would happen without the program. A positive wellbeing outcome requires an independent measure. Keep experimental estimates out of public briefs.
