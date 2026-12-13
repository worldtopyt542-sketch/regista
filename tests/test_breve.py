"""Canale di punta (Fra 13/12): video da ~30 s alternati a quelli piu' lunghi."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica, scrittore, telegram


class TestBreve(unittest.TestCase):
    def test_frasi_brevi(self):
        frasi = ["Gancio lungo che resta intero. Davvero.", "Prima frase. Seconda frase molto lunga e piena di dettagli.",
                 "पहला वाक्य। दूसरा वाक्य बहुत लंबा है और इसमें बहुत सारी जानकारी है।", "Finale breve. Seguite il canale per altro."]
        b = scrittore.frasi_brevi(frasi)
        self.assertEqual(b[0], frasi[0])
        self.assertEqual(b[1], "Prima frase.")
        self.assertEqual(b[2], "पहला वाक्य।")
        self.assertEqual(len(b), len(frasi))
        self.assertIsNone(scrittore.frasi_brevi(["Uno.", "Due.", "Tre."]))  # non accorcia: niente corta

    def test_alterna(self):
        st = {}
        con, senza = {"file_id": "a", "file_id_breve": "b"}, {"file_id": "a"}
        self.assertEqual([pubblica.scegli_breve(st, v, "hi") for v in (con, con, con, senza, con, con)],
                         [True, False, True, False, True, False])
        self.assertTrue(pubblica.scegli_breve(st, con, "en"))  # ogni canale ha il suo turno
        st2 = {"punta_ultima": "breve"}  # stato di prima: solo il canale di punta
        self.assertFalse(pubblica.scegli_breve(st2, con, "hi"))


class TestPlanning(unittest.TestCase):
    O = {"tz": "Asia/Kolkata", "ore": ["19:30"],
         "fasi": [{"dal": "2026-12-19", "ore": ["08:30", "20:00"], "giorni": {"dom": ["10:00", "20:30"]}},
                  {"dal": "2026-12-26", "ore": ["08:30", "13:00", "20:00"]}],
         "giorni": {"dom": ["09:00", "13:00", "19:00"]}}

    def test_fasi_e_weekend(self):
        import datetime as dt
        f = pubblica.ore_del_giorno
        self.assertEqual(f(self.O, dt.date(2026, 12, 15)), ["19:30"])  # martedi', prima settimana
        self.assertEqual(f(self.O, dt.date(2026, 12, 13)), ["09:00", "13:00", "19:00"])  # domenica: giorni di base
        self.assertEqual(f(self.O, dt.date(2026, 12, 20)), ["10:00", "20:30"])  # domenica della fase 2
        self.assertEqual(f(self.O, dt.date(2026, 12, 22)), ["08:30", "20:00"])
        self.assertEqual(f(self.O, dt.date(2026, 12, 29)), ["08:30", "13:00", "20:00"])
        self.assertEqual(f(self.O, dt.date(2026, 12, 27)), ["10:00", "20:30"])  # fase 3 senza giorni: quelli di prima

    def test_imparate(self):
        import datetime as dt
        o = {"tz": "Europe/Rome", "ore": ["13:15", "18:30", "21:15"]}
        self.assertEqual(pubblica.ore_del_giorno(o, dt.date(2027, 1, 5), ["21:15"]), ["13:15", "18:30", "21:15"])
        self.assertEqual(pubblica.ore_del_giorno(o, dt.date(2027, 1, 5), ["22:30", "21:15", "18:30"]),
                         ["18:30", "21:15", "22:30"])

    def test_orari_migliori(self):
        import statistiche
        cfg = {"pubblica": {"orari": {"it": {"tz": "Europe/Rome", "ore": ["13:15", "18:30", "21:15"]}}}}
        posts, n = {}, 0
        for ora_utc, views in (("12", 100), ("17", 300), ("20", 500), ("21", 900), ("06", 50)):
            for i in range(8):
                n += 1
                posts[str(n)] = {"lingua": "it", "data": f"2026-12-{1 + i:02d}T{ora_utc}:15:00+00:00",
                                 "aggiornato": "x", "views": views}
        out = statistiche.orari_migliori(posts, cfg, adesso=__import__("datetime").datetime(2026, 12, 20,
                                         tzinfo=__import__("datetime").timezone.utc))
        self.assertEqual(out["it"], ["22:30", "21:15", "18:30"])  # le 22 (nuova) battono il peggiore in uso
        self.assertEqual(statistiche.orari_migliori(dict(list(posts.items())[:10]), cfg), {})  # pochi post: niente

    def test_nomi(self):
        g = {"versioni": {"hi": {"copertina": "2026-12-13_n004_hi.jpg"}}}
        self.assertEqual(pubblica.nome_copertina(g, "hi", breve=True), "2026-12-13_n004_hi_breve.jpg")
        self.assertEqual(pubblica.nome_copertina(g, "hi"), "2026-12-13_n004_hi.jpg")

    def test_carica_breve(self):
        import carosello
        vero = carosello.carica_e_cancella
        carosello.carica_e_cancella = lambda token, chat, percorso, cap, f: {"video": {"file_id": "id:" + percorso}}
        try:
            g = {"versioni": {"hi": {}, "en": {}}}
            telegram.carica_lunghe("t", [1], g, {"hi:breve": "b.mp4", "en": "l.mp4"})
            self.assertEqual(g["versioni"]["hi"]["file_id_breve"], "id:b.mp4")
            self.assertEqual(g["versioni"]["en"]["file_id_tiktok"], "id:l.mp4")
        finally:
            carosello.carica_e_cancella = vero


if __name__ == "__main__":
    unittest.main()
