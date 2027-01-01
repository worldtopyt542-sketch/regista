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

    def test_buchi_neri_disegnati(self):  # Fra 17/12: niente foto quasi nere, buchi neri veri disegnati
        self.assertTrue(c.e_buco_nero("5 Biggest Black Holes Ever Found"))
        self.assertTrue(c.e_buco_nero("I 5 buchi neri piu' grandi"))
        self.assertFalse(c.e_buco_nero("Earth at Night Seen From Space"))
        cont = {"titolo": "5 biggest black holes", "slide": [{"nome": "TON 618", "query": "quasar"}] * 2}
        cont["slide"] = [dict(x) for x in cont["slide"]]
        with mock.patch.object(c, "foto_nasa", side_effect=AssertionError("niente foto NASA")):
            foto, crediti = c.immagini(cont, {"n": 1, "titolo": "5 Biggest Black Holes"}, "/tmp")
        self.assertEqual(crediti, [])
        self.assertEqual(len(set(foto.values())), 3)  # ogni slide diversa
        self.assertTrue(all(s["credito"] == "illustrazione" for s in cont["slide"]))
        im = c.sfondo(foto["copertina"], 540, 675)
        self.assertEqual(im.size, (540, 675))
        px = im.convert("L").getpixel((int(im.width * 0.5), int(im.height * 0.36)))
        self.assertLess(px, 40)  # ombra nera al centro
        self.assertGreater(max(im.convert("L").getdata()), 200)  # disco luminoso

    def test_stelle_di_neutroni_disegnate(self):  # 22/12: il carosello n008 aveva copertina e slide solo con le stelline
        for t in ("5 Wildest Facts About Neutron Stars", "Le stelle di neutroni", "Una pulsar", "Estrellas de neutrones"):
            self.assertTrue(c.e_stella_neutroni(t), t)
        self.assertFalse(c.e_stella_neutroni("The Sun is a star"))
        slide = [("Kilonova", "neutron star collision"), ("Magnetar", "magnetar"), ("Pulsar", "pulsar"), ("Teaspoon", "dense matter")]
        car = {"titolo": "5 Facts About Neutron Stars", "slide": [{"nome": n, "query": q, "testo": "x"} for n, q in slide]}
        with mock.patch.object(c, "foto_nasa", side_effect=AssertionError("niente foto")):
            foto, crediti = c.immagini(car, {"n": 8, "titolo": "Neutron stars"}, "/tmp")
        self.assertEqual(crediti, [])
        self.assertEqual([foto[i].split(":")[2] for i in range(4)], ["kilonova", "campo", "fari", "vicina"])
        self.assertTrue(all(s["credito"] == "illustrazione" for s in car["slide"]))
        for k, f in foto.items():
            im = c.sfondo(f, 216, 270)
            self.assertEqual(im.size, (216, 270))
            self.assertGreater(im.convert("L").crop((40, 20, 180, 120)).getextrema()[1], 230, f)  # la stella si vede, in alto

    def test_foto_controllate(self):  # 22/12: in copertina era finita la foto di una pagina con scritte in inglese
        def scarica(url, dest, max_mb=200):
            Image.new("RGB", (1200, 1500), (40, 60, 90)).save(dest, "JPEG")
        trovate = {"Ring Nebula Hubble M57": [], "Hubble M57": ["pagina", "anello"], "Moon": ["griglia"]}

        def nasa(q, usati):
            nid = next((x for x in trovate.get(q, []) if x not in usati), None)
            return nid and {"id": nid, "alt": [nid], "fonte": "NASA, " + nid}
        cont = {"titolo": "T", "query_copertina": "Ring Nebula Hubble M57", "slide": [{"nome": "Moon", "query": "Moon"}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(c, "CONTROLLO_SPENTO", False), \
             mock.patch("fonti.nasa_foto", side_effect=nasa), mock.patch("fonti.scarica", side_effect=scarica), \
             mock.patch("scrittore.gemini", side_effect=[{"adatta": False}, {"adatta": True}, {"adatta": False}]):
            foto, crediti = c.foto_nasa(cont, d, "k")
        self.assertEqual(set(foto), {"copertina"})  # la slide senza foto giusta resta col cielo disegnato
        self.assertEqual(crediti, ["NASA, anello"])
        self.assertNotIn("credito", cont["slide"][0])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(c, "CONTROLLO_SPENTO", False), \
             mock.patch("scrittore.gemini", side_effect=RuntimeError("quota")) as g:
            p = os.path.join(d, "a.jpg")
            scarica("", p)
            self.assertTrue(c.foto_adatta(p, "Moon", "k") and c.foto_adatta(p, "Moon", "k"))
            self.assertEqual(g.call_count, 1)  # non aspetta Gemini a ogni foto

    def test_senza_foto_cielo_ricco(self):
        im = c.sfondo(None, 540, 675, 3).convert("L")
        self.assertGreater(max(im.getdata()), 180)

    def test_look_dal_ferma_i_vecchi(self):
        car = {"id": "a", "creato": "2026-12-17T09:56:00", "titolo": "T", "crediti": [],
               "lingue": {"en": {"titolo": "T", "instagram": ["u1"]}}}
        cfg = {"caroselli": {"ora_utc": 0, "auto": True, "attesa_ore": 0, "piattaforme": ["instagram"],
                             "look_dal": "2026-12-17T15:45:00"}}
        ora = dt.datetime(2026, 12, 18, 15, tzinfo=dt.timezone.utc)
        with mock.patch.object(c, "carica_tutti", return_value={"a": car}), \
             mock.patch("buffer.pubblica_carosello", return_value=[{"servizio": "instagram", "ok": True}]):
            self.assertEqual(c.giro({}, {}, ora, cfg), [])

    def test_inglese_passa_dal_traduttore(self):  # la base scritta in italiano non deve finire sul canale EN
        cont = {"titolo": "I buchi neri", "sottotitolo": "s", "domanda": "d", "descrizione": "x", "hashtags": [],
                "slide": [{"nome": "n", "testo": "t"}]}
        visto = {}
        def finto(chiave, dati, lingue):
            visto.update(lingue)
            return {k: dict(dati, titolo="Black holes" if k == "en" else dati["titolo"]) for k in lingue}
        cfg = {"lingue": {"en": {"nome": "English"}, "it": {"nome": "Italiano"}}}
        with mock.patch("scrittore.traduci", side_effect=finto), mock.patch("comune.lingue", return_value=cfg["lingue"]):
            out = c.traduci("k", cont, cfg)
        self.assertIn("en", visto)
        self.assertEqual(out["en"]["titolo"], "Black holes")

    def test_titoletti_tradotti(self):  # 22/12: carosello hindi con "THE DENSITY" sulle slide
        base = {"nomi": ["The Density", "TON 618"]}
        self.assertFalse(c.nomi_tradotti({"nomi": ["THE DENSITY", "TON 618"]}, base, "hi"))
        self.assertTrue(c.nomi_tradotti({"nomi": ["घनत्व", "TON 618"]}, base, "hi"))
        self.assertTrue(c.nomi_tradotti(base, base, "en"))

    def test_controllo_lingua(self):  # Fra 17/12: mai piu' un post nella lingua sbagliata
        import comune
        it = "Nel buco nero come Magellano: cosa succede se ci cadi dentro, passo dopo passo, fino al centro"
        en = "What happens if you fall into a black hole, step by step, all the way to the centre of it"
        self.assertFalse(comune.lingua_ok(it, "en"))
        self.assertTrue(comune.lingua_ok(it, "it"))
        self.assertTrue(comune.lingua_ok(en, "en"))
        self.assertFalse(comune.lingua_ok(en, "es"))
        self.assertFalse(comune.lingua_ok(en, "hi"))
        self.assertTrue(comune.lingua_ok("ब्लैक होल में गिरने पर क्या होता है, NASA", "hi"))
        car = {"id": "a", "creato": "2026-12-18T00:00:00", "titolo": "T", "crediti": [],
               "lingue": {"en": {"titolo": it, "descrizione": it, "instagram": ["u1"]}}}
        cfg = {"caroselli": {"ora_utc": 0, "auto": True, "attesa_ore": 0, "piattaforme": ["instagram"]}}
        ora = dt.datetime(2026, 12, 18, 15, tzinfo=dt.timezone.utc)
        st = {}
        with mock.patch.object(c, "carica_tutti", return_value={"a": car}), \
             mock.patch("buffer.pubblica_carosello", side_effect=AssertionError("non deve pubblicare")):
            self.assertEqual(c.giro(st, {}, ora, cfg), [])
        self.assertEqual(st["caroselli"]["a"]["fatti"]["en"]["saltato"], "lingua sbagliata")
        import pubblica
        with self.assertRaises(RuntimeError):
            pubblica.pubblica("v.mp4", it, it, "#a", "", "en", {})

    def test_release_una_a_settimana(self):
        """Una al mese si riempiva (1000 file, 30/12): le slide di due settimane diverse vanno in Release diverse."""
        tag = []
        risposta = mock.Mock(status_code=200)
        risposta.json.return_value = {"id": 1, "browser_download_url": "u"}
        with tempfile.NamedTemporaryFile(suffix=".jpg") as f, \
             mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "a/b", "GITHUB_TOKEN": "x"}), \
             mock.patch("requests.get", side_effect=lambda url, **k: tag.append(url.rsplit("/", 1)[1]) or risposta), \
             mock.patch("requests.post", return_value=risposta), \
             mock.patch.object(c.dt, "date", mock.Mock(wraps=dt.date)) as oggi:
            for giorno in (dt.date(2027, 1, 11), dt.date(2027, 1, 17), dt.date(2027, 1, 18)):
                oggi.today.return_value = giorno
                self.assertEqual(c.url_pubblico(f.name, "s.jpg"), "u")
        self.assertEqual(tag, ["caroselli-2027w02", "caroselli-2027w02", "caroselli-2027w03"])


if __name__ == "__main__":
    unittest.main()
