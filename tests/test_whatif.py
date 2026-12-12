"""Format What If (Fra 12/12): scenari ipotetici con fisica vera, 60-90 s su tutti i social, timbro nel gancio."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune, editor, fatti


class TestWhatIf(unittest.TestCase):
    def test_scaletta_e_consegna(self):
        voci = [v for v in comune.carica(fatti.SCALETTA, {})["video"] if v.get("formato") == "whatif"]
        self.assertGreaterEqual(len(voci), 10)
        for v in voci:
            self.assertEqual(len(v["voci"]), 5)
            self.assertTrue(v["titolo"].startswith("What If"))
        t = fatti.tema_scaletta(voci[0])
        self.assertIn("FORMAT WHAT IF", t)
        self.assertIn("REAL footage", t)

    def test_timbro_in_ogni_lingua_dentro_lo_schermo(self):
        for cod in ("en", "it", "es", "hi"):
            self.assertIn(cod, fatti.WHAT_IF)
        path = "/tmp/_whatif.ass"
        editor.scrivi_ass(path, [], "", 3.0, "", lingua="hi", timbro=fatti.WHAT_IF["hi"])
        riga = [r for r in open(path, encoding="utf-8") if "Timbro,," in r][0]
        self.assertIn("\\fs", riga)
        self.assertIn("क्या हो अगर?", riga)


if __name__ == "__main__":
    unittest.main()
