# Buffer gratuito: poche richieste al mese e un video YouTube ogni 24 ore per canale (22/12)
import datetime as dt, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ammiraglia, buffer, caroselli, pubblica, statistiche

ORA = dt.datetime(2026, 12, 22, 18, 0, tzinfo=dt.timezone.utc)  # 19:00 in Italia
CFG = {"piattaforme": ["tiktok", "instagram", "youtube"],
       "orari": {"it": {"tz": "Europe/Rome", "ore": ["07:45", "18:30"]}},
       "youtube_buffer": {"ore": 24.25, "orari": {"it": "18:30"}}}


def gruppo(gid, voto=50):
    return {"id": gid, "revisione": {"punteggio": voto}, "versioni": {"it": {"file_id": "f" + gid, "titolo": gid}}}


def stato(**k):
    return dict({"programmati": [], "log": [], "slot_usati": [], "gruppi_fatti": []}, **k)


class Risposta:
    text = ""

    def __init__(self, j, h=None, codice=200):
        self.j, self.headers, self.status_code = j, h or {}, codice

    def json(self):
        return self.j


class Limiti(unittest.TestCase):
    def setUp(self):
        for d in (buffer.CANALI, statistiche.LETTI):
            d.clear()
        p = mock.patch.dict(os.environ, {"BUFFER_API_KEY_IT": "x"})
        p.start()
        self.addCleanup(p.stop)

    def test_gql_dice_quanto_aspettare(self):
        r = Risposta({"errors": [{"message": "Too many", "extensions": {"code": "RATE_LIMIT_EXCEEDED", "window": "30d"}}]},
                     {"Retry-After": "311353"}, 429)
        with mock.patch.object(buffer.requests, "post", return_value=r), self.assertRaises(buffer.LimiteBuffer) as e:
            buffer.gql("{x}")
        self.assertEqual((e.exception.attesa, e.exception.finestra), (311353, "30d"))

    def test_canali_letti_una_volta(self):
        dati = [{"account": {"organizations": [{"id": "o"}]}},
                {"channels": [{"id": "c", "service": "tiktok", "isDisconnected": False}]}]
        with mock.patch.object(buffer, "CHIAVE", "segreta"), mock.patch.object(buffer, "gql", side_effect=dati) as g:
            self.assertEqual(buffer.canali(), buffer.canali())
            self.assertEqual(g.call_count, 2)
        self.assertNotIn("segreta", str(buffer.CANALI))

    def test_metriche_a_blocchi_una_volta_al_giorno(self):
        letti = {f"p{i}": {"id": f"p{i}", "channelService": "tiktok", "metrics": [{"type": "views", "value": i}]} for i in range(50)}
        stat = {"post": {str(i): {"lingua": "it", "data": ORA.isoformat(), "buffer": [f"p{i}"], "metriche": {}, "yt": []}
                         for i in range(50)}}
        with mock.patch.object(buffer, "post_recenti", return_value=letti) as g, mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": ""}):
            statistiche.aggiorna_metriche(stat, ORA)
            statistiche.LETTI.clear()
            statistiche.aggiorna_metriche(stat, ORA + dt.timedelta(hours=2))
        self.assertEqual(g.call_count, 1)
        self.assertEqual(stat["post"]["7"]["views"], 7)

    def test_lingua_ferma_sposta_e_non_perde(self):
        st = stato(programmati=[{"gruppo": "a", "lingua": "it", "slot": "s1", "quando": ORA.isoformat()}])
        fino = pubblica.ferma(st, "it", 3 * 86400, ORA)
        self.assertEqual(pubblica.sposta_fermi(st, CFG, ORA), 1)
        self.assertGreaterEqual(dt.datetime.fromisoformat(st["programmati"][0]["quando"]), fino)

    def test_carosello_fermato_si_riprova(self):
        car = {"id": "c1", "creato": "2026-12-20T00:00:00", "lingue": {"it": {
            "titolo": "Le meraviglie dello spazio", "instagram": ["u"], "tiktok": ["u"]}}}
        st = stato(caroselli={"c1": {"ok": True, "fatti": {"it": {"data": ORA.isoformat(), "esiti": [
            {"ok": False, "errore": "Too many requests"}]}}}})
        with mock.patch.object(caroselli, "carica_tutti", return_value={"c1": car}), \
                mock.patch.object(buffer, "pubblica_carosello", return_value=[{"servizio": "instagram", "ok": True, "id": "1"}]):
            self.assertEqual(len(caroselli.giro(st, CFG, ORA, {"caroselli": {"attivo": True}})), 1)


class Coda(unittest.TestCase):
    setUp = Limiti.setUp

    def test_esce_il_migliore_ogni_24_ore(self):
        tutti = {g["id"]: g for g in (gruppo("a", 60), gruppo("b", 80))}
        st = stato(yt_invii={"it": (ORA - dt.timedelta(hours=23)).isoformat()})
        for g in tutti:
            pubblica.in_coda_yt(st, g, "it")
            pubblica.in_coda_yt(st, g, "it")  # mai doppi
        self.assertEqual(pubblica.giro_youtube(st, tutti, CFG, ORA), [])
        self.assertEqual(pubblica.giro_youtube(st, tutti, CFG, ORA + dt.timedelta(hours=2)), [("it", "b")])
        self.assertEqual(st["programmati"][0]["solo"], ["youtube"])
        self.assertEqual([x["gruppo"] for x in st["yt_coda"]["it"]], ["a"])
        self.assertEqual(pubblica.giro_youtube(st, tutti, CFG, ORA + dt.timedelta(hours=2)), [])

    def test_canale_collegato_smaltisce_la_coda(self):  # senza Buffer: niente limite di 24 ore, ne' stop di Buffer
        import youtube_diretto
        cfg = dict(CFG, diretto=["youtube"])
        env = {"YT_CLIENT_ID": "i", "YT_CLIENT_SECRET": "s", "YT_REFRESH_TOKEN_IT": "r"}
        tutti = {g["id"]: g for g in (gruppo("a", 60), gruppo("b", 80))}
        st = stato(yt_coda={"it": [{"gruppo": "a"}, {"gruppo": "b"}]},
                   buffer_fermo={"it": (ORA + dt.timedelta(days=3)).isoformat()})
        mezzogiorno = ORA.replace(hour=11, minute=0)
        with mock.patch.dict(os.environ, env):
            self.assertEqual(pubblica.giro_youtube(st, tutti, cfg, ORA.replace(hour=2)), [])  # di notte no
            self.assertEqual(pubblica.giro_youtube(st, tutti, cfg, mezzogiorno), [("it", "b")])
            quando = st["programmati"][0]["quando"]
            pubblica.sposta_fermi(st, cfg, mezzogiorno)
            self.assertEqual(st["programmati"][0]["quando"], quando)
            st["programmati"].clear()
            st["yt_invii"] = {"it": mezzogiorno.isoformat()}
            self.assertEqual(pubblica.giro_youtube(st, tutti, cfg, mezzogiorno + dt.timedelta(hours=2)), [])
            self.assertEqual(pubblica.giro_youtube(st, tutti, cfg, mezzogiorno + dt.timedelta(hours=5)), [("it", "a")])

    def test_video_rimasto_privato_torna_a_buffer(self):
        import diretto, youtube_diretto, tempfile
        env = {"YT_CLIENT_ID": "i", "YT_CLIENT_SECRET": "s", "YT_REFRESH_TOKEN_IT": "r"}
        ok = mock.Mock(status_code=200, headers={"Location": "u"})
        su = mock.Mock(status_code=200)
        su.json.return_value = {"id": "x1", "status": {"privacyStatus": "private"}}
        with tempfile.NamedTemporaryFile() as f, mock.patch.dict(os.environ, env), mock.patch.object(diretto, "STATO", {}), \
             mock.patch.object(youtube_diretto, "accesso", return_value="t"), \
             mock.patch.object(youtube_diretto.requests, "post", return_value=ok) as post, \
             mock.patch.object(youtube_diretto.requests, "put", return_value=su):
            self.assertTrue(youtube_diretto.attivo("it"))
            self.assertRaises(RuntimeError, youtube_diretto.carica, f.name, "T", "d", [], "it")
            self.assertEqual(post.call_args.kwargs["json"]["snippet"]["categoryId"], "28")
            self.assertFalse(youtube_diretto.attivo("it"))

    def test_buffer_chiude_youtube_un_solo_avviso(self):
        errore = RuntimeError("Buffer: youtube: InvalidInputError: Automatic publishing to YouTube is not available on the Free plan right now.")
        st = stato(yt_coda={"it": [{"gruppo": "a"}]})
        chiuso, avviso = pubblica.yt_chiuso(st, "it", errore, ORA)
        self.assertTrue(chiuso and "YouTube fermo" in avviso)
        self.assertEqual(pubblica.yt_chiuso(st, "hi", errore, ORA), (True, None))
        self.assertEqual(pubblica.yt_chiuso(st, "it", RuntimeError("altro"), ORA), (False, None))
        tutti = {"a": gruppo("a")}
        self.assertEqual(pubblica.giro_youtube(st, tutti, CFG, ORA + dt.timedelta(hours=3)), [])  # non ogni 3 ore
        self.assertEqual(pubblica.giro_youtube(st, tutti, CFG, ORA + dt.timedelta(hours=24.5)), [("it", "a")])

    def test_video_legato_a_una_data_passa_davanti(self):
        tutti = {"a": dict(gruppo("a", 10), scaletta=122), "b": gruppo("b", 90)}
        cfg = dict(CFG, youtube_buffer=dict(CFG["youtube_buffer"], prima=[{"numero": 122, "fino": "2026-12-22"}]))
        for quando, atteso in ((ORA, "a"), (ORA + dt.timedelta(days=1), "b")):
            st = stato(yt_invii={"it": "2000-01-01T00:00:00+00:00"}, yt_coda={"it": [{"gruppo": "a"}, {"gruppo": "b"}]})
            self.assertEqual(pubblica.giro_youtube(st, tutti, cfg, quando), [("it", atteso)])

    def test_collega_non_salva_il_canale_sbagliato(self):
        import collega, youtube_diretto
        r = {"YT_CLIENT_ID": "i", "YT_CLIENT_SECRET": "s", "refresh": "r", "canale": "Altro"}
        for risposta, salvati in (("n", 0), ("s", 3)):
            with mock.patch.object(youtube_diretto, "autorizza", return_value=r), mock.patch("builtins.input", return_value=risposta), \
                    mock.patch.object(collega, "metti_secret") as m:
                try:
                    collega.collega("youtube", "it", ["c.json"])
                except SystemExit:
                    pass
                self.assertEqual(m.call_count, salvati)

    def test_fuori_orario_aspetta(self):
        st = stato(yt_invii={"it": "2000-01-01T00:00:00+00:00"}, yt_coda={"it": [{"gruppo": "a"}]})
        self.assertEqual(pubblica.giro_youtube(st, {"a": gruppo("a")}, CFG, ORA - dt.timedelta(hours=8)), [])

    def test_accettato_ma_non_uscito_torna_in_coda(self):
        st = stato(log=[{"gruppo": "a", "lingua": "it", "data": ORA.isoformat(), "esito": "ok", "buffer": ["1", "2"]},
                        {"gruppo": "b", "lingua": "it", "data": ORA.isoformat(), "esito": "ok", "buffer": ["3"]}])
        letti = {"1": {"id": "1", "channelService": "youtube", "status": "error", "error": {"message": "daily limit"}},
                 "2": {"id": "2", "channelService": "tiktok", "status": "error", "error": {"message": "x"}},
                 "3": {"id": "3", "channelService": "youtube", "status": "sent", "sentAt": "2026-12-22T05:49:00.000Z"}}
        with mock.patch.object(buffer, "post_recenti", return_value=letti) as g:
            self.assertEqual(pubblica.controlla_usciti(st, CFG, ORA), [("it", "tiktok", "x")])
            self.assertEqual(pubblica.controlla_usciti(st, CFG, ORA), [])
            self.assertEqual(g.call_count, 1)
        self.assertEqual([x["gruppo"] for x in st["yt_coda"]["it"]], ["a"])
        self.assertEqual(st["yt_invii"]["it"][:16], "2026-12-22T05:49")

    def test_riprende_i_persi_una_volta(self):
        tutti = {g: gruppo(g) for g in "abc"}
        st = stato(log=[{"gruppo": "a", "lingua": "it", "data": "x", "esito": "Buffer: Too many requests"},
                        {"gruppo": "b", "lingua": "it", "data": "x", "esito": "ok", "errori": {"youtube": "LimitReachedError: 1"}},
                        {"gruppo": "c", "lingua": "it", "data": "x", "esito": "ok", "errori": {"youtube": "LimitReachedError: 1"}}])
        stat = {"post": {"k": {"gruppo": "c", "lingua": "it", "data": "2026-12-19", "yt": ["id"], "buffer": ["9"]}}}
        self.assertEqual(pubblica.riprendi_persi(st, tutti, CFG, ORA, stat), (1, 1))
        self.assertEqual([p["gruppo"] for p in st["programmati"]], ["a"])
        self.assertEqual([x["gruppo"] for x in st["yt_coda"]["it"]], ["b"])
        self.assertEqual(pubblica.riprendi_persi(st, tutti, CFG, ORA, stat), (0, 0))

    def test_a_pagamento_niente_coda(self):
        self.assertTrue(pubblica.yt_limitato("it", CFG))
        self.assertFalse(pubblica.yt_limitato("it", dict(CFG, youtube_buffer={"ore": 24, "senza_limite": ["it"]})))

    def test_spinta_ferma_se_la_coda_e_piena(self):
        with mock.patch.object(ammiraglia, "carica", return_value={"yt_coda": {"it": [{}] * 10}}):
            self.assertEqual(ammiraglia.scelta({}, 2, {"pubblica": {"spinta": {"lingua": "it"}}}, {}, [], spinta=True), [])


class GiroCompleto(unittest.TestCase):
    """main() con Telegram e Buffer finti: smistamento verso la coda e limite di richieste."""
    setUp = Limiti.setUp

    def giro(self, esito):
        adesso = dt.datetime.now(dt.timezone.utc)
        st = stato(programmati=[{"gruppo": "a", "lingua": "it", "file_id": "fa", "msg": "", "slot": "s",
                                 "quando": (adesso - dt.timedelta(minutes=1)).isoformat()}],
                   yt_controllo={"it": adesso.isoformat()}, persi_ripresi="x", comandi=pubblica.COMANDI,
                   ultimo_report=adesso.date().isoformat())
        salvati, chiamate = {}, []

        def finta(percorso, titolo, desc, tags, canale, lingua, cfg, lungo=None, per_social=None, vede=""):
            chiamate.append(cfg["piattaforme"])
            if isinstance(esito, Exception):
                raise esito
            return esito
        g = gruppo("a")
        carica = lambda p, d=None: ({"pubblica": dict(CFG, copertina_primo_fotogramma=False)} if p == pubblica.CONFIG
                                    else st if p == pubblica.STATO else d)
        with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "t"}), mock.patch.object(pubblica, "carica", carica), \
                mock.patch.object(pubblica, "salva", lambda p, d: salvati.update(d)), \
                mock.patch.object(pubblica, "tg", return_value=[]), mock.patch.object(pubblica, "rete", return_value=Risposta({"result": []})), \
                mock.patch.object(pubblica.comune, "gruppi", return_value={"a": g}), \
                mock.patch.object(pubblica, "scarica_video", return_value="v.mp4"), mock.patch.object(pubblica, "pubblica", finta), \
                mock.patch.object(pubblica.carosello, "giro"), mock.patch.object(caroselli, "giro"):
            pubblica.main()
        return salvati, chiamate

    def test_youtube_va_in_coda(self):
        st, chiamate = self.giro('[{"servizio": "tiktok", "ok": true, "id": "1"}, {"servizio": "instagram", "ok": true, "id": "2"}]')
        self.assertEqual(chiamate, [["tiktok", "instagram"]])
        self.assertEqual(st["yt_coda"], {"it": [{"gruppo": "a", "breve": False}]})
        self.assertEqual(st["programmati"], [])

    def test_limite_non_perde_il_video(self):
        st, _ = self.giro(buffer.LimiteBuffer("basta", 86400 * 3, "30d"))
        self.assertEqual([p["gruppo"] for p in st["programmati"]], ["a"])
        self.assertIn("it", st["buffer_fermo"])
        self.assertEqual(st["log"], [])

    def test_limite_su_un_solo_social(self):
        st, _ = self.giro('[{"servizio": "tiktok", "ok": true, "id": "1"}, {"servizio": "instagram", "ok": false, "errore": "x", "attesa": 900}]')
        self.assertEqual([p["solo"] for p in st["programmati"]], [["instagram"]])


if __name__ == "__main__":
    unittest.main()
