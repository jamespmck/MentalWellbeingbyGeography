"""Refresh the compact NDIA extract from the two official September 2026 downloads."""
from build import HERE, ROOT, SOURCES, json, read_csv, re, require, number

links = {}
def psychosocial():
    districts = {}
    for prefix, field in [(4611, "participants"), (4621, "providers")]:
        path = ROOT / "tmp" / (field + "-sep26.csv")
        links[field] = f"https://dataresearch.ndis.gov.au/media/{prefix}/download?attachment="
        for r in read_csv(path):
            if (r["DsbltyGrpNm"] != "Psychosocial disability" or r["SuppClass"] != "ALL"
                    or r["AgeBnd"] != "ALL"):
                continue
            state, district = r["StateCd"], r["SrvcDstrctNm"]
            if state != "ALL" or district in ("ALL", "Other", "Other Territories"):
                continue
            rec = districts.setdefault(district, dict(district=district,
                                       quarter_end="2026-09-30", participants=None, providers=None))
            require(rec[field] is None and r["RprtDt"] == "30SEP2026", r)
            raw = r.get("ActvPrtcpnt", r.get("PrvdrCnt"))
            rec[field] = raw if re.fullmatch(r"<[0-9]+", raw) else number(raw)
    require(len(districts) == 80, len(districts))
    require(all(r["participants"] is not None and r["providers"] is not None for r in districts.values()), "Missing district")
    return districts


records = psychosocial()
(HERE / "districts.json").write_text(json.dumps(dict(downloads=links, sha256=SOURCES, records=records), indent=2), encoding="utf-8")
