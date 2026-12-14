"""Run after integration 43 and 45, using the archived raw workbooks."""
import csv
import runpy
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data/processed"
HIGHER = PROC / "higher_geography_ready_v02"
LOGISTIC = PROC / "logistic_ready_v02"
SCRIPTS = ROOT / "scripts/04_integration"


class ResearchChecks(unittest.TestCase):
    def test_duplicate_measurements_fail(self):
        pivot = runpy.run_path(str(next(SCRIPTS.glob("43_*.py"))))["pivot_selected_long"]
        frame = pd.DataFrame(dict(code=["A","A"], metric=["x","x"], value=[2,4]))
        with self.assertRaisesRegex(ValueError, "Ambiguous measurement"):
            pivot(frame, ["code"], ["metric"])

    def test_medicare_annual_totals(self):
        phn = pd.read_csv(next(HIGHER.glob("phn_selected_aihw*.csv"))).set_index("phn_code_2017")
        self.assertEqual(len(phn), 31)
        rates = pd.read_csv(ROOT/"outputs/community/medicare_rates_per_1000_phn.csv").set_index("phn")
        for unit in ["patient", "service"]:
            col, = [c for c in phn if c.startswith("2024_25_medicare_")
                    and c.endswith(unit + "_rate_per_1_000_population_all_providers")]
            self.assertTrue(phn[col].eq(rates.loc[phn.index, unit+"2024"]).all())
        self.assertFalse(any("nsmhw" in k or "estimated_need" in k for k in phn))

    def test_separate_diagnoses(self):
        lga = pd.read_csv(next(HIGHER.glob("lga_selected*.csv"))).set_index("lga_code")
        albury = lga.loc[10050]
        fields = [c for c in lga if c.startswith("cmhcs_by_principal_diag_2020_21_")]
        self.assertGreater(len(fields), 1)
        col, = [c for c in fields if "schizophrenia" in c]
        self.assertAlmostEqual(albury[col],81.55567299782895)

    def test_quality_and_leakage(self):
        review = runpy.run_path(str(next(SCRIPTS.glob("45_*.py"))))
        for field in ["phn_any_12m_estimated_need_share", "phn_any_12m_mental_disorder_persons_estimated",
                      "phn_population_16_85_from_nsmhw_any_12m"]:
            self.assertTrue(review["is_excluded_feature_name"](field))
        with next(LOGISTIC.glob("sa2_logistic*.csv")).open(encoding="utf-8-sig") as f:
            cols = next(csv.reader(f))
        self.assertEqual([c for c in cols if any(k in c for k in ("nsmhw","estimated_need","phn_any_12m"))],
                         [review["PRIMARY_LOGISTIC_OUTCOME"]])
        x = pd.read_csv(LOGISTIC / "sa2_census_predictors_v02.csv").set_index("sa2_code_2021")
        a = pd.read_csv(ROOT / "outputs/community/community_sa2.csv").set_index("code")
        self.assertEqual(len(x), 2270)
        self.assertTrue(x.index.is_unique)
        self.assertTrue(a.loc[x.index, "any_status"].eq("available").all())
        self.assertEqual(list(x.columns[1:]), review["CENSUS_PREDICTORS"])
        for short, long_name in [("carer","unpaid_disability_assistance"),("volunteer","volunteer")]:
            expected = a.loc[x.index,short] / a.loc[x.index,short + "_base"]
            self.assertLess((expected - x[long_name+"_share"]).abs().max(), 1e-10)

    def test_held_out_networks(self):
        folds = pd.read_csv(ROOT/"outputs/validation/spatial_validation.csv")
        networks = " ".join(folds.held_out_phns).split()
        self.assertEqual(len(networks),len(set(networks)))
        self.assertEqual(len(networks),31)
        self.assertEqual(folds.test_n.sum(),2270)
        self.assertTrue((folds.train_n+folds.test_n).eq(2270).all())
        self.assertTrue(folds.calibration_slope.notna().all())


if __name__ == "__main__":
    unittest.main()
