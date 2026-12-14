"""Refresh only the portable inputs. Requires the source archives listed in release.toml."""
import csv
import hashlib
import json
import re
import tomllib
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import openpyxl
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUT = HERE / "inputs"
CONFIG = tomllib.loads((HERE / "release.toml").read_text(encoding="utf-8"))
SOURCES = CONFIG["sources"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def census():
    fields = {
        "G01": ["Age_15_19_yr_P", "Age_20_24_yr_P", "Age_65_74_yr_P", "Age_75_84_yr_P", "Age_85ov_P"],
        "G02": ["Median_tot_hhd_inc_weekly", "Average_household_size"],
        "G43": ["lfs_Unmplyed_lookng_for_wrk_P", "lfs_Tot_LF_P"],
        "G19B": [f"P_{d}_Tot" for d in ("Asthma", "Diabetes", "Heart_disease", "Lung_cond",
                                       "Arthritis", "Cancer", "Stroke", "Kidney_disease")],
    }
    with zipfile.ZipFile(ROOT / SOURCES["census"]) as archive:
        tables = []
        for table, columns in fields.items():
            path, = [f for f in archive.namelist() if f.endswith(f"_{table}_AUST_SA2.csv")]
            with archive.open(path) as f:
                df = pd.read_csv(f, usecols=["SA2_CODE_2021", *columns], dtype={"SA2_CODE_2021": str})
                check(df.SA2_CODE_2021.is_unique, "Duplicate Census code")
                tables.append(df.set_index("SA2_CODE_2021"))
    frame = pd.concat(tables, axis=1)
    frame["age15_24"] = frame[fields["G01"][:2]].sum(axis=1, skipna=False)
    frame["age65_plus"] = frame[fields["G01"][2:]].sum(axis=1, skipna=False)
    frame = frame.drop(columns=fields["G01"]).rename(columns={
        "Median_tot_hhd_inc_weekly": "income", "Average_household_size": "household_size",
        "lfs_Unmplyed_lookng_for_wrk_P": "unemployed", "lfs_Tot_LF_P": "labour_force",
        **{k: k[2:-4].lower().replace("lung_cond", "lung_condition") for k in fields["G19B"]}})
    master = pd.read_csv(ROOT / SOURCES["master"], dtype={"sa2_code_2021": str},
                         usecols=["sa2_code_2021", "area_albers_sqkm"]).set_index("sa2_code_2021")
    check(master.index.is_unique, "Duplicate master code")
    land = master[master.area_albers_sqkm > 0]
    check(len(land) == 2454 and land.index.isin(frame.index).all(), "Unexpected Census alignment")
    return land.join(frame).rename_axis("code")


def distress(codes):
    book = openpyxl.load_workbook(ROOT / SOURCES["nhs"], data_only=True, read_only=True)
    sheet = book["Table 36.8"]
    check("distress" in sheet["A3"].value and "2022" in sheet["A4"].value, "Check NHS edition")
    excluded = {str(c) for c, in book["SA2s excluded"].iter_rows(min_row=10, max_col=1, values_only=True)
                if str(c).isdigit()}
    rows = {}
    for rec in sheet.iter_rows(min_row=8, max_col=9, values_only=True):
        code = str(rec[0])
        if not code.isdigit():
            continue
        n, error, flag, pct, low, high, base = rec[2:]
        check(code in codes and code not in rows and code not in excluded, code)
        check(flag in ("", None, "*", "**") and 0 <= low <= pct <= high <= 100
              and 0 <= n <= base and error >= 0, rec)
        status = ("unreliable" if flag == "**" or error > 50 else "small" if base < CONFIG["minimum_base"]
                  else "caution" if flag == "*" or error >= 25 else "available")
        rows[code] = [status, *([n, base, pct, low, high, error] if status in ("available", "caution") else [None]*6)]
    book.close()
    check(len(rows) == 2342 and excluded <= set(codes), "Check NHS coverage")
    for code in set(codes) - rows.keys():
        rows[code] = ["excluded" if code in excluded else "missing"] + [None]*6
    return pd.DataFrame.from_dict(rows, orient="index", columns=[
        "status", "count", "base", "pct", "lower95", "upper95", "rrmse_pct"]).add_prefix("distress_")


def benefits():
    columns = {"Benefits subsidised ($)": "pbs", "Benefits paid ($)": "mbs", "Fees charged ($)": "fees"}
    values = {}
    with (ROOT / SOURCES["aihw"]).open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["age_group"] != "Total" or r["practitioner"].strip() not in ("", "All providers"):
                continue
            if "capita" not in r["metric"]:
                continue
            field = columns[r["measure"]]
            code = r["sa3_code_2021"]
            line = values.setdefault(code, {})
            check(field not in line and re.fullmatch("2021.22", r["year"]) and r["geographic_area_type"] == "SA3"
                  and r["metric"] == ("Fees" if field == "fees" else "Benefits") + " per capita (current price)"
                  and r["topics"] == ("Prescriptions dispensed" if field == "pbs" else "Medicare services delivered"), r)
            raw = r["sum_values"].strip()
            check(raw.isdigit() or raw == "n.p", r)
            line[field] = None if raw == "n.p" else int(raw)
    data = pd.DataFrame.from_dict(values, orient="index").rename_axis("sa3")
    check(data.count().to_dict() == {"mbs": 326, "fees": 326, "pbs": 331}, "Check spending coverage")
    return data


def main():
    INPUT.mkdir(exist_ok=True)
    frame = census()
    outputs = {"sa2.csv": frame.join(distress(frame.index)), "sa3.csv": benefits()}
    manifest = {"source_sha256": {k: digest(ROOT / path) for k, path in SOURCES.items() if not k.endswith("_url")},
                "sources": SOURCES, "files": {}}
    with TemporaryDirectory(dir=INPUT) as tmp:
        for name, data in outputs.items():
            path = Path(tmp) / name
            data.sort_index().to_csv(path, lineterminator="\n")
            manifest["files"][name] = digest(path)
        for name in outputs:
            (Path(tmp) / name).replace(INPUT / name)
        (INPUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(frame.shape, outputs["sa2.csv"].distress_status.value_counts().to_dict())


if __name__ == "__main__":
    main()
