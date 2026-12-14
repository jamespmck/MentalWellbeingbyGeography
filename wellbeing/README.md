# Updating the wellbeing backend

Use the repository root. Python 3.12 in a dedicated environment is the tested runtime. For the supplied December release, a machine with the dependencies installed can rebuild offline using just the compact extracts, the public community CSVs, and the scripts and templates. The R models are independent historical analyses.

```sh
python -m venv .venv
# Activate .venv for your shell
python -m pip install -r wellbeing/requirements.txt
python -m wellbeing --package
```

This command regenerates the data under outputs/wellbeing, reassembles the standalone community page and verifies the ZIP. Omit --package during development. To run a separate analysis without publishing, use `python -m wellbeing --out tmp/check`. The run writes to a temporary directory before replacing the result files. Failed fits leave the previous model outputs alone. The compact data and source hashes are checked each time. Inspect [the guide](../docs/wellbeing.md) before interpreting results.

## Rebuilding the earlier research

The [discovery review](../docs/discovery.md) explains the 502 candidates, ten outcome checks, eight fitted outcomes and regional tests. The public run rebuilds both the original 25-predictor benchmark and the expanded analyses. The two optional workflows below for independent surveys and new external profiles use only the compact benchmark. They do not extrapolate the discovery models to unobserved populations.

The portable archive in wellbeing/inputs/discovery.zip holds the SA2 features, geographic keys, outcomes, catalogue, source register and hashes. Its companion JSON ties it to the community data and benchmark inputs. Rebuilding the archive requires the working tables listed in that JSON, including earlier local files outside the compact distribution. Missing legacy files tracked in Git LFS can be read from a verified local object. No checkout restoration is required.

```sh
python -m wellbeing.discovery.archive
python -m wellbeing.discovery.run --out tmp/discovery
python -m wellbeing --reuse tmp/discovery --package
```

For a standard public build use the single command at the top. The staged example separates data refresh, fitting and presentation development. Reuse checks the design, archive, recorded discovery scripts, output hashes, outcomes and original benchmark agreement. Refit after any change to upstream data, modelling code or dependencies. A diagnostic subset such as `--only distress` is for development only.

Where access to the PHIDU working tables is permitted, `python -m wellbeing.discovery.run --out tmp/private-context --local-context` runs a separate linear sensitivity analysis. It reads selected council and PHN measures locally. Keep its directory private. The public integration rejects such a run. The source register identifies historical field names for audit, including fields omitted from the public features.

## Modules and update procedure

| Module | Responsibility |
|---|---|
| release.toml | Edition, data locations, predictors grouped by domain, outcome definitions, seed, folds and repetitions |
| extract.py | Read the NHS workbook, Census DataPack, master geography and AIHW files. Verify headers, geography, quality flags and counts. Write the compact inputs and source hashes. |
| dataset.py | Enforce one row per code, build an allowlist of measures and denominators, filter outcomes and validate approved surveys. |
| models.py | Fit, validate, compare, explain and export held-out area estimates. |
| discovery/archive.py | Reconcile v02, recover earlier sources and verify study estimates against the original workbooks. |
| discovery/design.toml | Candidate blocks, screening, penalties, seed and validation design. |
| discovery/fit.py and run.py | Construct geographic folds, screen within training data, compare models and record feature stability. |
| discovery/report.py | Validate public run artifacts and prepare selectable models for the offline page. |
| alignment.py | Combine complete K10 counts, calculate uncertainty and retain spending at SA3 level. |
| score.py | Score a separate, comparable area profile after excluding its network. |
| portfolio.js | Pure scenario calculation shared by the browser and Node CLI. |
| __main__.py | Stage, record and publish the run. The offline renderer in scripts/community reads the same public CSVs. |

1. Keep dated raw files. Download the [ABS National Health Survey Table 36 workbook](https://www.abs.gov.au/statistics/health/health-conditions-and-risks/national-health-survey/2022/NHSDC36.xlsx) to tmp/NHSDC36.xlsx for a full rebuild. Source archives and upstream tables follow [the community build instructions](../docs/community_guide.md). The original project working files include some local archives outside Git. Compact builds are independent of them.
2. For a raw refresh, use `python -m wellbeing --refresh --refresh-discovery --package`. This reads local files, regenerates the added inputs, rebuilds the community tables, fits the models and updates the page and ZIP. To refresh only the research extracts, run `python -m wellbeing.extract`. Never update an input hash manually to force a changed source through validation.
3. For a new release, check survey scope, code vintage, suppression, price basis, measures and denominator definitions against the original documentation. Update release.toml and the relevant adapter, expected coverage checks, dated labels, package name, tests and guide. A change of geographic standard needs an explicit correspondence review. The model does not guess mappings.
4. Add an expanded measure in discovery/archive.py with its source, period, block and denominator. Check eligibility in discovery/run.py and rebuild the archive. For changes to the benchmark, add a new predictor in dataset.features with its denominator and period, then declare the feature once in release.toml. Never include outcome derivatives, service spending, subsequent observations or raw area IDs. A change of outcome requires an independent definition, eligible population and quality rule. Register it in dataset.outcome and release.toml. Test any non-standard scope in the UI as well.
5. Compare the held-out errors, regional coverage, subgroup performance and change in influential variables with the preceding release. Retain the manifest and the reviewed tables together. The renderer checks the community CSV fingerprint and omits incompatible research results. Asset and output paths are repository-relative.

## Independent positive wellbeing

Use one approved survey, one period, the 2021 SA2 geography and a pre-specified positive response definition. This adapter supports unweighted respondent counts. It does not implement survey weighting or complex-design standard errors. Each row has these CSV headers.

```text
code,indicator,source,period,scope,boundaries,base,positive,approved
```

Use nine-digit SA2 codes, `SA2 2021` as boundaries, consistent scope and documentation, and `yes` for approved rows. Unapproved or under-100 bases are excluded. A five-fold run needs at least 100 eligible areas across five networks, with sufficient variation in each training set. Survey coverage must support inference. Keep the input and derived records in a private location, outside version control.

```sh
python -m wellbeing --survey tmp/survey.csv --out tmp/private-results
```

This adds a fourth target to the local outputs. The public HTML and ZIP remain unchanged. Use the same financial year or survey period for changes over time. The supplied models are cross-sectional.

## New local profiles

For communities represented by existing SA2s, select those SA2s in the tool to obtain a denominator-weighted comparison. For a new, aggregate SA2-like profile in a single PHN, create a CSV with columns `profile`, `phn` and all feature names in the [missingness table](../outputs/wellbeing/missingness.csv). Use a unique local identifier starting with a letter. PHN codes use the form PHN101. The feature order is flexible.

Use Census 2021 shares in percentage points. Age and chronic condition counts divide by the Census population. Unemployment divides by the labour force. Other shares use the [community data dictionary](../docs/community_guide.md). Income is weekly median household dollars. Household size uses persons per household. Density is ln(1 + Census population per square kilometre). Remoteness codes run from 0 for Major Cities to 4 for Very Remote in increasing order. Reproduce the same definitions and geographic scope. Never use this command to reconstruct withheld values.

```sh
python -m wellbeing.score tmp/profiles.csv --target distress
```

Targets are distress, condition, any and, with --survey, positive. The scorer trains outside the specified PHN. It rejects incomplete features and withholds estimates outside training ranges. This checks individual feature limits only. It cannot validate unusual combinations, future conditions or areas beyond the study scope.

## Replaying proposals and testing

The planner exports JSON including its inputs and results. The command below reads the assumptions and recomputes all results. A JSON object containing just the input fields is also accepted. Monetary values use incremental real AUD. See [the scenario assumptions](../docs/wellbeing.md). No effect estimate is inferred from a model coefficient.

```sh
node wellbeing/portfolio.js tmp/Investment-scenario.json
python -m unittest discover -s tests -p "test_*.py"
node --test tests/community.test.js tests/portfolio.test.js
node tests/community.browser.js
node tests/community.tools.js
node tests/wellbeing.browser.js
```

Browser checks need Playwright and Chrome. Node 20 or later is recommended. The offline tool needs only a modern browser.
