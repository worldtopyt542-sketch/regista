import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import lungo


class TestLungo(unittest.TestCase):
    def test_versione_piu_recente_e_lunga(self):
        a = [{"name": n, "url": n} for n in ["2026-12-01_n004_it.mp4", "2026-12-09_n004_it.mp4",
                                              "2026-12-09_n004_it_tiktok.mp4", "2026-12-09_n004_en.mp4",
                                              "2026-12-10_n005_m1_it.mp4", "2026-12-10_n005_it.mp4", "x.jpg"]]
        v = lungo.migliori_video(a, "it")
        self.assertEqual(v[4]["name"], "2026-12-09_n004_it_tiktok.mp4")
        self.assertEqual(v[5]["name"], "2026-12-10_n005_m1_it.mp4")
        self.assertNotIn(6, v)

    def test_categoria_con_piu_video_e_mai_usati(self):
        voci = [{"n": i, "categoria": "A" if i < 7 else "B", "formato": "storia"} for i in range(1, 15)]
        cat, nums = lungo.scegli_categoria(voci, set(range(1, 15)), [{"numeri": [1]}])
        self.assertEqual(cat, "B")
        self.assertEqual(nums, list(range(7, 15)))
        cat, nums = lungo.scegli_categoria(voci, set(range(1, 15)), [{"numeri": list(range(7, 15))}])
        self.assertEqual((cat, nums), ("A", [1, 2, 3, 4, 5, 6]))

    def test_gruppo_con_la_lingua(self):
        tutti = {"a": {"id": "2026-12-12_a", "scaletta": 7, "crediti": "x", "versioni": {"hi": {}}},
                 "b": {"id": "2026-12-09_b", "scaletta": 7, "crediti": "x", "versioni": {"en": {}, "it": {}}}}
        self.assertEqual(lungo.gruppo_di(7, tutti, "en")["id"], "2026-12-09_b")
        self.assertEqual(lungo.gruppo_di(7, tutti, "hi")["id"], "2026-12-12_a")

    def test_capitoli_youtube(self):
        r = lungo.capitoli(["a", "b", "c"], [80.5, 70, 65])
        self.assertEqual(r, ["0:00 Intro", "0:04 a", "1:24 b", "2:34 c"])

    def test_crediti_senza_doppioni(self):
        self.assertEqual(lungo.crediti_uniti(["🎥 Footage:\n- NASA", "🎥 Footage:\n- ESA/Webb (CC BY 4.0)"]),
                         ["🎥 Footage:", "- NASA", "- ESA/Webb (CC BY 4.0)"])

    def test_senza_chiave_titoli_invariati(self):
        os.environ.pop("GEMINI_API_KEY", None)
        self.assertEqual(lungo.traduci_titoli("it", ["Top 5 Biggest Storms"]), ["Top 5 Biggest Storms"])
        t, corto = lungo.titolo_video("it", "Planets", 10, ["a"])
        self.assertTrue(t and corto)

    def test_righe_senza_parole_spezzate(self):
        from PIL import Image, ImageDraw
        d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        righe, px = lungo._righe_che_entrano(d, "I PIANETI PIU' ESTREMI", 560, 176)
        self.assertEqual(" ".join(righe), "I PIANETI PIU' ESTREMI")
        self.assertNotIn("I", righe)  # mai una parola corta da sola in testa

    def test_miniatura_senza_fotogrammi_del_video(self):
        import tempfile
        from PIL import Image
        c = tempfile.mkdtemp()
        f = lungo.sfondo_pulito(["Saturno: 5 fatti", "Anelli di Saturno"], os.path.join(c, "f.png"))
        lungo.copertina("it", "Titolo", f, os.path.join(c, "m.jpg"), 1280, 720, corto="I pianeti piu' estremi")
        self.assertEqual(Image.open(os.path.join(c, "m.jpg")).size, (1280, 720))


if __name__ == "__main__":
    unittest.main()
