"""Canale Hindi (Fra 12/12, canale di punta): lingua attiva, font devanagari, hashtag, priorita' dei video."""
import datetime as dt, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ammiraglia, comune, editor, testi_post


class TestHindi(unittest.TestCase):
    def setUp(self):
        self.cfg = comune.carica(comune.CONFIG, {})

    def test_lingua_attiva_con_voce_e_font(self):
        hi = comune.lingue(self.cfg)["hi"]
        self.assertTrue(hi["voce"].startswith("hi-IN-"))
        self.assertEqual(comune.font_lingua("hi", self.cfg), "Mukta ExtraBold")
        self.assertTrue(os.path.exists(comune.file_font(comune.font_lingua("hi", self.cfg))))
        self.assertEqual(comune.font_lingua("en", self.cfg), "Inter Display Black")
        self.assertIn(self.cfg["brand"]["colori_lingua"]["hi"], editor.PALETTE)

    def test_font_devanagari_disegna_hindi(self):
        from PIL import ImageFont
        f = ImageFont.truetype(comune.file_font("Mukta ExtraBold"), 60)
        self.assertGreater(f.getlength("ब्लैक होल"), 100)
        self.assertGreater(f.getlength("NASA 5"), 50)  # numeri e sigle latine nello stesso font

    def test_hashtag_alternati_e_marchio(self):
        tags = comune.hashtag({"hashtags": ["#space", "#universe", "#blackhole", "#nasa", "#stars", "#cosmos"]},
                              self.cfg, "hi")
        self.assertLessEqual(len(tags), 8)
        self.assertEqual(tags[:2], ["#space", "#hindifacts"])
        for f in self.cfg["brand"]["hashtag_fissi"]:
            self.assertIn(f, tags)
        # le altre lingue non cambiano
        self.assertEqual(comune.hashtag({"hashtags": ["#space"]}, self.cfg, "it"),
                         ["#space"] + self.cfg["brand"]["hashtag_fissi"])

    def test_testi_post_hindi(self):
        self.assertEqual(testi_post.emoji("सूरज का सबसे गर्म हिस्सा"), "☀️")
        self.assertEqual(testi_post.emoji("ब्लैक होल के अंदर"), "🕳️")
        self.assertIn("कमेंट", testi_post.domanda("hi"))

    def test_scelta_prima_le_classifiche_estreme(self):
        voci = [{"n": 3, "titolo": "Earth at Night Seen From Space", "formato": "storia"},
                {"n": 6, "titolo": "5 Most Beautiful Nebulae", "formato": "top5"},
                {"n": 10, "titolo": "5 Hottest Places in the Universe", "formato": "top5"},
                {"n": 12, "titolo": "5 Loudest Events in the Universe", "formato": "top5"}]
        s = ammiraglia.scelta({}, 3, self.cfg, stat={}, voci=voci)
        self.assertEqual([v["n"] for v in s], [10, 12, 6])
        fatte = {"fatte_lingua": {"hi": [10]}}
        self.assertEqual(ammiraglia.scelta(fatte, 1, self.cfg, stat={}, voci=voci)[0]["n"], 12)

    def test_scelta_le_views_vere_vincono(self):
        voci = [{"n": 3, "titolo": "Earth at Night", "formato": "storia"},
                {"n": 10, "titolo": "5 Hottest Places", "formato": "top5"},
                {"n": 12, "titolo": "5 Loudest Events", "formato": "top5"}]
        stat = {"post": {"a": {"scaletta": 3, "views": 9000}, "b": {"scaletta": 12, "views": 40}}}
        self.assertEqual([v["n"] for v in ammiraglia.scelta({}, 3, self.cfg, stat=stat, voci=voci)], [3, 12, 10])

    def test_prima_i_video_gia_pubblicati(self):
        voci = [{"n": 3, "titolo": "Earth at Night", "formato": "storia"},
                {"n": 10, "titolo": "5 Hottest Places", "formato": "top5"}]
        stat = {"post": {"a": {"scaletta": 3}}}  # uscito, views non ancora lette
        self.assertEqual([v["n"] for v in ammiraglia.scelta({}, 2, self.cfg, stat=stat, voci=voci)], [3, 10])

    def test_lingua_di_punta_per_prima(self):
        self.assertEqual(ammiraglia.ordina_lingue(["en", "it", "es", "hi"], self.cfg), ["hi", "en", "it", "es"])

    def test_slot_mai_prima_del_canale_di_punta(self):
        import pubblica
        dopo = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=30)
        t, _ = pubblica.prossimo_slot("en", set(), {"orari": self.cfg["pubblica"]["orari"]}, dopo=dopo)
        self.assertGreaterEqual(t, dopo)
        t, _ = pubblica.prossimo_slot("hi", set(), {"orari": self.cfg["pubblica"]["orari"]})
        self.assertEqual(str(t.tzinfo), "Asia/Kolkata")


class TestQualita(unittest.TestCase):
    def test_video_corto_sotto_i_20_mb_di_telegram(self):
        for d in (20, 35, 45, 52, 60):
            self.assertLess((editor.banda(d) + 0.2) * d / 8, 19.5, d)  # + audio
        self.assertLess((editor.banda(100) + 0.2) * 100 / 8, 50)  # versione lunga: limite di caricamento

    def test_classifica_taglia_a_fine_parola(self):
        righe = editor.righe_classifica([("#5", "पृथ्वी के चक्रवात और तूफ़ान")], 0, 3, "&H00FFFFFF")
        self.assertIn("पृथ्वी के\u2026", righe[0])

    def test_video_dalla_release_se_telegram_non_lo_da(self):
        import pubblica
        from unittest import mock
        g = {"versioni": {"hi": {"copertina": "2026-12-12_n004_hi.jpg"}}}
        risposta = mock.MagicMock(); risposta.__enter__.return_value = risposta
        risposta.iter_content.return_value = [b"x" * 2000]
        with mock.patch.object(pubblica, "scarica_da_tg", side_effect=RuntimeError("file is too big")), \
             mock.patch.object(pubblica, "nomi_anteprime", return_value=[]), \
             mock.patch.object(pubblica.requests, "get", return_value=risposta) as get:
            out = pubblica.scarica_video("t", "id", g, "hi", tiktok=True)
        self.assertTrue(get.call_args[0][0].endswith("/anteprime/2026-12-12_n004_hi_tiktok.mp4"))
        self.assertTrue(os.path.getsize(out) > 1000)


if __name__ == "__main__":
    unittest.main()
