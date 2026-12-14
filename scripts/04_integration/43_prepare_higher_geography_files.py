from __future__ import annotations

import hashlib
import runpy
import re
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MASTER_DIR = PROJECT_ROOT / "data" / "processed" / "master_tables_v01"
MODEL_DIR = PROJECT_ROOT / "data" / "processed" / "modelling_views_v01"
OUT = PROJECT_ROOT / "data" / "processed" / "higher_geography_ready_v02"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
METHOD = PROJECT_ROOT / "docs" / "methodology"
SOURCE_REG = PROJECT_ROOT / "docs" / "source_registers"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def slug(value: object, max_len: int = 140) -> str:
    text = "" if pd.isna(value) else str(value)
    text = text.replace("\n", " ").replace("\r", " ")
    text = text.replace("&", " and ").replace("%", "pct")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    text = re.sub(r"_+", "_", text)
    if len(text) > max_len:
        return text[:max_len-13] + "_" + hashlib.sha256(text.encode()).hexdigest()[:12]
    return text or "unnamed"


def clean_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype("string")
        .str.replace(",", "", regex=False)
        .str.replace("n.p", "", regex=False)
        .str.replace("np", "", regex=False)
        .str.strip(),
        errors="coerce",
    )


def normalise_code(series: pd.Series) -> pd.Series:
    return series.astype("string").str.replace(r"\.0$", "", regex=True).str.strip()


def source_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_table(df: pd.DataFrame, filename: str, rows: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / filename
    df.to_csv(path, index=False, encoding="utf-8")
    rows.append(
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


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    return pd.read_csv(path, low_memory=False, **kwargs)


def pivot_selected_long(
    df: pd.DataFrame,
    index_cols: list[str],
    name_cols: list[str],
    value_col: str = "value",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    work = df.copy()
    work[value_col] = clean_numeric(work[value_col])
    work = work.dropna(subset=index_cols + [value_col])
    for col in index_cols:
        work[col] = normalise_code(work[col])
    work["feature_name"] = work[name_cols].fillna("").astype(str).agg("__".join, axis=1).map(slug)
    catalog = (
        work[name_cols + ["feature_name"]]
        .drop_duplicates()
        .sort_values("feature_name")
        .reset_index(drop=True)
    )
    keys = index_cols + ["feature_name"]
    duplicates = work.duplicated(keys, keep=False)
    if duplicates.any() or catalog["feature_name"].duplicated().any():
        raise ValueError(f"Ambiguous measurement keys: {work.loc[duplicates, keys].head().to_dict('records')}")
    wide = work.pivot(index=index_cols, columns="feature_name", values=value_col).reset_index()
    wide.columns.name = None
    return wide, catalog


def prepare_sa3_aihw() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = read_csv(MASTER_DIR / "sa3_aihw_regional_profiles_mental_health_service_use_long.csv", dtype=str)
    df["sum_values"] = clean_numeric(df["sum_values"])
    df = df[df["age_group"].fillna("").eq("Total")].copy()
    selected_topics = {
        "Admitted patient care hospitalisations",
        "Community care contacts",
        "Emergency department presentations",
        "Medicare services delivered",
        "Prescriptions dispensed",
    }
    df = df[df["topics"].isin(selected_topics)]
    metric_text = df["metric"].fillna("").str.lower()
    df = df[
        metric_text.str.contains("rate|per capita")
        | df["measure"].fillna("").isin(["Patients", "Services", "Prescriptions", "Hospitalisations", "Contacts", "Presentations"])
    ].copy()
    df["practitioner"] = df["practitioner"].str.strip()
    keep_practitioner = df["practitioner"].fillna("").isin(
        ["", "All providers", "General practitioner", "Psychiatrist", "Clinical psychologist", "Other psychologists"]
    )
    df = df[keep_practitioner].copy()
    df["value"] = df["sum_values"]
    wide, catalog = pivot_selected_long(
        df,
        index_cols=["sa3_code_2021"],
        name_cols=["year", "age_group", "topics", "practitioner", "measure", "metric"],
    )
    names = df[["sa3_code_2021", "geographic_area_name"]].drop_duplicates("sa3_code_2021")
    wide = names.merge(wide, on="sa3_code_2021", how="right")
    return wide, catalog


PHIDU_SELECTED_SHEETS = {
    "IRSD",
    "Income_support",
    "Labour_force",
    "Housing_Transport",
    "Homelessness",
    "Census_disability",
    "Health_workforce",
    "CMHCS_by_sex",
    "CMHCS_by_principal_diag",
    "ED_mental_disorders_age",
}


def filter_phidu(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["source_sheet"].isin(PHIDU_SELECTED_SHEETS)].copy()
    measure = df["measure_type"].fillna("").str.lower()
    group = df["measure_group"].fillna("").str.lower()
    selected = (
        measure.str.contains("pct|%|rate|asr|index score")
        | (
            df["source_sheet"].eq("Health_workforce")
            & measure.eq("number")
            & group.str.contains("psychologist|psychiatrist|medical practitioner|registered nurses|total nurses")
        )
        | (
            df["source_sheet"].isin(["CMHCS_by_sex", "CMHCS_by_principal_diag"])
            & measure.str.contains("asr")
        )
        | (
            df["source_sheet"].eq("ED_mental_disorders_age")
            & measure.str.contains("asr")
        )
        | (
            df["source_sheet"].eq("Homelessness")
            & measure.str.contains("asr")
        )
    )
    df = df[selected].copy()
    df["value"] = clean_numeric(df["value"])
    return df


def read_phidu(filename, geography):
    # The legacy CSV lost diagnosis subheadings. Re-read the five header rows.
    reader = runpy.run_path(str(Path(__file__).with_name("40_build_barrier_master_tables_from_raw.py")))
    records = reader["phidu_sheet_to_long"](reader[filename], geography, selected_sheets=PHIDU_SELECTED_SHEETS)
    if records.empty:
        raise ValueError(f"Missing PHIDU input: {filename}")
    return records


def prepare_lga_phidu() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = read_phidu("PHIDU_LGA", "lga")
    df = filter_phidu(df)
    names = df[["lga_code", "lga_name"]].dropna(subset=["lga_code"]).drop_duplicates("lga_code")
    wide, catalog = pivot_selected_long(
        df,
        index_cols=["lga_code"],
        name_cols=["source_sheet", "measure_period_or_context", "measure_group", "measure_detail", "measure_type"],
    )
    wide = names.merge(wide, on="lga_code", how="right")
    return wide, catalog


def prepare_phn_phidu() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = read_phidu("PHIDU_PHN_LGA", "phn_component")
    df = filter_phidu(df)
    names = (
        df[["phn_component_code", "phn_component_name"]]
        .dropna(subset=["phn_component_code"])
        .drop_duplicates("phn_component_code")
    )
    wide, catalog = pivot_selected_long(
        df,
        index_cols=["phn_component_code"],
        name_cols=["source_sheet", "measure_period_or_context", "measure_group", "measure_detail", "measure_type"],
    )
    wide = names.merge(wide, on="phn_component_code", how="right")
    return wide, catalog


def phn_only_context(phn_context: pd.DataFrame) -> pd.DataFrame:
    phn_only = phn_context[
        phn_context["phn_component_code"].astype("string").str.startswith("PHN", na=False)
    ].copy()
    phn_only = phn_only.rename(
        columns={
            "phn_component_code": "phn_code_2017",
            "phn_component_name": "phn_name_2017",
        }
    )
    return phn_only


def prepare_phn_aihw_service_use() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = read_csv(MODEL_DIR / "phn_aihw_service_use_native_long_v01.csv", dtype=str)
    df["value"] = clean_numeric(df["value_numeric"] if "value_numeric" in df.columns else df["value"])
    df["phn_code_2017"] = df["geographicareacode_normalised"].astype("string").str.replace("-", "", regex=False)
    df["phn_name_2017"] = df["phn_name_2017"].fillna(df.get("geographicareaname", pd.Series(index=df.index)))

    source = df["source_csv"].fillna("")
    measure = df["measure"].fillna("")
    selected = source.str.contains("Medicare mental health services PHN SA4|Mental health-related prescriptions PHN and SA4|ED_PHN_SA4|Admitted patient care state and territory PHN_SA4", regex=True)
    selected &= measure.str.contains("rate|Patients|Services|Prescriptions|Hospitalisations|Presentations", case=False, regex=True)
    df = df[selected].copy()

    # One explicit vintage and population per source. The inpatient file is single-year.
    annual = df["financialyear"].fillna("").str.replace("–", "-", regex=False)
    current = df["source_csv"].str.contains("Medicare|prescriptions")
    inpatient = df["source_csv"].str.contains("Admitted patient care")
    df["period"] = annual.mask(inpatient & annual.eq(""), "2023-24")
    df = df.loc[(df["period"] == current.map({True:"2024-25", False:"2023-24"}))
                & df["demographic"].fillna("").isin(["", "Total"])
                & df["demographiccategory"].fillna("").isin(["", "Total"])].copy()
    if df["source_csv"].nunique() != 4:
        raise ValueError("Expected four PHN sources with pinned reporting periods")
    for col in ["providertype", "medicationtype", "separationtype", "presentationtype", "mentalhealthpresentationtype"]:
        if col not in df.columns:
            df[col] = ""
    wide, catalog = pivot_selected_long(
        df,
        index_cols=["phn_code_2017", "phn_name_2017"],
        name_cols=["period", "demographic", "demographiccategory", "source_csv", "measure", "providertype", "medicationtype", "separationtype", "presentationtype", "mentalhealthpresentationtype"],
    )

    if len(wide) != 31 or not wide["phn_code_2017"].is_unique:
        raise ValueError("PHN coverage mismatch")
    return wide, catalog


def prepare_lhd_status() -> pd.DataFrame:
    lhd_equivalent_bridge = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "geography"
        / "bridge_sa2_2021_to_lhd_equivalent_area_dominant.csv"
    )
    if lhd_equivalent_bridge.exists():
        return pd.DataFrame(
            [
                {
                    "geography": "LHD_equivalent",
                    "readiness": "partial_bridge_ready_context_table_not_built",
                    "prepared_table_created": "bridge_only",
                    "reason": "Deterministic SA2 2021 to LHD-equivalent bridge is present for jurisdictions with resolved official machine-readable sources; remaining jurisdictions are explicitly status-flagged.",
                    "next_deterministic_action": "Resolve remaining jurisdiction sources, then acquire machine-readable LHD-equivalent service/capacity/context indicators and join where analytically appropriate.",
                }
            ]
        )

    lhd_bridge = PROJECT_ROOT / "data" / "processed" / "geography" / "bridge_sa2_2021_to_lhd_area_dominant.csv"
    if lhd_bridge.exists():
        return pd.DataFrame(
            [
                {
                    "geography": "LHD",
                    "readiness": "bridge_ready_context_table_not_built",
                    "prepared_table_created": "bridge_only",
                    "reason": "Deterministic SA2 2021 to NSW LHD bridge is present; selected LHD service/capacity/context indicators have not yet been built.",
                    "next_deterministic_action": "Acquire machine-readable LHD service/capacity/context indicators and join them through the SA2-to-LHD bridge where analytically appropriate.",
                }
            ]
        )

    return pd.DataFrame(
        [
            {
                "geography": "LHD",
                "readiness": "not_ready",
                "prepared_table_created": "no",
                "reason": "Current raw source is cached/PDF state health geography material; no machine-readable SA2-to-LHD concordance and no selected LHD context table has been built.",
                "next_deterministic_action": "Acquire machine-readable LHD boundary/concordance or shapefile, map SA2 to LHD deterministically, then acquire state LHD service/capacity indicators.",
            }
        ]
    )


def missingness_profile(df: pd.DataFrame, table_name: str, key_cols: set[str]) -> pd.DataFrame:
    rows = []
    for col in df.columns:
        rows.append(
            {
                "table_name": table_name,
                "column_name": col,
                "is_key": col in key_cols,
                "rows": len(df),
                "missing_n": int(df[col].isna().sum()),
                "missing_pct": df[col].isna().mean() if len(df) else pd.NA,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    for path in [OUT, AUDIT, METHOD, SOURCE_REG]:
        path.mkdir(parents=True, exist_ok=True)

    table_rows: list[dict] = []
    catalogs = []
    profiles = []

    sa3, sa3_catalog = prepare_sa3_aihw()
    write_table(sa3, "sa3_selected_aihw_service_use_features_v02.csv", table_rows)
    sa3_catalog.insert(0, "prepared_table", "sa3_selected_aihw_service_use_features_v02.csv")
    catalogs.append(sa3_catalog)
    profiles.append(missingness_profile(sa3, "sa3_selected_aihw_service_use_features_v02.csv", {"sa3_code_2021", "geographic_area_name"}))

    lga, lga_catalog = prepare_lga_phidu()
    write_table(lga, "lga_selected_phidu_context_features_v02.csv", table_rows)
    lga_catalog.insert(0, "prepared_table", "lga_selected_phidu_context_features_v02.csv")
    catalogs.append(lga_catalog)
    profiles.append(missingness_profile(lga, "lga_selected_phidu_context_features_v02.csv", {"lga_code", "lga_name"}))

    phn_context, phn_context_catalog = prepare_phn_phidu()
    write_table(phn_context, "phn_selected_phidu_context_features_v02.csv", table_rows)
    phn_context_catalog.insert(0, "prepared_table", "phn_selected_phidu_context_features_v02.csv")
    catalogs.append(phn_context_catalog)
    profiles.append(missingness_profile(phn_context, "phn_selected_phidu_context_features_v02.csv", {"phn_component_code", "phn_component_name"}))

    phn_context_only = phn_only_context(phn_context)
    write_table(phn_context_only, "phn_selected_phidu_context_features_phn_only_v02.csv", table_rows)
    phn_context_only_catalog = phn_context_catalog.copy()
    phn_context_only_catalog["prepared_table"] = "phn_selected_phidu_context_features_phn_only_v02.csv"
    catalogs.append(phn_context_only_catalog)
    profiles.append(missingness_profile(phn_context_only, "phn_selected_phidu_context_features_phn_only_v02.csv", {"phn_code_2017", "phn_name_2017"}))

    phn_service, phn_service_catalog = prepare_phn_aihw_service_use()
    write_table(phn_service, "phn_selected_aihw_service_use_features_v02.csv", table_rows)
    phn_service_catalog.insert(0, "prepared_table", "phn_selected_aihw_service_use_features_v02.csv")
    catalogs.append(phn_service_catalog)
    profiles.append(missingness_profile(phn_service, "phn_selected_aihw_service_use_features_v02.csv", {"phn_code_2017", "phn_name_2017"}))

    lhd_status = prepare_lhd_status()
    write_table(lhd_status, "lhd_readiness_status_v02.csv", table_rows)

    feature_catalog = pd.concat(catalogs, ignore_index=True, sort=False)
    feature_catalog_path = SOURCE_REG / f"higher_geography_feature_catalog_v02_{RUN_TS}.csv"
    feature_catalog.to_csv(feature_catalog_path, index=False)

    missingness = pd.concat(profiles, ignore_index=True, sort=False)
    missingness_path = AUDIT / f"higher_geography_ready_missingness_v02_{RUN_TS}.csv"
    missingness.to_csv(missingness_path, index=False)

    build_register = pd.DataFrame(table_rows)
    audit_path = AUDIT / f"higher_geography_ready_build_register_{RUN_TS}.csv"
    build_register.to_csv(audit_path, index=False)

    note_path = METHOD / f"higher_geography_ready_note_{RUN_TS}.md"
    note_path.write_text(
        "\n".join(
            [
                "# Higher geography ready tables note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                "This build prepares selected wide tables for SA3, LGA and PHN from native long tables.",
                "The source long tables remain authoritative for drill-down; these outputs are curated EDA/join candidates.",
                "PHN PHIDU context is emitted both as the native component table and as a PHN-only 31-row table for direct PHN joins.",
                "AIHW service-use variables are outcome-adjacent and should be used in access-gap or descriptive models, not the first primary social-determinants model.",
                "Health district mapping is partial. Check jurisdiction status before use.",
            ]
        ),
        encoding="utf-8",
    )

    print("Built higher-geography outputs:")
    for row in table_rows:
        print(f"- {row['relative_path']} ({row['rows']} rows, {row['columns']} columns)")
    print(f"Feature catalog: {feature_catalog_path}")
    print(f"Missingness audit: {missingness_path}")
    print(f"Build audit: {audit_path}")
    print(f"Build note: {note_path}")


if __name__ == "__main__":
    main()
