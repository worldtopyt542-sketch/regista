import os, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import fatti, fonti, carosello

V = {"en": {"file_id": "x"}}


class TestRifiniture(unittest.TestCase):
    def setUp(self):
        self.tutti = {"g1": {"id": "g1", "formato": "facts", "titolo": "Moon", "scaletta": 7, "versioni": V},
                      "g2": {"id": "g2", "formato": "facts", "titolo": "Mars", "scaletta": 8, "versioni": V}}
        self.fb = [{"gruppo": "g1", "chat": "1", "data": "d1", "voto": "su"},
                   {"gruppo": "g1", "chat": "1", "data": "d2", "testo": "Togli i frame neri"},
                   {"gruppo": "g2", "chat": "1", "data": "d3", "voto": "giu"},
                   {"gruppo": "g2", "chat": "1", "data": "d4", "testo": "Non mi piace"}]
        self.voci = [{"n": 7, "titolo": "Moon", "formato": "storia", "voci": ["a"], "gancio": "h"}]

    def test_solo_con_pollice_su_e_commento(self):
        r = fatti.rifiniture({}, self.tutti, self.fb, self.voci, storico=[])
        self.assertEqual([x["gid"] for x in r], ["g1"])
        self.assertEqual(r[0]["modifica"], 1)
        self.assertIn("Togli i frame neri", fatti.tema_rifinitura(r[0]))

    def test_una_volta_sola_poi_modifica_2(self):
        r = fatti.rifiniture({}, self.tutti, self.fb, self.voci, storico=[])[0]
        arch = {"feedback_rifiniti": r["chiavi_fb"]}
        self.assertEqual(fatti.rifiniture(arch, self.tutti, self.fb, self.voci, storico=[]), [])
        self.tutti["g3"] = {"id": "g3", "formato": "facts", "titolo": "Moon v2", "scaletta": 7, "modifica": 1,
                            "base": "g1", "correzioni": r["correzioni"], "versioni": V}
        fb = self.fb + [{"gruppo": "g3", "chat": "2", "data": "d5", "voto": "su"},
                        {"gruppo": "g3", "chat": "2", "data": "d6", "testo": "Musica piu' alta"}]
        r2 = fatti.rifiniture(arch, self.tutti, fb, self.voci, storico=[])
        self.assertEqual([(x["gid"], x["modifica"]) for x in r2], [("g3", 2)])
        self.assertEqual(r2[0]["correzioni"], ["Togli i frame neri", "Musica piu' alta"])
        self.assertIn("g1", carosello.sostituiti(self.tutti, []))  # la Modifica prende il posto dell'originale


class TestNeri(unittest.TestCase):
    def test_tratto_pulito(self):
        self.assertEqual(fonti.tratto_pulito([(0, 1.0), (6.0, 7.0)], 8.0), (1.0, 6.0))
        self.assertEqual(fonti.tratto_pulito([], 5.0), (0.0, 5.0))

    def test_togli_neri_su_clip_vera(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "c.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=320x240:d=1:r=25",
                        "-f", "lavfi", "-i", "testsrc=s=320x240:d=4:r=25", "-filter_complex",
                        "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p", p], check=True)
        self.assertTrue(fonti.togli_neri(p))
        import editor
        self.assertLess(editor.durata(p), 4.2)


if __name__ == "__main__":
    unittest.main()
