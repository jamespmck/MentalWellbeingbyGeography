"""Run from the repository root with python -m wellbeing."""
import argparse
import json
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from . import extract
from .alignment import regional
from .dataset import COMMUNITY, features, load, outcome, wellbeing_survey
from .extract import CONFIG, HERE, INPUT, ROOT, check, digest
from .models import evaluate

OUT = ROOT / "outputs/wellbeing"


def records(df):
    return json.loads(df.to_json(orient="records", double_precision=5))


def regional_errors(folder, frame, methods):
    predictions = pd.read_csv(folder / "held_out.csv", dtype={"code": str})
    rows = predictions[predictions.split == "phn"].join(frame.remote, on="code")
    errors = rows.melt(id_vars=["target", "remote", "reference_pct"], value_vars=list(methods),
                       var_name="model", value_name="expected_pct")
    errors["difference_pp"] = errors.reference_pct - errors.expected_pct
    errors["absolute_pp"] = errors.difference_pp.abs()
    summary = errors.groupby(["target", "model", "remote"], as_index=False, dropna=False).agg(
        n=("absolute_pp", "count"), mae_pp=("absolute_pp", "mean"),
        reference_minus_expected_pp=("difference_pp", "mean"))
    check(summary.n.sum() == len(errors), "Incomplete remoteness diagnostics")
    return summary


def run(folder, survey=None, reuse=None):
    frame, money = load()
    x = features(frame)
    targets = dict(CONFIG["targets"])
    ys = {key: outcome(frame, key) for key in targets}
    if survey:
        ys["positive"], targets["positive"] = wellbeing_survey(survey, frame)
    tables = []
    for key, target in ys.items():
        print(f"{key} · {target.count()} eligible SA2s", flush=True)
        tables.append(evaluate(x, target, frame.phn, key))
    scores, validation, effects, contributions = [pd.concat(parts, ignore_index=True) for parts in zip(*tables)]
    check(not scores.duplicated(["code", "target"]).any(), "Duplicate predictions")
    group_scores = scores.join(frame.remote, on="code")
    group_scores["abs_error"] = group_scores.difference_pp.abs()
    diagnostics = group_scores.groupby(["target", "remote"], as_index=False).agg(
        n=("code", "size"), mae_pp=("abs_error", "mean"), reference_minus_expected_pp=("difference_pp", "mean"))
    alignment = regional(frame, money)
    importance = effects.groupby(["target", "level", "variable"], as_index=False).agg(
        delta_mae_pp=("delta_mae_pp", "mean"), minimum=("delta_mae_pp", "min"), maximum=("delta_mae_pp", "max"))
    importance = importance.sort_values("delta_mae_pp", ascending=False)
    summary = validation[validation.fold == "all"]
    files = {"predictions": scores, "validation": validation, "permutation_folds": effects,
             "importance": importance, "ridge_contributions": contributions, "remoteness": diagnostics,
             "alignment": alignment, "missingness": x.isna().sum().rename("missing").rename_axis("feature").reset_index()}
    for name, df in files.items():
        df.to_csv(folder / (name + ".csv"), index=False, float_format="%.8f", lineterminator="\n")
    inputs = [COMMUNITY, INPUT / "manifest.json", HERE / "release.toml", *sorted(HERE.glob("*.py"))]
    manifest = dict(edition=CONFIG["edition"], inputs={str(p.relative_to(ROOT).as_posix()): digest(p) for p in inputs},
                    runtime={"python": platform.python_version(), **{k: version(k) for k in ("numpy", "pandas", "scikit-learn", "scipy")}},
                    model=CONFIG, targets=targets, outputs={p.name: digest(p) for p in sorted(folder.glob("*.csv"))})
    if survey:
        manifest["survey_sha256"] = digest(survey)
    public = {"edition": CONFIG["edition"], "community_sha256": digest(COMMUNITY),
              "targets": targets, "metrics": records(summary), "importance": records(importance),
              "regions": {r["sa3"]: r for r in records(alignment)}, "scores": {}}
    for key in targets:
        result = scores[scores.target == key][["code", "reference_pct", "ensemble", "difference_pp", "imputed"]]
        public["scores"][key] = {r["code"]: r for r in records(result)}
    public["k10"] = {r["code"]: r for r in records(frame.filter(regex="^distress_").reset_index())}
    if not survey:
        from .discovery.report import integrate, ARTIFACTS
        audit = integrate(folder, public, reuse)
        discovery = public["discovery"]
        errors = regional_errors(folder, frame, discovery["choices"])
        errors.to_csv(folder / "discovery_remoteness.csv", index=False, float_format="%.8f", lineterminator="\n")
        discovery["remoteness"] = records(errors)
        manifest["outputs"]["discovery_remoteness.csv"] = digest(folder / "discovery_remoteness.csv")
        for path in [INPUT / "discovery.json", HERE / "discovery/design.toml"]:
            manifest["inputs"][path.relative_to(ROOT).as_posix()] = digest(path)
        manifest["discovery"] = audit
        manifest["outputs"].update({name+".csv":digest(folder/(name+".csv")) for name in ARTIFACTS})
        manifest["targets"] = public["targets"]
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (folder / "research.json").write_text(json.dumps(public, ensure_ascii=False, allow_nan=False,
                                                      separators=(",", ":")), encoding="utf-8")
    print(summary[["target", "model", "mae_pp"]].round(3).to_string(index=False))
    print("SA3s with comparable benefits", alignment.difference_aud.count())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Refresh portable inputs from local archives first")
    parser.add_argument("--refresh-discovery", action="store_true", help="Reconstruct multi-source tables from historical working files")
    parser.add_argument("--reuse", type=Path, help="Use a verified matching public discovery run")
    parser.add_argument("--package", action="store_true", help="Verify and package the refreshed public tool")
    parser.add_argument("--survey", type=Path, help="Separate approved positive wellbeing survey, local use only")
    parser.add_argument("--out", type=Path, help="Separate research destination, skips publishing to the community tool")
    args = parser.parse_args()
    if args.survey and (not args.out or args.out.resolve() == OUT):
        parser.error("A private survey requires a separate --out directory")
    if args.out and (args.package or args.refresh or args.refresh_discovery):
        parser.error("Separate analysis runs cannot update public inputs or packages")
    if args.reuse and args.survey:
        parser.error("Survey analyses cannot reuse a public discovery run")
    if args.refresh:
        from scripts.community import build
        extract.main()
        build.main()
    if args.refresh_discovery:
        from .discovery.archive import build as rebuild_archive
        rebuild_archive()
    destination = args.out or OUT
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as tmp:
        stage = Path(tmp)
        run(stage, args.survey, args.reuse)
        for file in sorted(stage.iterdir(), key=lambda f: f.name == "manifest.json"):
            file.replace(destination / file.name)
    if not args.out:
        from scripts.community.render import refresh
        refresh()
        if args.package:
            from scripts.community import package
            package.main()


if __name__ == "__main__":
    main()
