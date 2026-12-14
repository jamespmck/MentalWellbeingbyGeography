from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
VIEW_DIR = PROJECT_ROOT / "data" / "processed" / "modelling_views_v01"
OUT = PROJECT_ROOT / "data" / "processed" / "eda_ready_v01"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
METHOD = PROJECT_ROOT / "docs" / "methodology"
SOURCE_REG = PROJECT_ROOT / "docs" / "source_registers"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")
PRIMARY_OUTCOME = "nsmhw_any_12m_mental_disorder_proportion_pct"
BINARY_OUTCOME = "nsmhw_any_12m_mental_disorder_above_national_mean"
BINARY_OUTCOME_LABEL = "nsmhw_any_12m_mental_disorder_mean_comparison"
BINARY_OUTCOME_THRESHOLD = "nsmhw_any_12m_mental_disorder_national_mean_threshold_pct"
MEDIAN_BINARY_OUTCOME = "nsmhw_any_12m_mental_disorder_above_national_median"
MEDIAN_BINARY_OUTCOME_LABEL = "nsmhw_any_12m_mental_disorder_median_comparison"
MEDIAN_BINARY_OUTCOME_THRESHOLD = "nsmhw_any_12m_mental_disorder_national_median_threshold_pct"
KEY_COLUMNS = [
    "sa2_code_2021",
    "sa2_name_2021",
    "sa3_code_2021",
    "sa3_name_2021",
    "state_code_2021",
    "state_name_2021",
    "phn_code_2017",
    "phn_name_2017",
    "remoteness_area_code_2021",
    "remoteness_area_name_2021",
]


def read_view(name: str) -> pd.DataFrame:
    path = VIEW_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Required modelling view not found: {path}")
    df = pd.read_csv(path, low_memory=False)
    if "sa2_code_2021" in df.columns:
        df["sa2_code_2021"] = df["sa2_code_2021"].astype("string").str.replace(r"\.0$", "", regex=True)
    return df


def latest_register() -> Path:
    matches = sorted(SOURCE_REG.glob("variable_eligibility_register_v01_*.csv"))
    if not matches:
        raise FileNotFoundError("No variable_eligibility_register_v01_*.csv found.")
    return matches[-1]


def source_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_table(df: pd.DataFrame, filename: str, table_rows: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / filename
    df.to_csv(path, index=False, encoding="utf-8")
    table_rows.append(
        {
            "run_timestamp": RUN_TS,
            "table_name": filename,
            "relative_path": str(path.relative_to(PROJECT_ROOT)),
            "rows": len(df),
            "columns": len(df.columns),
            "sha256": source_hash(path),
        }
    )
    return path


def eligible_predictors(register: pd.DataFrame, table_name: str) -> list[str]:
    eligible = {
        "eligible_primary_review_required",
        "eligible_with_interpretation_guardrails",
    }
    return (
        register[
            register["table_name"].eq(table_name)
            & register["model_eligibility"].isin(eligible)
        ]["column_name"]
        .drop_duplicates()
        .tolist()
    )


def build_exclusion_audit(social: pd.DataFrame) -> pd.DataFrame:
    audit = social[
        [
            c
            for c in [
                "sa2_code_2021",
                "sa2_name_2021",
                "state_name_2021",
                "remoteness_area_name_2021",
                "population_total_census_2021",
                PRIMARY_OUTCOME,
            ]
            if c in social.columns
        ]
    ].copy()
    audit["exclude_missing_primary_outcome"] = audit[PRIMARY_OUTCOME].isna()
    audit["exclude_non_positive_census_population"] = pd.to_numeric(
        audit["population_total_census_2021"], errors="coerce"
    ).fillna(0).le(0)

    name_text = audit["sa2_name_2021"].astype("string").str.lower().fillna("")
    remote_text = audit["remoteness_area_name_2021"].astype("string").str.lower().fillna("")
    audit["exclude_nonstandard_geography"] = (
        name_text.str.contains("migratory|offshore|shipping|no usual address", regex=True)
        | remote_text.str.contains("migratory|offshore|shipping|no usual address", regex=True)
    )
    audit["flag_tiny_population_under_100"] = pd.to_numeric(
        audit["population_total_census_2021"], errors="coerce"
    ).lt(100)
    audit["flag_possible_special_use_name"] = name_text.str.contains(
        "airport|industrial|military|cemetery|reserve|national park|botanic|port|water catchment|wilderness",
        regex=True,
    )
    audit["include_primary_eda"] = ~(
        audit["exclude_missing_primary_outcome"]
        | audit["exclude_non_positive_census_population"]
        | audit["exclude_nonstandard_geography"]
    )

    reasons = []
    for _, row in audit.iterrows():
        row_reasons = []
        for col in [
            "exclude_missing_primary_outcome",
            "exclude_non_positive_census_population",
            "exclude_nonstandard_geography",
        ]:
            if bool(row[col]):
                row_reasons.append(col.replace("exclude_", ""))
        reasons.append(";".join(row_reasons))
    audit["primary_exclusion_reasons"] = reasons
    return audit


def add_binary_outcome_columns(df: pd.DataFrame, national_mean: float, national_median: float) -> pd.DataFrame:
    out = df.copy()
    outcome = pd.to_numeric(out[PRIMARY_OUTCOME], errors="coerce")

    out[BINARY_OUTCOME_THRESHOLD] = national_mean
    out[BINARY_OUTCOME] = outcome.gt(national_mean).astype("Int64")
    out.loc[outcome.isna(), BINARY_OUTCOME] = pd.NA
    out[BINARY_OUTCOME_LABEL] = pd.NA
    out.loc[outcome.gt(national_mean), BINARY_OUTCOME_LABEL] = "above_national_mean"
    out.loc[outcome.le(national_mean), BINARY_OUTCOME_LABEL] = "at_or_below_national_mean"

    out[MEDIAN_BINARY_OUTCOME_THRESHOLD] = national_median
    out[MEDIAN_BINARY_OUTCOME] = outcome.gt(national_median).astype("Int64")
    out.loc[outcome.isna(), MEDIAN_BINARY_OUTCOME] = pd.NA
    out[MEDIAN_BINARY_OUTCOME_LABEL] = pd.NA
    out.loc[outcome.gt(national_median), MEDIAN_BINARY_OUTCOME_LABEL] = "above_national_median"
    out.loc[outcome.le(national_median), MEDIAN_BINARY_OUTCOME_LABEL] = "at_or_below_national_median"
    return out


def missingness_profile(df: pd.DataFrame, table_name: str, predictor_cols: list[str]) -> pd.DataFrame:
    rows = []
    for col in df.columns:
        missing_n = int(df[col].isna().sum())
        role = "predictor" if col in predictor_cols else "non_predictor"
        rows.append(
            {
                "table_name": table_name,
                "column_name": col,
                "column_role": role,
                "rows": len(df),
                "missing_n": missing_n,
                "missing_pct": missing_n / len(df) if len(df) else pd.NA,
                "all_missing": missing_n == len(df),
            }
        )
    return pd.DataFrame(rows)


def prepare_view(
    df: pd.DataFrame,
    table_name: str,
    register: pd.DataFrame,
    exclusion_audit: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    predictor_cols = [c for c in eligible_predictors(register, table_name) if c in df.columns]
    all_missing_predictors = [c for c in predictor_cols if df[c].isna().all()]
    predictor_cols = [c for c in predictor_cols if c not in all_missing_predictors]

    joined = df.merge(
        exclusion_audit[
            [
                "sa2_code_2021",
                "include_primary_eda",
                "primary_exclusion_reasons",
                "flag_tiny_population_under_100",
                "flag_possible_special_use_name",
                BINARY_OUTCOME_THRESHOLD,
                BINARY_OUTCOME,
                BINARY_OUTCOME_LABEL,
                MEDIAN_BINARY_OUTCOME_THRESHOLD,
                MEDIAN_BINARY_OUTCOME,
                MEDIAN_BINARY_OUTCOME_LABEL,
            ]
        ],
        on="sa2_code_2021",
        how="left",
        validate="one_to_one",
    )
    eda = joined[joined["include_primary_eda"].eq(True)].copy()

    missing_flags = []
    for col in predictor_cols:
        if eda[col].isna().any():
            flag_col = f"{col}__missing_flag"
            eda[flag_col] = eda[col].isna().astype("int8")
            missing_flags.append(flag_col)

    keep = [c for c in KEY_COLUMNS if c in eda.columns]
    keep += [
        c
        for c in [
            PRIMARY_OUTCOME,
            BINARY_OUTCOME,
            BINARY_OUTCOME_LABEL,
            BINARY_OUTCOME_THRESHOLD,
            MEDIAN_BINARY_OUTCOME,
            MEDIAN_BINARY_OUTCOME_LABEL,
            MEDIAN_BINARY_OUTCOME_THRESHOLD,
            "nsmhw_any_12m_mental_disorder_rrmse_pct",
            "nsmhw_any_12m_mental_disorder_rrmse_flag",
            "flag_tiny_population_under_100",
            "flag_possible_special_use_name",
        ]
        if c in eda.columns
    ]
    keep += predictor_cols + missing_flags
    keep = list(dict.fromkeys(keep))

    prepared = eda[keep].copy()
    drop_rows = [
        {
            "source_table": table_name,
            "column_name": col,
            "drop_reason": "all_missing_predictor_after_source_build",
        }
        for col in all_missing_predictors
    ]

    profile = missingness_profile(eda, table_name, predictor_cols)
    return prepared, pd.DataFrame(drop_rows), profile


def combine_views(social: pd.DataFrame, cultural: pd.DataFrame) -> pd.DataFrame:
    key_outcome = [
        c
        for c in KEY_COLUMNS
        + [
            PRIMARY_OUTCOME,
            BINARY_OUTCOME,
            BINARY_OUTCOME_LABEL,
            BINARY_OUTCOME_THRESHOLD,
            MEDIAN_BINARY_OUTCOME,
            MEDIAN_BINARY_OUTCOME_LABEL,
            MEDIAN_BINARY_OUTCOME_THRESHOLD,
            "nsmhw_any_12m_mental_disorder_rrmse_pct",
            "nsmhw_any_12m_mental_disorder_rrmse_flag",
            "flag_tiny_population_under_100",
            "flag_possible_special_use_name",
        ]
        if c in social.columns
    ]
    social_predictors = [c for c in social.columns if c not in key_outcome]
    cultural_add = [
        c
        for c in cultural.columns
        if c not in key_outcome
        and c not in social_predictors
        and not c.endswith("__missing_flag")
    ]
    cultural_flags = [c for c in cultural.columns if c.endswith("__missing_flag") and c not in social.columns]
    return social[key_outcome + social_predictors].merge(
        cultural[["sa2_code_2021"] + cultural_add + cultural_flags],
        on="sa2_code_2021",
        how="left",
        validate="one_to_one",
    )


def main() -> None:
    for path in [OUT, AUDIT, METHOD]:
        path.mkdir(parents=True, exist_ok=True)

    table_rows: list[dict] = []
    register = pd.read_csv(latest_register())

    social = read_view("sa2_modelling_view_social_determinants_v01.csv")
    cultural = read_view("sa2_modelling_view_cultural_language_demand_v01.csv")
    access = read_view("sa2_modelling_view_access_gap_need_denominators_v01.csv")

    exclusion_audit = build_exclusion_audit(social)
    included_outcome = pd.to_numeric(
        exclusion_audit.loc[exclusion_audit["include_primary_eda"].eq(True), PRIMARY_OUTCOME],
        errors="coerce",
    )
    national_mean = included_outcome.mean()
    national_median = included_outcome.median()
    exclusion_audit = add_binary_outcome_columns(exclusion_audit, national_mean, national_median)
    write_table(exclusion_audit, "sa2_primary_analysis_exclusion_audit_v01.csv", table_rows)

    social_prepared, social_drops, social_profile = prepare_view(
        social, "sa2_modelling_view_social_determinants_v01.csv", register, exclusion_audit
    )
    cultural_prepared, cultural_drops, cultural_profile = prepare_view(
        cultural, "sa2_modelling_view_cultural_language_demand_v01.csv", register, exclusion_audit
    )
    access_prepared, access_drops, access_profile = prepare_view(
        access, "sa2_modelling_view_access_gap_need_denominators_v01.csv", register, exclusion_audit
    )

    write_table(social_prepared, "sa2_eda_social_determinants_v01.csv", table_rows)
    write_table(cultural_prepared, "sa2_eda_cultural_language_demand_v01.csv", table_rows)
    write_table(access_prepared, "sa2_eda_access_gap_need_denominators_v01.csv", table_rows)

    write_table(social_prepared, "sa2_rf_social_determinants_candidates_v01.csv", table_rows)
    write_table(cultural_prepared, "sa2_rf_cultural_language_candidates_v01.csv", table_rows)
    combined = combine_views(social_prepared, cultural_prepared)
    write_table(combined, "sa2_rf_combined_candidates_v01.csv", table_rows)

    drops = pd.concat([social_drops, cultural_drops, access_drops], ignore_index=True)
    if drops.empty:
        drops = pd.DataFrame(columns=["source_table", "column_name", "drop_reason"])
    write_table(drops, "dropped_predictor_columns_v01.csv", table_rows)

    missingness = pd.concat([social_profile, cultural_profile, access_profile], ignore_index=True)
    write_table(missingness, "prepared_view_missingness_profile_v01.csv", table_rows)

    threshold_audit = pd.DataFrame(
        [
            {
                "run_timestamp": RUN_TS,
                "threshold_type": "mean",
                "primary_outcome": PRIMARY_OUTCOME,
                "binary_outcome_column": BINARY_OUTCOME,
                "binary_outcome_label_column": BINARY_OUTCOME_LABEL,
                "threshold_column": BINARY_OUTCOME_THRESHOLD,
                "threshold_method": "unweighted_mean_of_primary_eda_included_sa2_outcome_values",
                "threshold_value_pct": national_mean,
                "included_sa2_count": int(exclusion_audit["include_primary_eda"].eq(True).sum()),
                "above_threshold_count": int(
                    exclusion_audit.loc[
                        exclusion_audit["include_primary_eda"].eq(True), BINARY_OUTCOME
                    ].sum()
                ),
                "at_or_below_threshold_count": int(
                    exclusion_audit["include_primary_eda"].eq(True).sum()
                    - exclusion_audit.loc[
                        exclusion_audit["include_primary_eda"].eq(True), BINARY_OUTCOME
                    ].sum()
                ),
                "comparison_rule": "1 if primary outcome is greater than threshold; 0 if primary outcome is less than or equal to threshold; missing if primary outcome is missing",
            },
            {
                "run_timestamp": RUN_TS,
                "threshold_type": "median",
                "primary_outcome": PRIMARY_OUTCOME,
                "binary_outcome_column": MEDIAN_BINARY_OUTCOME,
                "binary_outcome_label_column": MEDIAN_BINARY_OUTCOME_LABEL,
                "threshold_column": MEDIAN_BINARY_OUTCOME_THRESHOLD,
                "threshold_method": "unweighted_median_of_primary_eda_included_sa2_outcome_values",
                "threshold_value_pct": national_median,
                "included_sa2_count": int(exclusion_audit["include_primary_eda"].eq(True).sum()),
                "above_threshold_count": int(
                    exclusion_audit.loc[
                        exclusion_audit["include_primary_eda"].eq(True), MEDIAN_BINARY_OUTCOME
                    ].sum()
                ),
                "at_or_below_threshold_count": int(
                    exclusion_audit["include_primary_eda"].eq(True).sum()
                    - exclusion_audit.loc[
                        exclusion_audit["include_primary_eda"].eq(True), MEDIAN_BINARY_OUTCOME
                    ].sum()
                ),
                "comparison_rule": "1 if primary outcome is greater than threshold; 0 if primary outcome is less than or equal to threshold; missing if primary outcome is missing",
            },
        ]
    )
    write_table(threshold_audit, "binary_outcome_threshold_audit_v01.csv", table_rows)

    build_register = pd.DataFrame(table_rows)
    audit_path = AUDIT / f"eda_rf_prepared_views_build_register_{RUN_TS}.csv"
    build_register.to_csv(audit_path, index=False)

    note_path = METHOD / f"eda_rf_prepared_views_note_{RUN_TS}.md"
    note_path.write_text(
        "\n".join(
            [
                "# EDA and Random Forest prepared views note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                "This preparation layer excludes SA2 rows missing the primary NSMHW outcome, non-positive Census population, or explicit non-standard geography labels.",
                "Tiny and possible special-use SA2s are flagged for sensitivity analysis rather than automatically removed.",
                "Fully missing eligible predictor columns are dropped. Remaining missing predictor values are retained and paired with missingness flags.",
                f"The binary logistic outcome `{BINARY_OUTCOME}` is computed as 1 where `{PRIMARY_OUTCOME}` is greater than the unweighted national mean across included primary EDA SA2s, and 0 where it is less than or equal to that mean.",
                f"The binary logistic outcome `{MEDIAN_BINARY_OUTCOME}` is computed as 1 where `{PRIMARY_OUTCOME}` is greater than the unweighted national median across included primary EDA SA2s, and 0 where it is less than or equal to that median.",
                "No imputation is performed here; imputation should occur inside the modelling pipeline after train/test splitting.",
            ]
        ),
        encoding="utf-8",
    )

    print("Built prepared EDA/RF outputs:")
    for row in table_rows:
        print(f"- {row['relative_path']} ({row['rows']} rows, {row['columns']} columns)")
    print(f"Build audit: {audit_path}")
    print(f"Build note: {note_path}")


if __name__ == "__main__":
    main()
