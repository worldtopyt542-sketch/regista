import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import carosello

V = {"en": {"file_id": "x"}}


class TestRifatti(unittest.TestCase):
    def test_la_versione_vecchia_non_si_propone(self):
        tutti = {"a1": {"titolo": "Old Moon", "versioni": V, "carosello": True},
                 "b2": {"titolo": "New Moon", "scaletta": 7, "versioni": V, "carosello": True},
                 "c3": {"titolo": "Mars", "versioni": V, "carosello": True}}
        storico = [{"titolo": "Old Moon", "scaletta": 7}]
        st = {"carosello": {"1": {"msg": None, "coda": ["a1"], "storia": [], "visti": ["a1"], "lingua": None,
                                  "mostrato": None}}}
        carosello.sincronizza(st, tutti, [1], storico=storico)
        self.assertEqual(st["carosello"]["1"]["coda"], ["b2", "c3"])
        carosello.sincronizza(st, tutti, [1], anche_vecchi=1, storico=storico)
        self.assertEqual(st["carosello"]["1"]["coda"], ["b2", "c3"])  # una volta sola, niente doppioni


if __name__ == "__main__":
    unittest.main()
