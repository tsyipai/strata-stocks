"""Offline checks against immutable simulation inputs. No files are written."""
import copy
import json
import unittest

if __package__:
    from . import campaign_audit as c
else:
    import campaign_audit as c


class CampaignChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads((c.RUN / "protocol.json").read_text())
        cls.years, cls.digest = c.snapshot(cls.protocol)
        cls.trials = c.completed(c.RUN, cls.protocol)
        cls.missing, cls.counts = c.outcomes(cls.years)
        cls.summary, cls.selected = c.assess(cls.years, cls.trials, cls.missing)

    def test_frozen_labels_and_valuation_conventions_are_distinct(self):
        self.assertEqual(self.counts, {"observed": 2455, "settled": 12, "unresolved": 16})
        self.assertEqual(sum(r["campaign_unresolved"] for r in self.missing.values()), 13)
        for key in ("FRC", "SBNY", "SIVB"):
            e = self.missing[2023, key]
            self.assertFalse(e["campaign_unresolved"])
            self.assertEqual(e["forecast_label"], "unresolved")
            self.assertEqual(e["recovered_low"], "")
            self.assertEqual(c.position(key, self.years[2]["tape"], e, "high"), (0., {}))

    def test_all_recorded_results_reconcile_and_unchanged_baskets_stay_unchanged(self):
        for trial, row in zip(self.trials, self.summary):
            self.assertAlmostEqual(row["original"], trial["summary"]["total"], places=10)
            self.assertAlmostEqual(row["original_50bps"], trial["output"]["sensitivity"]["stress"], places=10)
            if not row["carried_marks"]:
                for suffix in ("", "_50bps"):
                    for scenario in ("low", "high"):
                        self.assertAlmostEqual(row[scenario+suffix], row["original"+suffix], places=10)

    def test_prefix_and_tampered_trial(self):
        self.assertEqual(c.completed(c.RUN, self.protocol, 1), self.trials[:1])
        with self.assertRaises(ValueError):
            c.completed(c.RUN, self.protocol, 0)
        with self.assertRaises(ValueError):
            c.completed(c.RUN, self.protocol, 51)
        altered = copy.deepcopy(self.trials[0])
        altered["output"]["folds"][0]["picks"][0]["gross"] += .01
        with self.assertRaisesRegex(ValueError, "Gross return"):
            c.replay(self.years, altered, self.missing)

    def test_first_batch_and_actual_campaign_selections(self):
        first = c.completed(c.RUN, self.protocol, 10)
        _, picked = c.assess(self.years, first, self.missing)
        self.assertEqual(picked, [])
        for trial, key, direction in [(18, "MRO", -1), (20, "HES", 1), (25, "PBCT", -1)]:
            if trial > len(self.trials):
                continue
            self.assertIn((trial,key), [(s["trial"], s["ticker"]) for s in self.selected])
            row = self.summary[trial-1]
            self.assertGreater(row["delta_low_pp"]*direction, 0)
        # A calendar-specific quote correction must never change another vintage.
        self.assertNotIn((2021, "MRO"), self.missing)

    def test_cash_rights_and_predecessor_conversion(self):
        tape = self.years[1]["tape"]
        lo, hi = [c.position("ABMD", tape, self.missing[2022, "ABMD"], s)
                  for s in ("low", "high")]
        self.assertEqual(lo[1], {})
        self.assertEqual(hi[1], {})
        self.assertAlmostEqual(hi[0]-lo[0], 35/359.1700134277344)
        value, securities = c.position("PBCT", tape, self.missing[2022, "PBCT"], "low")
        self.assertEqual(list(securities), [tape["MTB"]["security"]])
        self.assertAlmostEqual(value-sum(securities.values()), .1825/17.81999969482422)
        self.assertAlmostEqual(value, (.118*164.66000366210938*127.3006362915039/141.59844970703125
                                       + .1825)/17.81999969482422)
        growth, shares = c.position("FBHS", tape, self.missing[2022, "FBHS"], "low")
        self.assertEqual(len(shares), 2)
        self.assertAlmostEqual(growth, sum(shares.values()))

    def test_replay_charges_both_legs_only_when_the_security_changes(self):
        def fake(ticker):
            return dict(path=[1,1], filled=True, security=ticker, successor=ticker,
                        unresolved=False, cashRatio=0, status="observed")
        years, folds = [], []
        for i,k in enumerate(("A","A","B")):
            info = dict(year=i, signal=i, entry=i, end=i+1)
            years.append(dict(info=info, tape={k:fake(k)}))
            pick = dict(security=k, ticker=k, weight=1, gross=0, status="observed", unresolved=False)
            folds.append(dict(**info,picks=[pick]))
        trial = dict(output=dict(folds=folds))
        total, rows = c.replay(years, trial, {}, "low")
        self.assertAlmostEqual(rows[0][1], 10000*.001/1.001)
        self.assertAlmostEqual(rows[1][1], 0)
        self.assertAlmostEqual(total+1, .999/(1.001**2))


if __name__ == "__main__":
    unittest.main()
