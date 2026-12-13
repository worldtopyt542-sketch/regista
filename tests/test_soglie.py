import datetime as dt, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import statistiche


class TestSoglie(unittest.TestCase):
    def test_conta_views_per_lingua_social_e_finestra(self):
        adesso = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        giorno = lambda g: (adesso - dt.timedelta(days=g)).isoformat()
        stat = {"post": {
            "a": {"lingua": "en", "data": giorno(2), "metriche": {"tiktok": {"views": 30000}, "youtube": {"views": 500}}},
            "b": {"lingua": "en", "data": giorno(20), "metriche": {"tiktok": {"views": 20000}}},
            "c": {"lingua": "en", "data": giorno(40), "metriche": {"tiktok": {"views": 99999}, "youtube": {"views": 1000}}},
            "d": {"lingua": "it", "data": giorno(1), "metriche": {"instagram": {"views": 1200}}},
        }, "canali_yt": {"en": {"nome": "X", "iscritti": 250, "views": 1, "video": 1}}}
        self.assertEqual(statistiche.views_social(stat, "en", "tiktok", 30, adesso), 50000)
        self.assertEqual(statistiche.views_social(stat, "en", "youtube", 90, adesso), 1500)
        t = statistiche.soglie(stat, adesso=adesso)
        self.assertIn("EN", t)
        self.assertIn("IT", t)
        self.assertIn("50.000 / 100.000", t)
        self.assertIn("iscritti 250 / 500", t)
        self.assertIn("1.200 views in 30 gg", t)

    def test_config_sovrascrive(self):
        adesso = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        stat = {"post": {"a": {"lingua": "es", "data": adesso.isoformat(), "metriche": {"tiktok": {"views": 10}}}}}
        self.assertIn("10 / 50 views", statistiche.soglie(stat, {"tiktok": {"views_30": 50}}, adesso))

    def test_canale_muto(self):
        adesso = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        stat = {"post": {str(i): {"lingua": "it", "data": adesso.isoformat(), "metriche": {"tiktok": {"views": 0}}}
                         for i in range(4)}}
        self.assertIn("TikTok IT: 4 post in 7 giorni e 0 views", statistiche.soglie(stat, adesso=adesso))

    def test_vuoto(self):
        self.assertIn("nessun post", statistiche.soglie({"post": {}}))


if __name__ == "__main__":
    unittest.main()
