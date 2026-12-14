# Wellbeing and investment

Good Measure • December 2026 • Research edition

Open [CommunityEvidence.html](../outputs/community/CommunityEvidence.html), choose an area and select **Wellbeing & investment**. Choose the outcome first. Consult the table and its definitions before using a number. The **Map** view includes an adult distress layer.

The [discovery review](discovery.md) covers the default local model, six choices for expected shares, eight outcomes and the full source audit. The tables and model diagnostics below describe the original 25-predictor benchmark. Use the investment and scenario sections for all models.

## Original benchmark results

| Outcome | Reference population and source | Eligible areas | Combined model error | Training mean error |
|---|---|---:|---:|---:|
| High or very high K10 psychological distress | Adults aged 18+ in scope, [ABS National Health Survey 2022, Table 36.8](https://www.abs.gov.au/statistics/health/health-conditions-and-risks/national-health-survey/2022) | 2,271 | 0.81 pp | 2.58 pp |
| Reported long-term mental health condition | All ages, [2021 Census G19](https://www.abs.gov.au/census/find-census-data/datapacks) | 2,345 | 0.69 pp | 2.21 pp |
| Any 12-month mental disorder | People aged 16–85 in scope, [ABS national study 2020–22](https://www.abs.gov.au/statistics/health/mental-health/national-study-mental-health-and-wellbeing/2020-2022) | 2,270 | 1.49 pp | 3.04 pp |

Errors measure the mean absolute difference in percentage points (pp), giving each eligible SA2 equal weight. Predictions describe the same historical period. They have no demonstrated accuracy for future years. The ABS distress and disorder references are themselves modelled estimates. Census reports are a separate measure collected in the same Census as many predictors. Associations can reflect shared measurement, age composition and the way ABS estimated outcomes. A higher-than-expected percentage cannot establish unmet need, ineffective services or a cause. No national positive-wellbeing series is assumed. An independent survey can be analysed separately.

The ABS adult distress model covers people in private dwellings. The ABS omits areas with over 20% of residents living in very remote areas or discrete Aboriginal and Torres Strait Islander communities. Other exclusions apply. Of the 2,454 areas, 63 were excluded, 49 had no published row, 34 had unreliable values and 35 more had a model base under 100. Two more have caution flags and are displayed with warnings but excluded from fitting. The map and regional comparison retain those caution flags. Intervals belong to the ABS source. Regional intervals combine count errors assuming independence. Each complete multi-area profile weights SA2 shares by the outcome-specific denominator. No partial catchment total is displayed. A mix of health networks means the component predictions can come from different training folds.

## How the backend estimates predictive strength

The benchmark uses 25 measures across six domains. Symptoms, reported mental health conditions, the modelled outcomes, service spending and geographic identifiers are excluded from the predictor list. Geography uses remoteness and population density. Physical health predictors are area shares from eight Census condition questions. No individual clinical records are used.

Five test groups keep each dominant Primary Health Network together. Median imputation and scaling are fitted within each training set. Ridge regression, random forest and gradient boosting each estimate percentages. Predictions are clipped to 0–100 and averaged with equal weights fixed in advance. A training-mean baseline is included. The combined model is not always the most accurate. Ridge averaged 0.80 pp for K10. There are only six eligible SA2s in the dominant Very Remote category for K10, with 1.47 pp average error. Seek community-led evidence where representation is thin.

* [Predictions](../outputs/wellbeing/predictions.csv) include fold, network, each method, number of imputed inputs and reference minus combined prediction.
* [Validation](../outputs/wellbeing/validation.csv) reports mean absolute error, root mean squared error and prediction minus reference bias by fold and overall. [Remoteness checks](../outputs/wellbeing/remoteness.csv) show the reverse sign for the reference difference, consistent with the interface.
* [Predictive strength](../outputs/wellbeing/importance.csv) measures the extra test error after shuffling one feature or group together. The boosting model uses four repetitions per fold. Negative changes are possible. The range across [folds](../outputs/wellbeing/permutation_folds.csv) is descriptive. Correlated features can substitute for one another.
* [Ridge contributions](../outputs/wellbeing/ridge_contributions.csv) give signed linear contributions relative to the training means in percentage points. They sum with the intercept to the unclipped linear prediction. This is the independent-feature linear SHAP calculation, specific to that model. It cannot identify a policy intervention.
* [Coverage](../outputs/wellbeing/missingness.csv) counts missing predictors before outcome filtering. The [manifest](../outputs/wellbeing/manifest.json) records configuration, hashes and runtime versions.

## How benefits are compared

The [regional table](../outputs/wellbeing/alignment.csv) combines adult K10 estimates with the [AIHW 2021–22 regional profiles](https://www.aihw.gov.au/mental-health/monitoring/regional-profiles). All 340 SA3s remain in the table. Medicare benefits and prescription subsidies are summed in current Australian dollars per resident. Fees overlap with benefits and are shown separately. Other service spending, including hospital, NDIS and community funding, is missing. Periods overlap only partly and the populations differ. Avoid interpreting the result as spending per person in distress.

A reference requires at least five other regions with complete benefits and a distress share within two percentage points. These exploratory settings give 240 regional comparisons. This is an unweighted median among qualifying regions, with no adjustment for cost of delivery or age. For example, Canada Bay has $73 in Medicare benefits and $14 in subsidies per resident. The $87 combined figure is $8 below the $95 median for 46 other regions. That difference does not establish a funding gap.

## Testing investment proposals

The planner starts empty. Use evaluated effects relative to continuing current delivery, a comparable population, a common price year and one shared outcome unit. Include workforce and implementation limits in the package sizes. Document evidence sources and local assumptions. Validate each option with affected communities. Program effects cannot be calculated from the geographic models.

Enter up to 16 indivisible packages. Total cost is the present value of all incremental costs. Annual cash savings and separately valued social benefits are constant end-of-year amounts. Discount them over the same 1–50 year horizon. Outcomes are undiscounted totals over that horizon. Choose an appropriate real discount rate for the decision. Set a minimum dollar allocation for priority packages if needed. Give competing or overlapping packages a shared exclusion group. A package can belong to one group. Different groups are assumed additive.

| Measure | Calculation |
|---|---|
| Financial ROI | Discounted cash savings less total cost, divided by total cost |
| Social benefit per dollar | Discounted cash and additional social benefits divided by total cost |
| Net benefit | Discounted cash and additional social benefits less total cost |
| Cost per additional outcome | Total cost divided by positive incremental outcomes |

Exclude double counting and specify whose costs and benefits are included. Financial return can favour small projects and leave money unused. The optimiser searches every feasible combination, including doing nothing when allowed. It prefers lower cost on equal scores. Low and high scenarios scale effects and benefits together and reverse the multiplier on negative values. Costs remain fixed. The tool shows sensitivity for the original selection and reoptimises each scenario. These ranges do not represent probabilities. Use the [NSW Treasury guidance on cost-benefit analysis](https://arp.nsw.gov.au/tpg23-08-nsw-government-guide-to-cost-benefit-analysis) as background and check the current rules for the relevant funder.

Package inputs persist across area changes within this page. Save the JSON file before closing. Reopen it to recalculate the results. Store it securely and avoid entering identifying data. Public briefs and funding papers exclude these scenarios and predictions. No real investment recommendation is issued without independently supported interventions.
