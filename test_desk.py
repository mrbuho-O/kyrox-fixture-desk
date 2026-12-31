import unittest
from desk import reconcile, export

summary = dict(ticker="tNVDA", name="Test Nvidia", reference_value=140.0)
info = dict(ticker="tNVDA", stock="Test Nvidia", reference_value=140.0)
missing = {"error": "Ticker NOQUOTE not found."}


class Tests(unittest.TestCase):
    def test_export(self):
        rows = reconcile(["tnvda", "NOQUOTE"], [summary], [info, missing])
        self.assertEqual(export(rows, "fixture").splitlines(), [
            "source,ticker,mock_reference", "KYROX_MOCK,tNVDA,140.0"])
        with self.assertRaises(ValueError):
            export(rows, "live")

    def test_zero_is_not_missing(self):
        rows = reconcile(["tNVDA"], [dict(summary, reference_value=0)], [dict(info, reference_value=0)])
        self.assertEqual(rows[0][2:], ["0", "Mock"])

    def test_mismatch(self):
        for changed in [dict(info, stock="Other"), dict(info, reference_value=150), missing]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                reconcile(["tNVDA"], [summary], [changed])

    def test_unavailable_is_not_missing(self):
        with self.assertRaises(ValueError):
            reconcile(["NOQUOTE"], [], [{"error": "Offline"}])

    def test_duplicate_catalogue(self):
        with self.assertRaises(ValueError):
            reconcile(["tnvda"], [summary, summary], [info])

    def test_bad_values(self):
        for amount in [-1, True, float("inf"), "100"]:
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                reconcile(["tNVDA"], [dict(summary, reference_value=amount)], [dict(info, reference_value=amount)])
