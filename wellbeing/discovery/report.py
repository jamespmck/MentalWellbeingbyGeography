"""Small public projection of the fitted discovery results. Never reads private survey or PHIDU runs."""
import json
from pathlib import Path
import shutil

import pandas as pd

from ..dataset import load
from ..extract import CONFIG, check, digest
from .archive import ARCHIVE, DESIGN, TARGETS
from .run import inputs, run

CHOICES = {
    "local_ridge": "Expanded SA2 · no service activity",
    "structural_ridge": "SA2 and regional context · no service activity",
    "benchmark_ensemble": "Original 25 · combined model",
    "expanded_ensemble": "Full discovery · combined model",
    "reduced_ensemble": "Selected predictors · combined model",
    "elastic_net": "Full discovery · Elastic Net"
}
ARTIFACTS = ("experiments", "held_out", "outcomes", "feature_catalogue", "source_register", "screening", "stability")


def validate_run(folder):
    audit = json.loads((folder/"discovery.json").read_text(encoding="utf-8"))
    check(not audit["local_only"] and not audit["private_inputs"], "Private run cannot be published")
    check(audit["design"] == DESIGN and audit["archive"] == digest(ARCHIVE), "Stale discovery inputs")
    for name, sha in audit["scripts"].items():
        check(digest(Path(__file__).with_name(name)) == sha, "Discovery code changed. Refit before packaging.")
    for name in ARTIFACTS:
        check(audit["outputs"][name] == digest(folder/(name+".csv")), name + " changed")
    return audit


def records(df):
    return json.loads(df.to_json(orient="records", double_precision=6))


def integrate(folder, public, reuse=None):
    if reuse:
        audit = validate_run(reuse)
        for name in [*(k+".csv" for k in ARTIFACTS), "discovery.json"]:
            shutil.copyfile(reuse/name, folder/name)
        tables = {k:pd.read_csv(folder/(k+".csv"), dtype={"code":str, "fold":str}) for k in ARTIFACTS}
    else:
        tables = run(folder)
        audit = validate_run(folder)
    frame, _, _, outcomes, meta, _, _ = inputs()
    check(set(tables["outcomes"].target) == set(TARGETS) | {"distress","condition"}, "Incomplete discovery analysis")
    trials = tables["experiments"]
    comparisons = trials.loc[trials.fold.eq("all")].drop(columns=["fold","held_out"])
    scores = tables["held_out"]
    rankings = tables["stability"]
    brief = dict(candidates=len(meta), choices=CHOICES, metrics=records(comparisons),
                 coverage=records(tables["outcomes"]), rankings={}, estimates={}, information={})
    for target, part in scores.loc[scores.split.eq("phn")].groupby("target"):
        part = part.set_index("code")
        check(part.index.is_unique and part[list(CHOICES)].notna().all().all(), target)
        if target not in public["targets"]:
            public["targets"][target] = {**CONFIG["targets"]["any"], "label":TARGETS[target][2],
                                         "kind":"ABS modelled"}
        else:
            old = public["scores"][target]
            check(set(old)==set(part.index), "Benchmark cohort drift")
            check(max(abs(old[c]["ensemble"] - v) for c,v in part.benchmark_ensemble.items()) < .001,
                  "Benchmark prediction drift")
        # Column order is recorded in choices. All displayed estimates are out of network.
        brief["estimates"][target] = json.loads(part[list(CHOICES)].to_json(orient="index",double_precision=5))
        if target not in CONFIG["targets"]:
            vals = outcomes[[target+"_"+s for s in ["pct", "base", "ci_lower_pct", "ci_upper_pct", "status"]]].copy()
            vals.columns = ["rate","base","lower","upper","status"]
            brief["information"][target] = json.loads(vals.to_json(orient="index",double_precision=4))
        stable = rankings.loc[rankings.target.eq(target) & rankings.folds_tested.ge(3) &
                              rankings.folds_selected.ge(3) & rankings.mean_effect_pp.gt(0)]
        stable = stable.sort_values("mean_effect_pp",ascending=False).head(20)
        brief["rankings"][target] = records(stable.join(meta[["block","domain","period"]],on="feature"))
    public["discovery"] = brief
    return audit
