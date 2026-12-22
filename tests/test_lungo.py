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

    def test_voce_nella_lingua_sbagliata(self):
        en = "Measuring over 122 feet long, it is the ship that would fly from the ground to space and back"
        self.assertFalse(lungo.voce_giusta([("it", .9, "è il razzo più potente della storia"), ("en", .95, en)], "it"))
        self.assertFalse(lungo.voce_giusta([("it", .5, en)], "it"))  # voce italiana che legge inglese
        self.assertTrue(lungo.voce_giusta([("it", .98, "è il razzo più potente della storia e non è il solo")], "it"))
        self.assertTrue(lungo.voce_giusta([("ur", .7, "یہ")], "hi"))
        self.assertFalse(lungo.voce_giusta([("en", .9, en)], "hi"))

    def test_ascolta_passa_l_audio_a_whisper(self):
        import subprocess, tempfile, types
        f = os.path.join(tempfile.mkdtemp(), "v.mp4")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=30", f], check=True)
        lunghezze, vero = [], lungo._WHISPER

        class Finto:
            def transcribe(self, audio, **_):
                lunghezze.append(len(audio))
                return [types.SimpleNamespace(text="ciao")], types.SimpleNamespace(language="it", language_probability=.9)
        lungo._WHISPER = Finto()
        try:
            self.assertEqual(lungo.ascolta(f), [("it", .9, "ciao")] * 2)
        finally:
            lungo._WHISPER = vero
        self.assertTrue(all(n > 16000 * 5 for n in lunghezze))

    def test_capitolo_scartato_si_riempie_e_cambia_categoria(self):
        voci = [{"n": i, "categoria": "A" if i < 7 else "B", "formato": "storia"} for i in range(1, 13)]
        visti, vero = [], lungo.prepara

        def finto(lingua, numeri, *_):
            visti.extend(numeri)
            return [{"n": n} for n in numeri if n not in (1, 2)], [n for n in numeri if n in (1, 2)]
        lungo.prepara = finto
        try:
            cat, cap = lungo.scegli_capitoli("it", voci, set(range(1, 13)), [], None, [], {}, "")
            self.assertEqual((cat, [c["n"] for c in cap]), ("B", list(range(7, 13))))
            self.assertEqual(len(visti), len(set(visti)))
            cat, cap = lungo.scegli_capitoli("it", voci, {1, 2, 3, 4, 5}, [], None, [], {}, "")
            self.assertEqual((cat, cap), (None, []))
        finally:
            lungo.prepara = vero

    def test_descrizione_entro_il_limite_con_tutti_i_cc_by(self):
        cc = [f"- ESA/Hubble (heic{i:04d}a), CC BY 4.0, modified: https://esahubble.org/videos/heic{i:04d}a/" for i in range(22)]
        altri = [f"- NASA, {'Titolo lungo ' * 6}{i}: https://images.nasa.gov/details/{i}" for i in range(60)]
        altri += [f"- Video by autore{i} on Pixabay: https://pixabay.com/videos/id-{i}/" for i in range(20)]
        for l in ("en", "it", "es", "hi"):
            d = lungo.descrizione(l, "Titolo", ["0:00 Intro"], ["🎥 Footage:"] + altri + cc, "Mixed")
            self.assertLessEqual(len(d.encode()), 5000)
            for r in cc + ["autore19", "images.nasa.gov"]:
                self.assertIn(r, d)
        self.assertNotIn("Footage", lungo.descrizione("it", "T", [], ["🎥 Footage:", "- NASA, x: y"], "Rockets"))

    def test_titoli_senza_emoji(self):
        self.assertEqual(lungo.pulisci_titolo("Vulcani: 58 km 🌋"), "Vulcani: 58 km")
        self.assertEqual(lungo.pulisci_titolo("ब्लैक होल की फोटो"), "ब्लैक होल की फोटो")

    def test_soggetto_della_miniatura(self):
        self.assertEqual(lungo.soggetto(["Saturn V by the Numbers"], "Rockets"), "earth")
        self.assertIsNone(lungo.soggetto(["Saturn V by the Numbers"]))
        self.assertEqual(lungo.soggetto(["5 Biggest Black Holes", "Falling Into a Black Hole", "Mars facts"]), "black hole")


if __name__ == "__main__":
    unittest.main()
