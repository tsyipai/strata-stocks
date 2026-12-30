import json
import unittest

import numpy as np
import pandas as pd

from .build import FEATURES, money, score, valid_age
from .fetch import day


class TestSurprises(unittest.TestCase):
    def test_dollar_format(self):
        self.assertEqual(money("($0.58)"), -.58)
        self.assertTrue(np.isnan(money("N/A")))
        self.assertTrue(np.isnan(money("$1.5x")))

    def test_wrong_day_fails(self):
        with self.assertRaises(ValueError):
            day("2011-01-26", json.dumps({"data": {"asOf": "Thu, Jan 27, 2011"}}))

    def test_split_and_losses(self):
        def case(t, actual, forecast, pct):
            return dict(ticker=t, actual=actual, forecast=forecast, estimates=4,
                        pct=pct, fiscal="Dec/2024", surprise_asof="2025-01-29")

        x = pd.DataFrame([case("A", -.2, -.4, 50), case("B", -.1, -.2, 50),
                          case("C", .4, .4, "N/A"), case("D", .4, 0, "N/A"),
                          case("E", .4, .5, 20), case("F", 1, .5, 100),
                          case("F", 2, .5, 300)])
        y = score(x).set_index("ticker")
        self.assertEqual(y.index.tolist(), ["A", "B", "C"])
        self.assertTrue(y.loc["A", FEATURES].equals(y.loc["B", FEATURES]))
        self.assertEqual(y.loc["A", "surprise_sign"], 1)
        self.assertEqual(y.loc["C", "surprise_sign"], 0)

    def test_delay_and_expiration(self):
        x = pd.DataFrame(dict(start_date="2010-01-01", surprise_asof="2024-12-29",
                              ready="2025-01-02", available="2025-01-01",
                              date=["2025-01-01", "2025-01-02", "2025-03-31", "2025-04-01"]))
        self.assertEqual(valid_age(x).tolist(), [False, True, True, False])


if __name__ == "__main__":
    unittest.main()
