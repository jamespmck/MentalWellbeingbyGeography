"""Paired comparisons of local, regional and reduced models."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

from ..dataset import COMMUNITY, features, load, outcome, read_table
from ..extract import CONFIG, INPUT, ROOT, check, digest
from ..models import metrics
from .archive import ARCHIVE, DESIGN, HIGHER, TARGETS, eligible_phidu, one
from .fit import fold_models


def inputs(local=False):
    manifest = json.loads(ARCHIVE.with_suffix(".json").read_text(encoding="utf-8"))
    for path, key in [(ARCHIVE, "archive"), (COMMUNITY, "community"), (INPUT / "sa2.csv", "sa2")]:
        check(digest(path) == manifest[key], f"Incompatible discovery input {path.name}. Rebuild the archive.")
    with ZipFile(ARCHIVE) as z:
        def read(name, key="code", **types):
            return pd.read_csv(z.open(name + ".csv"), dtype={"code":str, **types}, index_col=key)
        x = read("features")
        keys = read("geography", sa3=str, sa4=str, phn=str, lga=str, lhd=str)
        y = read("outcomes")
        meta = read("catalogue", "feature")
        register = read("register", None)
    frame, _ = load()
    for table in (keys, y, x):
        check(frame.index.equals(table.index), "Mismatched SA2 input")
    baseline = features(frame)
    check(list(x.columns) == list(meta.index) and x.columns.is_unique, "Feature manifest mismatch")
    check(np.allclose(x[baseline.columns], baseline, equal_nan=True), "25-feature benchmark drift")
    x[baseline.columns] = baseline
    check(not any("nsmhw" in k or "mental_health_cond" in k or "distress" in k for k in x), "Outcome leakage")
    sources = {}
    if local:
        # PHIDU licensed extracts and all derived outputs stay in a separate local directory.
        extras = {}
        for geo, pattern, id_col in [("lga","lga_selected*","lga_code"),("phn","phn_selected*only*","phn_code_2017")]:
            path = one(HIGHER, pattern)
            table = read_table(path, id_col)
            sources[path.name] = digest(path)
            for k in table:
                if not eligible_phidu(k) or "aboriginal" in k or "torres_strait" in k:
                    continue
                label = geo + "_phidu__" + k
                val = pd.to_numeric(keys[geo].map(table[k]), errors="coerce")
                extras[label] = val
                meta.loc[label] = dict(source=path.name, column=k, domain="phidu", block="phidu",
                                       period="2020–21" if k.startswith("cmhcs") else "2021",
                                       method="dominant correspondence", available=val.count())
        check(extras and all(v.count() > 0 for v in extras.values()), "Review PHIDU alignment")
        x = x.join(pd.DataFrame(extras))
    return frame, x, keys, y, meta, register, sources


def eligible_columns(meta, target):
    # Same-period description only. Never use FY 2021–22 activity to explain the 2021 Census.
    mask = pd.Series(True, index=meta.index)
    if target == "condition":
        mask &= ~meta.period.isin(["2021–22","2022","2021-12"])
    elif target != "distress":
        mask &= meta.period.ne("2022")
    return meta.index[mask]


def compare(x, y, keys, meta, target, split, local):
    use = y.notna()
    groups = keys.loc[use, split]
    x = x.loc[use, eligible_columns(meta, target)]
    keys = keys.loc[use]
    actual = y[use].to_numpy()
    check(np.isfinite(actual).all() and ((actual >= 0) & (actual <= 100)).all(), target)
    blocks = meta.block.to_dict()
    predictions, results, selections = [], [], []
    for i, (train, test) in enumerate(GroupKFold(DESIGN["folds"]).split(x, actual, groups), 1):
        check(set(groups.iloc[train]).isdisjoint(groups.iloc[test]), "Leaking validation group")
        tested = groups.iloc[test]
        p, sizes, details = fold_models(x, actual, keys, blocks, train, test, DESIGN["seed"]+i,
                                        secondary=split=="sa4", local=local)
        selections.extend(dict(target=target, fold=i, **row) for row in details)
        for name, prediction in p.items():
            valid = np.isfinite(prediction)
            check(valid.all() or (name.startswith("mapped_") and np.array_equal(valid, keys.lhd.iloc[test].notna())), name)
            results.append(dict(target=target, split=split, fold=i, model=name, features=sizes[name],
                                held_out=" ".join(sorted(tested.unique())), **metrics(actual[test][valid], prediction[valid])))
        predictions.append(pd.DataFrame(dict(code=x.index[test], fold=i, target=target, split=split,
                                              held_out=tested.to_numpy(), reference_pct=actual[test], **p)))
    scores = pd.concat(predictions).sort_values("code")
    check(scores.code.is_unique and set(scores.code)==set(x.index), target)
    for name in scores.columns[6:]:
        valid = scores[name].notna()
        results.append(dict(target=target, split=split, fold="all", model=name,
                            features=np.mean([r["features"] for r in results if r["model"]==name]),
                            **metrics(scores.reference_pct[valid], scores[name][valid])))
    return scores, results, selections


def run(folder, local=False, only=None):
    frame, x, keys, y, meta, register, sources = inputs(local)
    targets = dict(CONFIG["targets"])
    for key, (_, _, label) in TARGETS.items():
        targets.setdefault(key, {**CONFIG["targets"]["any"], "label":label, "kind":"ABS modelled"})
    coverage, results, predictions, votes = [], [], [], []
    for key, definition in targets.items():
        if only and key not in only:
            continue
        values = outcome(frame,key) if key in CONFIG["targets"] else y[key+"_pct"]
        n = values.count()
        reasons = y[key+"_status"].value_counts().to_dict() if key in TARGETS else {}
        coverage.append(dict(target=key, outcome=definition["label"], eligible=n, excluded=len(frame)-n,
                             fitted=n>=DESIGN["minimum_areas"], **reasons))
        if n < DESIGN["minimum_areas"]:
            continue
        print(key, n, flush=True)
        with threadpool_limits(limits=1):
            for split in ("phn", "sa4"):
                scored, reports, selected = compare(x, values, keys, meta, key, split, local)
                predictions.append(scored)
                results.extend(reports)
                votes.extend(selected)
    folder.mkdir(parents=True, exist_ok=True)
    validation = pd.DataFrame(results)
    scores = pd.concat(predictions, ignore_index=True)
    check(not scores.duplicated(["target","code","split"]).any(), "Duplicate prediction")
    tables = {"experiments":validation, "held_out":scores, "outcomes":pd.DataFrame(coverage),
              "feature_catalogue":meta.reset_index(), "source_register":register}
    if votes:
        selections = pd.DataFrame(votes)
        stability = selections.groupby(["target","feature"], as_index=False).agg(
            folds_tested=("delta_mae_pp","count"), folds_selected=("chosen","sum"),
            mean_effect_pp=("delta_mae_pp","mean"), mean_coefficient=("coefficient","mean"))
        tables.update(screening=selections, stability=stability.sort_values("mean_effect_pp", ascending=False))
    for name, table in tables.items():
        table.to_csv(folder / (name+".csv"), index=False, float_format="%.8f", lineterminator="\n")
    audit = dict(design=DESIGN, local_only=local, private_inputs=sources, archive=digest(ARCHIVE),
                 scripts={p.name:digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
                 outputs={name:digest(folder/(name+".csv")) for name in tables})
    (folder/"discovery.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return tables


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--local-context", action="store_true")
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    check(not args.out.resolve().is_relative_to(ROOT / "outputs"), "Use a separate analysis folder")
    run(args.out, args.local_context, args.only)
