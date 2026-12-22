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


class GraficaLinka2(unittest.TestCase):
    """Issue #212/#217: fade-in dei sottotitoli, ombra morbida, dissolvenza fra le clip senza spostare la voce."""

    def test_fade_solo_sul_primo_frame_del_gruppo(self):
        self.assertIn(f"\\fad({editor.CAP_ENTRA_MS},0)", editor.testo_entra(True))
        self.assertNotIn("\\fad", editor.testo_entra(False))
        self.assertIn(f"\\blur{editor.CAP_SFUMA}", editor.testo_entra(False))

    def test_sottotitoli_nel_file_ass(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.ass")
            gruppi = [[(0.0, 0.4, "uno"), (0.4, 0.8, "due")], [(0.8, 1.2, "tre")]]
            editor.scrivi_ass(p, gruppi, "", 2.0, "")
            cap = [r for r in open(p, encoding="utf-8") if ",Cap," in r]
        self.assertEqual(len(cap), 3)
        self.assertEqual(sum("\\fad(" in r for r in cap), 2)  # un fade per gruppo

    def test_dissolvenza_allineata_alla_voce(self):
        f = editor.filtro_dissolvi([3.0, 2.5, 4.0], 0.3)
        self.assertIn("xfade=transition=fade:duration=0.3:offset=3.000", f)
        self.assertIn("offset=5.500[v]", f)
        self.assertEqual(f.count("tpad=stop_mode=clone:stop_duration=0.3"), 3)

    def test_config(self):
        import json
        cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json"), encoding="utf-8"))
        self.assertGreater(cfg["fatti"]["dissolvenza"], 0)

    def test_scritte_dopo_la_dissolvenza(self):
        righe = ["Dialogue: 0,0:00:00.00,0:00:00.20,Cap,,0,0,0,,UNO",
                 "Dialogue: 0,0:00:00.10,0:00:01.00,Cap,,0,0,0,,DUE",
                 "Dialogue: 0,0:00:00.00,0:00:04.00,Rank,,0,0,330,,#2",
                 "Dialogue: 0,0:00:00.00,0:00:04.00,Testa,,0,0,0,,TITOLO"]
        out = editor.dopo_dissolvenza(righe, 0.3)
        self.assertEqual(len(out), 3)  # "UNO" finiva prima: sparisce
        self.assertTrue(out[0].startswith("Dialogue: 0,0:00:00.30,0:00:01.00,Cap"))
        self.assertIn("0:00:00.30,0:00:04.00,Rank", out[1])
        self.assertIn("0:00:00.00,0:00:04.00,Testa", out[2])  # la testata resta ferma
