from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

BASE_LOGISTIC = PROJECT_ROOT / "data" / "processed" / "logistic_ready_v01" / "sa2_logistic_regression_median_outcome_candidates_v01.csv"
MASTER_SA2 = PROJECT_ROOT / "data" / "processed" / "master_tables_v01" / "master_sa2.csv"
HIGHER = PROJECT_ROOT / "data" / "processed" / "higher_geography_ready_v02"
GEOGRAPHY = PROJECT_ROOT / "data" / "processed" / "geography"
OUT = PROJECT_ROOT / "data" / "processed" / "logistic_ready_v02"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
METHOD = PROJECT_ROOT / "docs" / "methodology"
SOURCE_REG = PROJECT_ROOT / "docs" / "source_registers"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")

# Only these local Census variables enter the diagnostic models. Retain the
# broader table locally for research, separate from the compact input.
CENSUS_PREDICTORS = [
    "age_15_24_share", "age_65_plus_share", "need_assistance_core_activity_share",
    "unpaid_disability_assistance_share", "volunteer_share", "no_motor_vehicle_dwellings_share",
    "unemployment_rate", "median_weekly_household_income_census", "renting_households_share",
    "average_household_size_census",
]

ROW_ID_COLUMNS = ["sa2_code_2021", "sa2_name_2021"]
PRIMARY_LOGISTIC_OUTCOME = "nsmhw_any_12m_mental_disorder_above_national_median"
SOURCE_FILES = {
    "base_sa2_logistic_candidates": BASE_LOGISTIC,
    "community_census": PROJECT_ROOT / "outputs/community/community_sa2.csv",
    "master_sa2_geography_keys": MASTER_SA2,
    "sa3_aihw_service_use": HIGHER / "sa3_selected_aihw_service_use_features_v02.csv",
    "phn_aihw_service_use": HIGHER / "phn_selected_aihw_service_use_features_v02.csv",
    "phn_phidu_context": HIGHER / "phn_selected_phidu_context_features_phn_only_v02.csv",
    "lga_phidu_context": HIGHER / "lga_selected_phidu_context_features_v02.csv",
    "sa2_lga_bridge": GEOGRAPHY / "bridge_sa2_2021_to_lga_2021_area_dominant.csv",
    "sa2_lhd_equivalent_bridge": GEOGRAPHY / "bridge_sa2_2021_to_lhd_equivalent_area_dominant.csv",
}

EXCLUDE_NAME_OR_KEY_PATTERNS = [
    r"(^|_)name(_|$)",
    r"(^|_)code(_|$)",
    r"identifier",
    r"uri$",
]


def ensure_dirs() -> None:
    for path in [OUT, AUDIT, METHOD, SOURCE_REG]:
        path.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required source table not found: {path}")
    return pd.read_csv(path, low_memory=False, **kwargs)


def numeric_or_missing(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def safe_slug(value: str) -> str:
    text = str(value).strip().lower()
    text = text.replace("&", " and ").replace("%", "pct")
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    text = re.sub(r"_+", "_", text)
    return text or "unknown"


def is_excluded_feature_name(column: str) -> bool:
    lower = column.lower()
    if "birthplace" in lower:
        return True
    if "nsmhw" in lower or "phn_any_12m" in lower or "estimated_need" in lower:
        return True
    return any(re.search(pattern, lower) for pattern in EXCLUDE_NAME_OR_KEY_PATTERNS)


def keep_numeric_features(df: pd.DataFrame, key_columns: list[str], prefix: str) -> tuple[pd.DataFrame, list[dict]]:
    out = df[key_columns].copy()
    rows = []
    for column in df.columns:
        if column in key_columns:
            continue
        prefixed = f"{prefix}__{column}"
        reason = "kept_numeric_higher_geography_predictor"
        action = "keep"
        role = "candidate_predictor"

        if is_excluded_feature_name(column):
            rows.append(
                {
                    "run_timestamp": RUN_TS,
                    "source_table_role": prefix,
                    "source_column": column,
                    "output_column": "",
                    "role": "excluded",
                    "action": "exclude",
                    "reason": "excluded_name_code_identifier_birthplace_or_unused_outcome",
                }
            )
            continue

        numeric = numeric_or_missing(df[column])
        non_missing_source = df[column].notna().sum()
        if non_missing_source > 0 and numeric.notna().sum() == 0:
            rows.append(
                {
                    "run_timestamp": RUN_TS,
                    "source_table_role": prefix,
                    "source_column": column,
                    "output_column": "",
                    "role": "excluded",
                    "action": "exclude",
                    "reason": "excluded_non_numeric_higher_geography_column",
                }
            )
            continue

        out[prefixed] = numeric
        rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": prefix,
                "source_column": column,
                "output_column": prefixed,
                "role": role,
                "action": action,
                "reason": reason,
            }
        )
    return out, rows


def assert_one_row_per_key(df: pd.DataFrame, keys: list[str], label: str) -> None:
    duplicated = int(df.duplicated(keys).sum())
    if duplicated:
        raise ValueError(f"{label} has {duplicated} duplicate rows on key(s) {keys}")


def merge_feature_table(
    base: pd.DataFrame,
    features: pd.DataFrame,
    *,
    key_columns: list[str],
    label: str,
    audit_rows: list[dict],
) -> pd.DataFrame:
    before_rows = len(base)
    before_cols = len(base.columns)
    assert_one_row_per_key(features, key_columns, label)
    out = base.merge(features, on=key_columns, how="left", validate="many_to_one")
    new_cols = [c for c in out.columns[before_cols:] if c not in key_columns]
    matched = int(out[new_cols].notna().any(axis=1).sum()) if new_cols else 0
    audit_rows.append(
        {
            "run_timestamp": RUN_TS,
            "join_name": label,
            "key_columns": ";".join(key_columns),
            "input_rows": before_rows,
            "output_rows": len(out),
            "new_columns": len(new_cols),
            "rows_with_any_joined_value": matched,
            "row_status": "pass" if len(out) == before_rows else "fail",
        }
    )
    return out


def add_remoteness_features(df: pd.DataFrame, master: pd.DataFrame, register_rows: list[dict], audit_rows: list[dict]) -> pd.DataFrame:
    existing_share_column = "remoteness_area_share_of_sa2" in df.columns
    remoteness_cols = ["sa2_code_2021", "remoteness_area_name_2021"]
    if not existing_share_column:
        remoteness_cols.append("remoteness_area_share_of_sa2")
    remoteness = master[remoteness_cols].copy()
    assert_one_row_per_key(remoteness, ["sa2_code_2021"], "master remoteness")
    out = df.merge(remoteness, on="sa2_code_2021", how="left", validate="one_to_one")
    categories = sorted(out["remoteness_area_name_2021"].dropna().astype(str).unique())
    remoteness_dummies = pd.DataFrame(index=out.index)
    for category in categories:
        col = f"remoteness__{safe_slug(category)}"
        remoteness_dummies[col] = out["remoteness_area_name_2021"].astype(str).eq(category).astype(int)
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "remoteness",
                "source_column": "remoteness_area_name_2021",
                "output_column": col,
                "role": "candidate_predictor",
                "action": "keep",
                "reason": "one_hot_encoded_sa2_remoteness_category",
            }
        )
    remoteness_extra_columns = 0
    if "remoteness_area_share_of_sa2" in out.columns:
        remoteness_dummies["remoteness__area_share_of_sa2"] = numeric_or_missing(out["remoteness_area_share_of_sa2"])
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "remoteness",
                "source_column": "remoteness_area_share_of_sa2",
                "output_column": "remoteness__area_share_of_sa2",
                "role": "candidate_predictor",
                "action": "keep",
                "reason": "kept_sa2_remoteness_allocation_weight",
            }
        )
        remoteness_extra_columns = 1
    out = pd.concat([out, remoteness_dummies], axis=1)

    audit_rows.append(
        {
            "run_timestamp": RUN_TS,
            "join_name": "sa2_remoteness_from_master_sa2",
            "key_columns": "sa2_code_2021",
            "input_rows": len(df),
            "output_rows": len(out),
            "new_columns": len(categories) + remoteness_extra_columns,
            "rows_with_any_joined_value": int(out["remoteness_area_name_2021"].notna().sum()),
            "row_status": "pass" if len(out) == len(df) else "fail",
        }
    )
    return out.drop(columns=["remoteness_area_name_2021", "remoteness_area_share_of_sa2"], errors="ignore")


def add_lhd_bridge_features(df: pd.DataFrame, register_rows: list[dict], audit_rows: list[dict]) -> pd.DataFrame:
    lhd = read_csv(SOURCE_FILES["sa2_lhd_equivalent_bridge"], dtype=str)
    selected = lhd[
        [
            "sa2_code_2021",
            "lhd_equivalent_allocation_weight_area",
            "lhd_equivalent_bridge_status",
        ]
    ].copy()
    selected["lhd_equivalent__allocation_weight_area"] = numeric_or_missing(selected["lhd_equivalent_allocation_weight_area"])
    selected["lhd_equivalent__mapped_flag"] = (
        selected["lhd_equivalent_bridge_status"].astype("string").eq("mapped_state_health_region_equivalent").astype(int)
    )
    features = selected[["sa2_code_2021", "lhd_equivalent__allocation_weight_area", "lhd_equivalent__mapped_flag"]]
    out = merge_feature_table(
        df,
        features,
        key_columns=["sa2_code_2021"],
        label="lhd_equivalent_bridge_features",
        audit_rows=audit_rows,
    )
    for source_column, output_column, reason in [
        ("lhd_equivalent_allocation_weight_area", "lhd_equivalent__allocation_weight_area", "kept_lhd_equivalent_area_allocation_weight"),
        ("lhd_equivalent_bridge_status", "lhd_equivalent__mapped_flag", "kept_lhd_equivalent_mapping_availability_flag"),
    ]:
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "lhd_equivalent_bridge",
                "source_column": source_column,
                "output_column": output_column,
                "role": "candidate_predictor",
                "action": "keep",
                "reason": reason,
            }
        )
    return out


def main() -> None:
    ensure_dirs()
    for path in SOURCE_FILES.values():
        if not path.exists():
            raise FileNotFoundError(f"Required source table not found: {path}")

    base = read_csv(BASE_LOGISTIC, dtype=str)
    missing_required = [c for c in ROW_ID_COLUMNS + [PRIMARY_LOGISTIC_OUTCOME] if c not in base.columns]
    if missing_required:
        raise ValueError(f"Base logistic dataset missing required columns: {missing_required}")
    if not base["sa2_code_2021"].is_unique:
        raise ValueError("Base logistic dataset must contain one row per SA2.")

    # Retain the historical binary field only for replication. R constructs
    # fold-specific labels from raw proportions, never the full-sample median.
    key = "nsmhw_any_12m_mental_disorder_"
    master = read_csv(MASTER_SA2, dtype=str).set_index("sa2_code_2021")
    if not master.index.is_unique:
        raise ValueError("Duplicate master area")
    quality = master.loc[base["sa2_code_2021"]]
    eligible = (numeric_or_missing(quality[key + "population_count"]).ge(100)
                & numeric_or_missing(quality[key + "rrmse_pct"]).lt(25)
                & quality[key + "rrmse_flag"].isna()
                & numeric_or_missing(base.set_index("sa2_code_2021")["population_total_census_2021"]).ge(100))
    base = base.loc[base.sa2_code_2021.isin(eligible.index[eligible])].reset_index(drop=True)
    # Replace reconstructed denominators even when using a pre-fix v01 input.
    census = read_csv(SOURCE_FILES["community_census"], dtype=str).set_index("code").loc[base.sa2_code_2021]
    for field, prefix in [("carer", "unpaid_disability_assistance"), ("volunteer", "volunteer")]:
        denominator = numeric_or_missing(census[field + "_base"])
        base[prefix + "_share"] = (numeric_or_missing(census[field]) / denominator.where(denominator.gt(0))).to_numpy()
    output = base.copy()
    for column in output.columns:
        if column not in ROW_ID_COLUMNS:
            output[column] = numeric_or_missing(output[column])

    register_rows: list[dict] = []
    audit_rows: list[dict] = []

    for column in base.columns:
        role = "row_identifier" if column in ROW_ID_COLUMNS else "primary_binary_logistic_outcome" if column == PRIMARY_LOGISTIC_OUTCOME else "candidate_predictor"
        output_column = "remoteness__area_share_of_sa2" if column == "remoteness_area_share_of_sa2" else column
        reason = (
            "carried_forward_from_existing_sa2_logistic_candidate_dataset_and_renamed_to_remoteness_prefix"
            if column == "remoteness_area_share_of_sa2"
            else "carried_forward_from_existing_sa2_logistic_candidate_dataset"
        )
        corrected = column in {"unpaid_disability_assistance_share", "volunteer_share"}
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "community_census" if corrected else "base_sa2_logistic_candidates",
                "source_column": column,
                "output_column": output_column,
                "role": role,
                "action": "keep",
                "reason": "published_census_base" if corrected else reason,
            }
        )

    master_cols = [
        "sa2_code_2021",
        "sa3_code_2021",
        "phn_code_2017",
        "sa2_to_phn_ratio",
    ]
    master = read_csv(MASTER_SA2, dtype=str, usecols=master_cols + ["remoteness_area_name_2021", "remoteness_area_share_of_sa2"])
    assert_one_row_per_key(master, ["sa2_code_2021"], "master_sa2 geography keys")
    key_features = master[master_cols].copy()
    key_features["sa2_to_phn_ratio"] = numeric_or_missing(key_features["sa2_to_phn_ratio"])
    output = output.merge(key_features, on="sa2_code_2021", how="left", validate="one_to_one")
    register_rows.append(
        {
            "run_timestamp": RUN_TS,
            "source_table_role": "master_sa2_geography_keys",
            "source_column": "sa2_to_phn_ratio",
            "output_column": "sa2_to_phn_ratio",
            "role": "candidate_predictor",
            "action": "keep",
            "reason": "kept_sa2_to_phn_bridge_weight_as_numeric_predictor",
        }
    )
    for key_col in ["sa3_code_2021", "phn_code_2017"]:
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "master_sa2_geography_keys",
                "source_column": key_col,
                "output_column": "",
                "role": "join_key",
                "action": "temporary_join_only",
                "reason": "used_to_join_higher_geography_features_then_removed_from_final_dataset",
            }
        )

    output = add_remoteness_features(output, master, register_rows, audit_rows)

    lga_bridge = read_csv(SOURCE_FILES["sa2_lga_bridge"], dtype=str)
    lga_bridge = lga_bridge[["sa2_code_2021", "lga_code_2021", "lga_allocation_weight_area"]].copy()
    lga_bridge["lga_bridge__allocation_weight_area"] = numeric_or_missing(lga_bridge["lga_allocation_weight_area"])
    lga_bridge = lga_bridge[["sa2_code_2021", "lga_code_2021", "lga_bridge__allocation_weight_area"]]
    output = merge_feature_table(
        output,
        lga_bridge,
        key_columns=["sa2_code_2021"],
        label="sa2_to_lga_2021_bridge",
        audit_rows=audit_rows,
    )
    for source_column, output_column, role, action, reason in [
        ("lga_code_2021", "", "join_key", "temporary_join_only", "used_to_join_lga_context_features_then_removed_from_final_dataset"),
        ("lga_allocation_weight_area", "lga_bridge__allocation_weight_area", "candidate_predictor", "keep", "kept_lga_area_allocation_weight_as_bridge_quality_predictor"),
    ]:
        register_rows.append(
            {
                "run_timestamp": RUN_TS,
                "source_table_role": "sa2_lga_bridge",
                "source_column": source_column,
                "output_column": output_column,
                "role": role,
                "action": action,
                "reason": reason,
            }
        )

    higher_specs = [
        (
            "sa3_aihw",
            SOURCE_FILES["sa3_aihw_service_use"],
            ["sa3_code_2021"],
            "sa3_aihw_service_use_features",
        ),
        (
            "phn_aihw",
            SOURCE_FILES["phn_aihw_service_use"],
            ["phn_code_2017"],
            "phn_aihw_service_use_features",
        ),
        (
            "phn_phidu",
            SOURCE_FILES["phn_phidu_context"],
            ["phn_code_2017"],
            "phn_phidu_context_features",
        ),
        (
            "lga_phidu",
            SOURCE_FILES["lga_phidu_context"],
            ["lga_code"],
            "lga_phidu_context_features",
        ),
    ]
    for prefix, path, keys, label in higher_specs:
        source = read_csv(path, dtype=str)
        if keys == ["lga_code"]:
            source = source.rename(columns={"lga_code": "lga_code_2021"})
            keys = ["lga_code_2021"]
        features, rows = keep_numeric_features(source, keys, prefix)
        register_rows.extend(rows)
        output = merge_feature_table(
            output,
            features,
            key_columns=keys,
            label=label,
            audit_rows=audit_rows,
        )

    output = add_lhd_bridge_features(output, register_rows, audit_rows)

    temporary_join_columns = ["sa3_code_2021", "phn_code_2017", "lga_code_2021"]
    output = output.drop(columns=temporary_join_columns, errors="ignore")

    for column in list(output.columns):
        if column not in ROW_ID_COLUMNS:
            output[column] = numeric_or_missing(output[column])

    forbidden = [
        c
        for c in output.columns
        if c not in ROW_ID_COLUMNS
        and (
            (c != PRIMARY_LOGISTIC_OUTCOME and any(token in c.lower() for token in ("nsmhw", "phn_any_12m", "estimated_need")))
            or c.startswith("birthplace_")
            or c in temporary_join_columns
            or ("__" in c and (c.endswith("__name") or c.endswith("__code")))
        )
    ]
    if forbidden:
        raise ValueError(f"Final output contains forbidden identifier/birthplace columns: {forbidden[:20]}")
    if len(output) != len(base) or not output["sa2_code_2021"].is_unique:
        raise ValueError("Final full-geography logistic dataset row integrity check failed.")

    output_path = OUT / "sa2_logistic_regression_full_geography_median_outcome_candidates_v02.csv"
    register_path = OUT / "logistic_full_geography_column_selection_register_v02.csv"
    join_audit_path = OUT / "logistic_full_geography_join_audit_v02.csv"
    source_register_path = SOURCE_REG / f"logistic_full_geography_dataset_source_register_v02_{RUN_TS}.csv"
    build_register_path = AUDIT / f"logistic_full_geography_dataset_build_register_{RUN_TS}.csv"
    note_path = METHOD / f"logistic_full_geography_dataset_note_{RUN_TS}.md"

    output.to_csv(output_path, index=False, encoding="utf-8")
    # R derives labels separately from the ABS proportions for each holdout.
    output[ROW_ID_COLUMNS + CENSUS_PREDICTORS].to_csv(
        OUT / "sa2_census_predictors_v02.csv", index=False, encoding="utf-8"
    )
    column_register = pd.DataFrame(register_rows)
    join_audit = pd.DataFrame(audit_rows)
    column_register.to_csv(register_path, index=False, encoding="utf-8")
    join_audit.to_csv(join_audit_path, index=False, encoding="utf-8")

    source_register = pd.DataFrame(
        [
            {
                "run_timestamp": RUN_TS,
                "source_table_role": role,
                "relative_path": str(path.relative_to(PROJECT_ROOT)),
                "rows": len(read_csv(path, dtype=str)),
                "columns": len(read_csv(path, dtype=str, nrows=0).columns),
                "sha256": sha256_file(path),
            }
            for role, path in SOURCE_FILES.items()
        ]
    )
    source_register.to_csv(source_register_path, index=False, encoding="utf-8")

    predictor_columns = [c for c in output.columns if c not in ROW_ID_COLUMNS + [PRIMARY_LOGISTIC_OUTCOME]]
    family_counts = {
        "base_sa2": len([c for c in predictor_columns if "__" not in c and not c.startswith(("remoteness__", "lga_bridge__", "lhd_equivalent__"))]),
        "remoteness": len([c for c in predictor_columns if c.startswith("remoteness__")]),
        "sa3_aihw": len([c for c in predictor_columns if c.startswith("sa3_aihw__")]),
        "phn_aihw": len([c for c in predictor_columns if c.startswith("phn_aihw__")]),
        "phn_phidu": len([c for c in predictor_columns if c.startswith("phn_phidu__")]),
        "lga_phidu": len([c for c in predictor_columns if c.startswith("lga_phidu__")]),
        "lga_bridge": len([c for c in predictor_columns if c.startswith("lga_bridge__")]),
        "lhd_equivalent_bridge": len([c for c in predictor_columns if c.startswith("lhd_equivalent__")]),
    }
    build_register = pd.DataFrame(
        [
            {
                "run_timestamp": RUN_TS,
                "table_name": output_path.name,
                "relative_path": str(output_path.relative_to(PROJECT_ROOT)),
                "rows": len(output),
                "columns": len(output.columns),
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
                "table_name": join_audit_path.name,
                "relative_path": str(join_audit_path.relative_to(PROJECT_ROOT)),
                "rows": len(join_audit),
                "columns": len(join_audit.columns),
                "predictor_columns": pd.NA,
                "sha256": sha256_file(join_audit_path),
            },
        ]
    )
    build_register.to_csv(build_register_path, index=False, encoding="utf-8")

    note_path.write_text(
        "\n".join(
            [
                "# Full-geography logistic regression candidate dataset note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                f"Source SA2 logistic candidates: `{BASE_LOGISTIC.relative_to(PROJECT_ROOT)}`",
                f"Output table: `{output_path.relative_to(PROJECT_ROOT)}`",
                "",
                "This corrected modelling table flattens higher-geography variables onto each SA2 row using deterministic join keys.",
                "SA3, PHN, LGA and LHD-equivalent identifiers/names are used only as temporary joins and are removed from the final modelling table.",
                "Country-of-birth variables remain excluded. Language-spoken-at-home variables from the existing SA2 candidate table are retained.",
                "No imputation, scaling or manual data entry is performed in this build step.",
                "",
                f"Rows: {len(output)}",
                f"Columns: {len(output.columns)}",
                f"Candidate predictor columns: {len(predictor_columns)}",
                "",
                "Predictor family counts:",
                *[f"- {family}: {count}" for family, count in family_counts.items()],
            ]
        ),
        encoding="utf-8",
    )

    print("Built full-geography logistic regression candidate dataset:")
    print(f"- {output_path.relative_to(PROJECT_ROOT)} ({len(output)} rows, {len(output.columns)} columns)")
    print(f"- candidate predictors: {len(predictor_columns)}")
    for family, count in family_counts.items():
        print(f"  - {family}: {count}")
    print(f"- column register: {register_path.relative_to(PROJECT_ROOT)}")
    print(f"- join audit: {join_audit_path.relative_to(PROJECT_ROOT)}")
    print(f"- source register: {source_register_path.relative_to(PROJECT_ROOT)}")
    print(f"- build register: {build_register_path.relative_to(PROJECT_ROOT)}")
    print(f"- method note: {note_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
