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
        self.assertEqual([pubblica.scegli_breve(st, v) for v in (con, con, con, senza, con, con)],
                         [True, False, True, False, True, False])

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
