import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import editor


class NumeriAnimati(unittest.TestCase):
    """Issue #250: la cifra detta nei sottotitoli conta da 0 al valore."""

    def test_formati(self):
        self.assertEqual(editor.numero_contato("13,800", 0.5), "6,900")
        self.assertEqual(editor.numero_contato("13.800", 1), "13.800")  # migliaia all'italiana
        self.assertEqual(editor.numero_contato("93%", 0), "0%")
        self.assertEqual(editor.numero_contato("300.000KM", 0.5), "150.000KM")
        self.assertEqual(editor.numero_contato("12,5", 0.5), "6,2")  # decimale con la virgola

    def test_niente_anni_e_piccoli(self):
        for w in ("1969", "7", "PLUTO", "4.6"):
            self.assertIsNone(editor.numero_contato(w, 0.5), w)

    def test_righe_ass(self):
        g = [(0.0, 0.4, "a"), (0.4, 1.4, "330"), (1.4, 1.8, "million")]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.ass")
            editor.scrivi_ass(p, [g], "", 2.0, "")
            cap = [r for r in open(p, encoding="utf-8").read().splitlines() if ",Cap," in r]
        self.assertIn(" 0 MILLION", cap[0])  # prima di dirla la cifra e' a zero
        self.assertTrue(any("&}330{" in r for r in cap[-2:]))  # arriva al valore vero
        self.assertGreater(len(cap), 6)  # i passi del conteggio

    def test_spento(self):
        g = [(0.0, 0.4, "a"), (0.4, 1.4, "330")]
        vecchio, editor.CONTA_NUMERI = editor.CONTA_NUMERI, False
        try:
            self.assertEqual(editor.righe_conta(0.4, 1.4, g, 1, "&H0000D4FF", str), [])
            self.assertEqual(editor.prima_di_dirla("330", True), "330")
        finally:
            editor.CONTA_NUMERI = vecchio


if __name__ == "__main__":
    unittest.main()
