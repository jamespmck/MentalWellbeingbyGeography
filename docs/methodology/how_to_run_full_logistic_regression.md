# Reproduce the December 2026 analysis

Use the repository root as the working directory. The two analyses use base R, tested with 4.5.2. They read the checked-in compact Census input and community SA2 file. No network or package installations are needed to run them with R installed.

```powershell
.\RUN_FULL_LOGISTIC_REGRESSION.ps1
.\RUN_LOGISTIC_ASSOCIATION_RANKING.ps1
```

On other platforms run the R scripts directly.

```sh
Rscript scripts/06_modelling/01_full_logistic_regression_median_outcome.R
Rscript scripts/06_modelling/02_rank_standardised_logistic_associations.R
```

Each run creates a timestamped directory under outputs/models in the corresponding v02 folder. The first fold supplies the detailed association and diagnostic reports. The five-fold reports are spatial_validation.csv and fold_coefficients.csv. Compare them with [the reference results](../../outputs/validation/spatial_validation.csv) and [standardised coefficients](../../outputs/validation/fold_coefficients.csv).

## Model definition

This is a spatial transfer check for the ABS modelled 12-month disorder proportion. SA2s with a caution flag, unreliable estimate, missing outcome or small base are excluded. The outcome in each fold is strictly above the training SA2 median. The archived fixed median column is for historical replication only. Networks are assigned by descending size to the smallest fold, without looking at outcomes. Splits use dominant PHN membership. They cannot eliminate every cross-border or spatial dependence.

The predictors cover younger and older age shares, core activity assistance, unpaid caring, volunteering, no vehicle, unemployment, household income, renting and household size. The predefined subset avoids hundreds of correlated and overlapping predictors in the former fit. Only training data inform medians and scaling. Checks stop unstable fits. Read the [review](../community_review.md) before interpreting model results. A higher classification score cannot establish unmet need or a case for cutting services.

## Rebuild the underlying data

A full rebuild of the December tables requires Git LFS data, Python 3.11+, pandas 3 and openpyxl. Retrieve the source files with Git LFS before running these commands. The community files in outputs/community are portable without LFS.

```sh
python scripts/community/build.py
python scripts/04_integration/43_prepare_higher_geography_files.py
python scripts/04_integration/45_build_logistic_regression_full_geography_dataset.py
python tests/test_research.py
```

The rebuild starts from the supplied SA2 Census candidates, geography bridges, master, native AIHW tables and PHIDU workbooks. It writes higher_geography_ready_v02 and logistic_ready_v02 and keeps v01 inputs separate. Rebuilding earlier acquisition stages requires additional archived inputs. The full PHIDU-derived tables stay local. Refer to the original PHIDU, Torrens University Australia workbooks for their CC BY-NC-SA 3.0 Australia terms. Do not include research predictions in community briefs.

The tests check annual rates against raw Medicare data, distinct diagnosis columns, duplicate rejection, Census denominators, outcome leakage, cohort size and network separation.
