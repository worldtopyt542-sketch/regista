import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune  # noqa: E402
import fatti  # noqa: E402
import ispirazione  # noqa: E402
import pubblica  # noqa: E402


def msg(testo="", **extra):
    return {"message": {"message_id": 7, "chat": {"id": 10}, "from": {"first_name": "Fra"}, "text": testo, **extra}}


class TestLinka(unittest.TestCase):
    def setUp(self):
        self.inviati = []
        self.p = mock.patch.object(pubblica, "tg", lambda t, m, **d: self.inviati.append(d) or {})
        self.p.start()
        self.st = {"carosello": {}}

    def tearDown(self):
        self.p.stop()

    def test_senza_link_aspetta_il_messaggio_dopo(self):
        u = msg("/linka")
        self.assertEqual(pubblica.linka("t", self.st, u["message"], u, [], "/linka"), 0)
        self.assertTrue(self.st["carosello"]["10"]["attesa_link"])
        self.assertIn("link", self.inviati[-1]["text"])

    def test_link_con_nota_in_coda(self):
        testo = "mi piace il gancio https://www.instagram.com/reel/ABC/"
        u = msg(testo)
        n = pubblica.linka("t", self.st, u["message"], u, pubblica.URL_RE.findall(testo), testo)
        self.assertEqual(n, 1)
        v = self.st["ispirazioni"][0]
        self.assertEqual(v["url"], "https://www.instagram.com/reel/ABC/")
        self.assertEqual(v["nota"], "mi piace il gancio")
        self.assertEqual((v["chat"], v["chi"]), (10, "Fra"))

    def test_video_inoltrato(self):
        u = msg("", video={"file_id": "VID"})
        pubblica.linka("t", self.st, u["message"], u, [], "")
        self.assertEqual(self.st["ispirazioni"][0]["file_id"], "VID")
        self.assertIsNone(pubblica.video_di({"document": {"mime_type": "image/png", "file_id": "X"}}))

    def test_analisi_subito_in_un_filo(self):
        fatto = []
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
                mock.patch.object(ispirazione, "da_fare", lambda: [{"url": "a"}]), \
                mock.patch.object(ispirazione, "main", lambda: fatto.append(1)):
            filo = pubblica.avvia_ispirazioni()
            filo.join()
        self.assertEqual(fatto, [1])
        with mock.patch.object(ispirazione, "da_fare", lambda: []):
            self.assertIsNone(pubblica.avvia_ispirazioni())

    def test_comando_nel_menu(self):
        self.assertIn("linka", [c["command"] for c in pubblica.COMANDI])


class TestIspirazione(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.p = mock.patch.object(comune, "ISPIRAZIONI", os.path.join(self.dir, "isp.json"))
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_da_fare_salta_gli_analizzati(self):
        pub = {"ispirazioni": [{"url": "a"}, {"url": "b"}, {"file_id": "c"}]}
        self.assertEqual([ispirazione.chiave_di(v) for v in ispirazione.da_fare(pub, {"analizzati": ["a"]})], ["b", "c"])

    def test_idee_valide(self):
        idee = ispirazione.idee_valide([{"titolo": "X", "formato": "suoni", "voci": list("abcde")},
                                        {"titolo": "Y", "voci": ["a"]}], 10001)
        self.assertEqual(len(idee), 1)
        self.assertEqual((idee[0]["n"], idee[0]["formato"]), (10001, "storia"))  # suoni non si inventa

    def test_spunti_nei_prompt_e_idee_prima_della_scaletta(self):
        idea = {"n": 10001, "titolo": "Idea", "formato": "top5", "voci": list("abcde"), "gancio": "g"}
        comune.salva(comune.ISPIRAZIONI, {"lista": [{"spunti": ["Open on motion"], "idee": [idea]}]})
        with mock.patch.object(comune, "linee_guida", lambda: {}):
            self.assertIn("Open on motion", comune.regole_prompt())
        self.assertEqual(fatti.prossime({}, 2)[0]["n"], 10001)
        self.assertEqual([v["n"] for v in fatti.ispirate_in_pausa({}, {})], [10001])
        self.assertEqual(fatti.ispirate_in_pausa({"scaletta_fatte": [10001]}, {}), [])
        self.assertEqual(fatti.ispirate_in_pausa({}, {"ispirazioni": {"anche_in_pausa": False}}), [])

    def test_workflow_salva_sempre_le_ispirazioni(self):
        # 23-24/12: il bot analizza il link nel giro, poi --da-fare dice "niente" e il salvataggio dentro l'if
        # non partiva: lo stesso Reel veniva rianalizzato (e riproposto su Telegram) a ogni giro
        wf = open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "pubblica.yml")).read()
        passo = wf.split("Ispirazioni da /linka", 1)[1].split("- name:", 1)[0]
        dopo_fi = passo.rsplit("fi", 1)[1]
        self.assertIn('salva-stato.sh "Ispirazioni" ispirazioni.json', dopo_fi)

    def test_piattaforma(self):
        self.assertEqual(ispirazione.piattaforma("https://youtube.com/shorts/abcdefghijk"), "YouTube")
        self.assertEqual(ispirazione.piattaforma("https://vm.tiktok.com/x"), "TikTok")


if __name__ == "__main__":
    unittest.main()
