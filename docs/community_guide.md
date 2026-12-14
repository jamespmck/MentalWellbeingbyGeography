# Community evidence guide

Good Measure • Australia • December 2026

Open [CommunityEvidence.html](../outputs/community/CommunityEvidence.html) in a browser. The HTML file contains all the data it displays. It makes no requests while you work. External source links open publisher websites. The example is Canada Bay, NSW, the worked example in the ABS mental health workbook.

Choose **Wellbeing & investment** for eight continuous research outcomes, the adult distress and Medicare comparison, and the budget planner. Check [the expanded model comparisons](discovery.md) and the [research and investment guide](wellbeing.md). These outputs stay separate from public briefs. Scenarios persist across area changes, so check their area names and clear them separately.

## Build a local case

An SA2 is an Australian Bureau of Statistics local statistical area. SA3s group SA2s into larger regions. Neither necessarily follows a suburb, postcode, council or service boundary. Search by name or code and check the state. Paste a list of 2021 SA2 codes for repeat reporting. To reproduce a catchment later, use the first row of the evidence CSV. Keep that file and the dated tool together.

Start with a decision you can influence. Choose the topic, then change the three indicators in the brief to match that decision. The larger evidence table stays visible. The first row of each indicator in a combined export describes the whole selection. Later rows describe component areas. Never add those rows to the combined figure.

| Purpose | Use the tool for | Add locally before sharing |
|---|---|---|
| Planning | Compare numbers, shares and estimated population change. Estimate whole sessions from available hours. | Map travel, accessible venues, workforce and repeat visits. Check the first workable change with residents. |
| Reporting | Separate historical population context from follow-up outcomes. Enter eligible people, people observed and people meeting the outcome. | Give dates, eligibility, data source, unique reach, contacts and non-response. Explain who was missed. |
| Funding | Cost extra places from fixed costs and cost per place. State which costs and time period are included. | Use recent referral, waiting and turn-away records to justify volume. Add wages, on-costs, accessibility, evaluation and partner costs without double counting. |
| Advocacy | Combine a documented local issue, community interpretation and a decision request. | Name the responsible body, proposed change, resources, deadline and public measure of progress. Agree who can speak for the group. |

**Document local service access** records a service, reporting period and source, with optional eligible and unaccommodated request counts. Use consistent definitions and document who could not make a request. Counts describe requests, which may include repeat contacts. Enter accessibility barriers only as de-identified, agreed observations. The sharing check resets on each edit. This evidence applies to every purpose for the same catchment, appears in approved text and print briefs, and stays out of CSV exports.

The calculators have no default assumptions. Each purpose has separate notes in the current page. A change of catchment prompts before discarding them. **Save text** includes the current brief, calculator result, notes, limitations, selected areas and source links. **Print / Save PDF** prints the full profile and current brief. All CSV exports contain public indicators only. Never enter client records. Check for re-identification in small groups before circulating a brief.

### Map and catchments

Select a map layer, click a polygon or use the **Inspect an SA2** list, then view, add or pin the area. Drag to pan, zoom with the buttons and use **Catchment** or **Australia** to reset. The map starts at the selected catchment. Amber edges mark selected areas. The PNG captures the current view, including any visible surrounding areas, legend, dates and source. Fixed class breaks aid comparison between views. They are display choices with no clinical or funding significance. Check the model quality layers and inspect individual intervals before sharing. Grey means the value is unavailable or withheld. Homelessness is a count and larger places can have more people. The data table supplies the numeric alternative.

The display uses simplified [ABS ASGS Edition 3 boundaries](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs-edition-3/jul2021-jun2026). Small islands can be missing. Some names are shortened on the map. Use the full names in the list. A regional layer repeats a published rate across the area it describes. The PHN map is indicative. **Start from a council or PHN** groups whole SA2s by largest land overlap or primary network correspondence. Check split areas and edit the SA2 selection. Never present a constructed catchment as an official council or network statistic.

### Peer comparisons and board decisions

Use **Compare areas** to pin the current selection, change the catchment and compare side by side. Click a pin to return. Pins are temporary. The comparison CSV includes codes for reuse. Some custom areas can overlap a pin or one of its peers. Never sum the columns.

One selected SA2 is matched to SA2s. Multiple SA2s are compared with complete SA3s. The 2021 Census population must be at least 100 and within half to twice the selected population. Both sides need at least 70% of their residents in the same dominant SA2 remoteness class. Exclude all overlaps with the current selection. Optional disadvantage matching requires the population-weighted median SA2 IRSD decile to differ by at most one, with deciles available for at least 90% of residents. Decile 1 represents greatest relative disadvantage. This summary is a project calculation.

The closest eight eligible communities by absolute log population ratio are retained, with ties broken by area code. Fewer than three gives no peer estimate. The tool divides pooled counts by pooled denominators. A missing component prevents a pooled result for that measure. State and national housing references alone use complete pairs and show area coverage. These choices are for exploration. Compare age structure, housing tenure and local circumstances before drawing conclusions. The dashboard shows up to three positive differences in 2021 shares across the topic and selected access indicators. A difference can reflect population mix, measurement or rounding. It cannot establish disadvantage, significance or funding priority.

Enter aggregate service figures under **Document local service access**. To check reach, use unique eligible people who started a service in one period, separating the chosen group and all other people with known status. Describe missing status and people who could not apply. Keep these figures separate from repeated requests. The executive view also collects valid planning, funding and reporting calculations across the current catchment.

### Preparing a submission

Choose three brief indicators. In **Board paper or submission**, choose the recipient type and add the decision, local evidence, response, costs, outcome and review arrangements. Use the preview to check the date, geographic scope, approved figures and assumptions. Board and grant drafts also show peer questions. The optional regional appendix uses the selected SA3 service rates and psychosocial district only. Short brief notes remain separate. Blank fields become prompts. Complete these before circulating the Word document or printing the paper alone. Changing audience or recipient clears the lived-experience permission. Service evidence approval applies across purposes, so review it separately for each audience. Clear document fields and service evidence separately. No document is submitted automatically.

### Three practical examples

* **Disability advocacy.** In Braidwood SA2, the 2021 Census counted 82 of 231 people needing help with core activities as also reporting a long-term mental health condition (35.5%, G21). Ask disabled residents which referral steps need changing. A useful request is a funded accessible referral option, with time to first contact reported quarterly. The overlap does not identify the reason for assistance.
* **Homelessness planning.** For Queanbeyan SA3, the ABS published a total of 190 people in 2021. Use the regional housing breakdown to ask about responses to severe crowding as well as sleeping out. Verify recent temporary accommodation exits and unsuccessful requests for housing locally. Never infer the number also living with disability from separate totals.
* **Mental health funding.** For Canada Bay SA3, the combined 2020–22 model estimates 11,899 of 69,747 in-scope people, or 17.1% (95% confidence interval 13.9–20.3%). Pair this with a dated service waiting list and locally costed places. A modelled count alone cannot tell you how many people would attend.

Include people with lived experience in deciding what to collect and publish. Budget for interpreters, accessibility, participation and feedback. Work with local Aboriginal and Torres Strait Islander organisations on authority to interpret and share data, particularly where the national study excludes communities. Protect small cells and avoid deficit labels or rankings.

## Data dictionary

[Local data](../outputs/community/community_sa2.csv) has one record per geographic 2021 SA2. Keep codes as text. A blank means unavailable or withheld. Zero is a published numeric value, subject to confidentiality adjustments. Every Census share uses the paired field ending in `_base` and includes unstated answers. The three rental fields use `rent_base`. Shares are crude and can reflect differences in age structure.

| Fields | Definition and source |
|---|---|
| code, name, state, sa3, region | 2021 SA2 and parent SA3, with state or territory abbreviation. OT means Other Territories. |
| remote, lga, land_share | Dominant remoteness and 2021 council by area. The council share is a fraction of land area. It is unsuitable for allocating people. |
| phn, network, phn_ratio | Dominant 2017 Primary Health Network and ratio from the project correspondence. Use as a lookup hint. |
| population, erp2021, erp2025 | G01 usual residents, then the separate all-age estimated resident population series from [Data by region](https://www.abs.gov.au/methodologies/data-region-methodology/2011-25). Compare the two estimates only. |
| condition, youth, condition_unknown | G19 reported long-term mental health condition including depression or anxiety, the same for ages 15–24, and all ages with unstated condition information. Unknown uses condition_base. |
| assistance, assistance_unknown | G18 people needing help or supervision in self-care, mobility or communication, and unstated responses. Both use assistance_base. See [ABS core activity definition](https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/disability-and-carers/core-activity-need-assistance-assnp). |
| both | G21 direct cross-tabulation. People reporting a long-term mental health condition among people needing help with core activities. |
| carer, volunteer | G25 unpaid assistance in the prior fortnight for disability, health or age-related needs and G23 formal volunteering in the prior year. Both cover people aged 15+. |
| english | G13 people who use a language other than English and speak English not well or not at all. Ask directly about communication preferences. |
| vehicle, alone | G34 occupied private dwellings with no vehicle and G42 one-person households. |
| rent, public, community | G37 rented dwellings, including subsets renting from state or territory housing authorities and community housing providers. Percentages use all occupied private dwellings. |
| help_child, help_adult, help_older | G18 need for core activity assistance at ages 0–14, 15–64 and 65+. Each base sums the corresponding age groups. |
| young_carer | G25 unpaid assistance at ages 15–24. Adjusted components can differ from published totals. |
| rent_cost, mortgage_cost | ABS Data by region, Housing Table 1, 2021. Payments above 30% of imputed household income divided by renting_base or mortgage_base. All income levels. See the [rent affordability definition](https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/housing/rent-affordability-indicator-raid). A threshold alone cannot establish hardship. |
| bedrooms, dwelling_base | Dwellings needing extra bedrooms divided by occupied private dwellings excluding visitor-only and non-classifiable households. This measure can overlap homelessness. |
| irsd | ABS 2021 Index of Relative Socio-economic Disadvantage national SA2 decile. A missing decile is left blank. |
| homeless | ABS Table 5.3 people experiencing homelessness by place of enumeration. No resident percentage is calculated. |
| any_*, severe_* | ABS modelled 12-month disorder, any or severe. Count and base are people. pct, lower95 and upper95 are percentages, rrmse_pct measures relative model error. See the quality rules below. |

The [ABS General Community Profile](https://www.abs.gov.au/census/find-census-data/datapacks) fields are listed exactly in [audit.json](../outputs/community/audit.json). In the browser CSV, `difference_pp` is local minus reference in percentage points, calculated before rounding. State and national benchmarks are summed geographic counts divided by summed corresponding bases. They exclude non-geographic rows and may differ from official headline figures. A user-selected SA2 or SA3 can overlap the catchment. Comparisons are descriptive.

### Quality rules

The [ABS national study](https://www.abs.gov.au/statistics/health/mental-health/national-study-mental-health-and-wellbeing/2020-2022) covers usual residents aged 16–85 in private dwellings, excluding Very Remote parts of Australia and discrete Aboriginal and Torres Strait Islander communities. The model describes expected outcomes based on area characteristics. Its population is specific to the model. The severe group is included in the any group. See the [ABS methodology](https://www.abs.gov.au/methodologies/national-study-mental-health-and-wellbeing-methodology/2020-2022).

* **available** has no caution flag. It still carries uncertainty. **caution** retains the ABS star or relative root mean square error (RRMSE) of at least 25%.
* **unreliable** withholds the ABS double-star or error above 50%. **small** withholds model figures when the model base is below 100. Good Measure also hides Census percentages for bases below 100 or counts exceeding the adjusted total. The 100 threshold is a local publication choice.
* **excluded** is on the ABS exclusion list. **missing** has no published estimate and is absent from that list. An incomplete measure is withheld for the whole selection. Other measures remain available.
* A single area uses the published model interval. For combined areas the ABS workbook treats area errors as independent. Sum counts and bases. Compute count error as the square root of the sum of squared products of each count and its fractional RRMSE. Divide count error by the combined base and multiply by 1.96 to get the 95% half-width on the proportion scale. Limit endpoints to 0–100%.

### Separate regional tables

[SA3](../outputs/community/homelessness_sa3.csv) and [council](../outputs/community/homelessness_lga.csv) housing counts come from [ABS Estimating Homelessness](https://www.abs.gov.au/statistics/people/housing/estimating-homelessness-census/2021), Tables 5.1 and 6.1. Categories cover improvised dwellings, tents or sleeping out, supported accommodation, temporary stays with other households, boarding houses, other temporary lodgings and severe crowding. Use the published total. Pandemic measures, undercount and privacy adjustment affect interpretation. An exact multi-area SA3 uses Table 5.1. Custom catchments sum Table 5.3.

[NDIS participation](../outputs/community/ndis_participants_2016_boundaries.csv) uses the [NDIA September 2026 files](https://dataresearch.ndis.gov.au/datasets/participant-datasets) for 30 September 2025 and 2026. SA2 and SA3 use 2016 boundaries. Select one level only. Preserve `<11` and leave absent rows blank. Participation cannot quantify broader disability or unmet need.

[Medicare rates](../outputs/community/medicare_rates_per_1000_phn.csv) are [AIHW mental health services](https://www.aihw.gov.au/mental-health/topic-areas/community-based-services/medicare-mental-health) for all providers by PHN per 1,000 population. The suffix is the financial year start, so patient2024 covers 2024–25. Patients can have several services. Other funding streams are outside this series.

[Mental health activity](../outputs/community/mental_health_rates_per_10000_sa3.csv) uses the local [AIHW regional profiles](https://www.aihw.gov.au/mental-health/monitoring/regional-profiles) snapshot for 2021–22. All seven rates are per 10,000 population. Admitted, contacts and ed refer to hospitalisations, community contacts and emergency presentations. Patients and visits are Medicare patients and services. Recipients and scripts are prescription patients and prescriptions dispensed. Preserve n.p where the source withholds a rate. A blank means the series has no row for this area. Events can repeat. Avoid summing regional rates or treating them as current service capacity.

[Psychosocial disability](../outputs/community/ndis_psychosocial_districts.csv) uses the September 2026 [NDIA active participant](https://dataresearch.ndis.gov.au/datasets/participant-datasets) and [active provider](https://dataresearch.ndis.gov.au/datasets/provider-datasets) series. It selects published district rows across all states, ages and support classes. National and residual categories are excluded. Retain every less-than bound. Providers can work across districts. These figures cannot establish provider availability, capacity or the number of people outside the NDIS.

## Rebuild and verify

Use Python 3.12 with the packages in wellbeing/requirements.txt, Node.js 20+ and Playwright with Chrome. From the repository root, the portable update is

```text
python -m wellbeing --package
python -m unittest discover -s tests -p "test_*.py"
node --test tests/community.test.js tests/portfolio.test.js
node tests/community.browser.js
node tests/community.tools.js
node tests/wellbeing.browser.js
```

The optional full raw rebuild uses python -m wellbeing --refresh --refresh-discovery --package. It requires the original working tables listed in wellbeing/inputs/discovery.json. It also requires the downloaded ABS 2022 National Health Survey Table 36 workbook at tmp/NHSDC36.xlsx. The community stage reads the local snapshot identified by SHA-256 in audit.json. It needs the master SA2, the ABS regional population long table, dominant council bridge, Census DataPack, ABS model and homelessness workbooks, AIHW Medicare ZIP and both NDIA CSVs. The latter came from [SA2](https://dataresearch.ndis.gov.au/media/4319/download?attachment=) and [SA3](https://dataresearch.ndis.gov.au/media/4241/download?attachment=). Retain dated inputs because publisher links can change. Review new headers, periods, suppression and geography before changing release checks. The supplied review registers record the full December workspace. The optional python scripts/community/review.py scan replaces them with an inventory of the current checkout, which can have different research intermediates. None of these commands runs the R models.

The build also reads the processed SA3 service-use table and three compact inputs in scripts/community. Their preparation is optional for a normal rebuild.

* Run extract_housing.py with the ABS Data by region archive identified in housing-source.json. Check the workbook headings for any new release.
* For extract_districts.py, save the [participant](https://dataresearch.ndis.gov.au/media/4611/download?attachment=) and [provider](https://dataresearch.ndis.gov.au/media/4621/download?attachment=) CSVs as tmp/participants-sep26.csv and tmp/providers-sep26.csv respectively. Source hashes are in districts.json.
* Run boundaries.py with the 2021 GDA2020 SA2 shapefile archive, NumPy, pyshp 2.3.1, Shapely 2.1.2 and pyproj 3.7.2. It projects to Australian Albers, simplifies each state's coverage at 165 metres and quantises to a 20 metre grid. It keeps each largest polygon and omits satellite polygons under 0.75 square kilometres.
