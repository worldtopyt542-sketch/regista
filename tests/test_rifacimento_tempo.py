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


if __name__ == "__main__":
    unittest.main()
