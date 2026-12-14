"""Assemble one offline page from the same portable tables used by the research backend."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "outputs/community"
RESEARCH = ROOT / "outputs/wellbeing"
TEXT = {"code", "code_2016", "name", "state", "sa3", "network", "phn", "lga", "region", "remote",
        "district", "quarter_end", "council", "year", "level"}


def parse(key, value):
    if key in TEXT or key.endswith("_status") or value == "n.p" or value.startswith("<"):
        return value
    if value == "":
        return None
    return int(value) if value.isdigit() else float(value)


def table(name, key):
    result = {}
    with (OUT / name).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if not row[key] or row[key] in result:
                raise ValueError(f"Missing or duplicate key in {name}")
            result[row[key]] = {k: parse(k, v) for k, v in row.items()}
    return result


def payload():
    areas = table("community_sa2.csv", "code")
    for a in areas.values():
        for model in ("any", "severe"):
            a[model] = [a.pop(model + "_" + k) for k in
                        ("status", "count", "base", "rrmse_pct", "pct", "lower95", "upper95")]
    paths = json.loads((HERE / "sa2-map.json").read_text(encoding="utf-8"))["paths"]
    if paths.keys() != areas.keys():
        raise ValueError("Map and CSV differ")
    data = dict(areas=list(areas.values()), paths=paths, regions=table("homelessness_sa3.csv", "region"),
                councils=table("homelessness_lga.csv", "council"),
                networks=table("medicare_rates_per_1000_phn.csv", "phn"),
                ndis=table("ndis_participants_2016_boundaries.csv", "code_2016"),
                districts=table("ndis_psychosocial_districts.csv", "district"),
                services=table("mental_health_rates_per_10000_sa3.csv", "sa3"))
    path = RESEARCH / "research.json"
    if path.exists():
        research = json.loads(path.read_text(encoding="utf-8"))
        expected = hashlib.sha256((OUT / "community_sa2.csv").read_bytes()).hexdigest()
        if research["community_sha256"] == expected and research["k10"].keys() == areas.keys():
            data["research"] = research
        else:
            print("Research omitted because the inputs changed. Run python -m wellbeing.")
    return data


def refresh():
    html = (HERE / "template.html").read_text(encoding="utf-8")
    for token, content in [("STYLE", "style.css"), ("LOGIC", "metrics.js"), ("APP", "app.js"),
                           ("TOOLS", "tools.html"), ("ATLAS", "atlas.js"), ("PAPERS", "papers.js"),
                           ("RESEARCH_PANEL", "research.html"), ("RESEARCH", "research.js"),
                           ("PORTFOLIO", "../../wellbeing/portfolio.js")]:
        slot = "/*" + token + "*/"
        if html.count(slot) != 1:
            raise ValueError("Check template slot " + token)
        html = html.replace(slot, (HERE / content).read_text(encoding="utf-8"))
    encoded = json.dumps(payload(), ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    temp = OUT / "CommunityEvidence.html.tmp"
    temp.write_text(html.replace("/*DATA*/", encoded), encoding="utf-8", newline="\n")
    temp.replace(OUT / "CommunityEvidence.html")


if __name__ == "__main__":
    refresh()
