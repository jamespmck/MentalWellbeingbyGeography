"""Regression checks for portable inputs, model isolation and published outputs."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from wellbeing.alignment import combine, regional
from wellbeing.dataset import features, load, outcome, read_table, wellbeing_survey
from wellbeing.extract import ROOT, digest
from wellbeing.models import splits
from wellbeing.score import score


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df, cls.money = load()
        cls.x = features(cls.df)

    def test_data_contract(self):
        self.assertEqual(self.x.shape, (2454, 25))
        for forbidden in ("condition", "distress_pct", "any_pct", "both", "sa3", "phn", "mbs", "condition_unknown"):
            self.assertNotIn(forbidden, self.x)
        self.assertAlmostEqual(self.x.loc["101021007", "diabetes"], 18500/4343)
        self.assertAlmostEqual(self.x.loc["101021007", "heart_disease"], 22500/4343)
        self.assertAlmostEqual(self.x.loc["101021007", "unemployment"], 6800/2090)
        self.assertEqual(self.df.loc["101021007", "distress_pct"], 11.1)
        self.assertEqual(outcome(self.df, "distress").count(), 2271)
        self.assertTrue(outcome(self.df, "distress")[self.df.distress_status.ne("available")].isna().all())

    def test_alignment(self):
        z = regional(self.df, self.money).set_index("sa3")
        self.assertEqual(len(z), 340)
        r = z.loc["12001"]
        self.assertEqual((r.mbs, r.pbs, r.fees, r.benefits_per_capita), (73, 14, 104, 87))
        self.assertEqual((r.matched_regions, r.median_benefits, r.difference_aud), (46, 95, -8))
        self.assertAlmostEqual(r.distress_pct, 657300/69424)
        self.assertLess(r.lower95, r.distress_pct)
        self.assertTrue(z[z.status.eq("incomplete")].difference_aud.isna().all())
        self.assertTrue(z[z.mbs.isna() | z.pbs.isna()].benefits_per_capita.isna().all())
        bad = self.df[self.df.sa3.eq("12001")].copy()
        bad.loc[bad.index[0], "distress_status"] = "small"
        self.assertNotIn("distress_pct", combine(bad))

    def test_held_out_predictions(self):
        folder = ROOT / "outputs/wellbeing"
        manifest = json.loads((folder / "manifest.json").read_text())
        for name, sha in manifest["outputs"].items():
            self.assertEqual(sha, digest(folder / name))
        preds = pd.read_csv(folder / "predictions.csv", dtype={"code": str})
        attrs = pd.read_csv(folder / "ridge_contributions.csv", dtype={"code": str})
        for key, score in preds.groupby("target"):
            y = outcome(self.df, key).dropna()
            self.assertEqual(sorted(score.code), list(y.index))
            self.assertTrue(score.groupby("phn").fold.nunique().eq(1).all())
            self.assertEqual(score.fold.nunique(), 5)
            self.assertTrue(np.allclose(score.ensemble, score[["ridge", "forest", "boosting"]].mean(axis=1)))
            self.assertTrue(np.allclose(score.difference_pp, score.reference_pct-score.ensemble))
            self.assertTrue((abs(score.difference_pp)).mean() < abs(score.reference_pct-score["mean"]).mean())
            phi = attrs[attrs.target.eq(key)].set_index("code").loc[score.code]
            self.assertTrue(np.allclose((phi[self.x.columns].sum(axis=1)+phi.intercept).clip(0,100), score.ridge, atol=1e-6))
            for train, test in splits(self.x.loc[y.index], y.to_numpy(), self.df.loc[y.index, "phn"]):
                self.assertTrue(set(y.index[train]).isdisjoint(y.index[test]))

    def test_survey_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "survey.csv"
            s = pd.DataFrame(dict(code=self.df.index[:3], indicator="positive", scope="adults",
                                  source="Test survey", period="2021", boundaries="SA2 2021", base=[100,99,200],
                                  positive=[61,42,85], approved=["yes","yes","no"]))
            s.to_csv(path, index=False)
            y, meta = wellbeing_survey(path, self.df)
            self.assertEqual(list(y.dropna()), [61])
            self.assertEqual(meta["kind"], "Survey reported")
            s.loc[1, "period"] = "2022"
            s.to_csv(path, index=False)
            with self.assertRaises(ValueError):
                wellbeing_survey(path, self.df)
            pd.concat([s,s]).to_csv(path, index=False)
            with self.assertRaises(ValueError):
                read_table(path, "code")

    def test_new_profiles(self):
        x = self.x.dropna().iloc[:2].copy()
        x["phn"] = self.df.loc[x.index, "phn"]
        x.index = ["local1", "local2"]
        x.loc["local2", "income"] = 1e8
        result = score(self.x, outcome(self.df, "distress"), self.df.phn, x, "distress")
        self.assertTrue(0 <= result.loc["local1", "expected_pct"] <= 100)
        self.assertEqual(result.loc["local2", "outside_training_range"], "income")
        self.assertTrue(pd.isna(result.loc["local2", "expected_pct"]))


if __name__ == "__main__":
    unittest.main()
