"""Prepare the compact 2021 SA2 extract from ABS Data by region, 2011–25."""
from build import HERE, RAW, SOURCES, csv, io, json, load_workbook, number, require, source, zipfile

columns = dict(dwelling_base=37, mortgage_base=39, renting_base=40,
               bedrooms=48, mortgage_cost=56, rent_cost=58, irsd=63)
file = "14100DO0007_2011-25.xlsx"
with zipfile.ZipFile(source(RAW / "abs/data_by_region/downloads/All-data-by-region-data-items.zip")) as z:
    w = load_workbook(io.BytesIO(z.read(file)), read_only=True, data_only=True)
rows = w["Table 1"].iter_rows(min_row=7, max_col=64, values_only=True)
header = next(rows)
labels = {key: header[i] for key, i in columns.items()}
require("rent payments are more" in labels["rent_cost"] and "IRSD" in labels["irsd"], labels)
result = {}
for r in rows:
    code = str(r[0])
    if r[2] != 2021 or len(code) != 9:
        continue
    require(code.isdigit() and code not in result, code)
    values = {key: number(r[i] if r[i] != "-" else None) for key, i in columns.items()}
    require(values["irsd"] is None or 1 <= values["irsd"] <= 10, code)
    result[code] = values
w.close()
require(len(result) == 2454, len(result))
with (HERE / "housing.csv").open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["code", *columns], lineterminator="\n")
    writer.writeheader()
    writer.writerows(dict(code=k, **v) for k, v in result.items())
(HERE / "housing-source.json").write_text(json.dumps(dict(sha256=SOURCES, workbook=file,
    table=1, year=2021, columns=labels), indent=2), encoding="utf-8")
print(len(result))
