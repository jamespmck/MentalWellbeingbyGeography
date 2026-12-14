from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PROJECT_ROOT / "data" / "processed" / "eda_ready_v01" / "sa2_rf_combined_candidates_v01.csv"
OUT = PROJECT_ROOT / "data" / "processed" / "logistic_ready_v01"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
METHOD = PROJECT_ROOT / "docs" / "methodology"
SOURCE_REG = PROJECT_ROOT / "docs" / "source_registers"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")

ROW_ID_COLUMNS = ["sa2_code_2021", "sa2_name_2021"]
PRIMARY_LOGISTIC_OUTCOME = "nsmhw_any_12m_mental_disorder_above_national_median"
PRIMARY_LOGISTIC_OUTCOME_LABEL = "nsmhw_any_12m_mental_disorder_median_comparison"
SENSITIVITY_LOGISTIC_OUTCOME = "nsmhw_any_12m_mental_disorder_above_national_mean"

EXCLUDED_EXACT_COLUMNS = {
    # Higher-geography and categorical geography identifiers.
    "sa3_code_2021",
    "sa3_name_2021",
    "state_code_2021",
    "state_name_2021",
    "phn_code_2017",
    "phn_name_2017",
    "remoteness_area_code_2021",
    "remoteness_area_name_2021",
    # Continuous/source outcome and quality/sensitivity metadata.
    "nsmhw_any_12m_mental_disorder_proportion_pct",
    "nsmhw_any_12m_mental_disorder_rrmse_pct",
    "nsmhw_any_12m_mental_disorder_rrmse_flag",
    "nsmhw_any_12m_mental_disorder_above_national_mean",
    "nsmhw_any_12m_mental_disorder_mean_comparison",
    "nsmhw_any_12m_mental_disorder_national_mean_threshold_pct",
    "nsmhw_any_12m_mental_disorder_median_comparison",
    "nsmhw_any_12m_mental_disorder_national_median_threshold_pct",
    # Sensitivity/model-control flags, not primary predictors.
    "flag_tiny_population_under_100",
    "flag_possible_special_use_name",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def exclusion_reason(column: str) -> str | None:
    if column in ROW_ID_COLUMNS:
        return None
    if column == PRIMARY_LOGISTIC_OUTCOME:
        return None
    if column in EXCLUDED_EXACT_COLUMNS:
        return "excluded_identifier_outcome_threshold_quality_or_model_control_metadata"
    if column.startswith("birthplace_"):
        return "excluded_country_of_birth_variable"
    if column.startswith("lga_") or "_lga_" in column:
        return "excluded_lga_identifier_or_context_key"
    if column.startswith("lhd_") or "_lhd_" in column:
        return "excluded_lhd_identifier_or_context_key"
    if column.startswith("nsmhw_"):
        return "excluded_unused_outcome_measurement"
    return None


def build_column_selection_register(source_columns: list[str], selected_columns: list[str]) -> pd.DataFrame:
    selected = set(selected_columns)
    rows = []
    for column in source_columns:
        if column in ROW_ID_COLUMNS:
            role = "row_identifier"
            action = "keep"
            reason = "needed_to_identify_sa2_rows_not_for_use_as_predictor"
        elif column == PRIMARY_LOGISTIC_OUTCOME:
            role = "primary_binary_logistic_outcome"
            action = "keep"
            reason = "median_threshold_binary_outcome_for_logistic_regression"
        elif column in selected:
            role = "candidate_predictor"
            action = "keep"
            if column.startswith("language_") or column.startswith("language_other_than_english_home_"):
                reason = "kept_language_spoken_at_home_or_proficiency_predictor"
            else:
                reason = "kept_candidate_predictor"
        else:
            role = "excluded"
            action = "exclude"
            reason = exclusion_reason(column) or "excluded_non_numeric_or_unsuitable_logistic_candidate"
        rows.append(
            {
                "run_timestamp": RUN_TS,
                "column_name": column,
                "role": role,
                "action": action,
                "reason": reason,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    for path in [OUT, AUDIT, METHOD, SOURCE_REG]:
        path.mkdir(parents=True, exist_ok=True)
    if not SOURCE.exists():
        raise FileNotFoundError(f"Required source table not found: {SOURCE}")

    source = pd.read_csv(SOURCE, low_memory=False)
    missing_required = [c for c in ROW_ID_COLUMNS + [PRIMARY_LOGISTIC_OUTCOME] if c not in source.columns]
    if missing_required:
        raise ValueError(f"Required columns missing from source table: {missing_required}")

    selected_columns = ROW_ID_COLUMNS + [PRIMARY_LOGISTIC_OUTCOME]
    predictor_columns = []
    excluded_non_numeric = []

    for column in source.columns:
        if column in selected_columns:
            continue
        if exclusion_reason(column):
            continue
        numeric = pd.to_numeric(source[column], errors="coerce")
        non_missing_source = source[column].notna().sum()
        non_missing_numeric = numeric.notna().sum()
        if non_missing_source > 0 and non_missing_numeric == 0:
            excluded_non_numeric.append(column)
            continue
        predictor_columns.append(column)

    selected_columns.extend(predictor_columns)
    logistic = source[selected_columns].copy()

    for column in predictor_columns + [PRIMARY_LOGISTIC_OUTCOME]:
        logistic[column] = pd.to_numeric(logistic[column], errors="coerce")

    output_path = OUT / "sa2_logistic_regression_median_outcome_candidates_v01.csv"
    logistic.to_csv(output_path, index=False, encoding="utf-8")

    column_register = build_column_selection_register(source.columns.tolist(), selected_columns)
    register_path = OUT / "logistic_candidate_column_selection_register_v01.csv"
    column_register.to_csv(register_path, index=False, encoding="utf-8")

    family_rows = []
    for prefix in ["language_", "birthplace_", "nsmhw_"]:
        family_rows.append(
            {
                "run_timestamp": RUN_TS,
                "column_family": prefix,
                "source_column_count": int(sum(c.startswith(prefix) for c in source.columns)),
                "kept_column_count": int(sum(c.startswith(prefix) for c in logistic.columns)),
            }
        )
    family_audit = pd.DataFrame(family_rows)
    family_audit_path = OUT / "logistic_candidate_family_selection_audit_v01.csv"
    family_audit.to_csv(family_audit_path, index=False, encoding="utf-8")

    output_register = pd.DataFrame(
        [
            {
                "run_timestamp": RUN_TS,
                "table_name": output_path.name,
                "relative_path": str(output_path.relative_to(PROJECT_ROOT)),
                "rows": len(logistic),
                "columns": len(logistic.columns),
                "predictor_columns": len(predictor_columns),
                "sha256": sha256_file(output_path),
            },
            {
                "run_timestamp": RUN_TS,
                "table_name": register_path.name,
                "relative_path": str(register_path.relative_to(PROJECT_ROOT)),
                "rows": len(column_register),
                "columns": len(column_register.columns),
                "predictor_columns": pd.NA,
                "sha256": sha256_file(register_path),
            },
            {
                "run_timestamp": RUN_TS,
                "table_name": family_audit_path.name,
                "relative_path": str(family_audit_path.relative_to(PROJECT_ROOT)),
                "rows": len(family_audit),
                "columns": len(family_audit.columns),
                "predictor_columns": pd.NA,
                "sha256": sha256_file(family_audit_path),
            },
        ]
    )
    output_register_path = AUDIT / f"logistic_regression_candidate_dataset_build_register_{RUN_TS}.csv"
    output_register.to_csv(output_register_path, index=False, encoding="utf-8")

    note_path = METHOD / f"logistic_regression_candidate_dataset_note_{RUN_TS}.md"
    note_path.write_text(
        "\n".join(
            [
                "# Logistic regression candidate dataset note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                f"Source table: {SOURCE.relative_to(PROJECT_ROOT)}",
                f"Output table: {output_path.relative_to(PROJECT_ROOT)}",
                "",
                f"Primary binary outcome: `{PRIMARY_LOGISTIC_OUTCOME}`.",
                "The table retains only SA2 row identifiers, the primary median-threshold logistic outcome, and numeric candidate predictors.",
                "Country-of-birth columns prefixed `birthplace_` are excluded.",
                "Language-spoken-at-home and English-proficiency columns prefixed `language_` are retained where numeric.",
                "SA3, state, PHN, LGA and LHD identifiers/context keys, unused outcome measurements, RRMSE fields, threshold metadata and model-control flags are excluded.",
                "No imputation or scaling is performed here; imputation must occur inside the modelling pipeline after train/test splitting.",
                "",
                f"Rows: {len(logistic)}",
                f"Columns: {len(logistic.columns)}",
                f"Candidate predictor columns: {len(predictor_columns)}",
                f"Excluded non-numeric candidate columns after explicit exclusions: {len(excluded_non_numeric)}",
            ]
        ),
        encoding="utf-8",
    )

    print("Built logistic regression candidate dataset:")
    print(f"- {output_path.relative_to(PROJECT_ROOT)} ({len(logistic)} rows, {len(logistic.columns)} columns)")
    print(f"- candidate predictors: {len(predictor_columns)}")
    print(f"- column selection register: {register_path.relative_to(PROJECT_ROOT)}")
    print(f"- family audit: {family_audit_path.relative_to(PROJECT_ROOT)}")
    print(f"- build register: {output_register_path.relative_to(PROJECT_ROOT)}")
    print(f"- method note: {note_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
