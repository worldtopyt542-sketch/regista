import os, re, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import editor


class GraficaLinka(unittest.TestCase):
    """Issue #182/#183: zoom lento morbido, stelle in parallasse all'inizio, riquadro fonte che sfuma."""

    def test_fonte_sfuma_dopo_2_5_s(self):
        righe = editor.righe_fonte("SOURCE: NASA", 6.0, "&H0000D4FF")
        self.assertEqual(len(righe), 2)
        for r in righe:
            self.assertIn("0:00:02.80", r)
            self.assertIn("\\fad(120,300)", r)
        self.assertIn(f"\\pos({editor.FONTE_X},", righe[0])

    def test_fonte_segmento_corto_senza_sfumatura(self):
        righe = editor.righe_fonte("SOURCE: NASA", 2.0, "&H0000D4FF")
        self.assertNotIn("\\fad", righe[0])

    def test_particelle_nella_zona_sicura_e_nei_primi_3_s(self):
        righe = editor.righe_particelle(8.0)
        self.assertEqual(len(righe), editor.PARTICELLE_N)
        for r in righe:
            self.assertIn(f"\\clip(0,{editor.SICURA_SU},{editor.SICURA_DX},{editor.SICURA_GIU})", r)
            self.assertIn(",0:00:03.00,", r)

    def test_zoom_15_in_4_s(self):
        z = editor.zoom_espr()
        self.assertIn("0.15", z)
        self.assertIn("min(t/4.0,1)", z)
        f = lambda t: 1 + 0.15 * (3 * min(t / 4, 1) ** 2 - 2 * min(t / 4, 1) ** 3)
        self.assertAlmostEqual(f(0), 1.0)
        self.assertAlmostEqual(f(4), 1.15)
        self.assertAlmostEqual(f(9), 1.15)


if __name__ == "__main__":
    unittest.main()
