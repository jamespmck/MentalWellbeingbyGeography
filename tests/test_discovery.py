"""Exercise the portable multi-source pipeline and its published predictions."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from wellbeing.discovery.fit import screen
from wellbeing.discovery.report import CHOICES, validate_run
from wellbeing.discovery.run import eligible_columns, inputs
from wellbeing.extract import ROOT

OUT = ROOT / "outputs/wellbeing"


class DiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame, cls.x, cls.geo, cls.y, cls.meta, cls.register, _ = inputs()
        cls.held = pd.read_csv(OUT / "held_out.csv", dtype={"code":str, "held_out":str})

    def test_sources_and_time(self):
        self.assertEqual(self.x.shape, (2454, 502))
        old = self.register.dropna(subset=["v02_family"])
        self.assertEqual(len(old), 476)
        self.assertTrue(old.column.is_unique)
        self.assertEqual(old.decision.eq("audit").sum(), 15)
        self.assertFalse(self.x.columns.str.contains("phidu|distress|nsmhw|benefits|fees|mental_health_cond").any())
        self.assertTrue(self.x.count().eq(self.meta.available).all())
        use = self.meta.loc[eligible_columns(self.meta, "condition")]
        self.assertFalse(use.period.isin(["2021–22", "2022", "2021-12"]).any())
        self.assertFalse(self.meta.loc[eligible_columns(self.meta, "any")].period.eq("2022").any())
        self.assertEqual(self.meta.block.eq("benchmark").sum(), 25)

    def test_region_rates_and_other_areas(self):
        for level in ("sa3","sa4","phn"):
            fields = self.meta.index[self.meta.block.eq(level+"_activity")]
            self.assertGreater(len(fields), 0)
            self.assertTrue(self.x[fields].groupby(self.geo[level]).nunique().le(1).all().all())
        for level in self.geo:
            code = self.x[level+"__other_income"].first_valid_index()
            others = self.x.income[self.geo[level].eq(self.geo.at[code,level])].drop(code)
            self.assertGreaterEqual(others.count(), 2)
            self.assertAlmostEqual(self.x.at[code,level+"__other_income"], others.mean(), places=6)

    def test_screen_is_fitted_only_on_train(self):
        train = pd.DataFrame(dict(x=[1,2,3,4], copy=[4,3,2,1], rare=[1,2,None,None], flat=[1]*4))
        a, b, names, reasons = screen(train, train.fillna(3))
        a2, _, names2, reasons2 = screen(train, train.fillna(0)*0)
        np.testing.assert_allclose(a, a2)
        self.assertEqual(names, ["x"])
        self.assertEqual((names, reasons), (names2, reasons2))
        self.assertEqual(reasons, {"copy":"correlated with x","rare":"low coverage","flat":"too few distinct values"})

    def test_coverage_and_geographic_holdouts(self):
        coverage = pd.read_csv(OUT/"outcomes.csv").set_index("target")
        self.assertEqual(coverage.loc[~coverage.fitted,"eligible"].to_dict(), {"substance":0,"mild":1})
        self.assertEqual(set(self.held.target), set(coverage.index[coverage.fitted]))
        self.assertEqual(set(self.held.split), {"phn","sa4"})
        stats = pd.read_csv(OUT/"experiments.csv", dtype={"fold":str})
        stats = stats.loc[stats.fold.eq("all")].set_index(["target","split","model"])
        for (target, split), rows in self.held.groupby(["target","split"]):
            self.assertEqual(rows.code.nunique(), coverage.at[target,"eligible"])
            self.assertTrue(rows.code.is_unique)
            self.assertEqual(rows.fold.nunique(), 5)
            self.assertTrue(rows.groupby("held_out").fold.nunique().eq(1).all())
            self.assertEqual(list(rows.held_out),list(self.geo.loc[rows.code,split]))
            if target + "_pct" in self.y:
                np.testing.assert_allclose(self.y.loc[rows.code,target+"_pct"], rows.reference_pct)
            for method in (CHOICES if split=="phn" else ["local_ridge","full_ridge","elastic_net"]):
                self.assertTrue(rows[method].between(0,100).all())
                mae = (rows.reference_pct - rows[method]).abs().mean()
                self.assertAlmostEqual(mae, stats.loc[(target,split,method),"mae_pp"],places=7)

    def test_publication(self):
        validate_run(OUT)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path/"discovery.json").write_text('{"local_only":true}')
            with self.assertRaisesRegex(ValueError, "Private"):
                validate_run(path)
        research = json.loads((OUT/"research.json").read_text(encoding="utf-8"))
        self.assertEqual(set(research["targets"]), set(self.held.target))
        for target, scores in research["scores"].items():
            rows = self.held[self.held.target.eq(target) & self.held.split.eq("phn")]
            np.testing.assert_allclose([scores[c]["ensemble"] for c in rows.code], rows.benchmark_ensemble, atol=.00001)
        for target, top in research["discovery"]["rankings"].items():
            self.assertTrue(top and all(r["folds_selected"] >= 3 and r["mean_effect_pp"] > 0 for r in top))
            self.assertEqual(len(research["discovery"]["estimates"][target]), len(self.held[self.held.target.eq(target) & self.held.split.eq("phn")]))
