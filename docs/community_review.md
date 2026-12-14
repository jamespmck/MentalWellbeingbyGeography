# Mental wellbeing by geography review

Good Measure • 14 December 2026 • Australian community edition

## Decision

Use the [offline community tool](../outputs/community/CommunityEvidence.html) and its [guide](community_guide.md) for place-based evidence. Keep the June modelling checkpoint for research. The strongest local evidence for disability and mental health together is a direct Census cross-tabulation. For housing, use published homelessness counts at the relevant geography. Neither provides a count of people requiring a specific program.

The release contains 2,454 local areas, 340 published statistical regions, 547 council or unincorporated housing entries and 31 Primary Health Networks. NDIS records are separate and dated. All figures are historical. Only the NDIA source was refreshed externally for this review.

## Findings and changes

| Priority | Evidence reviewed | Response in this release |
|---|---|---|
| Critical | The master has 2,473 rows, including 19 non-geographic entries. The main research view selects 2,342 local areas with a mental health outcome. It retains 32 double-star and 28 single-star any-disorder estimates. | Use positive-area geographies. Preserve Census and housing evidence for the 112 geographic SA2s without an estimate. Apply separate reliability rules to each model series. |
| Critical | The June full-geography candidate table included a PHN mental disorder count and share derived from the study outcome. Its PHN denominator also depends on study coverage. A split between rows can carry outcome information across training and test areas. | The v02 build removes the outcome-derived PHN fields. Both R runs use a fixed Census subset, with whole networks held out. Community outputs exclude research scores. No program funding or individual decisions should use those predictions. |
| Critical | The June higher-geography preparation script averaged rows with the same generated feature name. The original PHN key omitted financial year and demographic breakdowns. For PHN101 the historical wide Medicare patient rate is 101.2 per 1,000, the mean of ten years. The source reports 104 in 2024–25. | Rebuild the annual PHN series from the AIHW ZIP with explicit provider, financial year, measure and geography checks. Preserve separate patient and service rates. |
| High | The homelessness workbook contains place-of-enumeration counts. Three geographic areas with zero Census usual residents have positive homelessness counts. For 312 of 340 SA3s the sum of adjusted local counts differs from the published regional total. | Match the complete unique set of trimmed SA2 and SA3 names. Use published regional and council totals. Identify custom sums and avoid incompatible rates. |
| High | The June Census master omitted G19 and G21. Multiplying marginal rates would assume independence and would miss measured overlap. G25 also has its own published total. | Use raw profile counts and table-specific denominators. Include G21, youth, unpaid support, transport, language, housing and volunteering. Separate counts from non-response. |
| High | Council boundaries split local areas. In 340 geographic SA2s the largest council covers under 99% of land. Health district equivalents cover NSW, SA and WA only in the project bridge. | Council names and PHN links are hints. No proportional allocation of residents from land shares. No national health district comparison. |
| High | NDIA source codes refer to 2016. Historical March 2025 files repeat some geography codes under different state labels. Counts can be suppressed. | Use two September snapshots from the September 2026 publication. Check uniqueness within each date, retain suppressed strings, omit non-geographic residuals and avoid a join to 2021. |
| High | The gap registers document no validated national extract of fees, accessible hours, workforce vacancies, waiting times, neighbourhood centres, language-matched provision or commissioned funding at local level. | Provide prompts for local evidence, funding assumptions, time to service and accountability. Separate organisational outcomes and proposed capacity from historical context. |
| Medium | The README described excluded data, while Git tracks data and uses LFS. Some methodology notes reference retired outputs. Research scripts include machine-specific paths. | Add a portable self-contained file, data dictionary, source hashes, relative-path builder and repeatable tests. Keep historical outputs separate. |

## Verification

* [Raw reconciliation](../outputs/community/raw_reconciliation.csv) compared every file under data/raw with the v15 freeze. All 457 recorded SHA-256 values matched. There were 43 additions and no missing or changed freeze entries. Additions include subsequent project work as well as the new NDIA files.
* [Research inventory](../outputs/community/research_inventory.csv) streamed 57 processed CSVs in the local checkpoint, totalling 4,451,011 rows, including ten new research tables and registers. There were no duplicate headers, ragged rows or Unicode replacement characters. Entirely blank columns include 73 in the Census access table, 45 in the cultural table and seven in its modelling view. Unioned AIHW schemas also have empty fields. Blankness alone does not establish an error. Distinct first-column values are informative only when the first column is a key.
* [Build audit](../outputs/community/audit.json) records the actual inputs, Census fields, row counts and missing values. All published rows for both displayed model series matched the original workbook across count, base, percentage, lower and upper confidence limits, RRMSE and flag. Missing ERP affected 37 areas in 2021 and 34 in 2025. Population change is omitted when either end is missing or the 2021 base is below 100.
* Canada Bay reproduces the ABS workbook calculation from five SA2s. The estimate is 11,899 of 69,747, with RRMSE 9.6% and a 95% confidence interval of 13.9–20.3%. The test uses the workbook figures independently of the live calculation.
* Automated checks covered every geographic SA2, benchmark arithmetic, missing and small denominators, real zeroes, eligibility flags, repeat selection, invalid codes, individual and combined exports, regional data, budget and follow-up calculations, suppressed NDIS values, offline operation in Chrome, mobile width and print visibility. They do not establish screen-reader conformance or replace testing with community users.

| Model status after publication rules | Any disorder | Severe |
|---|---:|---:|
| Available without caution flag | 2,270 | 2,260 |
| Available with caution | 3 | 13 |
| Withheld for model population below 100 | 37 | 36 |
| Withheld for unreliability | 32 | 33 |
| On ABS exclusion list | 63 | 63 |
| No estimate and no listed reason | 49 | 49 |
| Total | 2,454 | 2,454 |

Categories are mutually exclusive. Unreliability takes precedence over the base rule. The [ABS methodology](https://www.abs.gov.au/methodologies/national-study-mental-health-and-wellbeing-methodology/2020-2022) describes important limitations of area prediction. Avoid ranking communities by point estimates or interpreting model differences as effects.

The [NDIA release](https://dataresearch.ndis.gov.au/datasets/participant-datasets) has 2,217 numeric SA2 codes and 338 numeric SA3 codes in September 2026. Of these 42 and three respectively have suppressed values. The two-date file includes prior-only codes, giving 2,562 rows. Missing rows are not zero. The [ABS homelessness](https://www.abs.gov.au/statistics/people/housing/estimating-homelessness-census/2021) and [AIHW Medicare](https://www.aihw.gov.au/mental-health/topic-areas/community-based-services/medicare-mental-health) series retain their own populations and years.

## Research corrections and validation

The December v02 build supersedes the June modelling checkpoint. Script 43 now reads PHIDU workbook headings including the diagnosis subheadings and reporting period, stops at the repeated network totals section, and rejects duplicate measurement keys. It keeps inpatient and emergency data for 2023–24 and Medicare and prescriptions for 2024–25, using overall demographic totals. The Medicare patient and service rates matched the raw annual series for all 31 networks. A missing SA3 service match remains blank for one eligible SA2.

Script 45 retains 2,270 SA2s with unflagged estimates and both population bases at least 100. The cross-geography table is for exploration. Both R entry points take ten specified local Census variables from a separate file. Service activity, bridge weights, area identifiers and PHN outcome aggregates are excluded from the fit. Assistance and volunteering use published Census totals.

The earlier holdout AUC of 0.924 relates to the June SA2-only model. That fit reported numerical and rank warnings. Its sample, test design and predictors differ from v02. The current runs group areas by dominant PHN and hold out each of 31 networks exactly once over five folds. The median and preprocessing are fitted within each training fold. Both R workflows agreed, with no fit warnings. Held-out AUC ranged from 0.785 to 0.875 and Brier scores from 0.147 to 0.200. Calibration slopes varied from 0.60 to 1.36, where 1 would represent ideal spread. This variation limits transfer to new places.

For the earlier v02 logistic analysis the target remains a modelled ABS proportion above a training-area median. Some Census factors may also inform the ABS model. The exercise cannot establish causality, validate against independent service outcomes or justify geographic allocation of funds.

## Community review before publication

1. Check the draft with disabled people, people who have experienced homelessness, peer workers and Aboriginal community-controlled organisations. Test keyboard and screen reader navigation, interpretation of absent data, consent and the proposed decision. Record changes and return an accessible summary. The technical team did not conduct community consultation or independent screen-reader testing.
2. Use the local access section to document eligible requests, capacity constraints, costs and waits from approved aggregate records. Enter the service, period and source. The tool excludes the local section until the sharing check is confirmed. This addresses gaps in a local brief without assuming national coverage of fees, accessibility, workforce vacancies or unsuccessful requests.
3. Before treating a model as a service planning instrument, validate against an independently defined outcome, assess drift and report results with the affected communities. Source data for that validation were unavailable.

This review checks file integrity across the snapshot and validates the indicators used in the community release. Historical files remain available for replication. The audit describes the reviewed local snapshot, which includes intermediate files outside the public package.

## Executive and advocacy extension, December 2026

The offline edition adds 2,454 simplified SA2 polygons, age-specific core activity assistance, young carers, housing costs, bedroom needs and disadvantage deciles. The source files and derivations are described in the [guide](community_guide.md). Housing source dashes stay missing. The numerator is unavailable for 111 SA2s for rent costs, 139 for mortgage costs and 117 for extra bedrooms. There are 101 missing IRSD deciles. National and state housing references show their coverage explicitly. Local totals and matched peer estimates still require complete components.

The AIHW 2021–22 extract supplies 2,319 rate records across seven measures. Hospitalisations, community contacts and emergency presentations each have five missing regional rows and four unpublished rates. Both Medicare measures lack 14 regional rows and both prescription measures lack nine. The 340-row file keeps empty regions visible. No regional rate is redistributed to a local population.

The NDIA September 2026 participant and provider downloads were checked separately from the earlier raw freeze. Both cover the same 80 named service districts for psychosocial disability. Bounded participant counts remain text. The service district is independently selected. Neither the district nor the 2016 NDIS geography is joined by place name to the 2021 Census.

Peer eligibility thresholds and display breaks are Good Measure design choices. Tests check membership, overlap exclusion, weighting, geography, suppression, mobile width and offline PNG and editable document export. The tests also exercise release permissions, input validation, changing audience and clearing data on changing catchment. Community review is still needed to assess the usefulness of prompts, accessibility and suitability of comparator groups.

## Continuous outcomes and investment research

The [wellbeing research guide](wellbeing.md) records the separate model, eligible cohorts, geographic checks and spending coverage. The local data review above predates the ABS 2022 National Health Survey extract. Its source hash is stored in the research input manifest. The [rebuild review](discovery.md) traces earlier tables and predictors into eight continuous outcome analyses, with two further outcomes withheld for insufficient coverage. The logistic scripts remain for replication.

Medicare benefits and prescription subsidies measure only part of public expenditure. Each conditional budget scenario needs a separate assessment of intervention effects, costs, equity and generalisability. Neither the regional comparison nor the predictive model supplies those effects.
