import math
import unittest
from datetime import date

from sse import core


def S(t, days_ago, as_of=date(2026, 12, 1)):
    from datetime import timedelta
    return core.Signal("A1", t, as_of - timedelta(days=days_ago))


class TestCore(unittest.TestCase):
    def test_decay_halves_each_half_life(self):
        self.assertAlmostEqual(core.decay(30, 30), 0.5)
        self.assertAlmostEqual(core.decay(60, 30), 0.25)

    def test_stale_and_future_signals_ignored(self):
        as_of = date(2026, 12, 1)
        live = core.live_signals([S("hiring_compliance_ops", 200), S("hiring_compliance_ops", -3), S("hiring_compliance_ops", 5)], as_of)
        self.assertEqual(len(live), 1)

    def test_repeat_signals_are_damped(self):
        f, _ = core.features([S("hiring_compliance_ops", 0), S("hiring_compliance_ops", 0)], date(2026, 12, 1))
        self.assertAlmostEqual(f["hiring_compliance_ops"], 1.5)

    def test_smoothing_stops_tiny_samples_claiming_huge_lift(self):
        rows = [({}, 0)] * 950 + [({}, 1)] * 50 + [({"rare": 1.0}, 1)] * 2
        base, w = core.learn_weights_reply_rate(rows)
        self.assertLess(w["rare"].lift, 3)        # raw rate would be 100% = 20x
        self.assertTrue(w["rare"].low_sample)

    def test_logistic_splits_credit_between_overlapping_signals(self):
        # 'noise' always rides along with 'real'; only 'real' moves replies
        import random
        rng = random.Random(1)
        rows = []
        for _ in range(8000):
            real = rng.random() < 0.25
            noise = real or rng.random() < 0.25          # noise shows up whenever real does
            f = {k: 1.0 for k, on in (("real", real), ("noise", noise)) if on}
            rows.append((f, int(rng.random() < (0.12 if real else 0.04))))
        _, w = core.learn_weights_logistic(rows)
        self.assertGreater(w["real"].weight, 0.8)
        self.assertLess(abs(w["noise"].weight), 0.3)

    def test_auc(self):
        self.assertAlmostEqual(core.auc([3, 2, 1, 0], [1, 1, 0, 0]), 1.0)
        self.assertAlmostEqual(core.auc([1, 1], [1, 0]), 0.5)

    def test_icp_gate(self):
        accts = [{"account_id": "A1", "company": "x"}, {"account_id": "A2", "company": "y"}]
        rows = core.score_all(accts, {}, {}, 0.05, date(2026, 12, 1), fit={"A1": 80, "A2": 30}, min_fit=60)
        self.assertEqual([r["account_id"] for r in rows], ["A1"])


if __name__ == "__main__":
    unittest.main()
