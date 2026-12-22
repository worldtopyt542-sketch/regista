import os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import caroselli, fatti, fonti, foto_vere, testi_post
from PIL import Image


def meta(**k):
    return {c: {"value": v} for c, v in k.items()}


def pagina(titolo="File:Laika 1957.jpg", w=1600, h=1200, pid=7, **k):
    base = dict(License="pd", LicenseShortName="Public domain", ImageDescription="Laika, the dog of Sputnik 2", Artist="TASS")
    return {"title": titolo, "pageid": pid, "index": 1,
            "imageinfo": [{"url": "https://x/o.jpg", "thumburl": "https://x/t.jpg", "width": w, "height": h,
                           "extmetadata": meta(**{**base, **k})}]}


class Licenze(unittest.TestCase):
    def test_ammesse(self):
        self.assertEqual(foto_vere.licenza(meta(License="pd", LicenseShortName="Public domain")), "public domain")
        self.assertEqual(foto_vere.licenza(meta(License="cc0", LicenseShortName="CC0")), "CC0")
        self.assertEqual(foto_vere.licenza(meta(License="cc-by-2.0", LicenseShortName="CC BY 2.0")), "CC BY 2.0")
        self.assertEqual(foto_vere.licenza(meta(License="cc-by-3.0-de", LicenseShortName="CC BY 3.0 de")), "CC BY 3.0")

    def test_rifiutate(self):
        for cod, nome in (("cc-by-sa-4.0", "CC BY-SA 4.0"), ("cc-by-nc-2.0", "CC BY-NC 2.0"), ("cc-by-nd-2.0", "CC BY-ND 2.0"),
                          ("", "No restrictions"), ("", "Fair use"), ("", ""), ("gfdl", "GFDL")):
            self.assertIsNone(foto_vere.licenza(meta(License=cod, LicenseShortName=nome)), nome)

    def test_diritti_dubbi(self):
        self.assertIsNone(foto_vere.licenza(meta(License="pd", Restrictions="personality")))
        self.assertIsNone(foto_vere.licenza(meta(License="pd", Categories="Dogs|Deletion requests December 2026")))

    def test_cc_by_senza_autore_no(self):
        self.assertIsNone(foto_vere._scheda(pagina(License="cc-by-4.0", LicenseShortName="CC BY 4.0", Artist="")))


class Soggetto(unittest.TestCase):
    def test_nome_intero(self):
        self.assertTrue(foto_vere.nominato("Ham (chimpanzee)", "Ham the chimp, 1961"))
        self.assertFalse(foto_vere.nominato("Ham (chimpanzee)", "Hamburg chimpanzee"))
        self.assertFalse(foto_vere.nominato("Edwin Hubble", "Hubble Space Telescope"))

    def test_candidate_solo_pertinenti_e_abbastanza_grandi(self):
        buona = foto_vere._scheda(pagina())
        piccola = foto_vere._scheda(pagina(w=300, h=200, pid=8))
        altra = foto_vere._scheda(pagina("File:Dog.jpg", pid=9, ImageDescription="a dog"))
        with mock.patch.object(foto_vere, "da_wikipedia", return_value=[]), \
                mock.patch.object(foto_vere, "da_categoria", return_value=[]), \
                mock.patch.object(foto_vere, "da_nasa", side_effect=RuntimeError("giu'")), \
                mock.patch.object(foto_vere, "da_commons", return_value=[piccola, altra, buona]):
            self.assertEqual([c["id"] for c in foto_vere.candidate("Laika", giro=1)], ["commons:7"])
            self.assertEqual(foto_vere.candidate("Laika", {"commons:7"}, 1), [])

    def _scegli(self, risposta):
        import scrittore
        foto_vere.GIA_VISTE.clear()

        def scarica(url, dest, max_mb=0):
            Image.new("RGB", (1600, 1200), (90, 90, 90)).save(dest, "JPEG")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(foto_vere, "candidate", return_value=[foto_vere._scheda(pagina())]), \
                mock.patch.object(fonti, "scarica", scarica), mock.patch.object(scrittore, "gemini", **risposta):
            return foto_vere.scegli("Laika", "k", d, "x")[1]

    def test_gemini_conferma_o_niente(self):
        self.assertEqual(self._scegli({"return_value": {"scelta": 1, "tipo": "foto", "viso_x": 0.4, "viso_y": 2}})["viso"], [0.4, 1.0])
        self.assertIsNone(self._scegli({"return_value": {"scelta": 0}}))
        self.assertIsNone(self._scegli({"side_effect": RuntimeError("quota")}))


class Giri(unittest.TestCase):
    def _giri(self, *esiti):
        foto_vere.GIA_VISTE.clear()
        with mock.patch.object(foto_vere, "candidate", return_value=[]), \
                mock.patch.object(foto_vere, "_giudica", side_effect=list(esiti)) as g:
            return foto_vere.scegli("Laika", "k", "/tmp", "x")[1], g.call_count

    def test_si_ferma_alla_foto_vera(self):
        foto = {"tipo": "foto", "titolo": "a", "licenza": "CC0"}
        vicina = {**foto, "tipo": "vicina"}
        self.assertEqual(self._giri(("a", foto, 1)), (foto, 1))
        self.assertEqual(self._giri(("a", vicina, 1), ("b", foto, 3)), (foto, 2))
        self.assertEqual(self._giri(("a", vicina, 1), (None, None, 3)), (vicina, 2))


class Miniature(unittest.TestCase):
    def test_per_scegliere_basta_la_piccola(self):
        c = {"id": "commons:1", "src": "https://t/a.jpg/1920px-a.jpg"}
        self.assertEqual(foto_vere.miniatura(c), "https://t/a.jpg/500px-a.jpg")
        self.assertIsNone(foto_vere.miniatura({"id": "commons:1", "src": "https://t/a.jpg"}))
        self.assertIsNone(foto_vere.miniatura({"id": "nasafoto:1", "src": None}))


class Calma(unittest.TestCase):
    def setUp(self):
        foto_vere._rinunce.clear()
        foto_vere.GIA_VISTE.clear()
        self.addCleanup(foto_vere._rinunce.clear)
        self.addCleanup(foto_vere._ultima.__setitem__, 0, foto_vere._ultima[0])  # un test sposta l'orologio avanti
        p = mock.patch.object(foto_vere.time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def _occupata(self):
        self.volte = getattr(self, "volte", 0) + 1
        raise foto_vere.Occupato("too busy")

    def _rinuncia_due_volte(self):
        for _ in range(3):
            with self.assertRaises(foto_vere.Occupato):
                foto_vere._con_calma(self._occupata, "ricerca")

    def test_aspetta_riprova_e_poi_rinuncia(self):
        self._rinuncia_due_volte()
        self.assertEqual(self.volte, 6)  # 3 tentativi per due richieste, la terza non parte nemmeno

    def test_ricerca_occupata_non_ferma_wikipedia_e_la_rinuncia_scade(self):
        self._rinuncia_due_volte()
        self.assertEqual(foto_vere._con_calma(lambda: "ok", "schede"), "ok")
        dopo = foto_vere.time.monotonic() + foto_vere.RIPOSO + 1
        with mock.patch.object(foto_vere.time, "monotonic", return_value=dopo):
            self.assertEqual(foto_vere._con_calma(lambda: "ok", "ricerca"), "ok")

    SEGS = [{"label": "", "testo": "h"}, {"label": "", "testo": "t", "soggetto": "Laika", "scienziato": "Oleg Gazenko"}]

    def _del_video(self, occupato_per):
        chiamate = []

        def candidate(nome, usati, giro):
            chiamate.append(nome)
            if nome == "Laika" and chiamate.count("Laika") <= occupato_per:
                foto_vere._saltate[0] += 1
            return [nome]

        def giudica(nome, cand, *a):
            ok = nome == "Laika" and chiamate.count("Laika") > occupato_per
            return ("a.jpg", {"id": "1", "tipo": "foto", "titolo": "a", "licenza": "CC0"}, 1) if ok else (None, None, 0)
        with mock.patch.object(foto_vere, "candidate", candidate), mock.patch.object(foto_vere, "_giudica", giudica):
            return foto_vere.del_video(self.SEGS, "k", "/tmp"), chiamate

    def test_sito_occupato_si_riprova_piu_tardi(self):
        (soggetti, ritratti, mancanti), chiamate = self._del_video(2)
        self.assertEqual((list(soggetti), ritratti, mancanti), ([1], {}, []))
        self.assertEqual(chiamate.count("Oleg Gazenko"), 2)  # cercato davvero e non trovato: non si ripete

    def test_occupato_fino_alla_fine_blocca_l_uscita(self):
        (soggetti, _, mancanti), _ = self._del_video(99)
        self.assertEqual((soggetti, mancanti), ({}, ["Laika"]))
        self.assertEqual(foto_vere.senza_foto(self.SEGS, soggetti, mancanti, "Animals in space"), ["Laika"])

    def test_chi_da_il_titolo_al_video_deve_vedersi(self):
        self.assertEqual(foto_vere.senza_foto(self.SEGS, {}, [], "Laika: The Lie"), ["Laika"])
        self.assertEqual(foto_vere.senza_foto(self.SEGS, {}, [], "Animals in space"), [])
        self.assertEqual(foto_vere.senza_foto(self.SEGS, {1: 1}, [], "Laika: The Lie"), [])

    def test_revisore_mette_il_blocco(self):
        import revisore
        g = {"titolo": "x", "versioni": {"en": {"titolo": "Laika in space", "descrizione": "Space.", "hashtags": "#space"}},
             "foto_mancanti": ["Laika"]}
        rev = revisore.rivedi(g, None)
        self.assertIn("manca la foto vera di Laika", (rev or g["revisione"])["blocchi"])


class Grafica(unittest.TestCase):
    def test_istante(self):
        parole = [(0.0, 0.4, "Edwin"), (3.0, 3.5, "Hubble,"), (4, 5, "saw")]
        self.assertEqual(foto_vere.istante("Edwin Hubble", parole, 9), 2.85)
        self.assertEqual(foto_vere.istante("Edwin Hubble", parole, 4), 1.5)  # resta almeno 2,5 s
        self.assertEqual(foto_vere.istante("Edwin Hubble", [], 9), 2.97)

    def test_scheda_e_composizione(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.jpg")
            Image.new("RGB", (900, 700), (120, 90, 60)).save(p)
            self.assertEqual(Image.open(foto_vere.componi(p, os.path.join(d, "b.jpg"))).size, (1080, 1920))
            s = Image.open(foto_vere.scheda(p, "Jocelyn Bell Burnell", os.path.join(d, "s.png"), (0.95, 0.0)))
            self.assertEqual(s.size, (foto_vere.SCHEDA_W, foto_vere.SCHEDA_FOTO_H + foto_vere.SCHEDA_NOME_H))

    def test_la_foto_riempie_la_pagina(self):
        f = foto_vere.finestra
        x0, x1, y, w, h = f(1600, 1200, (0.8, 0.5), (0.7, 0.2, 0.9, 0.8), 1080, 1920)  # soggetto a destra, ci sta
        self.assertEqual(x0, x1)
        self.assertAlmostEqual(x0 + w / 2, 1280)  # al centro del soggetto
        self.assertAlmostEqual(w / h, 1080 / 1920)
        self.assertLessEqual(y + h, 1200)
        x0, x1, _, w, _ = f(1600, 1100, (0.5, 0.5), (0.2, 0, 0.8, 1), 1080, 1920)  # piu' largo della pagina: scorre
        self.assertNotEqual(x0, x1)
        self.assertAlmostEqual(x1 + w / 2, 800)  # e si ferma col viso al centro
        *_, h = f(3000, 3000, (0.5, 0.5), (0.45, 0.45, 0.55, 0.55), 1080, 1920)  # soggetto piccolo: ci si avvicina
        self.assertAlmostEqual(h, 3000 / foto_vere.ZOOM_FOTO)
        for box in (None, (0, 0, 1, 1), (0.9, 0.9, 1, 1)):  # mai fuori dalla foto
            for m in ((800, 600), (600, 1400), (2400, 700)):
                x0, x1, y, w, h = f(*m, (0.95, 0.1), box, 1080, 1920)
                self.assertTrue(-0.01 <= min(x0, x1) and max(x0, x1) + w <= m[0] + 0.01 and y + h <= m[1] + 0.01)
                self.assertGreaterEqual(y, -h * foto_vere.ABBASSA - 0.01)

    def test_viso_sotto_le_scritte(self):
        """n097 22/12: titolo e numero dei Top 5 coprivano il viso di Ham, in cima alla foto."""
        for numero, giusto in ((foto_vere.VISO_Y_NUMERO, 910), (foto_vere.VISO_Y, 830)):
            for viso in (0.2, 0.3, 0.5):
                *_, y, _, h = foto_vere.finestra(1920, 1500, (0.5, viso), (0.1, 0, 0.9, 1), 1080, 1920, numero / 1920)
                self.assertAlmostEqual((viso * 1500 - y) / h * 1920, max(giusto, viso * 1920), delta=1)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.jpg")
            Image.new("RGB", (900, 700), (120, 90, 60)).save(p)
            im, _, _ = foto_vere.riempi(p, {"viso": (0.5, 0.1), "box": (0.3, 0, 0.7, 0.9)}, 1080, 1920, centro=910 / 1920)
        self.assertEqual(im.size, (1080, 1920))
        self.assertGreater(im.convert("L").getpixel((540, 5)), 60)  # anche in alto c'e' la foto, non il nero

    def test_niente_bordi_scuri_e_margine_bianco(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.jpg")
            im = Image.new("RGB", (900, 700), (250, 250, 250))
            im.paste((120, 90, 60), (20, 20, 880, 680))
            im.save(p, quality=95)
            pagina = Image.open(foto_vere.componi(p, os.path.join(d, "b.jpg"))).convert("L")
            self.assertGreater(min(pagina.getpixel(q) for q in ((5, 5), (1070, 1910), (540, 5), (5, 960))), 60)
            self.assertLess(max(pagina.getpixel(q) for q in ((5, 5), (1070, 1910), (540, 5), (5, 960))), 200)

    def test_riquadro_di_gemini(self):
        r = {"sinistra": 100, "alto": 200, "destra": 900, "basso": 1000}
        self.assertEqual(foto_vere.riquadro(r), [0.1, 0.2, 0.9, 1.0])
        self.assertIsNone(foto_vere.riquadro({"sinistra": 0.5}))
        self.assertIsNone(foto_vere.riquadro({"sinistra": 0.9, "alto": 0, "destra": 0.1, "basso": 1}))

    def test_senza_modello_si_ingrandisce_lo_stesso(self):
        import nitidezza
        with mock.patch.object(nitidezza, "_sessione", False):
            self.assertEqual(nitidezza.ingrandisci(Image.new("RGB", (100, 80)), 400, 320).size, (400, 320))

    def test_id_nasa_con_spazi_e_scheda_rotta(self):
        """n120 22/12: '/image/Moon to Mars Operations/collection.json' faceva perdere la foto della Luna."""
        self.assertEqual(foto_vere.codificato("http://x.gov/a b/c%20d.json"), "https://x.gov/a%20b/c%20d.json")
        c = {"id": "nasafoto:1", "href": "http://x.gov/a b/collection.json"}
        with mock.patch.object(fonti, "_get_json", side_effect=OSError("404")) as g:
            self.assertIsNone(foto_vere._scarica(c, "/tmp/x"))
        self.assertEqual(g.call_args[0][0], "https://x.gov/a%20b/collection.json")

    def test_segmenti_portano_soggetto_e_scienziato(self):
        s = {"hook": "h", "hook_query": "q", "finale": "f",
             "items": [{"label": "#1", "nome": "Laika", "testo": "t", "query": "dog", "soggetto": "Laika"}]}
        self.assertEqual([x.get("soggetto") for x in fatti.segmenti(s)], [None, "Laika", None])


class Copertina(unittest.TestCase):
    """Fra 22/12: in copertina la foto di chi da' il titolo al video, mai il #1 dei Top 5, mai il viso coperto."""

    def _segs(self, *coppie):
        s = {"hook": "h", "hook_query": "q", "finale": "f",
             "items": [{"label": l, "nome": n, "testo": "t", "query": "q", "soggetto": x} for l, n, x in coppie]}
        return fatti.segmenti(s)

    def test_quale_foto(self):
        storia = self._segs(("", "Laika", "Laika"), ("", "Lancio", "Sputnik 2"), ("", "Fine", ""))
        foto = {1: ("laika.jpg", {}), 2: ("sputnik.jpg", {})}
        self.assertEqual(fatti.foto_copertina(storia, foto, "Laika: The Tragic Truth")[0], "laika.jpg")
        self.assertIsNone(fatti.foto_copertina(storia, foto, "The Lie"))  # il finale non ha foto: la clip di sempre
        top = self._segs(("#3", "Laika", "Laika"), ("#2", "Miss Baker", "Miss Baker"), ("#1", "Ham", "Ham (chimpanzee)"))
        foto = {1: ("laika.jpg", {}), 2: ("baker.jpg", {}), 3: ("ham.jpg", {})}
        self.assertEqual(fatti.foto_copertina(top, foto, "5 Animals in Space")[0], "baker.jpg")
        self.assertIsNone(fatti.foto_copertina(top, {3: ("ham.jpg", {})}, "5 Animals in Space"))  # non svela il #1

    def test_soggetto_della_scaletta(self):
        voce = {"voci": ["the Moon, 160 days (set soggetto to Moon)", "the Sun", "Ham (set soggetto to Ham (chimpanzee))"]}
        s = fatti.soggetti_scaletta({"items": [{"soggetto": ""}, {"soggetto": ""}, {}]}, voce)
        self.assertEqual([it.get("soggetto") for it in s["items"]], ["Moon", "", "Ham (chimpanzee)"])
        segs = [{}, {"soggetto": "Moon", "foto_obbligatoria": True}]
        self.assertEqual(foto_vere.senza_foto(segs, {}, [], "Drive Through Space"), ["Moon"])  # non esce da solo
        self.assertEqual(foto_vere.senza_foto(segs, {1: 1}, [], "Drive Through Space"), [])
        self.assertEqual(fatti.soggetti_scaletta({"items": [{}]}, None), {"items": [{}]})

    def test_storia_al_contrario(self):
        """n120 22/12: "Beat 5 Proxima" per prima, "Beat 1 Moon" per ultima e la scritta "Beat" sopra il titolo."""
        voce = {"formato": "storia", "voci": ["the Moon, 160 days (set soggetto to Moon)", "the Sun, 171 years", "Proxima Centauri"]}
        voci = [("Beat 1", "The Moon", "The Moon takes 160 days."), ("Beat 2", "The Sun", "The Sun takes 171 years."),
                ("Beat 3", "Proxima Centauri", "The nearest star.")]
        for ordine in (voci, voci[::-1]):
            s = {"items": [{"label": l, "nome": n, "testo": t} for l, n, t in ordine]}
            fatti.soggetti_scaletta(fatti.ordina_storia(s, voce), voce)
            self.assertEqual([it["nome"] for it in s["items"]], ["The Moon", "The Sun", "Proxima Centauri"])
            self.assertEqual([it["label"] for it in s["items"]], [""] * 3)
            self.assertEqual(s["items"][0]["soggetto"], "Moon")
        top = {"items": [{"label": "#5", "nome": "x", "testo": "y"}]}
        self.assertEqual(fatti.ordina_storia(top, {"formato": "top5", "voci": ["x"]})["items"][0]["label"], "#5")

    def test_titolo_lascia_il_posto_alla_foto(self):
        import copertina, tempfile
        with tempfile.TemporaryDirectory() as d:
            ass = copertina._ass(os.path.join(d, "t.ass"), "Laika: the tragic truth behind the first dog in space",
                                 "#FFAA00", "#102040", copertina.editor.FONT, in_basso=True)
            _, y0, _, y1 = copertina._ingombro(ass=ass)
        self.assertGreaterEqual(y0 - copertina.SOTTO_LOGO - copertina.LOGO_Y - copertina.ALTO_LOGO - copertina.SOTTO_LOGO,
                                copertina.FOTO_MIN - 10)
        self.assertLessEqual(y1, copertina.BASSO_MAX + 2)


class Crediti(unittest.TestCase):
    def test_post(self):
        by = foto_vere._scheda(pagina(License="cc-by-2.0", LicenseShortName="CC BY 2.0", Artist="<a href='x'>Jane Doe</a> (NASA fan)"))
        pd = foto_vere._scheda(pagina())
        testo = testi_post.fonti_breve(fatti.crediti_testo([by, pd]), [], "en")
        self.assertEqual(testo, "🎥 Video: Wikimedia Commons, Jane Doe via Wikimedia Commons "
                                "(CC BY 2.0, edited, commons.wikimedia.org/?curid=7)")

    def test_carosello(self):
        t = caroselli.credito_post(["NASA, Ham: https://images.nasa.gov/details/x", foto_vere._scheda(pagina())["fonte"]])
        self.assertIn("NASA (public domain)", t)
        self.assertIn("Wikimedia Commons (public domain): Laika 1957", t)
        self.assertEqual(caroselli.credito_post([]), "")


if __name__ == "__main__":
    unittest.main()
