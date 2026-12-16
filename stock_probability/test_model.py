"""运行 python -B -m unittest -v test_model。"""
import unittest
import numpy as np
import pandas as pd
import model


class WalkForwardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices = model.load_prices(model.SAMPLE)
        cls.frame = model.make_dataset(cls.prices)
        cls.preds, cls.audit = model.walk_forward(cls.frame, 2021)

    def test_future_returns_and_missing(self):
        prices = self.prices.adj_close.to_numpy()
        f = self.frame
        self.assertTrue(f.up.tail(5).isna().all())
        self.assertEqual(f.up.isna().sum(), 5)
        np.testing.assert_array_equal(f.up.iloc[:-5], prices[25:] > prices[20:-5])
        np.testing.assert_array_equal(f.end_date.iloc[:-5], self.prices.index[25:])
        copy = self.prices.copy()
        copy.iloc[25, 0] = copy.iloc[20, 0]
        self.assertEqual(model.make_dataset(copy).up.iloc[0], 0)

    def test_splits_and_prior(self):
        for year in range(2021, 2026):
            t, c, e, past = model.split_year(self.frame, year)
            self.assertLess(t.end_date.max(), c.index.min())
            self.assertLess(c.end_date.max(), e.index.min())
            self.assertLess(past.end_date.max(), e.index.min())
            self.assertEqual(self.preds.loc[e.index[0], "history"], past.up.mean())

    def test_no_future_data_changes_previous_predictions(self):
        cut = pd.Timestamp("2023-07-05")
        prices = self.prices.copy()
        prices.loc[prices.index > cut, "adj_close"] *= 0.25
        prices.loc[prices.index > cut, "volume"] *= 10
        perturbed, _ = model.walk_forward(model.make_dataset(prices), 2021)
        pd.testing.assert_frame_equal(perturbed.loc[:cut, model.PROBS],
                                      self.preds.loc[:cut, model.PROBS])

    def test_scores_and_bins(self):
        p = self.preds.dropna(subset=["up"])
        self.assertEqual(len(p), 1207)
        scores, bins = model.evaluate(p)
        for key in model.PROBS:
            b = bins[(bins.period == "all") & (bins.model == key)]
            self.assertEqual(b.n.sum(), len(p))
            self.assertEqual(b.up_count.sum(), p.up.sum())
            self.assertTrue(p[key].between(0, 1).all())
            self.assertAlmostEqual(np.mean((p[key] - p.up)**2),
                                   scores[(scores.period == "all") & (scores.model == key)].brier.item())

    def test_extra_factor_and_new_horizon(self):
        inp = self.prices.copy()
        inp["x_example"] = np.log(inp.volume)
        p, a = model.walk_forward(model.make_dataset(inp, 20), 2021)
        self.assertIn("x_example", a)
        self.assertEqual(p.up.isna().sum(), 20)
        self.assertTrue(np.isfinite(p.full_cal).all())

    def test_logistic_solution(self):
        x = np.array([[-1, 2], [0, 0], [2, 1], [3, 2], [0, -1]])
        y = np.array([0, 1, 1, 1, 0])
        w = model.fit_logit(x, y, 0.05)
        a = model.design(x)
        g = a.T @ (model.sigmoid(a @ w) - y) / len(y) + np.array([0, .05, .05]) * w
        self.assertLess(np.linalg.norm(g), 1e-8)


if __name__ == "__main__":
    unittest.main()
