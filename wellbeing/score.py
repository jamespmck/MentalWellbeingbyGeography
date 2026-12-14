"""Score new aggregate profiles within the study's time period and geography."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .dataset import features, load, outcome, read_table, wellbeing_survey
from .extract import CONFIG, check
from .models import candidates, standardise


def score(x, y, groups, profiles, key):
    check(set(profiles) == {"phn", *x.columns} and not profiles.empty, "Wrong profile columns")
    check(profiles.phn.isin(groups).all(), "Use known dominant PHN codes")
    check(profiles.index.str.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,60}").all(),
          "Use a local profile ID starting with a letter, separate from ABS codes")
    new = profiles[x.columns].apply(pd.to_numeric, errors="raise")
    check(np.isfinite(new.to_numpy()).all(), "New profiles require complete finite features")
    rows = []
    with threadpool_limits(limits=1):
        for phn, part in new.groupby(profiles.phn):
            train = y.notna() & groups.ne(phn)
            check(train.sum() >= 100 and groups[train].nunique() >= 4 and y[train].nunique() > 1,
                  "Too few training areas outside the selected network")
            ref = x[train]
            outside = (part < ref.min()) | (part > ref.max())
            outside["remoteness"] |= ~part.remoteness.isin(ref.remoteness)
            output = pd.DataFrame(index=part.index)
            output["target"] = key
            output["held_out"] = phn
            output["outside_training_range"] = outside.apply(lambda r: " ".join(r.index[r]), axis=1)
            output["expected_pct"] = np.nan
            inside = part[~outside.any(axis=1)]
            if len(inside):
                a, b = standardise(ref, inside)
                predictions = [model.fit(a, y[train]).predict(b).clip(0, 100)
                               for model in candidates(CONFIG["seed"]).values()]
                output.loc[inside.index, "expected_pct"] = np.mean(predictions, axis=0)
            rows.append(output)
    return pd.concat(rows).sort_index()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("--target", choices=[*CONFIG["targets"], "positive"], required=True)
    parser.add_argument("--survey", type=Path)
    args = parser.parse_args()
    frame, _ = load()
    if args.target == "positive":
        if not args.survey:
            parser.error("Supply an independent survey for positive wellbeing")
        y, _ = wellbeing_survey(args.survey, frame)
    else:
        y = outcome(frame, args.target)
    results = score(features(frame), y, frame.phn, read_table(args.profiles, "profile"), args.target)
    print(results.to_csv(float_format="%.5f", lineterminator="\n"), end="")


if __name__ == "__main__":
    main()
