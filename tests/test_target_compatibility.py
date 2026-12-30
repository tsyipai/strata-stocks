"""Offline shape test of the real paper model. Never records forecasts or contacts a feed."""
import json
import unittest
import warnings

import joblib
import numpy as np
import pandas as pd

from lab import forward, target_paper, targets
from lab.identity import identity


class PaperCompatibility(unittest.TestCase):
    def test_full_roster_and_frozen_model(self):
        names = target_paper.sources()
        roster = pd.read_csv(forward.INPUT / "roster.csv")
        financials = pd.read_csv(forward.INPUT / "financials.csv")
        current = roster.merge(financials, on=["ticker", "date"], validate="1:1")
        annotated = identity(current.assign(date=forward.SIGNAL))
        self.assertEqual(annotated.ticker.tolist(), names)
        self.assertEqual(annotated.security_id.nunique(), len(names))
        self.assertFalse(annotated.identity_status.eq("unmapped").any())

        # Only a compatibility fixture. Repeat the last archived close for
        # three unavailable sessions in memory, without filling any ticker gaps.
        history = pd.read_parquet(forward.D / "quotes.parquet")
        history = history.loc[:"2026-12-24"].tail(253).reindex(columns=names + forward.MACRO)
        self.assertEqual(history.index[-1], "2026-12-24")
        extra = ["2026-12-28", "2026-12-29", forward.SIGNAL]
        px = pd.concat([history] + [history.tail(1).set_axis([d]) for d in extra])
        panel = forward.panel_for(forward.SIGNAL, px, prospective=True)
        self.assertEqual(set(panel.date), {forward.SIGNAL})
        self.assertEqual(set(panel.entry), {forward.ENTRY})
        self.assertTrue(panel.outcome_day.isna().all())
        self.assertTrue({"forward", "spy_forward", "label"}.isdisjoint(panel.columns))
        lookback = px[names].tail(253)
        eligible = lookback.notna().all() & (lookback > 0).all()
        self.assertEqual(set(panel.ticker), set(eligible[eligible].index))
        expected = lookback[panel.ticker].iloc[-1] / lookback[panel.ticker].iloc[-22] - 1
        np.testing.assert_allclose(panel.p_ret21, expected, rtol=1e-10)
        features = panel.filter(regex="^[fv]_")
        self.assertTrue(features.notna().any().all())
        frozen = financials.set_index("ticker").loc[panel.ticker, features.columns]
        np.testing.assert_allclose(features, frozen, equal_nan=True)

        report = json.loads((targets.OUT / "manifest.json").read_text())
        fit = next(row for row in report["fits"] if row["year"] == 2027)
        self.assertEqual(target_paper.digest(target_paper.MODEL), fit["model_sha256"])
        self.assertEqual(target_paper.digest(targets.PROTOCOL), report["protocol_sha256"])
        self.assertLess(fit["available"], forward.OBSERVED)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=DeprecationWarning, module="joblib.numpy_pickle")
            bundle = joblib.load(target_paper.MODEL)
            scores = targets.paper_predictions(panel)
        x = targets.matrix(identity(panel))
        self.assertTrue(np.isfinite(x.to_numpy()).all())
        self.assertEqual(list(x), bundle["features"])
        for key in ["beat", "high", "draw"]:
            self.assertEqual(list(x), bundle[key].feature_name_)
        self.assertEqual(scores.ticker.tolist(), panel.ticker.tolist())
        self.assertTrue(np.isfinite(scores[targets.HEADS + ["score"]].to_numpy()).all())
        rows = target_paper.selections(scores)
        self.assertEqual(len(rows), 12)
        self.assertEqual(len({row["issuer_id"] for row in rows}), 12)
        self.assertLessEqual(pd.DataFrame(rows).sector.value_counts().max(), 2)
        self.assertAlmostEqual(sum(row["weight"] for row in rows), 1)
        # Match the paper runner's JSON round trip without touching a seal or file.
        round_trip = pd.DataFrame(json.loads(json.dumps(rows, allow_nan=False)))
        self.assertTrue(target_paper.selections(round_trip) == rows)


if __name__ == "__main__":
    unittest.main()
