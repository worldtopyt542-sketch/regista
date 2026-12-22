import datetime as dt, json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica, caroselli as c  # noqa: E402

CFG = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json")))["pubblica"]


def post(lingua, quando, **k):
    return dict(lingua=lingua, quando=quando.astimezone(dt.timezone.utc).isoformat(), **k)


class TestRitmoInstagram(unittest.TestCase):
    def conta(self, lingua, giorno):
        """Quanti orari configurati di quel giorno vanno anche su Instagram."""
        from zoneinfo import ZoneInfo
        o = CFG["orari"][lingua]
        tz = ZoneInfo(o["tz"])
        ore = pubblica.ore_del_giorno(o, giorno, None)
        return sum("instagram" in pubblica.servizi_post(post(lingua, dt.datetime(giorno.year, giorno.month, giorno.day,
                   *map(int, hm.split(":")), tzinfo=tz)), CFG) for hm in ore)

    def test_fasi_del_test(self):
        self.assertEqual(self.conta("it", dt.date(2026, 12, 23)), 4)  # settimana a 4
        self.assertEqual(self.conta("en", dt.date(2026, 12, 23)), 4)
        self.assertEqual(self.conta("it", dt.date(2026, 12, 31)), 2)  # settimana a 2
        self.assertEqual(self.conta("es", dt.date(2026, 12, 31)), 2)
        self.assertEqual(self.conta("it", dt.date(2027, 1, 7)), 3)    # dopo: IT 3, ES 2, EN 2
        self.assertEqual(self.conta("es", dt.date(2027, 1, 7)), 2)
        self.assertEqual(self.conta("en", dt.date(2027, 1, 7)), 2)
        self.assertEqual(self.conta("it", dt.date(2026, 12, 27)), 3)  # domenica: tutti e 3 gli orari

    def test_prima_del_ritmo_e_solo(self):
        t = dt.datetime(2026, 12, 22, 7, 45, tzinfo=dt.timezone.utc)
        self.assertIn("instagram", pubblica.servizi_post(post("it", t), CFG))  # non ancora cominciato
        t = dt.datetime(2026, 12, 31, 8, 0, tzinfo=dt.timezone.utc)
        self.assertNotIn("instagram", pubblica.servizi_post(post("it", t), CFG))
        self.assertEqual(pubblica.servizi_post(post("it", t, solo=["instagram"]), CFG), ["instagram"])  # recupero
        self.assertIn("instagram", pubblica.servizi_post(post("hi", t), CFG))  # lingua non elencata

    def test_caroselli_instagram_solo_nei_suoi_giorni(self):
        car = {"id": "a", "creato": "2026-12-20T00:00:00", "titolo": "T", "crediti": [],
               "lingue": {"en": {"titolo": "T", "descrizione": "d", "hashtags": [], "instagram": ["u1"], "tiktok": ["u2"]}}}
        cfg = {"caroselli": {"ora_utc": 0, "auto": False, "piattaforme": ["instagram", "tiktok"],
                             "giorni": {"instagram": ["mar", "gio", "dom"]}}}
        st = {"caroselli": {"a": {"ok": True, "fatti": {}}, "b": {"ok": True, "fatti": {}}}}
        fatti = []
        with mock.patch.object(c, "carica_tutti", return_value={"a": car, "b": dict(car, id="b")}), \
             mock.patch("buffer.pubblica_carosello", side_effect=lambda u, t, x, srv, ch, **k: fatti.append(srv[0]) or [{"servizio": srv[0], "ok": True}]), \
             mock.patch("pubblica.canali_lingua", return_value=None), mock.patch("comune.lingua_ok", return_value=True):
            lun = dt.datetime(2026, 12, 28, 18, tzinfo=dt.timezone.utc)  # lunedi' a New York
            c.giro(st, {"orari": {"en": {"tz": "America/New_York"}}}, lun, cfg)
            self.assertEqual(fatti, ["tiktok"])
            mar = lun + dt.timedelta(days=1)
            c.giro(st, {"orari": {"en": {"tz": "America/New_York"}}}, mar, cfg)
            self.assertEqual(fatti, ["tiktok", "instagram", "tiktok"])  # IG del piu' vecchio (a), TikTok del nuovo (b)
        self.assertIn("en|instagram", st["caroselli"]["a"]["fatti"])
        self.assertNotIn("en|instagram", st["caroselli"]["b"]["fatti"])


if __name__ == "__main__":
    unittest.main()
