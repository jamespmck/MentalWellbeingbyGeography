from __future__ import annotations

import hashlib
import re
import warnings
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)
MASTER_DIR = PROJECT_ROOT / "data" / "processed" / "master_tables_v01"
OUT = PROJECT_ROOT / "data" / "processed" / "modelling_views_v01"
AUDIT = PROJECT_ROOT / "outputs" / "audits"
DICT = PROJECT_ROOT / "docs" / "data_dictionaries"
SOURCE_REG = PROJECT_ROOT / "docs" / "source_registers"
METHOD = PROJECT_ROOT / "docs" / "methodology"

RUN_TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def read_csv(name: str, **kwargs) -> pd.DataFrame:
    path = MASTER_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Required table not found: {path}")
    return pd.read_csv(path, low_memory=False, **kwargs)


def normalise_key_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if col.endswith("_code_2021") or col in {"sa2_code_2021", "phn_code_2017"}:
            out[col] = out[col].astype("string").str.replace(r"\.0$", "", regex=True).str.strip()
    return out


def safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    num = pd.to_numeric(num, errors="coerce")
    den = pd.to_numeric(den, errors="coerce")
    return num / den.where(den != 0)


def n(df: pd.DataFrame, col: str) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce")
    return pd.Series(pd.NA, index=df.index, dtype="Float64")


def first_existing(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    out = pd.Series(pd.NA, index=df.index, dtype="Float64")
    for col in cols:
        if col in df.columns:
            out = out.fillna(pd.to_numeric(df[col], errors="coerce"))
    return out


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


def base_columns(master: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "sa2_code_2021",
        "sa2_name_2021",
        "sa3_code_2021",
        "sa3_name_2021",
        "sa4_code_2021",
        "sa4_name_2021",
        "state_code_2021",
        "state_name_2021",
        "phn_code_2017",
        "phn_name_2017",
        "remoteness_area_code_2021",
        "remoteness_area_name_2021",
        "remoteness_area_share_of_sa2",
        "area_albers_sqkm",
        "nsmhw_any_12m_mental_disorder_persons_count",
        "nsmhw_any_12m_mental_disorder_rrmse_pct",
        "nsmhw_any_12m_mental_disorder_rrmse_flag",
        "nsmhw_any_12m_mental_disorder_proportion_pct",
        "nsmhw_any_12m_mental_disorder_ci_lower_pct",
        "nsmhw_any_12m_mental_disorder_ci_upper_pct",
        "nsmhw_any_12m_mental_disorder_population_count",
        "nsmhw_any_12m_severe_severity_proportion_pct",
        "nsmhw_12m_anxiety_disorder_proportion_pct",
        "nsmhw_12m_affective_disorder_proportion_pct",
        "nsmhw_12m_substance_use_disorder_proportion_pct",
        "nsmhw_12m_mental_physical_comorbidity_proportion_pct",
    ]
    return master[[c for c in cols if c in master.columns]].copy()


def build_derived_social_features(census: pd.DataFrame, income: pd.DataFrame, jobs: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    out = census[["sa2_code_2021"]].copy()
    pop = n(census, "g01_tot_p_p")
    out["population_total_census_2021"] = pop
    out["population_density_census_per_sqkm"] = safe_div(pop, n(master.set_index("sa2_code_2021").reindex(census["sa2_code_2021"]) .reset_index(), "area_albers_sqkm"))

    out["age_0_14_count"] = n(census, "g01_age_0_4_yr_p") + n(census, "g01_age_5_14_yr_p")
    out["age_15_24_count"] = n(census, "g01_age_15_19_yr_p") + n(census, "g01_age_20_24_yr_p")
    out["age_25_44_count"] = n(census, "g01_age_25_34_yr_p") + n(census, "g01_age_35_44_yr_p")
    out["age_45_64_count"] = n(census, "g01_age_45_54_yr_p") + n(census, "g01_age_55_64_yr_p")
    out["age_65_plus_count"] = n(census, "g01_age_65_74_yr_p") + n(census, "g01_age_75_84_yr_p") + n(census, "g01_age_85ov_p")
    for col in ["age_0_14_count", "age_15_24_count", "age_25_44_count", "age_45_64_count", "age_65_plus_count"]:
        out[col.replace("_count", "_share")] = safe_div(out[col], pop)

    out["indigenous_persons_count"] = n(census, "g01_indigenous_p_tot_p")
    out["indigenous_persons_share"] = safe_div(out["indigenous_persons_count"], pop)
    out["language_other_than_english_home_count"] = n(census, "g01_lang_used_home_oth_lang_p")
    out["language_other_than_english_home_share"] = safe_div(out["language_other_than_english_home_count"], pop)
    out["birthplace_elsewhere_count"] = n(census, "g01_birthplace_elsewhere_p")
    out["birthplace_elsewhere_share"] = safe_div(out["birthplace_elsewhere_count"], pop)

    out["need_assistance_core_activity_count"] = n(census, "g18_p_tot_need_for_assistance")
    out["need_assistance_core_activity_denominator"] = n(census, "g18_p_tot_tot")
    out["need_assistance_core_activity_share"] = safe_div(
        out["need_assistance_core_activity_count"], out["need_assistance_core_activity_denominator"]
    )

    carer_den = n(census, "g25_p_tot_tot")
    out["unpaid_disability_assistance_count"] = n(census, "g25_p_tot_prvided_unpaid_assist")
    out["unpaid_disability_assistance_share"] = safe_div(out["unpaid_disability_assistance_count"], carer_den)

    volunteer_den = n(census, "g23_p_tot_tot")
    out["volunteer_count"] = n(census, "g23_p_tot_volunteer")
    out["volunteer_share"] = safe_div(out["volunteer_count"], volunteer_den)

    out["lone_person_household_persons_count"] = n(census, "g27b_p_lonepsn_tot")
    out["lone_person_household_persons_share"] = safe_div(out["lone_person_household_persons_count"], pop)
    out["lone_parent_persons_count"] = n(census, "g27b_p_lonepnt_tot")
    out["lone_parent_persons_share"] = safe_div(out["lone_parent_persons_count"], pop)

    out["no_motor_vehicle_dwellings_count"] = n(census, "g34_num_mvs_per_dweling_0_mvs")
    out["motor_vehicle_dwelling_denominator"] = n(census, "g34_total_dwelings")
    out["no_motor_vehicle_dwellings_share"] = safe_div(
        out["no_motor_vehicle_dwellings_count"], out["motor_vehicle_dwelling_denominator"]
    )

    out["unemployed_count"] = n(census, "g43_lfs_unmplyed_lookng_for_wrk_p")
    out["labour_force_count"] = n(census, "g43_lfs_tot_lf_p")
    out["unemployment_rate"] = safe_div(out["unemployed_count"], out["labour_force_count"])
    out["labour_force_participation_pct_source"] = n(census, "g43_percnt_labforc_prticipation_p")
    out["employment_to_population_pct_source"] = n(census, "g43_percnt_employment_to_populn_p")

    out["median_age_persons_census"] = n(census, "g02_median_age_persons")
    out["median_weekly_personal_income_census"] = n(census, "g02_median_tot_prsnl_inc_weekly")
    out["median_weekly_household_income_census"] = n(census, "g02_median_tot_hhd_inc_weekly")
    out["median_weekly_family_income_census"] = n(census, "g02_median_tot_fam_inc_weekly")
    out["median_weekly_rent_census"] = n(census, "g02_median_rent_weekly")
    out["median_monthly_mortgage_repayment_census"] = n(census, "g02_median_mortgage_repay_monthly")
    out["average_persons_per_bedroom_census"] = n(census, "g02_average_num_psns_per_bedroom")
    out["average_household_size_census"] = n(census, "g02_average_household_size")

    out["renting_households_count"] = n(census, "g37_r_tot_total")
    out["public_or_community_housing_households_count"] = n(census, "g37_r_st_h_auth_total") + n(census, "g37_r_com_hp_total")
    out["tenure_household_denominator"] = n(census, "g37_total_total")
    out["renting_households_share"] = safe_div(out["renting_households_count"], out["tenure_household_denominator"])
    out["public_or_community_housing_households_share"] = safe_div(
        out["public_or_community_housing_households_count"], out["tenure_household_denominator"]
    )

    low_income_cols = [
        "g33_negative_nil_income_tot",
        "g33_hi_1_149_tot",
        "g33_hi_150_299_tot",
        "g33_hi_300_399_tot",
        "g33_hi_400_499_tot",
        "g33_hi_500_649_tot",
    ]
    out["low_income_households_count"] = sum(n(census, col) for col in low_income_cols)
    out["household_income_denominator"] = n(census, "g33_tot_tot")
    out["low_income_households_share"] = safe_div(out["low_income_households_count"], out["household_income_denominator"])

    inc = income[["sa2_code_2021"]].copy()
    for col in [
        "earners_persons_2022_23",
        "median_2022_23",
        "mean_2022_23",
        "sum_2022_23",
        "median_age_of_earners_years_2022_23",
    ]:
        if col in income.columns:
            inc[f"personal_income_{col}"] = pd.to_numeric(income[col], errors="coerce")
    out = out.merge(inc, on="sa2_code_2021", how="left", validate="one_to_one")

    job = jobs[["sa2_code_2021"]].copy()
    for col in [
        "number_of_jobs_000_persons_2022_23",
        "median_employment_income_per_job_persons_2022_23",
    ]:
        if col in jobs.columns:
            job[f"jobs_{col}"] = pd.to_numeric(jobs[col], errors="coerce")
    out = out.merge(job, on="sa2_code_2021", how="left", validate="one_to_one")
    if "jobs_number_of_jobs_000_persons_2022_23" in out.columns:
        out["jobs_per_1000_census_population_2022_23"] = safe_div(
            out["jobs_number_of_jobs_000_persons_2022_23"] * 1_000_000, pop
        )

    return out


def build_cultural_features(cultural: pd.DataFrame) -> pd.DataFrame:
    out = cultural[["sa2_code_2021"]].copy()
    keep = [
        c
        for c in cultural.columns
        if c.endswith("_share")
        or c in {"birthplace_total_count", "language_total_count"}
        or (c.endswith("_count") and any(x in c for x in ["china", "india", "nepal", "vietnam", "afghanistan", "arabic", "mandarin", "hindi", "punjabi", "urdu"]))
    ]
    for col in keep:
        if col != "sa2_code_2021":
            out[col] = pd.to_numeric(cultural[col], errors="coerce")
    return out


def normalise_phn_code(value) -> str | pd.NA:
    if pd.isna(value):
        return pd.NA
    text = str(value).strip().upper().replace("-", "")
    match = re.search(r"PHN\d+", text)
    return match.group(0) if match else text


def build_service_use_native_tables(aihw: pd.DataFrame, phn_pop: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    aihw = aihw.copy()
    if "value" in aihw.columns:
        aihw["value_numeric"] = pd.to_numeric(aihw["value"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    if "geographicareacode" in aihw.columns:
        aihw["geographicareacode_normalised"] = aihw["geographicareacode"].map(normalise_phn_code)

    phn = aihw[aihw.get("geographicareatype", pd.Series(index=aihw.index)).eq("PHN")].copy()
    phn = phn.merge(
        phn_pop.rename(columns={"phn_code_2017": "geographicareacode_normalised"}),
        on="geographicareacode_normalised",
        how="left",
    )

    sa4 = aihw[aihw.get("geographicareatype", pd.Series(index=aihw.index)).eq("SA4")].copy()
    return phn, sa4


def build_service_gap_register() -> pd.DataFrame:
    rows = [
        {
            "gap_domain": "local_mental_service_availability",
            "desired_variable": "mental_health_service_sites_within_distance_or_region",
            "current_resolution": "not_resolved_as_quantitative_variable",
            "why_not_resolved": "Healthdirect/NHSD entry page is cached but no approved public bulk table or API extract is present in raw sources.",
            "next_deterministic_action": "Acquire approved service directory extract with service type, address/coordinates, eligibility, bulk billing/cost and languages; then geocode and count by SA2/LGA/PHN.",
            "model_use_now": "exclude_from_modelling_views",
        },
        {
            "gap_domain": "multicultural_service_availability",
            "desired_variable": "language_matched_service_count_by_language_and_region",
            "current_resolution": "not_resolved_as_quantitative_variable",
            "why_not_resolved": "Language-capable service-location data are not available in the current raw machine-readable files.",
            "next_deterministic_action": "Acquire service records with languages supported/interpreter availability; join to Census language demand and calculate language-weighted availability.",
            "model_use_now": "demand_side_language_features_only",
        },
        {
            "gap_domain": "multicultural_service_use",
            "desired_variable": "service_use_by_language_or_cultural_group",
            "current_resolution": "not_resolved_as_quantitative_variable",
            "why_not_resolved": "DSS Data Exchange page is cached, but no public local aggregate extract by language/cultural group is present.",
            "next_deterministic_action": "Request/access aggregate DEX outputs by service type, geography and language/country where governance permits.",
            "model_use_now": "exclude_from_modelling_views",
        },
        {
            "gap_domain": "neighbourhood_centre_availability",
            "desired_variable": "neighbourhood_or_community_centre_count_by_region",
            "current_resolution": "not_resolved_as_quantitative_variable",
            "why_not_resolved": "ANHCA page is cached but no national machine-readable centre list is present.",
            "next_deterministic_action": "Acquire state network member directories or a national centre list; geocode and aggregate to SA2/LGA/PHN.",
            "model_use_now": "exclude_from_modelling_views",
        },
        {
            "gap_domain": "phn_funded_services_proportional_to_population",
            "desired_variable": "phn_funded_service_sites_or_funding_per_capita",
            "current_resolution": "partially_resolved_need_denominator_only",
            "why_not_resolved": "PHN population/estimated-need denominators are built, but no structured PHN-funded service-site/funding table is present.",
            "next_deterministic_action": "Acquire PHN commissioning/service outlet datasets, GrantConnect award records, or PHN annual-report tables; classify program/service type and aggregate per PHN population/need.",
            "model_use_now": "use_denominators_only_no_funding_adequacy_claim",
        },
        {
            "gap_domain": "mental_health_service_use",
            "desired_variable": "aihw_service_use_by_phn_sa4_sa3",
            "current_resolution": "resolved_as_native_geography_long_tables",
            "why_not_resolved": "",
            "next_deterministic_action": "Review AIHW dimensions before creating wide model features to avoid double-counting age/practitioner/service splits.",
            "model_use_now": "secondary_access_gap_or_descriptive_view_not_primary_social_determinants_model",
        },
    ]
    return pd.DataFrame(rows)


def classify_column(table: str, column: str) -> dict:
    c = column.lower()
    role = "candidate_predictor"
    family = "social_determinants"
    eligibility = "eligible_primary_review_required"
    leakage = "low"
    note = ""

    if c.endswith("_code_2021") or c.endswith("_name_2021") or c in {"sa2_code_2021", "sa2_name_2021"}:
        role = "identifier_or_group_key"
        eligibility = "exclude_as_predictor"
        family = "geography"
    elif c.startswith("nsmhw_"):
        role = "outcome_or_outcome_quality"
        eligibility = "target_or_sensitivity_outcome_only"
        family = "outcome"
        leakage = "not_applicable"
    elif "aihw" in table.lower() or "service_use" in table.lower() or c in {"value", "value_numeric"}:
        role = "service_use_or_activity"
        family = "access_gap_service_use"
        eligibility = "secondary_model_only_outcome_adjacent"
        leakage = "medium"
        note = "Service-use can reflect need, access, availability, crisis response or coding; do not use uncritically as availability."
    elif "birthplace" in c or "language_" in c:
        role = "cultural_language_need_or_barrier"
        family = "cultural_language_service_fit"
        eligibility = "eligible_with_interpretation_guardrails"
        note = "Interpret as community composition/service-fit need, not as inherent risk."
    elif any(x in c for x in ["rrmse", "ci_lower", "ci_upper", "flag"]):
        role = "quality_or_uncertainty"
        eligibility = "use_for_filtering_or_sensitivity_not_predictor"
        family = "outcome_quality"
    elif "gap" in table.lower() or "status" in table.lower():
        role = "audit_status"
        eligibility = "exclude_as_predictor"
        family = "source_gap_tracking"
    elif any(x in c for x in ["income", "rent", "mortgage", "unemployment", "jobs", "housing"]):
        family = "socioeconomic_stress"
    elif any(x in c for x in ["assistance", "disability", "carer"]):
        family = "disability_and_care_need"
    elif any(x in c for x in ["vehicle", "remoteness", "density"]):
        family = "access_barrier"

    return {
        "table_name": table,
        "column_name": column,
        "variable_family": family,
        "field_role": role,
        "model_eligibility": eligibility,
        "target_leakage_risk": leakage,
        "interpretation_note": note,
        "data_value_origin": "source_or_deterministic_arithmetic",
        "ai_entered_data_values": "no",
    }


def build_variable_register(outputs: list[Path]) -> pd.DataFrame:
    rows = []
    for path in outputs:
        df = pd.read_csv(path, nrows=0, low_memory=False)
        for col in df.columns:
            rows.append(classify_column(path.name, col))
    out = pd.DataFrame(rows)
    out.insert(0, "run_timestamp", RUN_TS)
    return out


def main() -> None:
    for path in [OUT, AUDIT, DICT, SOURCE_REG, METHOD]:
        path.mkdir(parents=True, exist_ok=True)

    table_rows: list[dict] = []
    output_paths: list[Path] = []

    master = normalise_key_columns(read_csv("master_sa2.csv"))
    census = normalise_key_columns(read_csv("sa2_census_access_need_2021.csv"))
    cultural = normalise_key_columns(read_csv("sa2_cultural_birthplace_language_2021.csv"))
    income = normalise_key_columns(read_csv("sa2_abs_personal_income_2018_19_to_2022_23.csv"))
    jobs = normalise_key_columns(read_csv("sa2_abs_jobs_income_2018_19_to_2022_23.csv"))
    phn_pop = normalise_key_columns(read_csv("phn_population_need_denominators_from_sa2.csv"))
    aihw = read_csv("native_aihw_geospatial_mental_health_service_use_long.csv")

    base = base_columns(master)
    derived_social = build_derived_social_features(census, income, jobs, master)
    cultural_features = build_cultural_features(cultural)

    social = base.merge(derived_social, on="sa2_code_2021", how="left", validate="one_to_one")
    social = social[social["sa2_code_2021"].ne("ZZZZZZZZZ")].copy()
    output_paths.append(write_table(social, "sa2_modelling_view_social_determinants_v01.csv", table_rows))

    cultural_view = base.merge(cultural_features, on="sa2_code_2021", how="left", validate="one_to_one")
    cultural_view = cultural_view.merge(
        derived_social[
            [
                "sa2_code_2021",
                "population_total_census_2021",
                "language_other_than_english_home_count",
                "language_other_than_english_home_share",
                "need_assistance_core_activity_share",
                "no_motor_vehicle_dwellings_share",
            ]
        ],
        on="sa2_code_2021",
        how="left",
        validate="one_to_one",
    )
    cultural_view = cultural_view[cultural_view["sa2_code_2021"].ne("ZZZZZZZZZ")].copy()
    output_paths.append(write_table(cultural_view, "sa2_modelling_view_cultural_language_demand_v01.csv", table_rows))

    access = social.merge(phn_pop, on=["phn_code_2017", "phn_name_2017"], how="left")
    access["phn_any_12m_estimated_need_share"] = safe_div(
        access["phn_any_12m_mental_disorder_persons_estimated"],
        access["phn_population_16_85_from_nsmhw_any_12m"],
    )
    access["sa2_any_12m_estimated_need_share"] = access["nsmhw_any_12m_mental_disorder_proportion_pct"] / 100
    access["phn_need_denominator_available"] = access["phn_population_16_85_from_nsmhw_any_12m"].notna()
    output_paths.append(write_table(access, "sa2_modelling_view_access_gap_need_denominators_v01.csv", table_rows))

    phn_aihw, sa4_aihw = build_service_use_native_tables(aihw, phn_pop)
    output_paths.append(write_table(phn_aihw, "phn_aihw_service_use_native_long_v01.csv", table_rows))
    output_paths.append(write_table(sa4_aihw, "sa4_aihw_service_use_native_long_v01.csv", table_rows))

    gap = build_service_gap_register()
    output_paths.append(write_table(gap, "service_availability_gap_resolution_register_v01.csv", table_rows))

    variable_register = build_variable_register(output_paths)
    var_path = SOURCE_REG / f"variable_eligibility_register_v01_{RUN_TS}.csv"
    variable_register.to_csv(var_path, index=False, encoding="utf-8")

    table_register = pd.DataFrame(table_rows)
    audit_path = AUDIT / f"modelling_views_v01_build_register_{RUN_TS}.csv"
    table_register.to_csv(audit_path, index=False, encoding="utf-8")

    note_path = METHOD / f"modelling_views_v01_build_note_{RUN_TS}.md"
    note_path.write_text(
        "\n".join(
            [
                "# Modelling views v01 build note",
                "",
                f"Run timestamp: {RUN_TS}",
                "",
                "This build creates deterministic modelling views from data/processed/master_tables_v01.",
                "No source data values are manually entered. Derived features are arithmetic ratios/counts from source columns.",
                "Unresolved service availability items are recorded in service_availability_gap_resolution_register_v01.csv.",
                "AIHW service-use tables remain native long tables; they are not treated as direct local availability measures.",
            ]
        ),
        encoding="utf-8",
    )

    print("Built modelling outputs:")
    for row in table_rows:
        print(f"- {row['relative_path']} ({row['rows']} rows, {row['columns']} columns)")
    print(f"Variable eligibility register: {var_path}")
    print(f"Build audit: {audit_path}")
    print(f"Build note: {note_path}")


if __name__ == "__main__":
    main()
