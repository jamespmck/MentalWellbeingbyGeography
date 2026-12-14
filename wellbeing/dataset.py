"""Contracts for model inputs. Only explicitly constructed features enter training."""
import json

import numpy as np
import pandas as pd

from .extract import CONFIG, INPUT, ROOT, SOURCES, check, digest

COMMUNITY = ROOT / "outputs/community/community_sa2.csv"
REMOTENESS = ["Major Cities of Australia", "Inner Regional Australia", "Outer Regional Australia",
              "Remote Australia", "Very Remote Australia"]


def read_table(path, key):
    df = pd.read_csv(path, dtype={key: str, "sa3": str}, encoding="utf-8-sig").set_index(key)
    check(df.index.is_unique and not df.index.hasnans, f"Duplicate or empty {key} in {path}")
    return df.sort_index()


def load():
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    check(manifest["sources"] == SOURCES, "Refresh inputs after a source change")
    for name in ("sa2.csv", "sa3.csv"):
        check(digest(INPUT / name) == manifest["files"][name], f"Stale input {name}. Run python -m wellbeing.extract")
    local = read_table(COMMUNITY, "code")
    health = read_table(INPUT / "sa2.csv", "code")
    money = read_table(INPUT / "sa3.csv", "sa3")
    check(local.index.equals(health.index) and local.index.str.fullmatch(r"[1-9][0-9]{8}").all(), "SA2 mismatch")
    check(money.index.isin(local.sa3).all() and (money.fillna(0) >= 0).all().all(), "Invalid SA3 amounts")
    check(local.remote.isin(REMOTENESS).all() and local.phn.str.fullmatch("PHN[0-9]{3}", na=False).all(),
          "Unknown remoteness or network")
    return local.join(health), money


def rate(numerator, denominator, minimum=1):
    valid = (denominator >= minimum) & (numerator >= 0) & (numerator <= denominator)
    return 100 * numerator.where(valid) / denominator.where(valid)


def features(df):
    x = pd.DataFrame(index=df.index)
    x["density_log"] = np.log1p(df.population / df.area_albers_sqkm)
    x["remoteness"] = df.remote.map(dict(zip(REMOTENESS, range(5))))
    x["household_size"] = df.household_size.where(df.household_size > 0)
    x["income"] = df.income.where(df.income > 0)
    x["unemployment"] = rate(df.unemployed, df.labour_force)
    for key in ("age15_24", "age65_plus", "asthma", "diabetes", "heart_disease", "lung_condition",
                "arthritis", "cancer", "stroke", "kidney_disease"):
        x[key] = rate(df[key], df.population)
    bases = {"rent_cost": "renting", "mortgage_cost": "mortgage", "bedrooms": "dwelling", "english": "language"}
    for key in ("rent", "bedrooms", "vehicle", "alone", "english", "carer", "volunteer", "assistance",
                "rent_cost", "mortgage_cost"):
        x[key] = rate(df[key], df[bases.get(key, key) + "_base"])
    keys = sum(CONFIG["domains"].values(), [])
    check(len(keys) == len(set(keys)) and set(keys) <= set(x), "Duplicate or unapproved model features")
    check(not np.isinf(x.to_numpy()).any(), "Non-finite predictor")
    return x[keys]


def outcome(df, key):
    if key == "condition":
        return rate(df.condition, df.condition_base, CONFIG["minimum_base"])
    check(key in ("any", "distress"), f"Unknown outcome {key}")
    good = df[key + "_status"].eq("available") & (df[key + "_base"] >= CONFIG["minimum_base"])
    return df[key + "_pct"].where(good)


def wellbeing_survey(path, df):
    """Optional, independently assessed single survey wave. Never infer positive wellbeing from K10."""
    survey = read_table(path, "code")
    fields = {"indicator", "source", "period", "scope", "boundaries", "base", "positive", "approved"}
    check(fields == set(survey) and survey.index.isin(df.index).all(), "Check survey schema and SA2 codes")
    for col in ("source", "indicator", "period", "scope", "boundaries"):
        check(survey[col].nunique() == 1 and survey[col].notna().all() and
              survey[col].astype(str).str.strip().ne("").all(), "Expected one defined " + col)
    check(survey.boundaries.eq(CONFIG["boundaries"]).all(), "Survey must match SA2 boundaries")
    for col in ("base", "positive"):
        check((survey[col] >= 0).all() and (survey[col] % 1 == 0).all(), "Invalid survey counts")
    check((survey.positive <= survey.base).all(), "Invalid survey denominator")
    y = rate(survey.positive, survey.base, CONFIG["minimum_base"]).where(survey.approved.eq("yes"))
    metadata = {k: str(survey[k].iloc[0]) for k in ("source", "scope", "period", "indicator")}
    metadata.update(label=metadata.pop("indicator"), kind="Survey reported")
    return y.reindex(df.index), metadata
