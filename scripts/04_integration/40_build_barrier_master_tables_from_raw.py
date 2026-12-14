from __future__ import annotations

import csv
import hashlib
import io
import re
import warnings
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError


PROJECT_ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

RAW = PROJECT_ROOT / "data" / "raw"
OUT = PROJECT_ROOT / "data" / "processed" / "master_tables_v01"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
DICT = PROJECT_ROOT / "docs" / "data_dictionaries"
METHOD = PROJECT_ROOT / "docs" / "methodology"

GCP_ZIP = RAW / "abs" / "census_2021_gcp_sa2" / "2021_GCP_SA2_for_AUS_short-header.zip"
SA2_XLSX = RAW / "abs" / "geography" / "SA2_2021_AUST.xlsx"
RA_XLSX = RAW / "abs" / "geography" / "RA_2021_AUST.xlsx"
PHN_SA2_XLSX = RAW / "geography_bridges" / "phn_concordance" / "phn_2017_asgs2021_sa2.xlsx"
NSMHW_DIR = RAW / "abs" / "nsmhw"
PERSONAL_INCOME_ZIP = RAW / "abs" / "personal_income" / "downloads" / "All datacubes.zip"
JOBS_ZIP = RAW / "abs" / "jobs_in_australia" / "downloads" / "All datacubes.zip"
DBR_ZIP = RAW / "abs" / "data_by_region" / "downloads" / "All-data-by-region-data-items.zip"
AIHW_GEOSPATIAL_DIR = RAW / "aihw" / "geospatial_mental_health_activity" / "downloads"
AIHW_SA3_PROFILES = RAW / "aihw" / "regional_profiles_sa3_embedding_api" / "individual"
PHIDU_LGA = RAW / "phidu" / "official_lga_phn_context" / "phidu_official_lga_australia.xlsx"
PHIDU_PHN_LGA = RAW / "phidu" / "official_lga_phn_context" / "phidu_official_phn_with_component_lgas.xlsx"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def normalise_code(value) -> str | pd.NA:
    if pd.isna(value):
        return pd.NA
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return pd.NA
    if re.fullmatch(r"\d+\.0", text):
        text = text[:-2]
    return text


def slug(value: object, max_len: int = 120) -> str:
    text = "" if pd.isna(value) else str(value)
    text = text.strip().lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text:
        text = "unnamed"
    return text[:max_len].strip("_")


def clean_value(value):
    if pd.isna(value):
        return pd.NA
    text = str(value).strip()
    if text in {"", "-", "..", "n.p", "np", "N/A", "NA"}:
        return pd.NA
    if text.lower() in {"nan", "none", "null", "not published"}:
        return pd.NA
    text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return value


def numeric_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.map(clean_value), errors="coerce")


def source_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Required raw source not found: {path}")


def write_table(df: pd.DataFrame, filename: str, table_notes: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / filename
    df.to_csv(path, index=False, encoding="utf-8")
    table_notes.append(
        {
            "table_name": path.name,
            "relative_path": str(path.relative_to(PROJECT_ROOT)),
            "rows": len(df),
            "columns": len(df.columns),
            "sha256": source_hash(path),
        }
    )
    return path


def add_column_catalog(rows: list[dict], table_name: str, df: pd.DataFrame, source: str, role: str) -> None:
    for col in df.columns:
        rows.append(
            {
                "table_name": table_name,
                "column_name": col,
                "source": source,
                "role": role if not col.endswith("_share") and not col.endswith("_rate") else "deterministic_derived",
                "ai_entered_data": "no",
            }
        )


def read_gcp_table(table: str) -> pd.DataFrame:
    require(GCP_ZIP)
    target = f"2021Census_{table}_AUST_SA2.csv"
    with zipfile.ZipFile(GCP_ZIP) as z:
        matches = [n for n in z.namelist() if n.endswith(target)]
        if not matches:
            raise FileNotFoundError(f"{target} not found inside {GCP_ZIP}")
        df = pd.read_csv(z.open(matches[0]), dtype=str, low_memory=False)
    df["SA2_CODE_2021"] = df["SA2_CODE_2021"].map(normalise_code).astype("string")
    for col in df.columns:
        if col != "SA2_CODE_2021":
            df[col] = numeric_series(df[col])
    return df.rename(columns={"SA2_CODE_2021": "sa2_code_2021"})


def prefix_gcp_table(table: str) -> pd.DataFrame:
    df = read_gcp_table(table)
    prefix = table.lower()
    rename = {
        col: "sa2_code_2021" if col == "sa2_code_2021" else f"{prefix}_{slug(col)}"
        for col in df.columns
    }
    return df.rename(columns=rename)


def merge_one_to_one(tables: list[pd.DataFrame]) -> pd.DataFrame:
    out = tables[0].copy()
    for df in tables[1:]:
        out = out.merge(df, on="sa2_code_2021", how="outer", validate="one_to_one")
    return out


def load_sa2_spine() -> pd.DataFrame:
    require(SA2_XLSX)
    df = pd.read_excel(SA2_XLSX, dtype=str)
    keep = [
        "SA2_CODE_2021",
        "SA2_NAME_2021",
        "SA3_CODE_2021",
        "SA3_NAME_2021",
        "SA4_CODE_2021",
        "SA4_NAME_2021",
        "GCCSA_CODE_2021",
        "GCCSA_NAME_2021",
        "STATE_CODE_2021",
        "STATE_NAME_2021",
        "AREA_ALBERS_SQKM",
        "ASGS_LOCI_URI_2021",
    ]
    df = df[keep].rename(columns={c: c.lower() for c in keep})
    for col in [c for c in df.columns if c.endswith("_code_2021")]:
        df[col] = df[col].map(normalise_code).astype("string")
    df["area_albers_sqkm"] = pd.to_numeric(df["area_albers_sqkm"], errors="coerce")
    if df["sa2_code_2021"].duplicated().any():
        raise ValueError("Duplicate SA2 codes in ABS SA2 structure file.")
    return df


def load_phn_bridge() -> pd.DataFrame:
    require(PHN_SA2_XLSX)
    df = pd.read_excel(PHN_SA2_XLSX, dtype=str)
    out = df.rename(
        columns={
            "SA2_CODE_2021": "sa2_code_2021",
            "PHN_CODE_2017": "phn_code_2017",
            "PHN_NAME_2017": "phn_name_2017",
            "RATIO_FROM_TO": "sa2_to_phn_ratio",
            "INDIV_TO_REGION_QLTY_INDICATOR": "phn_bridge_individual_quality",
            "OVERALL_QUALITY_INDICATOR": "phn_bridge_overall_quality",
        }
    )[
        [
            "sa2_code_2021",
            "phn_code_2017",
            "phn_name_2017",
            "sa2_to_phn_ratio",
            "phn_bridge_individual_quality",
            "phn_bridge_overall_quality",
        ]
    ]
    out["sa2_code_2021"] = out["sa2_code_2021"].map(normalise_code).astype("string")
    out["sa2_to_phn_ratio"] = pd.to_numeric(out["sa2_to_phn_ratio"], errors="coerce")
    return out.sort_values(["sa2_code_2021", "sa2_to_phn_ratio"], ascending=[True, False]).drop_duplicates(
        "sa2_code_2021"
    )


def build_remoteness() -> pd.DataFrame:
    require(RA_XLSX)
    ra = pd.read_excel(RA_XLSX, dtype=str)
    ra = ra.rename(
        columns={
            "SA1_CODE_2021": "sa1_code_2021",
            "RA_CODE_2021": "remoteness_area_code_2021",
            "RA_NAME_2021": "remoteness_area_name_2021",
            "AREA_ALBERS_SQKM": "sa1_area_albers_sqkm",
        }
    )
    ra["sa1_code_2021"] = ra["sa1_code_2021"].map(normalise_code).astype("string")
    ra["sa2_code_2021"] = ra["sa1_code_2021"].str.slice(0, 9).astype("string")
    ra["sa1_area_albers_sqkm"] = pd.to_numeric(ra["sa1_area_albers_sqkm"], errors="coerce").fillna(0)
    grouped = (
        ra.groupby(["sa2_code_2021", "remoteness_area_code_2021", "remoteness_area_name_2021"], dropna=False)
        .agg(remoteness_sa1_count=("sa1_code_2021", "count"), remoteness_area_sqkm=("sa1_area_albers_sqkm", "sum"))
        .reset_index()
    )
    totals = grouped.groupby("sa2_code_2021", dropna=False)["remoteness_area_sqkm"].sum().rename("sa2_ra_area_sqkm")
    grouped = grouped.merge(totals, on="sa2_code_2021", how="left")
    grouped["remoteness_area_share_of_sa2"] = grouped["remoteness_area_sqkm"] / grouped["sa2_ra_area_sqkm"]
    primary = grouped.sort_values(
        ["sa2_code_2021", "remoteness_area_share_of_sa2", "remoteness_area_sqkm"],
        ascending=[True, False, False],
    ).drop_duplicates("sa2_code_2021")
    return primary[
        [
            "sa2_code_2021",
            "remoteness_area_code_2021",
            "remoteness_area_name_2021",
            "remoteness_area_share_of_sa2",
        ]
    ].copy()


def read_nsmhw_workbook(path: Path, sheet_name: str, prefix: str) -> pd.DataFrame:
    cols = [
        "sa2_code_2021",
        "sa2_name_from_source",
        f"{prefix}_persons_count",
        f"{prefix}_rrmse_pct",
        f"{prefix}_rrmse_flag",
        f"{prefix}_proportion_pct",
        f"{prefix}_ci_lower_pct",
        f"{prefix}_ci_upper_pct",
        f"{prefix}_population_count",
    ]
    df = pd.read_excel(path, sheet_name=sheet_name, skiprows=6, header=None, usecols=range(9), names=cols)
    df["sa2_code_2021"] = df["sa2_code_2021"].map(normalise_code).astype("string")
    df = df[df["sa2_code_2021"].str.fullmatch(r"\d{9}", na=False)].copy()
    for col in cols:
        if col not in {"sa2_code_2021", "sa2_name_from_source", f"{prefix}_rrmse_flag"}:
            df[col] = numeric_series(df[col])
    return df.drop(columns=["sa2_name_from_source"])


def build_nsmhw_outcomes() -> pd.DataFrame:
    require(NSMHW_DIR)
    workbooks = {
        "Any_12-month_mental_disorder_-_modelled_-_SA2.xlsx": [("Persons", "nsmhw_any_12m_mental_disorder")],
        "12-month_Anxiety_disorders_-_modelled_-_SA2.xlsx": [("Persons", "nsmhw_12m_anxiety_disorder")],
        "12-month_Affective_disorders_-_modelled_-_SA2.xlsx": [("Persons", "nsmhw_12m_affective_disorder")],
        "12-month_Substance_Use_disorders_-_modelled_-_SA2.xlsx": [("Persons", "nsmhw_12m_substance_use_disorder")],
        "Comorbidity_of_12-month_mental_disorders_and_physical_conditions_-_modelled_-_SA2.xlsx": [
            ("Persons", "nsmhw_12m_mental_physical_comorbidity")
        ],
        "Any_12-month_mental_disorder_by_severity_-_modelled_-_SA2.xlsx": [
            ("Mild severity - Persons", "nsmhw_any_12m_mild_severity"),
            ("Moderate severity - Persons", "nsmhw_any_12m_moderate_severity"),
            ("Severe severity - Persons", "nsmhw_any_12m_severe_severity"),
        ],
    }
    parts = []
    for filename, sheets in workbooks.items():
        path = NSMHW_DIR / filename
        require(path)
        for sheet, prefix in sheets:
            parts.append(read_nsmhw_workbook(path, sheet, prefix))
    return merge_one_to_one(parts)


def build_census_access_need() -> pd.DataFrame:
    tables = [
        "G01",
        "G02",
        "G18",
        "G19B",
        "G19C",
        "G21C",
        "G23",
        "G25",
        "G27A",
        "G27B",
        "G29",
        "G32",
        "G33",
        "G34",
        "G35",
        "G37",
        "G38",
        "G39",
        "G40",
        "G41",
        "G42",
        "G43",
        "G44",
        "G45",
    ]
    return merge_one_to_one([prefix_gcp_table(table) for table in tables])


def build_cultural_language() -> pd.DataFrame:
    birth_tables = [f"G09{letter}" for letter in "ABCDEFGH"]
    birth = merge_one_to_one([read_gcp_table(table) for table in birth_tables])
    birth_keep = ["sa2_code_2021"] + [
        c for c in birth.columns if re.fullmatch(r"P_.+_Tot", c) and not re.fullmatch(r"P_Tot_Tot", c)
    ]
    if "P_Tot_Tot" in birth.columns:
        birth_keep.append("P_Tot_Tot")
    birth = birth[birth_keep].rename(columns={"P_Tot_Tot": "birthplace_total_count"})
    rename = {}
    for col in birth.columns:
        if col in {"sa2_code_2021", "birthplace_total_count"}:
            continue
        country = re.sub(r"^P_|_Tot$", "", col)
        rename[col] = f"birthplace_{slug(country)}_count"
    birth = birth.rename(columns=rename)
    if "birthplace_total_count" in birth.columns:
        for col in [c for c in birth.columns if c.startswith("birthplace_") and c.endswith("_count") and c != "birthplace_total_count"]:
            birth[col.replace("_count", "_share")] = birth[col] / birth["birthplace_total_count"].replace({0: pd.NA})

    lang_tables = [f"G13{letter}" for letter in "ABCDE"]
    lang = merge_one_to_one([read_gcp_table(table) for table in lang_tables])
    lang_keep = ["sa2_code_2021"] + [
        c for c in lang.columns if c.startswith("POL_") or c.startswith("P_LUatH_") or c.startswith("P_Tot_")
    ]
    lang = lang[lang_keep].rename(columns={"P_Tot_Tot": "language_total_count"})
    rename = {}
    for col in lang.columns:
        if col in {"sa2_code_2021", "language_total_count"}:
            continue
        rename[col] = f"language_{slug(col)}_count"
    lang = lang.rename(columns=rename)
    if "language_total_count" in lang.columns:
        for col in [c for c in lang.columns if c.startswith("language_") and c.endswith("_tot_count")]:
            lang[col.replace("_count", "_share")] = lang[col] / lang["language_total_count"].replace({0: pd.NA})
        for col in [c for c in lang.columns if c.endswith("uolse_nwornaa_count")]:
            lang[col.replace("_count", "_share")] = lang[col] / lang["language_total_count"].replace({0: pd.NA})

    return birth.merge(lang, on="sa2_code_2021", how="outer", validate="one_to_one")


def flatten_columns(columns) -> list[str]:
    out = []
    used = {}
    for col in columns:
        parts = [str(p) for p in (col if isinstance(col, tuple) else (col,)) if not str(p).startswith("Unnamed")]
        name = slug("_".join(parts))
        used[name] = used.get(name, 0) + 1
        if used[name] > 1:
            name = f"{name}_{used[name]}"
        out.append(name)
    return out


def read_zip_xlsx(zip_path: Path, startswith: str) -> bytes:
    require(zip_path)
    with zipfile.ZipFile(zip_path) as z:
        matches = [n for n in z.namelist() if n.startswith(startswith)]
        if not matches:
            raise FileNotFoundError(f"No workbook starting with {startswith!r} inside {zip_path}")
        return z.read(matches[0])


def build_personal_income_sa2() -> pd.DataFrame:
    xlsx = read_zip_xlsx(PERSONAL_INCOME_ZIP, "Table 1 - Total income")
    df = pd.read_excel(io.BytesIO(xlsx), sheet_name="Table 1.4", header=[5, 6], dtype=str)
    df.columns = flatten_columns(df.columns)
    df = df.rename(columns={"sa2": "sa2_code_2021", "sa2_name": "sa2_name_2021"})
    df["sa2_code_2021"] = df["sa2_code_2021"].map(normalise_code).astype("string")
    df = df[df["sa2_code_2021"].str.fullmatch(r"\d{9}", na=False)].copy()
    for col in df.columns:
        if col not in {"sa2_code_2021", "sa2_name_2021"}:
            df[col] = numeric_series(df[col])
    return df


def build_jobs_sa2() -> pd.DataFrame:
    xlsx = read_zip_xlsx(JOBS_ZIP, "Table 1 - Jobs and employment income")
    df = pd.read_excel(io.BytesIO(xlsx), sheet_name="Table 1.5", header=[5, 6, 7], dtype=str)
    df.columns = flatten_columns(df.columns)
    df = df.rename(columns={"sa2": "sa2_code_2021", "sa2_name": "sa2_name_2021"})
    df["sa2_code_2021"] = df["sa2_code_2021"].map(normalise_code).astype("string")
    df = df[df["sa2_code_2021"].str.fullmatch(r"\d{9}", na=False)].copy()
    for col in df.columns:
        if col not in {"sa2_code_2021", "sa2_name_2021"}:
            df[col] = numeric_series(df[col])
    return df


def build_dbr_population_people_sa2_long() -> pd.DataFrame:
    require(DBR_ZIP)
    xlsx = read_zip_xlsx(DBR_ZIP, "14100DO0001")
    df = pd.read_excel(io.BytesIO(xlsx), sheet_name="Table 1", header=6, dtype=str)
    df = df.rename(columns={"Code": "sa2_code_2021", "Label": "sa2_name_2021", "Year": "year"})
    df["sa2_code_2021"] = df["sa2_code_2021"].map(normalise_code).astype("string")
    df = df[df["sa2_code_2021"].str.fullmatch(r"\d{9}", na=False)].copy()
    df["year"] = numeric_series(df["year"]).astype("Int64")
    for col in df.columns:
        if col not in {"sa2_code_2021", "sa2_name_2021", "year"}:
            df[col] = numeric_series(df[col])
    df = df.rename(columns={col: slug(col) for col in df.columns})
    return df


def read_csv_from_zip(z: zipfile.ZipFile, member: str) -> pd.DataFrame:
    last_error = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin1"):
        try:
            return pd.read_csv(z.open(member), dtype=str, encoding=enc, low_memory=False)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise last_error


def build_aihw_geospatial_long() -> pd.DataFrame:
    rows = []
    for zip_path in sorted(AIHW_GEOSPATIAL_DIR.glob("*.zip")):
        with zipfile.ZipFile(zip_path) as z:
            for member in z.namelist():
                if not member.lower().endswith(".csv"):
                    continue
                df = read_csv_from_zip(z, member)
                df.columns = [slug(c) for c in df.columns]
                df.insert(0, "source_csv", member)
                df.insert(0, "source_zip", zip_path.name)
                rows.append(df)
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True, sort=False)


def build_aihw_sa3_profiles_long() -> pd.DataFrame:
    frames = []
    pattern = re.compile(r"aihw_regional_profiles_sa3_(\d{5})_(.+?)_2021_22\.csv$", re.I)
    for path in sorted(AIHW_SA3_PROFILES.glob("*.csv")):
        match = pattern.search(path.name)
        try:
            df = pd.read_csv(path, dtype=str, low_memory=False)
        except EmptyDataError:
            continue
        keep = [
            "Year",
            "Topics",
            "Practitioner",
            "Age Group",
            "Measure",
            "Metric",
            "Geographic Area Name",
            "Geographic Area Type",
            "SUM(Values)",
        ]
        present = [c for c in keep if c in df.columns]
        df = df[present].copy()
        df.insert(0, "sa3_code_2021", match.group(1) if match else pd.NA)
        df.insert(1, "source_file", path.name)
        df = df.rename(columns={c: slug(c) for c in df.columns})
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True, sort=False)


def build_phn_population(master: pd.DataFrame) -> pd.DataFrame:
    pop_col = "nsmhw_any_12m_mental_disorder_population_count"
    if pop_col not in master.columns:
        return pd.DataFrame()
    df = master.dropna(subset=["phn_code_2017"]).copy()
    return (
        df.groupby(["phn_code_2017", "phn_name_2017"], dropna=False)
        .agg(
            phn_sa2_count=("sa2_code_2021", "count"),
            phn_population_16_85_from_nsmhw_any_12m=("nsmhw_any_12m_mental_disorder_population_count", "sum"),
            phn_any_12m_mental_disorder_persons_estimated=("nsmhw_any_12m_mental_disorder_persons_count", "sum"),
        )
        .reset_index()
    )


def phidu_sheet_to_long(path: Path, geography: str, max_sheets: int | None = None, selected_sheets=None) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    xl = pd.ExcelFile(path)
    skip = {"Front_page", "Topics", "Contents", "Key", "Notes_on_the_data"}
    sheets = [s for s in xl.sheet_names if s not in skip and (selected_sheets is None or s in selected_sheets)]
    if max_sheets is not None:
        sheets = sheets[:max_sheets]
    out_frames = []
    for sheet in sheets:
        raw = pd.read_excel(xl, sheet_name=sheet, header=None, dtype=str)
        if raw.shape[0] < 6 or raw.shape[1] < 3:
            continue
        header0 = raw.iloc[0].ffill()
        # Merged subheadings reset at each new top-level group.
        subheads = raw.iloc[1:3].T.groupby(raw.iloc[0].notna().cumsum()).ffill()
        header3 = raw.iloc[3].ffill() if raw.shape[0] > 3 else pd.Series([pd.NA] * raw.shape[1])
        header4 = raw.iloc[4]
        data = raw.iloc[5:].copy()
        # PHN sheets repeat the network rows in a second totals section.
        if geography == "phn_component":
            totals = data.iloc[:, :2].apply(lambda c: c.str.strip().eq("Primary Health Network totals")).any(axis=1)
            data = data.loc[~totals.cummax()]
        code = data.iloc[:, 0].map(normalise_code)
        data = data[code.astype("string").str.fullmatch(r"[A-Z]*\d+[a-z]?", na=False)].copy()
        if data.empty:
            continue
        base = pd.DataFrame(
            {
                f"{geography}_code": data.iloc[:, 0].map(normalise_code).astype("string"),
                f"{geography}_name": data.iloc[:, 1].astype("string").str.strip(),
            }
        )
        value_rows = []
        for idx in range(2, raw.shape[1]):
            measure_type = header4.iloc[idx]
            if pd.isna(measure_type) or str(measure_type).strip() == "":
                continue
            measure_group = header0.iloc[idx]
            measure_period = header3.iloc[idx]
            vals = numeric_series(data.iloc[:, idx])
            tmp = base.copy()
            tmp["source_workbook"] = path.name
            tmp["source_sheet"] = sheet
            tmp["measure_group"] = str(measure_group).strip() if not pd.isna(measure_group) else ""
            tmp["measure_detail"] = " | ".join(str(v).strip() for v in subheads.iloc[idx].dropna())
            tmp["source_column"] = idx + 1
            tmp["measure_period_or_context"] = str(measure_period).strip() if not pd.isna(measure_period) else ""
            tmp["measure_type"] = str(measure_type).strip()
            tmp["value"] = vals.values
            value_rows.append(tmp)
        if value_rows:
            out_frames.append(pd.concat(value_rows, ignore_index=True))
    if not out_frames:
        return pd.DataFrame()
    return pd.concat(out_frames, ignore_index=True)


def build_status_register() -> pd.DataFrame:
    rows = [
        {
            "topic": "local_mental_service_availability",
            "source_path": str((RAW / "healthdirect" / "service_finder").relative_to(PROJECT_ROOT)),
            "status": "source_page_cached_no_public_bulk_table_confirmed",
            "quantitative_table_built": "no",
        },
        {
            "topic": "multicultural_service_availability",
            "source_path": str((RAW / "healthdirect" / "service_finder").relative_to(PROJECT_ROOT)),
            "status": "needs_structured_service_directory_or_api_before_geocoding",
            "quantitative_table_built": "no",
        },
        {
            "topic": "multicultural_service_use",
            "source_path": str((RAW / "dss" / "data_exchange").relative_to(PROJECT_ROOT)),
            "status": "source_page_cached_public_local_aggregate_extract_not_confirmed",
            "quantitative_table_built": "no",
        },
        {
            "topic": "neighbourhood_centre_availability",
            "source_path": str((RAW / "neighbourhood_centres").relative_to(PROJECT_ROOT)),
            "status": "source_page_cached_national_structured_list_not_confirmed",
            "quantitative_table_built": "no",
        },
        {
            "topic": "lhd_context",
            "source_path": str((RAW / "state_health_geography").relative_to(PROJECT_ROOT)),
            "status": "pdf_source_present_no_machine_readable_sa2_lhd_concordance_built",
            "quantitative_table_built": "no",
        },
    ]
    return pd.DataFrame(rows)


def main() -> None:
    for path in [OUT, AUDIT, DICT, METHOD]:
        path.mkdir(parents=True, exist_ok=True)

    table_notes: list[dict] = []
    column_rows: list[dict] = []

    spine = load_sa2_spine()
    phn = load_phn_bridge()
    remoteness = build_remoteness()
    outcomes = build_nsmhw_outcomes()

    master = (
        spine.merge(phn, on="sa2_code_2021", how="left", validate="one_to_one")
        .merge(remoteness, on="sa2_code_2021", how="left", validate="one_to_one")
        .merge(outcomes, on="sa2_code_2021", how="left", validate="one_to_one")
    )
    write_table(master, "master_sa2.csv", table_notes)
    add_column_catalog(column_rows, "master_sa2.csv", master, "ABS geography, PHN concordance, ASGS remoteness, ABS NSMHW", "identifier_or_outcome")

    census_access = build_census_access_need()
    write_table(census_access, "sa2_census_access_need_2021.csv", table_notes)
    add_column_catalog(column_rows, "sa2_census_access_need_2021.csv", census_access, "ABS 2021 Census GCP SA2", "raw_source_column")

    cultural = build_cultural_language()
    write_table(cultural, "sa2_cultural_birthplace_language_2021.csv", table_notes)
    add_column_catalog(column_rows, "sa2_cultural_birthplace_language_2021.csv", cultural, "ABS 2021 Census GCP SA2 G09/G13", "raw_or_deterministic_share")

    personal_income = build_personal_income_sa2()
    write_table(personal_income, "sa2_abs_personal_income_2018_19_to_2022_23.csv", table_notes)
    add_column_catalog(column_rows, "sa2_abs_personal_income_2018_19_to_2022_23.csv", personal_income, "ABS Personal Income in Australia Table 1.4", "raw_source_column")

    jobs = build_jobs_sa2()
    write_table(jobs, "sa2_abs_jobs_income_2018_19_to_2022_23.csv", table_notes)
    add_column_catalog(column_rows, "sa2_abs_jobs_income_2018_19_to_2022_23.csv", jobs, "ABS Jobs in Australia Table 1.5", "raw_source_column")

    dbr = build_dbr_population_people_sa2_long()
    write_table(dbr, "sa2_abs_data_by_region_population_people_2011_25_long.csv", table_notes)
    add_column_catalog(column_rows, "sa2_abs_data_by_region_population_people_2011_25_long.csv", dbr, "ABS Data by Region Table 1", "raw_source_column")

    aihw_geo = build_aihw_geospatial_long()
    write_table(aihw_geo, "native_aihw_geospatial_mental_health_service_use_long.csv", table_notes)
    add_column_catalog(column_rows, "native_aihw_geospatial_mental_health_service_use_long.csv", aihw_geo, "AIHW geospatial mental health service activity downloads", "raw_source_column")

    aihw_sa3 = build_aihw_sa3_profiles_long()
    write_table(aihw_sa3, "sa3_aihw_regional_profiles_mental_health_service_use_long.csv", table_notes)
    add_column_catalog(column_rows, "sa3_aihw_regional_profiles_mental_health_service_use_long.csv", aihw_sa3, "AIHW regional profiles SA3 CSV cache", "raw_source_column")

    phn_population = build_phn_population(master)
    write_table(phn_population, "phn_population_need_denominators_from_sa2.csv", table_notes)
    add_column_catalog(column_rows, "phn_population_need_denominators_from_sa2.csv", phn_population, "Derived by grouping master_sa2 over PHN code", "deterministic_derived")

    phidu_lga = phidu_sheet_to_long(PHIDU_LGA, "lga")
    write_table(phidu_lga, "lga_phidu_social_health_atlas_long.csv", table_notes)
    add_column_catalog(column_rows, "lga_phidu_social_health_atlas_long.csv", phidu_lga, "PHIDU Social Health Atlas LGA workbook", "raw_source_column_long")

    phidu_phn = phidu_sheet_to_long(PHIDU_PHN_LGA, "phn_component")
    write_table(phidu_phn, "phn_phidu_social_health_atlas_with_component_lgas_long.csv", table_notes)
    add_column_catalog(column_rows, "phn_phidu_social_health_atlas_with_component_lgas_long.csv", phidu_phn, "PHIDU Social Health Atlas PHN workbook", "raw_source_column_long")

    status = build_status_register()
    write_table(status, "source_gap_status_register.csv", table_notes)
    add_column_catalog(column_rows, "source_gap_status_register.csv", status, "Raw source cache/status inspection", "audit_status")

    table_register = pd.DataFrame(table_notes)
    table_register.insert(0, "run_timestamp", RUN_TS)
    table_register.to_csv(AUDIT / f"barrier_master_tables_build_register_{RUN_TS}.csv", index=False)

    column_catalog = pd.DataFrame(column_rows)
    column_catalog.insert(0, "run_timestamp", RUN_TS)
    column_catalog.to_csv(DICT / f"barrier_master_tables_column_catalog_{RUN_TS}.csv", index=False)

    source_manifest_rows = []
    for path in [
        GCP_ZIP,
        SA2_XLSX,
        RA_XLSX,
        PHN_SA2_XLSX,
        PERSONAL_INCOME_ZIP,
        JOBS_ZIP,
        DBR_ZIP,
        PHIDU_LGA,
        PHIDU_PHN_LGA,
    ] + sorted(NSMHW_DIR.glob("*.xlsx")) + sorted(AIHW_GEOSPATIAL_DIR.glob("*.zip")):
        if path.exists():
            source_manifest_rows.append(
                {
                    "run_timestamp": RUN_TS,
                    "source_relative_path": str(path.relative_to(PROJECT_ROOT)),
                    "bytes": path.stat().st_size,
                    "sha256": source_hash(path),
                }
            )
    pd.DataFrame(source_manifest_rows).to_csv(AUDIT / f"barrier_master_tables_source_manifest_{RUN_TS}.csv", index=False)

    note = METHOD / f"barrier_master_tables_build_note_{RUN_TS}.md"
    note.write_text(
        "\n".join(
            [
                "# Barrier master tables build note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                "This build is deterministic. It reads only files under data/raw and does not enter synthetic values.",
                "Missing or unavailable structured sources are recorded in source_gap_status_register.csv rather than imputed.",
                "",
                "Service-use tables are kept at native geography and should be treated as outcome-adjacent/endogenous in modelling.",
                "Country-of-birth and language/proficiency variables are retained as separate source columns and deterministic shares.",
            ]
        ),
        encoding="utf-8",
    )

    print("Built tables:")
    for row in table_notes:
        print(f"- {row['relative_path']} ({row['rows']} rows, {row['columns']} columns)")
    print(f"Audit register: {AUDIT / f'barrier_master_tables_build_register_{RUN_TS}.csv'}")
    print(f"Column catalog: {DICT / f'barrier_master_tables_column_catalog_{RUN_TS}.csv'}")


if __name__ == "__main__":
    main()
