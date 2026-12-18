import datetime as dt, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analista, diretto, tiktok_diretto  # noqa: E402

T0 = dt.datetime(2026, 12, 1, 18, 0, tzinfo=dt.timezone.utc)


class TestAnalista(unittest.TestCase):
    def setUp(self):
        diretto.STATO, diretto.PREFISSO = {}, ""

    def test_curva_fissa_solo_letture_vicine(self):
        v = {"pubblicato": T0.isoformat()}
        analista.punto(v, {"views": 50}, T0 + dt.timedelta(hours=1, minutes=20))
        self.assertEqual(v["serie"]["1h"]["views"], 50)
        analista.punto(v, {"views": 900}, T0 + dt.timedelta(hours=30))  # 6h saltato: lettura troppo lontana
        self.assertNotIn("6h", v["serie"])
        self.assertEqual(v["serie"]["24h"]["views"], 900)
        analista.punto(v, {"views": 2000}, T0 + dt.timedelta(hours=31))
        self.assertEqual(v["serie"]["24h"]["views"], 900)  # la prima lettura resta
        self.assertEqual(v["ultimo"]["views"], 2000)

    def test_orari_dal_migliore_con_minimo(self):
        c = {"video": {}}
        for i, (ora, views) in enumerate([(17, 100), (17, 120), (17, 90), (11, 900), (11, 800), (11, 1000), (6, 5000)]):
            c["video"][str(i)] = {"pubblicato": T0.replace(hour=ora).isoformat(), "serie": {"24h": {"views": views}}}
        o = analista.orari(c, "Europe/Rome")
        self.assertEqual([h for h, _, _ in o], ["12", "18"])  # le 7:00 hanno un video solo: non conta
        self.assertEqual(o[0][1], 900)

    def test_partenza_e_views_giorni(self):
        c = {"giorni": {}, "video": {str(i): {"pubblicato": T0.isoformat(), "ultimo": {"views": 10},
                                              "serie": {"24h": {"views": 50}, "7g": {"views": 100}}} for i in range(3)}}
        self.assertEqual(analista.partenza(c), 0.5)
        self.assertEqual(analista.views_giorni(c, 7, T0 + dt.timedelta(days=1)), 30)
        c["giorni"] = {"2026-12-01": {"views": 7}, "2026-11-01": {"views": 99}}
        self.assertEqual(analista.views_giorni(c, 7, T0 + dt.timedelta(days=1)), 7)

    def test_token_del_pubblicatore_in_sola_lettura(self):
        stat, pub = {}, {"token_diretti": {"tt_it": {"refresh": "r"}}}
        self.assertFalse(analista.prepara_token(stat, pub, "tiktok", {"diretto": ["tiktok"]}))
        diretto.salva_token("tt_it", {"refresh": "cambiato"})
        self.assertEqual(pub["token_diretti"]["tt_it"]["refresh"], "r")  # copia: lo stato del Pubblicatore non cambia
        self.assertTrue(analista.prepara_token(stat, pub, "tiktok", {"diretto": []}))
        diretto.salva_token("tt_it", {"refresh": "nostro"})
        self.assertEqual(stat["_token_diretti"]["tt_it"]["refresh"], "nostro")

    def test_tiktok_accesso_salvato(self):
        adesso = dt.datetime.now(dt.timezone.utc)
        diretto.salva_token("tt_en", {"accesso": "a", "scade": (adesso + dt.timedelta(hours=5)).isoformat()})
        self.assertEqual(tiktok_diretto.accesso_salvato("en"), "a")
        diretto.salva_token("tt_en", {"accesso": "a", "scade": (adesso + dt.timedelta(minutes=5)).isoformat()})
        self.assertEqual(tiktok_diretto.accesso_salvato("en"), "")

    def test_youtube_pubblico_e_riassunto(self):
        risposte = {
            "channels": {"items": [{"statistics": {"subscriberCount": "14", "viewCount": "5000", "videoCount": "2"},
                                    "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]},
            "playlistItems": {"items": [{"contentDetails": {"videoId": "aaaaaaaaaaa"}}]},
            "videos": {"items": [{"id": "aaaaaaaaaaa", "snippet": {"publishedAt": "2026-12-01T18:00:00Z", "title": "Saturno"},
                                  "statistics": {"viewCount": "1200", "likeCount": "30"}, "contentDetails": {"duration": "PT35S"}}]}}
        stat = {"post": {}}
        cfg = {"analista": {"youtube": {"it": "UCabc"}}, "lingue": ["it"],
               "pubblica": {"orari": {"it": {"tz": "Europe/Rome"}}}}
        with mock.patch.object(analista, "yt_get", side_effect=lambda p, **k: risposte[p]), \
                mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "k"}, clear=False), \
                mock.patch.object(analista.comune, "lingue", return_value=["it"]):
            esiti = analista.aggiorna(stat, {}, cfg, T0 + dt.timedelta(hours=24, minutes=30))
        self.assertEqual(esiti["it youtube"], "1 video")
        c = stat["canali"]["it"]["youtube"]
        self.assertEqual(c["conto"]["iscritti"], 14)
        self.assertEqual(c["video"]["aaaaaaaaaaa"]["serie"]["24h"]["views"], 1200)
        self.assertEqual(stat["analisi"]["it"]["youtube"]["mediana_24h"], 1200)
        self.assertIn("IT youtube: 1.2k views, 14 follower", analista.riassunto(stat))


if __name__ == "__main__":
    unittest.main()
