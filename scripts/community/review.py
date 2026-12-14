"""Stream every research CSV, including long tables, without changing its contents."""
import csv
import hashlib
from collections import Counter

from build import ROOT, RAW, PROC, OUT, write_csv, MASTER, read_csv


def reconcile_raw():
    manifest = ROOT / "docs/source_registers/raw_acquisition_freeze_manifest_v15.csv"
    frozen = {r["raw_file_relative_path"].replace(chr(92), "/"):r["sha256"].lower()
              for r in read_csv(manifest)}
    current = {}
    for path in sorted(RAW.rglob("*")):
        if path.is_file():
            with path.open("rb") as f:
                current[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(f,"sha256").hexdigest()
    for path in sorted(frozen.keys() | current.keys()):
        status = ("added" if path not in frozen else "absent" if path not in current
                  else "unchanged" if frozen[path]==current[path] else "changed")
        yield dict(path=path,status=status,freeze_sha256=frozen.get(path),current_sha256=current.get(path))

def audit(path):
    keys = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        header = next(rows)
        bad = count = corrupt = 0
        missing = [0]*len(header)
        for row in rows:
            count += 1
            bad += len(row) != len(header)
            if row:
                keys.add(row[0])
            corrupt += any("\ufffd" in v for v in row)
            for i, value in enumerate(row[:len(header)]):
                if not value.strip():
                    missing[i] += 1
    return dict(file=path.relative_to(PROC).as_posix(), rows=count, columns=len(header),
                first_field=header[0], distinct_first_values=len(keys), ragged_rows=bad,
                duplicate_headers=len(header)-len(set(header)), replacement_character_rows=corrupt,
                entirely_blank_fields=sum(x==count for x in missing), blank_cells=sum(missing))

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    raw = list(reconcile_raw())
    print(Counter(r["status"] for r in raw))
    write_csv("raw_reconciliation.csv", raw)
    results = [audit(p) for p in sorted(PROC.rglob("*.csv"))]
    write_csv("research_inventory.csv", results)
    print(len(results), sum(r["rows"] for r in results))
    for r in results:
        if r["ragged_rows"] or r["duplicate_headers"] or r["replacement_character_rows"]:
            print(r["file"], r["ragged_rows"], r["duplicate_headers"], r["replacement_character_rows"])
    base = list(read_csv(MASTER/"master_sa2.csv"))
    print(Counter(r["nsmhw_any_12m_mental_disorder_rrmse_flag"] for r in base if r["nsmhw_any_12m_mental_disorder_persons_count"]))
