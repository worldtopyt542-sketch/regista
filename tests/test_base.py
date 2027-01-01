"""Test veloci, senza chiavi e senza rete: girano su ogni Pull Request (workflow 'Controlli')."""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import comune, editor, pubblica, scopri  # noqa: E402


class Comune(unittest.TestCase):
    def test_attribuzione_cc_by_ha_link_e_licenza(self):
        t = comune.attribuzione({"licenza": "CC BY", "autore": "NASA Goddard", "titolo": "Sun", "url": "https://youtu.be/x"})
        self.assertIn("https://youtu.be/x", t)
        self.assertIn("CC BY 4.0", t)
        self.assertIn("NASA Goddard", t)

    def test_attribuzione_nasa(self):
        self.assertIn("does not endorse", comune.attribuzione({"licenza": "Public domain", "autore": "NASA"}))

    def test_hashtag_senza_doppioni_e_con_quelli_del_brand(self):
        h = comune.hashtag({"hashtags": ["#space", "space", "#Shorts"]}, {"brand": {"hashtag_fissi": ["#shorts"]}})
        self.assertEqual(h.count("#space"), 1)
        self.assertIn("#shorts", h)

    def test_niente_gta_nel_brand(self):
        cfg = comune.carica(comune.CONFIG, {})
        self.assertNotIn("gta", str(cfg).lower())


class Licenza(unittest.TestCase):
    def test_id_youtube(self):
        self.assertEqual(scopri.id_youtube("https://www.youtube.com/watch?v=em9cqXjEZ60"), "em9cqXjEZ60")
        self.assertEqual(scopri.id_youtube("https://youtu.be/em9cqXjEZ60"), "em9cqXjEZ60")

    def test_twitch_e_altri_siti_rifiutati(self):
        with self.assertRaises(scopri.LicenzaNonLibera):
            scopri.verifica("k", "https://www.twitch.tv/videos/123")

    def test_nasa_ammessa(self):
        self.assertEqual(scopri.verifica(None, "https://images.nasa.gov/details/x")["licenza"], "Public domain")

    def test_youtube_standard_rifiutato(self):
        finto = {"items": [{"status": {"license": "youtube"}, "snippet": {}}]}
        with mock.patch.object(scopri, "_get", return_value=finto):
            with self.assertRaises(scopri.LicenzaNonLibera):
                scopri.verifica("k", "https://youtu.be/em9cqXjEZ60")

    def test_youtube_cc_accettato(self):
        finto = {"items": [{"status": {"license": "creativeCommon"}, "snippet": {"channelTitle": "ESA", "title": "T"}}]}
        with mock.patch.object(scopri, "_get", return_value=finto):
            self.assertEqual(scopri.verifica("k", "https://youtu.be/em9cqXjEZ60")["autore"], "ESA")


class Scopritore(unittest.TestCase):
    def test_scarta_cgi_e_giochi(self):
        for titolo, cat in (("Houdini - Tornado FX Compilation (CGI VFX)", "28"), ("How to Air Roll in Rocket League", "20"),
                            ("Pen spinning Tornado tips", "22"), ("Goanimate Tornado", "1")):
            self.assertFalse(scopri.adatto({"snippet": {"title": titolo, "categoryId": cat}}), titolo)

    def test_accetta_natura_vera(self):
        self.assertTrue(scopri.adatto({"snippet": {"title": "Massive tornado caught on camera", "categoryId": "25"}}))
        self.assertTrue(scopri.adatto({"snippet": {"title": "Humpback whale breach", "categoryId": "15"}}))


class Pubblica(unittest.TestCase):
    def test_senza_mappa_solo_inglese_su_tutti_i_canali(self):
        self.assertIsNone(pubblica.canali_lingua("en", {}))
        self.assertEqual(pubblica.canali_lingua("it", {}), [])
        self.assertFalse(pubblica.ha_destinazione("it", {"canali": {"it": []}}))

    def test_mappa_per_lingua(self):
        cfg = {"canali": {"en": ["a"], "it": ["b"]}}
        self.assertEqual(pubblica.canali_lingua("it", cfg), ["b"])
        self.assertEqual(pubblica.canali_lingua("es", cfg), [])

    def test_ogni_lingua_ha_il_suo_fuso(self):
        _, k_it = pubblica.prossimo_slot("it", set(), {"orari": {"en": {"tz": "America/New_York", "ore": ["12:00"]}}})
        self.assertTrue(k_it.startswith("it|"))

    def test_testi_dal_gruppo(self):
        g = {"fonte": {"licenza": "CC BY", "autore": "A", "url": "u", "titolo": "t"},
             "versioni": {"it": {"titolo": "Ciao", "descrizione": "d", "hashtags": ["#a"]}}}
        titolo, _, tags, credito, lingua = pubblica.testi_gruppo(g, "it")
        self.assertEqual((titolo, tags, lingua), ("Ciao", "#a", "it"))
        self.assertIn("CC BY", credito)


class Editor(unittest.TestCase):
    def test_colore_ass(self):
        self.assertEqual(editor.ass_colore("#FFD400"), "&H0000D4FF")


class Fonti(unittest.TestCase):
    def test_nasa_pesante_prova_la_versione_piu_leggera_e_chiave_rifiutata_si_spegne(self):
        import fonti
        chiamate, scaricati = [], []

        def pixabay(q, usati, chiave):
            chiamate.append(q)
            raise RuntimeError("HTTP 400: [ERROR 400] Invalid API key.")

        def scarica(src, dest, max_mb=200):
            scaricati.append(src)
            if "medium" in src:
                raise RuntimeError("file troppo grande (928 MB)")

        vecchi = fonti.pixabay, fonti.scarica, fonti.pexels, fonti.nasa, fonti.nitida, fonti.esa, fonti.nasa_foto, fonti.svs
        fonti.pixabay, fonti.scarica, fonti.nitida = pixabay, scarica, lambda *a: True
        fonti.esa = fonti.nasa_foto = fonti.svs = lambda q, u: None
        fonti.pexels = lambda q, u, c: None
        fonti.nasa = lambda q, u: {"id": "nasa:x", "src": "a~medium.mp4", "alt": ["a~medium.mp4", "a~small.mp4"],
                                   "credito": "NASA", "fonte": "NASA"}
        fonti.SPENTE.clear()
        try:
            _, info = fonti.trova_clip("jupiter", "stock", set(), {"pixabay": "k"}, "/tmp", 0)
            fonti.trova_clip("saturn", "stock", set(), {"pixabay": "k"}, "/tmp", 1)
        finally:
            fonti.pixabay, fonti.scarica, fonti.pexels, fonti.nasa, fonti.nitida, fonti.esa, fonti.nasa_foto, fonti.svs = vecchi
            fonti.SPENTE.clear()
        self.assertEqual(info["src"], "a~small.mp4")
        self.assertEqual(chiamate, ["jupiter"])  # Pixabay non si riprova dopo la chiave rifiutata


class FormatRiferimenti(unittest.TestCase):
    def test_testata_fissa_e_numero_con_nome(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ass = os.path.join(d, "s.ass")
            editor.scrivi_ass(ass, [[(0, 1, "ciao")]], "#3 Bootes void", 4.0, "Footage: NASA", testata="5 scary things")
            testo = open(ass, encoding="utf-8").read()
        self.assertIn("}5 SCARY THINGS", testo)  # titolo sopra un solo rettangolo
        self.assertIn("\\p1}m 0 0 l", testo)
        self.assertIn("Rank,,0,0,410,,", testo)
        self.assertIn("}#3\\N", testo)  # il numero entra con uno scatto
        self.assertIn("BOOTES VOID", testo)

    def test_titolo_lungo_non_finisce_sotto_il_numero(self):
        """n097 22/12: con 4 righe il "#5" copriva l'ultima. Nei Top 5 il titolo sta in 3 righe, piu' piccolo."""
        lungo = "5 ANIMALI PIONIERI CHE HANNO RAGGIUNTO LO SPAZIO PRIMA DELL'UOMO"
        self.assertEqual(len(editor.righe_testata(lungo, 4, "&H30000000", None)), 5)  # storie: 4 righe + riquadro
        tre = editor.righe_testata(lungo, 4, "&H30000000", None, 3)
        self.assertEqual(len(tre), 4)
        self.assertIn("\\fs", tre[1])
        self.assertNotIn("\\fs", editor.righe_testata("5 SCARY THINGS", 4, "&H30000000", None, 3)[1])


class Scaletta(unittest.TestCase):
    def test_cento_voci_e_ordine(self):
        import fatti
        voci = comune.carica(fatti.SCALETTA, {})["video"]
        self.assertGreaterEqual(len(voci), 100)
        self.assertEqual([v["n"] for v in voci], list(range(1, len(voci) + 1)))
        self.assertTrue(all(len(v["voci"]) == 5 and v["formato"] in ("top5", "storia", "suoni", "scala", "whatif") for v in voci))
        prime = [v["n"] for v in voci if v.get("prima")]
        self.assertEqual([v["n"] for v in fatti.prossime({"scaletta_fatte": [1, 2] + prime}, 2)], [3, 4])
        if prime:  # le voci "prima" passano davanti all'ordine della scaletta
            self.assertEqual(fatti.prossime({"scaletta_fatte": [1, 2]}, 1)[0]["n"], prime[0])
        self.assertTrue(all(v["formato"] == "storia" for v in fatti.prossime({}, 3, "storia")))
        self.assertEqual(fatti.prossime({}, 1, numero=42)[0]["n"], 42)

    def test_storia_senza_numero_a_schermo(self):
        import fatti
        s = {"hook": "h", "hook_query": "q", "finale": "f",
             "items": [{"label": "", "nome": "ANDROMEDA", "testo": "t", "query": "q"},
                       {"label": "#1", "nome": "TON 618", "testo": "t", "query": "q"}]}
        self.assertEqual([x["label"] for x in fatti.segmenti(s)], ["", "", "#1 TON 618", ""])
        self.assertIn("FORMAT STORY", fatti.tema_scaletta({"titolo": "x", "voci": ["a"] * 5, "gancio": "g",
                                                           "formato": "storia"}))


class ClipPulite(unittest.TestCase):
    def test_tiene_solo_il_tratto_pulito_o_scarta(self):
        import subprocess, tempfile, fonti, scrittore
        vecchio = scrittore.gemini
        with tempfile.TemporaryDirectory() as d:
            clip = os.path.join(d, "c.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x240:d=12",
                            "-pix_fmt", "yuv420p", clip], check=True)
            try:
                scrittore.gemini = lambda *a, **k: {"pulito": [False, True, True, True, False, False],
                                                    "centro_x": [0.9, 0.2, 0.3, 0.4, 0.9, 0.9]}
                self.assertAlmostEqual(fonti.pulisci_clip(clip, "k", quadri=6), 0.3, places=2)
                self.assertAlmostEqual(editor.durata(clip), 4.0, delta=0.6)  # da t=3 a t=7: solo fra fotogrammi visti
                scrittore.gemini = lambda *a, **k: {"pulito": [True, False, True, False, False, True]}
                self.assertIsNone(fonti.pulisci_clip(clip, "k", quadri=6))
            finally:
                scrittore.gemini = vecchio
            self.assertEqual([f for f in os.listdir(d) if f.endswith(".jpg")], [])


class FotoNasa(unittest.TestCase):
    def test_foto_diventa_clip_verticale_e_le_piccole_si_scartano(self):
        import subprocess, tempfile, fonti
        with tempfile.TemporaryDirectory() as d:
            for lato, atteso in ((4000, True), (2000, False)):  # 2000x1000: ritaglio 9:16 alto 1000, sgranato
                img, out = os.path.join(d, f"f{lato}.jpg"), os.path.join(d, f"c{lato}.mp4")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s={lato}x{lato // 2}",
                                "-frames:v", "1", img], check=True)
                self.assertEqual(fonti.foto_in_clip(img, out, secondi=2), atteso)
            self.assertAlmostEqual(editor.durata(os.path.join(d, "c4000.mp4")), 2.0, delta=0.2)
            self.assertTrue(fonti.orizzontale(os.path.join(d, "c4000.mp4")))  # la foto larga resta larga


class FontiEsa(unittest.TestCase):
    def test_id_e_mp4(self):
        import fonti
        ricerca = '<a href="/videos/heic1509a/">x</a><a href="/videos/heic1509a/">y</a><a href="/public/videos/eso1907b/">z</a>'
        self.assertEqual(fonti.esa_video_ids(ricerca), ["heic1509a", "eso1907b"])
        pagina = ('<a href="https://cdn.esahubble.org/archives/videos/fulldome_4kmaster/heic1509a.mp4">'
                  '<a href="https://cdn.esahubble.org/archives/videos/medium_podcast/heic1509a.mp4">'
                  '<a href="http://cdn.esahubble.org/archives/videos/hd_1080p25_screen/heic1509a.mp4">')
        self.assertEqual(fonti.esa_mp4(pagina), [
            "https://cdn.esahubble.org/archives/videos/hd_1080p25_screen/heic1509a.mp4",
            "https://cdn.esahubble.org/archives/videos/medium_podcast/heic1509a.mp4"])
        altro = '<a href="https://cdn.eso.org/videos/small_flash/eso1907b.mp4">'
        self.assertEqual(fonti.esa_mp4(altro), ["https://cdn.eso.org/videos/small_flash/eso1907b.mp4"])


class Qualita(unittest.TestCase):
    def test_altezza_utile(self):
        import fonti
        self.assertEqual(fonti.altezza_utile(1920, 1080), 1080)   # orizzontale: conta l'altezza
        self.assertEqual(fonti.altezza_utile(1080, 1920), 1920)   # gia' 9:16
        self.assertEqual(fonti.altezza_utile(720, 1920), 1280)    # verticale stretto: conta la larghezza
        self.assertLess(fonti.altezza_utile(1280, 720), fonti.MIN_VIDEO)  # 720p: troppo sgranato

    def test_sfondo_generato(self):
        import animazione
        a = animazione.immagine(3, h=192, w=108)
        self.assertEqual(a.shape, (192, 108, 3))
        self.assertGreater(a.max(), 100)  # non e' un'immagine nera

    def test_pianeti_generati(self):
        import pianeti, numpy as np
        self.assertEqual(pianeti.riconosci("Saturn rings close up"), "saturn")
        self.assertEqual(pianeti.riconosci("tempesta su Giove"), "jupiter")
        self.assertIsNone(pianeti.riconosci("black hole"))
        tex = pianeti.texture("saturn")
        self.assertTrue(np.allclose(tex[:, 0], tex[:, -1], atol=0.05))  # niente cucitura sulla sfera
        f = pianeti.fotogramma(tex, pianeti.stelle(0, 192, 108), 0.3, anelli=True, atm=(1, 0.9, 0.6))
        self.assertEqual(f.shape, (192, 108, 3))
        self.assertGreater(f[96, 54].mean(), 60)  # al centro c'e' il pianeta illuminato

    def test_svs_sceglie_filmati_nitidi(self):
        import fonti
        mov = lambda u, w, h: {"type": "media", "instance": {"url": u, "media_type": "Movie", "width": w, "height": h}}
        pagina = {"media_groups": [{"items": [mov("http://svs/a_720p.mp4", 1280, 720), mov("http://svs/a_2160p.mp4", 3840, 2160),
                                              mov("http://svs/a_1080p.mp4", 1920, 1080), mov("http://svs/a_8k.mp4", 7680, 4320),
                                              {"type": "media", "instance": {"url": "http://svs/a.png", "media_type": "Image",
                                                                             "width": 3840, "height": 2160}}]}]}
        self.assertEqual(fonti.svs_mp4(pagina), ["https://svs/a_1080p.mp4", "https://svs/a_2160p.mp4"])


class LookVariato(unittest.TestCase):
    def test_varianti_ruotano(self):
        import fatti, json
        cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json")))
        a, b = fatti.variante(cfg, 0), fatti.variante(cfg, 1)
        self.assertNotEqual(a["palette"], b["palette"])
        self.assertNotEqual(a["musica"], b["musica"])
        self.assertIn(a["palette"], editor.PALETTE)
        self.assertTrue(a["avatar"] and b["avatar"])  # avatar_ogni 1: la navicella in tutti i video (feedback 03/12)

    def test_musica_avatar_copertina(self):
        import tempfile, musica, robot, copertina
        with tempfile.TemporaryDirectory() as d:
            for tema in musica.TEMI:
                musica.genera(tema, 3, os.path.join(d, tema + ".wav"))
                self.assertAlmostEqual(editor.durata(os.path.join(d, tema + ".wav")), 3, delta=0.2)
            self.assertEqual(robot.disegna(2).shape, (robot.LATO_H, robot.LATO_W, 4))
            img = os.path.join(d, "f.png")
            subprocess_run = __import__("subprocess").run
            subprocess_run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=1080x1920", "-frames:v", "1",
                            img], check=True)
            out = copertina.crea(img, "5 Largest Stars in the Universe", os.path.join(d, "c.jpg"), "aurora", pulita=True)
            self.assertTrue(os.path.getsize(out) > 10000)

    def test_logo_col_colore_del_video(self):
        import tempfile, logo
        with tempfile.TemporaryDirectory() as d:
            a = logo.bollino("#FFD400", os.path.join(d, "a.png"), lato=120)
            b = logo.bollino("#00E5FF", os.path.join(d, "b.png"), lato=120)
            self.assertNotEqual(open(a, "rb").read(), open(b, "rb").read())
            s = logo.scritta("Planet Off Scale", "#FF4FD8", out=os.path.join(d, "s.png"))
            self.assertTrue(os.path.getsize(s) > 5000)
            self.assertEqual(sorted(os.listdir(d)), ["a.png", "b.png", "s.png"])  # niente file di lavoro lasciati
        self.assertEqual(logo._righe("Planet Off Scale"), ("PLANET", "OFF SCALE"))


class BotCondiviso(unittest.TestCase):
    """Proprietario (1) + amico (2): richiesta d'accesso, ✅ dell'amico, 👍 e vocale di risposta come feedback."""

    def giro(self, d, updates):
        inviati = []
        risposta = mock.Mock()
        risposta.json.return_value = {"result": updates}
        with mock.patch.object(pubblica, "STATO", os.path.join(d, "pubblica.json")), \
                mock.patch.object(pubblica, "RADICE", d), mock.patch.object(comune, "PRONTE", os.path.join(d, "pronte")), \
                mock.patch.object(pubblica.requests, "get", return_value=risposta), \
                mock.patch.object(pubblica, "_tg", side_effect=lambda tok, m, **k: inviati.append((m, k)) or {}), \
                mock.patch.object(pubblica, "ora_limite", return_value=False), \
                mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "x"}):  # ora_limite: dopo le 15 il video usciva da solo
            pubblica.main()  # e il test falliva ogni pomeriggio (l'orario-limite ha i suoi test in test_senza_ok)
        return inviati, comune.carica(os.path.join(d, "pubblica.json"), {})

    def test_flusso(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            comune.salva(os.path.join(d, "archivio.json"), {"chat_id": 1})
            g = {"id": "g1", "titolo": "Big stars", "versioni": {"en": {"titolo": "t", "file_id": "F", "msg": "1:10",
                                                                         "copie": ["2:20"]}},
                 "msg_bottoni": "1:11", "msg_tutti": ["1:11", "2:21"]}
            comune.salva(os.path.join(d, "pronte", "g1.json"), g)
            amico = {"id": 2, "first_name": "Fra"}
            inviati, st = self.giro(d, [{"update_id": 1, "message": {"message_id": 5, "chat": {"id": 2, "type": "private"},
                                                                       "from": amico, "text": "/start"}}])
            self.assertIn("2", st["richieste"])
            self.assertTrue(any("auth:2" in str(k) for m, k in inviati))
            # il proprietario autorizza, l'amico approva, mette 👍 e risponde con un vocale
            q = lambda uid, chat, dato, chi: {"update_id": uid, "callback_query": {"id": "q", "data": dato, "from": chi,
                                              "message": {"message_id": 99, "chat": {"id": chat}}}}
            inviati, st = self.giro(d, [
                q(2, 1, "auth:2", {"id": 1, "first_name": "Jaja"}),
                q(3, 2, "ok:g1", amico), q(4, 2, "su:g1", amico),
                {"update_id": 5, "message": {"message_id": 30, "chat": {"id": 2, "type": "private"}, "from": amico,
                                             "voice": {"file_id": "V"}, "reply_to_message": {"message_id": 20}}}])
            self.assertIn("2", st["membri"])
            self.assertIn("g1", st["gruppi_fatti"])
            modificati = {(k["chat_id"], k["message_id"]) for m, k in inviati if m == "editMessageReplyMarkup"}
            self.assertTrue({("1", "11"), ("2", "21")} <= modificati)  # bottoni aggiornati per entrambi
            self.assertEqual([f.get("voto") for f in st["feedback"]], ["su", None])
            self.assertEqual(st["feedback"][1]["gruppo"], "g1")
            self.assertEqual(st["feedback"][1]["audio"], "V")

    def test_piace_a_entrambi_e_issue_con_un_solo_ok(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            comune.salva(os.path.join(d, "archivio.json"), {"chat_id": 1})
            comune.salva(os.path.join(d, "pubblica.json"), {"membri": {"2": "Fra"}})
            comune.salva(os.path.join(d, "pronte", "g1.json"), {"id": "g1", "titolo": "t", "versioni": {"en": {}},
                                                                "msg_tutti": ["1:11", "2:21"]})
            comune.salva(os.path.join(d, "linee_guida.json"), {"proposte": {"p1": {"titolo": "x", "testo": "y", "msg": ["1:7", "2:8"]}}})
            q = lambda uid, chat, dato: {"update_id": uid, "callback_query": {"id": "q", "data": dato, "from": {"id": chat, "first_name": f"U{chat}"},
                                                                             "message": {"message_id": 9, "chat": {"id": chat}}}}
            with mock.patch.object(comune, "LINEE_GUIDA", os.path.join(d, "linee_guida.json")), \
                    mock.patch.object(comune, "apri_issue", return_value=(77, "https://x/77")) as issue:
                inviati, st = self.giro(d, [q(1, 1, "su:g1"), q(2, 2, "su:g1"), q(3, 2, "dev:p1"), q(4, 1, "dev:p1")])
            self.assertTrue(any("Piace a tutti e due" in str(k) for m, k in inviati))
            self.assertEqual(issue.call_count, 1)  # il secondo ✅ non apre un'altra Issue
            self.assertIn("#77", st["proposte_fatte"]["p1"])

    def test_rimanda_i_video_in_sospeso_a_tutti(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            comune.salva(os.path.join(d, "archivio.json"), {"chat_id": 1})
            comune.salva(os.path.join(d, "pubblica.json"), {"membri": {"2": "Fra"}, "gruppi_fatti": ["g0"]})
            for gid in ("g0", "g1", "g2"):
                comune.salva(os.path.join(d, "pronte", gid + ".json"), {"id": gid, "titolo": gid, "versioni": {"en": {"file_id": "F" + gid}}})
            msg = {"update_id": 1, "message": {"message_id": 5, "chat": {"id": 2, "type": "private"}, "from": {"id": 2}, "text": "/rimanda 5"}}
            n = iter(range(100, 200))
            inviati = []
            def finto(tok, m, **k):
                inviati.append((m, k))
                return {"message_id": next(n)}
            risposta = mock.Mock()
            risposta.json.return_value = {"result": [msg]}
            with mock.patch.object(pubblica, "STATO", os.path.join(d, "pubblica.json")), \
                    mock.patch.object(pubblica, "RADICE", d), mock.patch.object(comune, "PRONTE", os.path.join(d, "pronte")), \
                    mock.patch.object(pubblica.requests, "get", return_value=risposta), mock.patch.object(pubblica, "_tg", side_effect=finto), \
                    mock.patch.object(pubblica, "ora_della_proposta", return_value=False), \
                    mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "x"}):  # dopo le 13:00 la proposta del giorno li rimanderebbe
                pubblica.main()
            st = comune.carica(os.path.join(d, "pubblica.json"), {})
            video = [k["chat_id"] for m, k in inviati if m == "sendVideo"]
            self.assertEqual(sorted(video), [1, 1, 2, 2])  # g1 e g2 a entrambi, g0 (gia' deciso) no
            self.assertEqual(set(st["extra"]), {"g1", "g2"})
            self.assertEqual(len(st["extra"]["g1"]["bottoni"]), 2)

    def test_account_buffer_per_lingua(self):
        cfg = {"servizio": "buffer", "canali": {"en": [], "it": [], "es": []}}
        with mock.patch.dict(os.environ, {"BUFFER_API_KEY_IT": "k-it"}):
            self.assertTrue(pubblica.ha_destinazione("it", cfg))
            self.assertIsNone(pubblica.canali_lingua("it", cfg))  # tutti i canali dell'account IT
        with mock.patch.dict(os.environ, {"BUFFER_API_KEY_IT": ""}):
            self.assertFalse(pubblica.ha_destinazione("it", cfg))
            self.assertIsNone(pubblica.canali_lingua("en", cfg))

    def test_url_con_caratteri_strani(self):
        import fonti
        u = fonti.url_pulito("https://svs.gsfc.nasa.gov/vis/a010000/Earth\u2019s view.mp4\n")
        self.assertEqual(u, "https://svs.gsfc.nasa.gov/vis/a010000/Earth%E2%80%99s%20view.mp4")
        self.assertEqual(fonti.url_pulito("https://a.b/x.mp4?a=1&b=%20"), "https://a.b/x.mp4?a=1&b=%20")

    def test_fonte_giu_si_spegne_dopo_3_errori(self):
        import fonti
        fonti.SPENTE.discard("svs"); fonti.GUASTI.clear()
        with mock.patch.object(fonti, "svs", side_effect=RuntimeError("HTTP 503: down")) as finto, \
                mock.patch.object(fonti, "ordine_fonti", return_value=["svs"]):
            for _ in range(5):
                with self.assertRaises(RuntimeError):
                    fonti._trova_clip("sun", "nasa", set(), {}, "/tmp", 0)
        self.assertEqual(finto.call_count, 3)
        fonti.SPENTE.discard("svs"); fonti.GUASTI.clear()

    def test_rete_riprova_dopo_connection_reset(self):
        import telegram, requests as rq
        chiamate = []

        def fai():
            chiamate.append(1)
            if len(chiamate) < 3:
                raise rq.exceptions.ConnectionError("Connection reset by peer")
            return "ok"
        with mock.patch("time.sleep"):
            self.assertEqual(telegram.rete(fai), "ok")
        self.assertEqual(len(chiamate), 3)
    def test_ffmpeg_con_byte_non_utf8_non_si_blocca(self):
        # un filmato con metadati in un'altra codifica faceva saltare un video intero (UnicodeDecodeError)
        import editor
        out = editor.run(["python3", "-c", "import sys; sys.stdout.buffer.write(b'ok \\xce\\x28')"])
        self.assertTrue(out.startswith("ok"))

    def test_avvisi_scadenze(self):
        import datetime as dt
        lista = [{"cosa": "Chiave X", "scade": "2027-12-04", "come": "rinnova"}]
        f = lambda giorno, gia=(): pubblica.scadenze_da_avvisare(lista, dt.date.fromisoformat(giorno), list(gia))
        self.assertEqual(f("2027-11-05"), [])  # 29 giorni: ancora niente
        primo = f("2027-11-27")  # 7 giorni prima
        self.assertIn("tra 7 giorni", primo[0][1])
        self.assertEqual(f("2027-11-30", [primo[0][0]]), [])  # stessa soglia: niente doppioni
        self.assertIn("domani", f("2027-12-03", [primo[0][0]])[0][1])
        self.assertIn("oggi", f("2027-12-04")[0][1])
        self.assertIn("da 2 giorni", f("2027-12-06")[0][1])  # scaduta: ogni giorno

    def test_proposta_giornaliera_anche_senza_voti(self):
        import tempfile, datetime as dt
        with tempfile.TemporaryDirectory() as d:
            comune.salva(os.path.join(d, "archivio.json"), {"chat_id": 1})
            comune.salva(os.path.join(d, "pubblica.json"), {"membri": {"2": "Fra"}, "ultima_proposta": "2000-01-01",
                                                            "feedback": [{"gruppo": "g1", "chat": 1, "chi": "A", "voto": "su"},
                                                                         {"gruppo": "g3", "chat": 2, "chi": "F", "voto": "giu"}]})
            for gid in ("g1", "g2", "g3"):
                comune.salva(os.path.join(d, "pronte", gid + ".json"), {"id": gid, "titolo": gid, "versioni": {"en": {"file_id": "F"}}})
            cfg = {"pubblica": {"proposta_giornaliera": {"ora": "00:00", "quanti": 5}}}
            comune.salva(os.path.join(d, "config.json"), cfg)
            n = iter(range(100, 300))
            inviati = []
            risposta = mock.Mock()
            risposta.json.return_value = {"result": []}
            with mock.patch.object(pubblica, "STATO", os.path.join(d, "pubblica.json")), \
                    mock.patch.object(pubblica, "CONFIG", os.path.join(d, "config.json")), \
                    mock.patch.object(pubblica, "RADICE", d), mock.patch.object(comune, "PRONTE", os.path.join(d, "pronte")), \
                    mock.patch.object(pubblica.requests, "get", return_value=risposta), \
                    mock.patch.object(pubblica, "_tg", side_effect=lambda t, m, **k: inviati.append((m, k)) or {"message_id": next(n)}), \
                    mock.patch("carosello._tg", side_effect=lambda t, m, **k: inviati.append((m, k)) or {"message_id": next(n)}), \
                    mock.patch("comune.look_ok", lambda g: True), \
                    mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "x"}):
                pubblica.main()
                gia = len(inviati)
                pubblica.main()  # stesso giorno: non riparte
            testi = [k.get("text", "") for m, k in inviati if m == "sendMessage"]
            proposta = [t for t in testi if t.startswith("🏆")]
            self.assertEqual(len(proposta), 2)  # una per membro
            self.assertIn("i primi 1 hanno gia' un 👍", proposta[0])
            # Fra 14/12: la proposta apre il carosello di /vota: prima il 👍 (ne basta uno), poi il mai votato, il 👎 in fondo
            coda = comune.carica(os.path.join(d, "pubblica.json"), {})["carosello"]["1"]
            self.assertEqual((coda.get("mostrato") or {}).get("gid"), "g1")
            self.assertEqual(coda["coda"], ["g1", "g2", "g3"])
            self.assertEqual(len(inviati), gia)

    def test_scarta_vecchi(self):
        st = {"gruppi_fatti": ["x"], "in_attesa": [], "feedback": [], "carosello": {"1": {"coda": ["a", "b"]}}}
        tutti = {k: {"id": k, "titolo": k, "creato": c, "versioni": {"en": {"file_id": "F"}}}
                 for k, c in (("a", "2026-12-01T10:00"), ("b", "2026-12-04T12:00"), ("x", "2026-11-01T00:00"))}
        self.assertEqual(pubblica.scarta_vecchi(st, tutti, "2026-12-04T11:51"), 1)
        self.assertIn("a", st["gruppi_fatti"])
        self.assertEqual(st["carosello"]["1"]["coda"], ["b"])

    def test_classifica_prima_cio_che_piace_a_tutti(self):
        st = {"gruppi_fatti": [], "in_attesa": [], "feedback": [
            {"gruppo": "a", "chat": 1, "chi": "A", "voto": "su"},
            {"gruppo": "b", "chat": 1, "chi": "A", "voto": "su"}, {"gruppo": "b", "chat": 2, "chi": "F", "voto": "su"},
            {"gruppo": "c", "chat": 1, "chi": "A", "voto": "su"}, {"gruppo": "c", "chat": 2, "chi": "F", "voto": "giu"}]}
        tutti = {k: {"id": k, "titolo": k, "versioni": {"en": {"file_id": "F"}}} for k in "abcd"}
        self.assertEqual([g["id"] for g in pubblica.classifica(st, tutti, [1, 2])], ["b", "a"])

    def test_variante_evita_cio_che_non_piace(self):
        import fatti
        cfg = comune.carica(comune.CONFIG, {})
        with mock.patch.object(comune, "linee_guida", return_value={"stile": {"palette_evitare": ["oro"], "avatar": False}}):
            for k in range(10):
                v = fatti.variante(cfg, k)
                self.assertNotEqual(v["palette"], "oro")
                self.assertFalse(v["avatar"])


class Top5Lingue(unittest.TestCase):
    def test_crea_un_video_per_lingua_con_voce_tradotta(self):
        import top5
        voci = [f"Number {5 - i}: boom" for i in range(5)]
        scelta = {"titolo": "Top", "items": [{"inizio": i * 20, "fine": i * 20 + 6} for i in range(5)]}
        voce = {"gancio": "Wait", "voci": voci, "titolo": "Top 5 launches", "descrizione": "d", "hashtags": ["#space"]}
        it = {"gancio": "Aspetta", "voci": [f"Numero {5 - i}: bum" for i in range(5)], "titolo": "Top 5 lanci",
              "descrizione": "d", "hashtags": ["#spazio"]}
        dette = []
        with mock.patch.object(top5.scrittore, "gemini", side_effect=[scelta, voce]), \
                mock.patch.object(top5.scrittore, "traduci", return_value={"it": it}) as tr, \
                mock.patch.object(top5.sorgenti, "scarica_pezzo", side_effect=lambda u, a, b, out: out), \
                mock.patch.object(top5.editor, "run"), mock.patch.object(top5.editor, "unisci"), \
                mock.patch.object(top5.editor, "scrivi_ass"), mock.patch.object(top5.editor, "durata", return_value=1.5), \
                mock.patch.object(top5.editor, "voce_ai", side_effect=lambda f, v, m: dette.append((v, f)) or []):
            out = top5.crea("u", {"titolo": "x", "canale": "c"}, [], [], "k", "/tmp",
                            lingue={"en": {"nome": "English", "voce": "en-V"}, "it": {"nome": "Italiano", "voce": "it-V"}})
        self.assertEqual(set(out), {"en", "it"})
        self.assertEqual(out["it"][1]["titolo"], "Top 5 lanci")
        self.assertEqual(tr.call_args[0][2], {"it": "Italiano"})
        self.assertIn(("it-V", "Aspetta Numero 5: bum"), dette)
        self.assertEqual(len([v for v, _ in dette if v == "it-V"]), 5)


class YoutubeDiretto(unittest.TestCase):
    ENV = {"YT_CLIENT_ID": "id", "YT_CLIENT_SECRET": "s", "YT_REFRESH_TOKEN_IT": "r"}

    def test_attivo_solo_con_i_secret_della_lingua(self):
        import youtube_diretto
        with mock.patch.dict(os.environ, self.ENV):
            os.environ.pop("YT_REFRESH_TOKEN_ES", None)
            self.assertTrue(youtube_diretto.attivo("it"))
            self.assertFalse(youtube_diretto.attivo("es"))

    def test_metadati_short(self):
        import youtube_diretto
        m = youtube_diretto.metadati("<b>" + "x" * 120, "desc", ["#space"], "public", "it")
        self.assertEqual(len(m["snippet"]["title"]), 100)
        self.assertNotIn("<", m["snippet"]["title"])
        self.assertIn("#Shorts", m["snippet"]["description"])
        self.assertEqual(m["snippet"]["tags"], ["space"])

    def test_youtube_diretto_e_il_resto_su_buffer(self):
        import buffer, youtube_diretto
        cfg = {"diretto": ["youtube"], "piattaforme": ["tiktok", "instagram", "youtube"], "canali": {}}
        with mock.patch.dict(os.environ, self.ENV), \
                mock.patch.object(youtube_diretto, "carica", return_value="abc") as yt, \
                mock.patch.object(buffer, "pubblica", return_value=[{"servizio": "tiktok", "ok": True, "id": "b1"}]) as bf, \
                mock.patch.object(pubblica, "url_pubblico", return_value="https://x/v.mp4"):
            esiti = __import__("json").loads(pubblica.pubblica_buffer("v.mp4", "T", "d", "#a", "c", "it", cfg))
        self.assertEqual(yt.call_args[0][4], "it")
        self.assertEqual(bf.call_args[0][3], ["tiktok", "instagram"])
        self.assertEqual({e["servizio"] for e in esiti}, {"youtube", "tiktok"})

    def test_senza_secret_tutto_su_buffer(self):
        import buffer
        cfg = {"diretto": ["youtube"], "piattaforme": ["tiktok", "youtube"], "canali": {}}
        env = {k: "" for k in self.ENV}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(buffer, "pubblica", return_value=[{"servizio": "youtube", "ok": True, "id": "b"}]) as bf, \
                mock.patch.object(pubblica, "url_pubblico", return_value="u"):
            pubblica.pubblica_buffer("v.mp4", "T", "d", "#a", "c", "it", cfg)
        self.assertEqual(bf.call_args[0][3], ["tiktok", "youtube"])


class VideoCorti(unittest.TestCase):
    def _script(self, n):
        it = [{"label": f"#{5 - i}", "nome": "X", "testo": " ".join(["w"] * n), "query": "q"} for i in range(5)]
        return {"titolo": "t", "descrizione": "d", "hook": "a b c d e f g h", "finale": "like and follow for more",
                "items": it, "hashtags": ["#a"]}

    def test_testo_da_30_40_secondi_accettato(self):
        import scrittore
        self.assertFalse([e for e in scrittore.valida(self._script(12)) if "parole" in e])  # 73 parole

    def test_testo_lungo_rifiutato(self):
        import scrittore
        self.assertTrue([e for e in scrittore.valida(self._script(20)) if "parole" in e])  # 113 parole


class ScaleCheck(unittest.TestCase):
    def test_catalogo_e_scaletta(self):
        import scala, json
        cat = scala.catalogo()
        self.assertEqual(cat["earth"]["km"], 12756)
        for k, o in cat.items():
            self.assertTrue(o["fonte"].startswith("https://"), k)
            self.assertEqual(set(o["nome"]), {"en", "it", "es"}, k)
        voci = [v for v in json.load(open(os.path.join(comune.RADICE, "scaletta.json")))["video"] if v["formato"] == "scala"]
        self.assertTrue(voci)
        for v in voci:  # 5 oggetti del catalogo, dal piu' piccolo al piu' grande
            km = [cat[k]["km"] for k in v["voci"]]
            self.assertEqual(len(km), 5)
            self.assertEqual(km, sorted(km), v["titolo"])

    def test_misura_e_ricerca(self):
        import scala
        self.assertEqual(scala.misura(12756), "12\u2009756 km")
        self.assertTrue(scala.misura(1e9).startswith("~"))
        self.assertEqual(scala.cerca("Quanto e' grande Giove?"), "jupiter")

    def test_fotogramma_non_esplode_coi_giganti(self):
        import scala
        cat = scala.catalogo()
        ogg = [cat[k] for k in ("earth", "sun", "vycma")]
        xs = scala.posizioni(ogg)
        sp = [scala._sfera(o["colore"], 200, o.get("stella")) for o in ogg]
        f = scala.ImageFont.truetype(scala.FONT, 40)
        for i in range(3):
            cx, kmpx = scala.camera(ogg, xs, i)
            img = scala.fotogramma(ogg, xs, cx, kmpx, scala._stelle(), sp, f)
            self.assertEqual(img.size, (1080, 1920))


class SpaceSounds(unittest.TestCase):
    def test_suono_nasa_tagliato_sul_punto_forte(self):
        import fonti, subprocess, tempfile
        d = tempfile.mkdtemp()
        src = os.path.join(d, "s.wav")  # 2 s di silenzio, poi 3 s di tono
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-t", "2", "-i", "anullsrc=r=44100:cl=mono", "-f", "lavfi",
                        "-i", "sine=f=440:d=3", "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1", src],
                       check=True, capture_output=True)
        self.assertGreaterEqual(fonti.punto_forte(src), 1.5)
        voci = [{"data": [{"nasa_id": "x1", "title": "Saturn radio"}], "href": "h"}]
        with mock.patch.object(fonti, "_get_json", side_effect=[{"collection": {"items": voci}}, ["http://a/x1~orig.wav"]]), \
                mock.patch.object(fonti, "scarica", side_effect=lambda u, dest, max_mb=0: __import__("shutil").copy(src, dest)):
            wav, info = fonti.nasa_suono("Saturn radio", set(), os.path.join(d, "out.wav"), 3.0)
        self.assertTrue(wav and os.path.getsize(wav) > 10000)
        self.assertAlmostEqual(editor.durata(wav), 3.0, delta=0.15)
        self.assertEqual(info["credito"], "NASA")
        self.assertIn("images.nasa.gov/details/x1", info["fonte"])
        out = editor.voce_e_suono(src, wav, os.path.join(d, "vs.m4a"))
        self.assertAlmostEqual(editor.durata(out), 5 + 0.25 + 3.0, delta=0.3)

    def test_tema_suoni(self):
        import fatti
        t = fatti.tema_scaletta({"titolo": "T", "voci": list("abcde"), "gancio": "g", "formato": "suoni"})
        self.assertIn("SPACE SOUNDS", t)


if __name__ == "__main__":
    unittest.main()
