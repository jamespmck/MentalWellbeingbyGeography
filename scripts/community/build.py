"""Build the offline community edition. Inputs are read only. Run from any folder."""
import csv
import hashlib
import io
import json
import math
import re
import zipfile
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RAW = ROOT / "data/raw"
PROC = ROOT / "data/processed"
MASTER = PROC / "master_tables_v01"
OUT = ROOT / "outputs/community"
SOURCES = {}
STATES = ["", "NSW", "Vic", "Qld", "SA", "WA", "Tas", "NT", "ACT", "OT"]
# Short headers refer to the Australian 2021 General Community Profile.
FIELDS = {
    "G01": {"population": "Tot_P_P"},
    "G13E": {"english": "P_Tot_UOLSE_NWorNAA", "language_base": "P_Tot_Tot"},
    "G18": {"assistance": "P_Tot_Need_for_assistance", "assistance_base": "P_Tot_Tot",
            "assistance_unknown": "P_Tot_Need_for_assistance_ns"},
    "G19B": {"condition": "P_Mental_health_cond_Tot", "youth": "P_Mental_health_cond_15_24"},
    "G19C": {"condition_base": "P_Tot_Tot", "youth_base": "P_Tot_15_24", "condition_unknown": "P_NS_Tot"},
    "G21C": {"both": "CANA_HNA_MHC_dep_anx", "both_base": "CANA_HNA_Tot"},
    "G23": {"volunteer": "P_Tot_Volunteer", "volunteer_base": "P_Tot_Tot"},
    "G25": {"carer": "P_Tot_prvided_unpaid_assist", "carer_base": "P_Tot_Tot"},
    "G34": {"vehicle": "Num_MVs_per_dweling_0_MVs", "vehicle_base": "Total_dwelings"},
    "G37": {"rent": "R_Tot_Total", "rent_base": "Total_Total",
            "public": "R_ST_h_auth_Total", "community": "R_Com_Hp_Total"},
    "G42": {"alone": "Tot_Lone_P_H", "alone_base": "Tot_Tot"},
}
AGE_GROUPS = {
    "help_child": ("0_4", "5_14"),
    "help_adult": ("15_19", "20_24", "25_34", "35_44", "45_54", "55_64"),
    "help_older": ("65_74", "75_84", "85_over"),
    "young_carer": ("15_19", "20_24"),
}
for group, bands in AGE_GROUPS.items():
    for band in bands:
        if group == "young_carer":
            FIELDS["G25"][group + band] = f"P_{band}_Prvided_unpaid_assist"
            FIELDS["G25"][group + band + "_base"] = f"P_{band}_Tot"
        else:
            prefix = "0_4_yrs" if band == "0_4" else band
            FIELDS["G18"][group + band] = f"P_{prefix}_Need_for_assistance"
            FIELDS["G18"][group + band + "_base"] = "P_85_yrs_over_Tot" if band == "85_over" else f"P_{band}_yrs_Tot"
HOME = ["improvised", "supported", "temporary_household", "boarding", "temporary_lodging",
        "severe_crowding", "homeless"]
MODEL = {"any": "any_12m_mental_disorder", "severe": "any_12m_severe_severity"}
STATS = ["persons_count", "rrmse_pct", "rrmse_flag", "proportion_pct",
         "ci_lower_pct", "ci_upper_pct", "population_count"]


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def source(path):
    with path.open("rb") as stream:
        SOURCES[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return path


def read_csv(path):
    with source(path).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def unique(rows, key):
    result = {}
    for row in rows:
        name = row[key]
        require(name and name not in result, f"Missing or duplicate {key}: {name}")
        result[name] = row
    return result


def number(value):
    if value is None or value == "":
        return None
    n = float(value)
    require(math.isfinite(n) and n >= 0 and n.is_integer(), f"Invalid count {value}")
    return int(n)


def geography():
    master = unique(read_csv(MASTER / "master_sa2.csv"), "sa2_code_2021")
    lga = unique(read_csv(PROC / "geography/bridge_sa2_2021_to_lga_2021_area_dominant.csv"), "sa2_code_2021")
    areas = {}
    for code, r in master.items():
        if float(r["area_albers_sqkm"] or 0) <= 0:
            continue
        require(re.fullmatch(r"[1-9]\d{8}", code), code)
        areas[code] = dict(code=code, name=r["sa2_name_2021"].strip(), state=STATES[int(code[0])],
                           region=r["sa3_name_2021"].strip(), sa3=r["sa3_code_2021"],
                           remote=r["remoteness_area_name_2021"], phn=r["phn_code_2017"],
                           network=r["phn_name_2017"], phn_ratio=float(r["sa2_to_phn_ratio"]),
                           lga=lga[code]["lga_name_2021"], land_share=float(lga[code]["lga_allocation_weight_area"]))
    require(len(master) == 2473 and len(areas) == 2454, "Check ASGS geography version")
    unique(areas.values(), "name")
    return master, areas


def census(areas):
    with zipfile.ZipFile(source(RAW / "abs/census_2021_gcp_sa2/2021_GCP_SA2_for_AUS_short-header.zip")) as z:
        for table, fields in FIELDS.items():
            file, = [n for n in z.namelist() if n.endswith(f"_{table}_AUST_SA2.csv")]
            with io.TextIOWrapper(z.open(file), encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                reader.fieldnames = [x.lower() for x in reader.fieldnames]
                rows = unique(reader, "sa2_code_2021")
            for code, area in areas.items():
                for key, field in fields.items():
                    area[key] = number(rows[code][field.lower()])
    housing = unique(read_csv(HERE / "housing.csv"), "code")
    require(housing.keys() == areas.keys(), "Check housing coverage")
    for code, a in areas.items():
        for group, bands in AGE_GROUPS.items():
            for suffix in ("", "_base"):
                vals = [a.pop(group + b + suffix) for b in bands]
                a[group + suffix] = sum(vals) if None not in vals else None
        a.update({k: number(v) for k, v in housing[code].items() if k != "code"})
    seen = set()
    for row in read_csv(MASTER / "sa2_abs_data_by_region_population_people_2011_25_long.csv"):
        code, year = row["sa2_code_2021"], row["year"]
        if year in ("2021", "2025") and code in areas:
            require((code, year) not in seen, (code, year))
            seen.add((code, year))
            areas[code]["erp" + year] = number(row["estimated_resident_population_no"])
    require(len(seen) == len(areas) * 2, "Missing ERP geography")


def homelessness(areas):
    def table(cube, sheet):
        file, = (RAW / "abs_homelessness/data_cubes_2021").glob(f"*__00{cube}__*.xlsx")
        w = load_workbook(source(file), read_only=True, data_only=True)
        yield from w[sheet].iter_rows(min_row=8, max_col=10, values_only=True)
        w.close()

    rows = unique((dict(name=r[3].strip(), homeless=number(r[4]))
                   for r in table(5, "Table_5.3") if r[3]), "name")
    require(set(rows) == {a["name"] for a in areas.values()}, "Unmatched SA2 homelessness name")
    for area in areas.values():
        area.update(rows[area["name"]])
    regions = unique((dict(region=r[2].strip(), **dict(zip(HOME, map(number, r[3:10]))))
                      for r in table(5, "Table_5.1") if r[2]), "region")
    require(set(regions) == {a["region"] for a in areas.values()}, "Unmatched SA3")
    for area in areas.values():
        region = regions[area["region"]]
        require(region.setdefault("sa3", area["sa3"]) == area["sa3"], area["region"])
    councils = []
    for r in table(6, "Table_6.1"):
        if r[1]:
            state = r[1].strip()
        if r[2]:
            councils.append(dict(council=r[2].strip() + " · " + state, **dict(zip(HOME, map(number, r[3:10])))))
    require(len(councils) == 547, "Check council rows")
    return regions, unique(councils, "council")


def models(master, areas):
    for key, col in MODEL.items():
        pattern = "Any*severity*.xlsx" if key == "severe" else "Any*disorder_-*.xlsx"
        file, = (RAW / "abs/nsmhw").glob(pattern)
        w = load_workbook(source(file), read_only=True, data_only=True)
        excluded = {str(r[0]) for r in w["SA2s excluded"].iter_rows(min_row=8, max_row=71, values_only=True)
                    if str(r[0]).isdigit()}
        sheet = w["Severe severity - Persons" if key == "severe" else "Persons"]
        published = set()
        for row in sheet.iter_rows(min_row=7, max_row=2353, max_col=9, values_only=True):
            code = str(row[0])
            if not code.isdigit():
                continue
            require(code in areas and code not in published and code not in excluded, code)
            published.add(code)
            count, error, flag, pct, lo, hi, base = row[2:]
            for stat, v in zip(STATS, row[2:]):
                original = master[code][f"nsmhw_{col}_{stat}"]
                match = (v or "") == original if stat == "rrmse_flag" else float(original) == v
                require(match, (code, key, stat, original, v))
            require(0 <= lo <= pct <= hi <= 100 and 0 <= count <= base and error >= 0, (code, row))
            status = ("unreliable" if flag == "**" or error > 50 else "small" if base < 100
                      else "caution" if flag == "*" or error >= 25 else "available")
            if status in ("unreliable", "small"):
                count = error = pct = lo = hi = base = None
            areas[code][key] = [status, count, base, error, pct, lo, hi]
        for code in areas.keys() - published:
            require(not master[code][f"nsmhw_{col}_persons_count"], code)
            areas[code][key] = ["excluded" if code in excluded else "missing"] + [None] * 6
        require(len(published) == 2342 and excluded <= areas.keys(), key)
        w.close()


def medicare(areas):
    networks = {}
    path = RAW / "aihw/geospatial_mental_health_activity/downloads/Medicare-mental-health-service-2024-25.zip"
    with zipfile.ZipFile(source(path)) as z:
        file, = [n for n in z.namelist() if "PHN SA4" in n]
        for r in csv.DictReader(io.TextIOWrapper(z.open(file), encoding="cp1252")):
            if r["GeographicAreaType"] != "PHN" or " ".join(r["ProviderType"].split()) != "All providers":
                continue
            code = r["GeographicAreaCode"].replace("-", "")
            rec = networks.setdefault(code, {"phn": code, "name": r["phnname"]})
            if r["Measure"] in ("Patient rate per 1,000 population", "Service rate per 1,000 population"):
                field = r["Measure"].split()[0].lower() + r["FinancialYear"][:4]
                require(field not in rec, (field, code))
                rec[field] = number(r["Value"])
    require(len(networks) == 31 and all(len(r) == 22 for r in networks.values()), "Unexpected PHN series")
    require({a["phn"] for a in areas.values()} <= networks.keys(), "Unknown PHN")
    return networks


def participants():
    # Use the source geography, never a fractional redistribution to 2021.
    records = {}
    for scale, digits in [("SA2", 9), ("SA3", 5)]:
        path = RAW / "ndia/community_update" / (scale.lower() + ".csv")
        for r in read_csv(path):
            code = r[scale + "Cd2016"]
            if r["RprtDt"] not in ("30SEP2025", "30SEP2026") or not code.isdigit():
                continue
            require(len(code) == digits, code)
            area = dict(code_2016=code, level=scale, state=r["StateCd"], name=r[scale+"Nm2016"])
            record = records.setdefault(code, dict(**area, sep2025=None, sep2026=None))
            field = "sep" + r["RprtDt"][-4:]
            require(record[field] is None and all(record[k] == v for k, v in area.items()), area)
            value = r["PrtcpntCnt"]
            require(value == "<11" or value.isdigit(), value)
            record[field] = value if value == "<11" else number(value)
    for scale, expected in [("SA2", 2217), ("SA3", 338)]:
        require(sum(r["level"] == scale and r["sep2026"] is not None for r in records.values()) == expected,
                "Unexpected NDIA September 2026 coverage")
    return records


def regional_services(areas):
    columns = {
        ("Admitted patient care hospitalisations", "Hospitalisations"): "admitted",
        ("Community care contacts", "Contacts"): "contacts",
        ("Emergency department presentations", "Presentations"): "ed",
        ("Medicare services delivered", "Patients"): "patients",
        ("Medicare services delivered", "Services"): "visits",
        ("Prescriptions dispensed", "Patients"): "recipients",
        ("Prescriptions dispensed", "Prescriptions"): "scripts",
    }
    result = {a["sa3"]: dict(sa3=a["sa3"], region=a["region"], year="2021-22",
              **dict.fromkeys(columns.values())) for a in areas.values()}
    seen = set()
    for r in read_csv(MASTER / "sa3_aihw_regional_profiles_mental_health_service_use_long.csv"):
        if (r["metric"] != "Rate per 10,000 population" or r["age_group"] != "Total"
                or r["practitioner"].strip() not in ("", "All providers")):
            continue
        code = r["sa3_code_2021"]
        field = columns[r["topics"], r["measure"]]
        require(re.fullmatch("2021.22", r["year"]) and (code, field) not in seen, r)
        seen.add((code, field))
        raw = r["sum_values"].strip().replace(",", "")
        result[code][field] = raw if raw == "n.p" else number(raw)
    require(len(seen) == 2319, len(seen))
    return result


def psychosocial():
    snapshot = json.loads(source(HERE / "districts.json").read_text(encoding="utf-8"))
    require(len(snapshot["records"]) == 80, "Check district coverage")
    return snapshot["records"]


def write_csv(name, rows):
    rows = list(rows)
    with (OUT / name).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def flat(row):
    result = {k: v for k, v in row.items() if k not in MODEL}
    for k in MODEL:
        for label, v in zip(["status", "count", "base", "rrmse_pct", "pct", "lower95", "upper95"], row[k]):
            result[k + "_" + label] = v
    return result


def main():
    master, areas = geography()
    census(areas)
    regions, councils = homelessness(areas)
    models(master, areas)
    networks = medicare(areas)
    ndis = participants()
    layer = json.loads(source(HERE / "sa2-map.json").read_text(encoding="utf-8"))
    require(layer["paths"].keys() == areas.keys(), "Map coverage changed")
    data = dict(areas=list(areas.values()), regions=regions, councils=councils, networks=networks, ndis=ndis,
                paths=layer["paths"], services=regional_services(areas), districts=psychosocial())
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    html = (HERE / "template.html").read_text(encoding="utf-8")
    for token, content in [("STYLE", "style.css"), ("LOGIC", "metrics.js"), ("APP", "app.js"),
                           ("TOOLS", "tools.html"), ("ATLAS", "atlas.js"), ("PAPERS", "papers.js")]:
        require(html.count("/*" + token + "*/") == 1, "Check template slot " + token)
        html = html.replace("/*" + token + "*/", (HERE / content).read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv("community_sa2.csv", map(flat, areas.values()))
    write_csv("mental_health_rates_per_10000_sa3.csv", data["services"].values())
    write_csv("ndis_psychosocial_districts.csv", data["districts"].values())
    write_csv("homelessness_sa3.csv", regions.values())
    write_csv("homelessness_lga.csv", councils.values())
    write_csv("medicare_rates_per_1000_phn.csv", networks.values())
    write_csv("ndis_participants_2016_boundaries.csv", ndis.values())
    audit = dict(input_sha256=SOURCES, census_fields=FIELDS, rows={k: len(v) for k, v in data.items()},
                 boundaries_sha256=layer["input_sha256"],
                 ndia_districts={k: v for k, v in json.loads((HERE / "districts.json").read_text(encoding="utf-8")).items()
                                 if k != "records"},
                 housing=json.loads(source(HERE / "housing-source.json").read_text(encoding="utf-8")),
                 models={k: Counter(a[k][0] for a in areas.values()) for k in MODEL},
                 missing={k: sum(a[k] is None for a in areas.values()) for k in next(iter(areas.values()))})
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    (OUT / "CommunityEvidence.html").write_text(html.replace("/*DATA*/", encoded), encoding="utf-8")
    print(audit["rows"], audit["models"], {k: v for k, v in audit["missing"].items() if v})


if __name__ == "__main__":
    main()
