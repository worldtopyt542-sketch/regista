import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import fatti  # noqa: E402


class TestRifacimentoTempo(unittest.TestCase):
    def test_rimasti_solo_numeri_nuovi_non_iniziati(self):
        scaletta = [{"n": 13}, {"n": 14}, {"n": 15}]
        lavori = [("rif", {}), ("new", 0), ("new", 1), ("new", 2)]
        self.assertEqual(fatti.rimasti(lavori, scaletta, 2), [14, 15])
        self.assertEqual(fatti.rimasti(lavori, scaletta, 0), [13, 14, 15])
        self.assertEqual(fatti.rimasti(lavori, scaletta, 4), [])

    def test_senza_scaletta_niente(self):
        self.assertEqual(fatti.rimasti([("new", 0)], [], 0), [])

    def test_quota_finita(self):
        e = RuntimeError("Sceneggiatore: nessun modello ha funzionato. a: HTTP 429 | b: HTTP 404 | c: HTTP 429")
        self.assertTrue(fatti.quota_finita(e))
        e = RuntimeError("Sceneggiatore: nessun modello ha funzionato. a: HTTP 429 | b: 96 parole (obiettivo 70-85)")
        self.assertFalse(fatti.quota_finita(e))
        self.assertFalse(fatti.quota_finita(RuntimeError("altro")))

    def test_minuti_al_reset(self):
        import datetime
        # 07:21 UTC = 23:21 a Los Angeles (dicembre, UTC-8): reset alle 00:05 PT = 44 min
        t = datetime.datetime(2026, 12, 12, 7, 21, tzinfo=datetime.timezone.utc)
        self.assertAlmostEqual(fatti.minuti_al_reset(t), 44, delta=1)


if __name__ == "__main__":
    unittest.main()
