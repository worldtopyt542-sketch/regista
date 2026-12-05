import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import editor, fatti, fonti


class FeedbackFormat(unittest.TestCase):
    def test_classifica_top5(self):
        et = ["", "#5 MERCURY", "#4 MARS", "#3 SATURN", "#2 NEPTUNE", "#1 JUPITER", ""]
        self.assertEqual(fatti.classifica_top5(et)[0], ("#5", "MERCURY"))
        self.assertIsNone(fatti.classifica_top5(["", "", "", "", "", "", ""]))  # formato storia

    def test_fonti_in_descrizione(self):
        d = fatti.con_fonti("Wow.", ["https://www.nasa.gov/a", "https://esa.int/b", "https://www.nasa.gov/c", ""], "it")
        self.assertTrue(d.endswith("Fonti: nasa.gov, esa.int"))

    def test_numeri_da_rifare(self):
        self.assertEqual([v["n"] for v in fatti.prossime({}, 1, numero="39-41, 3")], [39, 40, 41, 3])
        self.assertEqual([v["n"] for v in fatti.prossime({}, 1, numero="12")], [12])

    def test_fonti_ruotano(self):
        prime = {fonti.ordine_fonti("nasa", n)[0] for n in range(4)}
        self.assertEqual(prime, {"nasa", "esa", "svs", "nasafoto"})
        self.assertEqual(sorted(fonti.ordine_fonti("stock", 1)), sorted(fonti.ordine_fonti("nasa", 2)))

    def test_doppione(self):
        import numpy as np
        a = np.zeros(576, np.float32)
        self.assertTrue(fonti.doppione(a + 3, [a]))
        self.assertFalse(fonti.doppione(a + 80, [a]))
        self.assertFalse(fonti.doppione(None, [a]))

    def test_classifica_laterale(self):
        cl = [("#5", "A"), ("#4", "B"), ("#3", "C"), ("#2", "D"), ("#1", "E")]
        gancio = "\n".join(editor.righe_classifica(cl, -2, 3, "&H00FFFFFF"))
        self.assertNotIn("???", gancio)
        self.assertNotIn(" A", gancio)
        meta = "\n".join(editor.righe_classifica(cl, 2, 3, "&H00FFFFFF"))
        self.assertIn("#4 B", meta)
        self.assertIn("}#1", meta)
        self.assertNotIn("E", meta.split("}#1")[1])
        self.assertNotIn("???", "\n".join(editor.righe_classifica(cl, -1, 3, "&H00FFFFFF")))


if __name__ == "__main__":
    unittest.main()
