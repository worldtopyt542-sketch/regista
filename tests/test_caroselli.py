import datetime as dt, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import caroselli as c
from PIL import Image


class Caroselli(unittest.TestCase):
    def test_slide_per_social(self):
        with tempfile.TemporaryDirectory() as d:
            out = c.disegna(c.ESEMPIO, "en", {}, d, "t")
            self.assertEqual(set(out), {"instagram", "tiktok"})  # una versione per social, mai la stessa
            for social, ps in out.items():
                self.assertEqual(len(ps), len(c.ESEMPIO["slide"]) + 2)  # copertina + fatti + finale
                self.assertEqual(Image.open(ps[0]).size, c.FORMATI[social][:2])

    def test_hindi(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(c.disegna(c.ESEMPIO, "hi", {}, d, "t")["tiktok"]), 7)

    def test_titolo_senza_tagli(self):
        im = Image.new("RGB", (1080, 1350))
        from PIL import ImageDraw
        d = ImageDraw.Draw(im)
        f, righe, _ = c.adatta(d, "THE FIVE MOST INCREDIBLY ENORMOUS STARS EVER MEASURED", "en", 920, 4, 124, 60)
        self.assertLessEqual(len(righe), 4)
        self.assertTrue(all(d.textlength(r, font=f) <= 920 for r in righe))
        self.assertNotIn("…", " ".join(righe))

    def test_giro_uno_al_giorno_per_lingua(self):
        car = {"id": "a", "creato": "2026-12-14T00:00:00", "titolo": "T", "crediti": [],
               "lingue": {"en": {"titolo": "T", "descrizione": "d", "hashtags": ["#space"], "instagram": ["u1"], "tiktok": ["u2"]}}}
        car2 = dict(car, id="b")
        cfg = {"caroselli": {"ora_utc": 14, "auto": False, "piattaforme": ["instagram"]}, "brand": {}}
        st = {"caroselli": {"a": {"ok": True, "fatti": {}}, "b": {"ok": True, "fatti": {}}}}
        chiamate = []
        with mock.patch.object(c, "carica_tutti", return_value={"a": car, "b": car2}), \
             mock.patch("buffer.pubblica_carosello", side_effect=lambda *a, **k: chiamate.append(a) or [{"servizio": "instagram", "ok": True, "id": "x"}]), \
             mock.patch("pubblica.canali_lingua", return_value=None):
            presto = dt.datetime(2026, 12, 14, 10, tzinfo=dt.timezone.utc)
            self.assertEqual(c.giro(st, {}, presto, cfg), [])  # prima dell'ora: niente
            tardi = dt.datetime(2026, 12, 14, 15, tzinfo=dt.timezone.utc)
            self.assertEqual(len(c.giro(st, {}, tardi, cfg)), 1)  # uno solo al giorno per lingua
            self.assertEqual(chiamate[0][0], ["u1"])
            dopo = dt.datetime(2026, 12, 15, 15, tzinfo=dt.timezone.utc)
            self.assertEqual(len(c.giro(st, {}, dopo, cfg)), 1)  # il giorno dopo il secondo

    def test_scartato_e_auto(self):
        car = {"id": "a", "creato": "2026-12-14T00:00:00", "titolo": "T", "crediti": [],
               "lingue": {"en": {"titolo": "T", "instagram": ["u1"]}}}
        cfg = {"caroselli": {"ora_utc": 0, "auto": True, "attesa_ore": 6, "piattaforme": ["instagram"]}}
        ora = dt.datetime(2026, 12, 14, 8, tzinfo=dt.timezone.utc)
        with mock.patch.object(c, "carica_tutti", return_value={"a": car}), \
             mock.patch("buffer.pubblica_carosello", return_value=[{"servizio": "instagram", "ok": True}]), \
             mock.patch("pubblica.canali_lingua", return_value=None):
            self.assertEqual(c.giro({"caroselli": {"a": {"ok": False, "fatti": {}}}}, {}, ora, cfg), [])  # ❌ lo ferma
            self.assertEqual(c.giro({}, {}, ora - dt.timedelta(hours=4), cfg), [])  # auto: attesa non finita
            self.assertEqual(len(c.giro({}, {}, ora, cfg)), 1)  # auto dopo attesa_ore


if __name__ == "__main__":
    unittest.main()
