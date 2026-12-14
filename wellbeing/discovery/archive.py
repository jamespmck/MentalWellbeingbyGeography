"""Ingest the earlier working tables without overwriting historical or absent checkouts."""
import io
import json
import re
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import numpy as np
import pandas as pd

from ..dataset import COMMUNITY, features, load, read_table
from ..extract import HERE, ROOT, INPUT, check, digest

DESIGN = tomllib.loads((Path(__file__).with_name("design.toml")).read_text(encoding="utf-8"))
ARCHIVE = INPUT / "discovery.zip"
DATA = ROOT / "data/processed"
MASTER = DATA / "master_tables_v01"
VIEWS = DATA / "modelling_views_v01"
HIGHER = DATA / "higher_geography_ready_v02"
OLD = DATA / "logistic_ready_v02"
CODE = "sa2_code_2021"
WIDE = DATA / "legacy_wide_sa2_masters/sa2_predictor_universe_v07_with_housing_affordability_context.csv"
TARGETS = {
    "any": ("any_12m_mental_disorder", "Any*disorder_-*", "Any 12-month mental disorder"),
    "anxiety": ("12m_anxiety_disorder", "12-month_Anxiety*", "Anxiety disorder"),
    "affective": ("12m_affective_disorder", "12-month_Affective*", "Affective disorder"),
    "substance": ("12m_substance_use_disorder", "12-month_Substance*", "Substance use disorder"),
    "comorbidity": ("12m_mental_physical_comorbidity", "Comorbidity*", "Mental and physical comorbidity"),
    **{k: (f"any_12m_{k}_severity", "Any*severity*", k.title() + " severity")
       for k in ("mild", "moderate", "severe")},
}


def one(directory, pattern):
    path, = directory.glob(pattern)
    return path


def existing(path):
    """Use an existing local Git LFS object only when its published pointer verifies it."""
    if path.is_file() and path.stat().st_size > 200:
        return path
    rel = path.relative_to(ROOT).as_posix()
    pointer = subprocess.check_output(["git", "show", "HEAD:" + rel], cwd=ROOT, text=True)
    match = re.search(r"oid sha256:([a-f0-9]{64})", pointer)
    check(match, f"Missing original input {rel}")
    sha = match[1]
    obj = ROOT / ".git/lfs/objects" / sha[:2] / sha[2:4] / sha
    check(obj.is_file() and digest(obj) == sha, f"Supply verified original input {rel}")
    return obj


def number(s):
    return pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan)


def ratio(n, base, scale=100):
    return number(n) * scale / number(base).where(number(base) > 0)


class Archive:
    def __init__(self):
        self.frame, _ = load()
        self.x = {}
        self.meta = {}
        self.inputs = {}
        self.columns = {}
        self.used = {}
        self.matrix = self.read(MASTER / "master_sa2.csv").reindex(self.frame.index)
        self.keys = self.matrix[["sa3_code_2021", "sa4_code_2021", "phn_code_2017"]].copy()
        self.keys.columns = ["sa3", "sa4", "phn"]
        check(self.keys.sa3.equals(self.frame.sa3) and self.keys.phn.equals(self.frame.phn), "Geography drift")
        for level, field in [("lga", "lga_code_2021"), ("lhd", "lhd_equivalent_code")]:
            key = "lhd_equivalent" if level == "lhd" else level
            bridge = self.read(one(DATA / "geography", f"bridge_sa2_2021_to_{key}*dominant*.csv"))
            self.keys[level] = bridge[field].reindex(self.keys.index)
            if level == "lhd":
                self.keys[level] = self.frame.state + "-" + self.keys[level]
        check(self.keys[["sa3", "sa4", "phn"]].notna().all().all(), "Missing geography")
        check(self.keys.groupby("sa3").sa4.nunique().max() == 1, "SA3 split across SA4")
        self.keys.index.name = "code"
        self.y = pd.DataFrame(index=self.frame.index)

    def record(self, path):
        actual = existing(path)
        self.inputs[path.relative_to(ROOT).as_posix()] = digest(actual)
        return actual

    def read(self, path, key=CODE, **kwargs):
        data = pd.read_csv(self.record(path), dtype=str, encoding="utf-8-sig", **kwargs)
        self.columns[path.name] = list(data)
        if key:
            check(data[key].notna().all() and data[key].is_unique, f"Bad key in {path.name}")
            return data.set_index(key)
        return data

    def add(self, label, values, source, column, domain, period="2021", block="sa2", method="published"):
        check(label not in self.meta and re.fullmatch("[a-z0-9_]+", label), label)
        values = number(values.reindex(self.frame.index))
        self.x[label] = values
        self.meta[label] = dict(feature=label, source=source, column=column, domain=domain, block=block,
                                period=period, method=method, available=int(values.notna().sum()))
        self.used.setdefault((source, column), []).append(label)

    def outcomes(self):
        for key, (stem, pattern, _) in TARGETS.items():
            prefix = "nsmhw_" + stem + "_"
            df = self.matrix.filter(regex="^" + prefix).rename(columns=lambda c: c[len(prefix):])
            book = self.record(one(ROOT / "data/raw/abs/nsmhw", pattern + ".xlsx"))
            sheet = key.title() + " severity - Persons" if "severity" in stem else "Persons"
            original = pd.read_excel(book, sheet_name=sheet, header=None, skiprows=6, nrows=2350,
                                     usecols="A:I", dtype=str)
            original = original[original[0].str.fullmatch(r"\d{9}", na=False)].set_index(0)
            check(original.index.is_unique and len(original) == 2342, key)
            check(set(original.index) == set(df.index[df.proportion_pct.notna()]), key + " coverage")
            for i, field in enumerate(["persons_count", "rrmse_pct", "rrmse_flag", "proportion_pct",
                                       "ci_lower_pct", "ci_upper_pct", "population_count"], 2):
                a, b = df.loc[original.index, field], original[i]
                equal = a.fillna("").equals(b.fillna("")) if i == 4 else np.allclose(number(a), number(b))
                check(equal, f"{key} differs from workbook on {field}")
            error, base = number(df.rrmse_pct), number(df.population_count)
            pct = number(df.proportion_pct)
            good = base.ge(DESIGN["sensitivity_min_base"]) & error.lt(25) & df.rrmse_flag.isna()
            status = pd.Series("unavailable", index=df.index)
            status.loc[pct.notna()] = "caution"
            status.loc[base.lt(DESIGN["sensitivity_min_base"])] = "small"
            status.loc[error.gt(50) | df.rrmse_flag.eq("**")] = "unreliable"
            status.loc[good] = "available"
            self.y[key + "_status"] = status
            self.y[key + "_pct"] = pct.where(good)
            self.y[key + "_base"] = base.where(good)
            for field in ["ci_lower_pct", "ci_upper_pct"]:
                self.y[key + "_" + field] = number(df[field]).where(good)
        check(np.allclose(self.y.any_pct, self.frame.any_pct.where(self.frame.any_status.eq("available")),
                          equal_nan=True), "ABS reference population changed")

    def local(self):
        from ..extract import CONFIG
        baseline = features(self.frame)
        for domain, keys in CONFIG["domains"].items():
            for key in keys:
                self.add(key, baseline[key], "wellbeing.dataset.features", key, domain, block="benchmark")
        for domain, keys in {"housing": ["public", "community"], "social": ["young_carer", "help_child",
                             "help_adult", "help_older"]}.items():
            for key in keys:
                base = "rent" if domain == "housing" else key
                self.add(key, ratio(self.frame[key], self.frame[base+"_base"]), COMMUNITY.name, key, domain,
                         method="percent of paired Census base")
        path = one(VIEWS, "sa2_modelling_view_social*")
        social = self.read(path)
        for k in ["age_0_14_share", "age_25_44_share", "age_45_64_share", "language_other_than_english_home_share",
                  "lone_person_household_persons_share", "lone_parent_persons_share",
                  "public_or_community_housing_households_share", "low_income_households_share",
                  "labour_force_participation_pct_source", "employment_to_population_pct_source",
                  "median_age_persons_census", "median_weekly_personal_income_census", "median_weekly_family_income_census",
                  "median_weekly_rent_census", "median_monthly_mortgage_repayment_census", "average_persons_per_bedroom_census"]:
            self.add(k, number(social[k]) * (100 if k.endswith("share") else 1), path.name, k,
                     "demography" if k.startswith(("age", "lone", "language", "median_age")) else "economy",
                     method="Census fractions converted to percent" if k.endswith("share") else "published")
        path = MASTER / "sa2_census_access_need_2021.csv"
        census = self.read(path)
        for k in census:
            if k.startswith("g43_") and k.endswith("_p") and any(t in k for t in ["non_sch_qual", "migtn_", "mign_"]):
                self.add(k, ratio(census[k], census.g43_p_15_yrs_over_p), path.name, k, "education_mobility",
                         method="percent of persons 15+")
        path = MASTER / "sa2_cultural_birthplace_language_2021.csv"
        languages = self.read(path)
        for k in languages:
            if not k.startswith("language_pol_") or not k.endswith(("_tot_count", "_nwornaa_count")):
                continue
            if "uolse_tot" in k or "_tot_" in k[:-10] or "aindlng" in k:
                continue
            self.add(k.removesuffix("_count")+"_share", ratio(languages[k], self.frame.population),
                     path.name, k, "language_access", method="percent of all Census residents")
        path = one(ROOT / "data/raw/abs/seifa", "Statistical_Area_Level_2*.xlsx")
        raw = pd.read_excel(self.record(path), sheet_name="Table 1", header=None, skiprows=6, dtype=str)
        raw = raw[raw[0].str.fullmatch(r"\d{9}", na=False)].set_index(0)
        check(raw.index.is_unique and number(raw.loc["101021007", [2]]).iloc[0] == 1024, "SEIFA layout")
        for i, key in enumerate(["irsd", "irsad", "ier", "ieo"]):
            self.add("seifa_"+key, raw[2+2*i], path.name, key, "disadvantage", method="Table 1 national score")

    def history(self):
        path = one(MASTER, "sa2_abs_data_by_region_population*")
        history = self.read(path, None)
        check(not history.duplicated([CODE, "year"]).any(), "Duplicate ERP year")
        residents = {}
        for year in ["2020", "2021", "2022"]:
            annual = history.loc[history.year == year].set_index(CODE)
            residents[year] = number(annual.estimated_resident_population_no)
            if year in {"2020", "2022"}:
                for k in ["internal_arrivals_no", "internal_departures_no", "net_internal_migration_no",
                          "net_overseas_migration_no", "births_no", "deaths_no"]:
                    if (year=="2020") != (k in ("births_no", "deaths_no")):
                        continue
                    self.add(k.removesuffix("_no")+"_per_1000", ratio(annual[k], residents[year], 1000),
                             path.name, k, "population_change", year, method="per 1000 ERP")
        self.add("population_change", ratio(residents["2021"]-residents["2020"], residents["2020"]),
                 path.name, "estimated_resident_population_no", "population_change", "2020–21", method="percent change")
        for pattern in ("sa2_abs_jobs*", "sa2_abs_personal*"):
            path = one(MASTER, pattern)
            source = self.read(path)
            for k in source:
                if not k.endswith(("_2018_19", "_2019_20", "_2020_21")) or k.startswith("sum_"):
                    continue
                year = "20" + k[-2:]
                value = number(source[k])
                method = "published"
                if k.startswith(("number_of_jobs", "earners")):
                    value = ratio(value, residents[max("2020", year)], 1e6 if "jobs" in k else 1000)
                    method = "per 1000 ERP (2020 for 2018–19), job thousands converted to units"
                self.add(k, value, path.name, k, "employment_income", k[-7:], method=method)
        legacy = self.read(WIDE)
        for k in legacy:
            if k.startswith("census_qs_") and k.endswith("_pct"):
                topic = k[10:].split("_unnamed")[0]
                if topic not in {"people_and_population", "education", "income_and_work", "housing", "families",
                                 "dwellings", "unpaid_work_and_care", "australian_defence_force_service"}:
                    continue
                if any(t in k for t in ("top_response", "indigenous", "torres_strait", "not_stated")):
                    continue
                label = k.replace("census_qs_", "qs_").replace("unnamed_", "")
                self.add(label, number(legacy[k]).where(number(legacy[k]).between(0, 100)),
                         WIDE.name, k, topic, method="2021 QuickStats percentage")
            if k.startswith("dss_sa2_2021_allocated_") and k.endswith("_recipients"):
                self.add(k.replace("sa2_2021_allocated_", ""), ratio(legacy[k], self.frame.population, 1000),
                         WIDE.name, k, "income_support", "2021-12", "allocated", "allocated per 1000 Census residents")
        k = "ndia_poc_sa2_participants_count"
        self.add("ndia_participants", ratio(legacy[k], self.frame.population, 1000), WIDE.name, k,
                 "participation", "2021-12", "allocated", "2016 redistribution per 1000 Census residents")
        for k in ("dss_selected_reference_period", "ndia_poc_sa2_participants_reference_period"):
            check(set(legacy[k].dropna().str[:7]) == {"2021-12"}, k)

    def context(self):
        for level in self.keys:
            groups = self.keys[level]
            for k in ("income", "unemployment", "rent_cost", "assistance", "age65_plus", "age15_24",
                      "seifa_irsd", "volunteer", "density_log"):
                x = self.x[k]
                by_group = x.groupby(groups)
                count = by_group.transform("count") - x.notna().astype(int)
                other = (by_group.transform("sum") - x.fillna(0)) / count.where(count >= 2)
                self.add(level+"__other_"+k, other, "derived", k, "regional_context", block=level,
                         method="unweighted mean of at least two other SA2s with data, dominant link")
        path = one(HIGHER, "sa3_selected*.csv")
        source = self.read(path, "sa3_code_2021")
        for k in source:
            if "rate_per_10_000_population" in k and k.startswith("2021_22_total_"):
                label = "sa3_aihw__" + k
                self.add(label, self.keys.sa3.map(source[k]), path.name, k, "service_activity", "2021–22",
                         "sa3_activity", "regional rates per 10000, same-period sensitivity")
        for level in ("sa4", "phn"):
            path = one(VIEWS, level + "_aihw*")
            records = self.read(path, None)
            for year in ["2018", "2019", "2020"]:
                subset = records.loc[records.financialyear.str.startswith(year, na=False)]
                values = {}
                for r in subset.itertuples():
                    name = None
                    if pd.notna(r.providertype) and r.measure in ("Patient rate per 1,000 population",
                                                                 "Service rate per 1,000 population"):
                        name = "medicare_" + re.sub(r"\s+", "_", r.providertype.lower()) + "_" + r.measure.split()[0].lower()
                    elif r.demographic == "Total" and r.measure in ("Patient rate per 1,000 population",
                                                                    "Prescription rate per 1,000 population"):
                        name = "pbs_" + r.measure.split()[0].lower()
                    elif r.presentationtype == "Mental health-related presentations" and r.measure == "Rate (per 10,000 population)":
                        name = "ed_presentations"
                    if name:
                        code = r.geographicareacode_normalised
                        check(code.startswith(level.upper()), (level, code))
                        code = code[3:] if level == "sa4" else code
                        bucket = values.setdefault(name, {})
                        check(code not in bucket, (level, year, code, name))
                        bucket[code] = r.value_numeric
                check(len(values) == 15, (level, year, list(values)))
                for name, records_by_code in sorted(values.items()):
                    col = level+"__"+name+"_"+year
                    self.add(col, self.keys[level].map(records_by_code), path.name, name, "service_activity",
                             year+"–"+str(int(year)+1)[2:], level+"_activity",
                             "regional rates per 10000 for ED, per 1000 otherwise")
                    check(self.meta[col]["available"] > 2000, col)

    def reconcile(self):
        # Historical candidate tables are outcome-filtered. Rebuild columns on the complete spine.
        path = one(OLD, "sa2_logistic*")
        old = self.read(path)
        register = self.read(one(OLD, "*selection_register*"), None)
        kept = register.loc[register.role.eq("candidate_predictor") & register.action.eq("keep")]
        duplicates = kept.loc[kept.output_column.duplicated(), "output_column"].tolist()
        check(duplicates in ([], ["remoteness__area_share_of_sa2"]), "Unexpected duplicate candidate")
        kept = kept.drop_duplicates("output_column", keep="last")
        check(len(kept) == 476 and set(kept.output_column) == set(old.columns[2:]), "v02 selection changed")
        self.roles = kept.set_index("output_column").source_table_role.to_dict()
        self.old = old
        self.read(one(DATA/"eda_ready_v01", "sa2_rf_combined*"))
        self.read(one(VIEWS, "sa2_modelling_view_cultural*"))
        for name in ("sa3", "sa4"):
            check(self.keys[name].str.fullmatch(r"\d{5}" if name=="sa3" else r"\d{3}").all(), name)
        check(old.index.isin(self.frame.index).all(), "Legacy cohort drift")
        for k in old:
            if k in self.x and k.endswith("_share"):
                fresh = self.x[k].loc[old.index]
                historical = number(old[k])*100
                both = fresh.notna() & historical.notna()
                check(np.allclose(fresh[both], historical[both]), "Check old/new denominator for "+k)
            if k.startswith("sa3_aihw__") and k in self.x:
                check(np.allclose(self.x[k].loc[old.index], number(old[k]), equal_nan=True), k)

    def classify(self, source, k):
        if (source, k) in self.used:
            return "used", ",".join(self.used[source, k])
        if k in self.x and (k in self.roles or source.startswith("sa2_rf_")):
            return "reconstructed", k
        if "nsmhw" in k or "estimated_need" in k:
            return "outcome only", "No outcome or component enters predictors"
        if "missing_flag" in k:
            return "audit", "Legacy missingness flag, training folds handle missing data"
        if k.startswith(("lga_phidu__", "phn_phidu__")) and eligible_phidu(k.split("__")[1]):
            return "local context", "Local PHIDU analysis only"
        if "2022_23" in k or re.search(r"202[3456]", k):
            return "later period", "Outside reference window, use earlier series where available"
        if k.startswith("phn_aihw__"):
            return "later period", "Use historical PHN activity"
        if k.startswith("sa3_aihw__"):
            return "financial context", "Benefits and fees excluded from outcome models"
        if k.startswith(("lga_phidu__", "phn_phidu__")):
            return "local only", "Outside selected period or scope"
        if k.startswith("remoteness__") or "allocation" in k or k.startswith(("sa2_to_", "lhd_")):
            return "geography", "Join metadata or alternative coding of remoteness"
        if k.startswith(("birthplace", "indigenous", "language_pol_aindlng", "census_qs_aboriginal", "census_qs_cultural")):
            return "context only", "Identity or place of birth excluded from predictive discovery"
        if k.startswith("census_qs_health"):
            return "overlap", "Use verified physical conditions and avoid outcome components"
        if k.startswith("seifa"):
            return "reconstructed", "Use four original ABS Table 1 scores"
        if k.startswith("language"):
            return "alternative coding", "Use population shares and avoid duplicates, totals and nested response categories"
        if k.endswith("_count") or "denominator" in k:
            return "base", "Counts and bases retained upstream, prefer rates"
        if k in ALIASES:
            return "benchmark", ALIASES[k]
        if k.startswith("census_qs_"):
            return "alternative coding", "Count, nonresponse, overlapping or area-specific top responses"
        if k in self.roles:
            return "alternative coding", "Population size or geographic metadata"
        return "upstream", "Original field retained in source, not a separate model input"

    def register(self):
        lines = []
        for source, columns in self.columns.items():
            for k in columns:
                role = self.roles.get(k) if source.startswith("sa2_logistic_regression_full") else None
                status, detail = self.classify(source, k)
                lines.append(dict(source=source, column=k, v02_family=role, decision=status, explanation=detail))
        return pd.DataFrame(lines)


ALIASES = {"age_15_24_share":"age15_24", "age_65_plus_share":"age65_plus",
           "need_assistance_core_activity_share":"assistance", "unpaid_disability_assistance_share":"carer",
           "volunteer_share":"volunteer", "no_motor_vehicle_dwellings_share":"vehicle",
           "median_weekly_household_income_census":"income", "renting_households_share":"rent",
           "average_household_size_census":"household_size", "unemployment_rate":"unemployment",
           "population_density_census_per_sqkm":"density_log"}


def eligible_phidu(k):
    return k.startswith(("census_disability_2021_", "housing_transport_2021_", "labour_force_2021_",
                         "irsd_2021_", "homelessness_2021_", "cmhcs_by_sex_2020_21_", "cmhcs_by_principal_diag_2020_21_"))


def build():
    a = Archive()
    a.local()
    a.history()
    a.context()
    a.reconcile()
    a.outcomes()
    content = {"features":pd.DataFrame(a.x), "geography":a.keys, "outcomes":a.y,
               "catalogue":pd.DataFrame(a.meta.values()).set_index("feature"),
               "register":a.register()}
    with TemporaryDirectory(dir=INPUT) as tmp:
        path = Path(tmp) / ARCHIVE.name
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
            for key, df in content.items():
                csv = df.to_csv(index=key!="register", index_label="feature" if key=="catalogue" else "code",
                                lineterminator="\n", float_format="%.12g")
                bundle.writestr(ZipInfo(key+".csv"), csv, compress_type=ZIP_DEFLATED)
            bundle.writestr(ZipInfo("sources.json"), json.dumps(a.inputs, sort_keys=True, indent=2))
        path.replace(ARCHIVE)
    manifest = {"archive":digest(ARCHIVE), "community":digest(COMMUNITY), "sa2":digest(INPUT / "sa2.csv"),
                "sources":a.inputs, "extractor":digest(Path(__file__))}
    ARCHIVE.with_suffix(".json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Verified",len(a.inputs),"sources,",len(a.meta),"candidate features")


if __name__ == "__main__":
    build()

