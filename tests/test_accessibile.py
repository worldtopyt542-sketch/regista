import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import accessibile as a, buffer, caroselli, comune, scrittore, testi_post  # noqa: E402

FRASI = {"en": "A bright orange star in the dark.", "it": "Una stella arancione nel buio.",
         "es": "Una estrella naranja en la oscuridad.", "hi": "अंधेरे में एक चमकता नारंगी तारा।"}


class Accessibile(unittest.TestCase):
    def setUp(self):
        a.SPENTO = False

    def test_alt_di_ogni_slide(self):
        c = caroselli.ESEMPIO
        for cod in ("en", "it", "es", "hi"):
            alt = a.alt_carosello(c, cod, {"copertina": "f.jpg", 0: "f0.jpg", 1: "disegno:buco_nero:3"})
            self.assertEqual(len(alt), len(c["slide"]) + 2)  # come le slide disegnate
            self.assertTrue(all(0 < len(x) <= 1000 for x in alt))
            self.assertIn("Sirius", alt[1])
            self.assertIn(a.PAROLE[cod]["buco_nero"], alt[2])  # disegno nostro: detto illustrazione, non foto
            alt = a.alt_carosello(c, cod, {"copertina": "disegno:stella_neutroni:fari:80"})
            self.assertIn(a.PAROLE[cod]["stella_neutroni"], alt[0])
            self.assertIn(a.PAROLE[cod]["cielo"], alt[3])  # nessuna foto: cielo disegnato
            self.assertIn(c["domanda"], alt[-1])

    def test_carosello_vecchio_senza_alt(self):
        alt = a.alt_post({"titolo": "5 stelle"}, "it", 7)
        self.assertEqual(len(alt), 7)
        self.assertIn("5 stelle", alt[0])
        self.assertEqual(a.alt_post({"alt": ["x", "y"]}, "it", 2), ["x", "y"])

    def test_buffer_alt_solo_instagram(self):
        inviati = []

        def finto(query, v=None):
            inviati.append(v["i"])
            return {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "1"}}}
        canali = [{"id": s, "service": s, "isDisconnected": False} for s in ("instagram", "tiktok")]
        with mock.patch.object(buffer, "canali", return_value=canali), mock.patch.object(buffer, "gql", side_effect=finto):
            buffer.pubblica_carosello(["u1", "u2"], "T", "t", alt=["uno", "due"])
        ig, tt = inviati
        self.assertEqual([x["image"]["metadata"]["altText"] for x in ig["assets"]], ["uno", "due"])
        self.assertTrue(all("metadata" not in x["image"] for x in tt["assets"]))

    def test_alt_rifiutato_il_carosello_esce(self):
        for rifiuto in ({"createPost": {"__typename": "InvalidInputError", "message": "no"}}, RuntimeError("Buffer: altText")):
            inviati = []

            def finto(query, v=None):
                inviati.append([dict(x["image"]) for x in v["i"]["assets"]])
                if len(inviati) > 1:
                    return {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "1"}}}
                if isinstance(rifiuto, Exception):
                    raise rifiuto
                return rifiuto
            with mock.patch.object(buffer, "canali", return_value=[{"id": "i", "service": "instagram", "isDisconnected": False}]), \
                 mock.patch.object(buffer, "gql", side_effect=finto):
                self.assertTrue(buffer.pubblica_carosello(["u1", "u2"], "T", "t", alt=["a", "b"])[0]["ok"])
            self.assertEqual(inviati[1], [{"url": "u1"}, {"url": "u2"}])

    def test_riga_video_una_chiamata_per_gruppo(self):
        st = {}
        with mock.patch.object(a, "_estrai", return_value=[("Frame 1", "x")]), \
             mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
             mock.patch.object(scrittore, "gemini", return_value=FRASI) as g:
            self.assertEqual(a.riga_video(st, "g1", "it", "v.mp4", "T", {"descrizione_video": True}), "👁 Nel video si vede: " + FRASI["it"])
            self.assertIn(FRASI["hi"], a.riga_video(st, "g1", "hi", "v.mp4", "T", {"descrizione_video": True}))
            self.assertEqual(g.call_count, 1)
            self.assertEqual(a.riga_video(st, "g2", "it", "v.mp4", "T", {}), "")
            self.assertEqual(g.call_count, 1)

    def test_gemini_giu_il_post_esce(self):
        st = {}
        with mock.patch.object(a, "_estrai", return_value=[("Frame 1", "x")]), \
             mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
             mock.patch.object(scrittore, "gemini", side_effect=RuntimeError("429")) as g:
            self.assertEqual(a.riga_video(st, "g1", "it", "v.mp4", "T", {"descrizione_video": True}), "")
            self.assertEqual(a.riga_video(st, "g1", "en", "v.mp4", "T", {"descrizione_video": True}), "")
            self.assertEqual(g.call_count, 1)  # nello stesso giro non si riprova
        self.assertEqual(st["si_vede"], {})  # al giro dopo si riprova

    def test_un_giro_solo_non_aspetta(self):
        with mock.patch.object(scrittore, "modelli_candidati", return_value=["m"]), \
             mock.patch.object(scrittore, "_post", side_effect=RuntimeError("429")), \
             mock.patch("time.sleep", side_effect=AssertionError("non deve aspettare")):
            with self.assertRaises(RuntimeError):
                scrittore.gemini("k", "p", giri=1)

    def test_riga_nel_testo(self):
        riga = "👁 Nel video si vede: una stella."
        for s in ("youtube", "tiktok", "instagram"):
            _, testo = testi_post.per_piattaforma(s, "Titolo", "Desc", "#a", "NASA", "it", vede=riga)
            self.assertGreater(testo.index(riga), testo.index(testi_post.DOMANDA["it"]))
            self.assertLess(testo.index(riga), testo.index("🎥"))
        senza = testi_post.per_piattaforma("instagram", "Titolo", "d" * 1700, "#a", "NASA", "it")[1]
        con = testi_post.per_piattaforma("instagram", "Titolo", "d" * 1700, "#a", "NASA", "it", vede="x" * 300)[1]
        self.assertEqual(con, senza)  # non ci sta: restano crediti e hashtag


if __name__ == "__main__":
    unittest.main()
