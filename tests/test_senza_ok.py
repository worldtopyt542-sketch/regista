"""Andrea 21/12: ogni giorno escono video (weekend come i feriali, e senza ✅ dopo l'orario-limite)."""
import datetime as dt, json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica

CFG = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json")))["pubblica"]


class TestWeekend(unittest.TestCase):
    def test_weekend_come_feriali(self):
        for lingua, o in CFG["orari"].items():
            for giorno in ("2026-12-21", "2026-12-28", "2027-01-04"):  # lunedi', col sabato e la domenica prima
                lun = dt.date.fromisoformat(giorno)
                n = len(pubblica.ore_del_giorno(o, lun))
                for d in (-2, -1):
                    self.assertEqual(len(pubblica.ore_del_giorno(o, lun + dt.timedelta(days=d))), n, (lingua, giorno, d))


class TestSenzaOk(unittest.TestCase):
    def setUp(self):
        self.prima = pubblica.programma_gruppo, pubblica.comune.look_ok, pubblica.ha_destinazione, pubblica.ore_imparate
        self.chiamati = []
        adesso = dt.datetime(2026, 12, 21, 15, 0, tzinfo=dt.timezone.utc)  # 16:00 a Roma
        self.adesso = adesso

        def finto(token, st, g, cfg, avvisi, chi=""):
            self.chiamati.append((g["id"], chi))
            st["gruppi_fatti"].append(g["id"])
            for c in g["versioni"]:
                st["programmati"].append({"gruppo": g["id"], "lingua": c, "quando": (adesso + dt.timedelta(hours=2)).isoformat()})
        pubblica.programma_gruppo = finto
        pubblica.comune.look_ok = lambda g, cfg=None: True
        pubblica.ha_destinazione = lambda lingua, cfg: True
        pubblica.ore_imparate = lambda lingua, o: None

    def tearDown(self):
        pubblica.programma_gruppo, pubblica.comune.look_ok, pubblica.ha_destinazione, pubblica.ore_imparate = self.prima

    def cfg(self, ora="15:00"):
        return {"senza_ok": {"ora": ora, "fuso": "Europe/Rome"},
                "orari": {"it": {"tz": "Europe/Rome", "ore": ["18:30", "21:15"]}}}

    def g(self, gid, punti=50, blocchi=None):
        return {"id": gid, "versioni": {"it": {"file_id": "f"}}, "revisione": {"punteggio": punti, "blocchi": blocchi or []}}

    def st(self):
        return {"programmati": [], "gruppi_fatti": [], "in_attesa": [], "feedback": [{"gruppo": "c", "voto": "giu", "chi": "Fra"}]}

    def test_riempie_gli_orari_vuoti(self):
        tutti = {x["id"]: x for x in (self.g("a", 60), self.g("b", 90), self.g("c", 99), self.g("d", 95, ["licenza"]),
                                       self.g("e", 70))}
        st = self.st()
        # 2 orari IT nelle prossime 24 ore: escono i 2 migliori senza 👎 e senza blocchi
        self.assertEqual(pubblica.senza_ok("t", st, tutti, self.cfg(), set(), adesso=self.adesso), ["b", "e"])
        self.assertTrue(all("orario-limite" in chi for _, chi in self.chiamati))
        self.assertEqual(pubblica.senza_ok("t", st, tutti, self.cfg(), set(), adesso=self.adesso), [])  # gia' coperti

    def test_da_rifare_aspetta_la_versione_nuova(self):
        cfg = self.cfg()
        cfg["senza_ok"]["da_rifare"] = {"numeri": [121], "creati_prima": "2026-12-22T10:00"}
        tutti = {"a": {**self.g("a", 90), "scaletta": 121, "creato": "2026-12-22T08:07:40"},
                 "b": {**self.g("b", 50), "scaletta": 121, "creato": "2026-12-22T18:00:00"}}
        self.assertEqual(pubblica.senza_ok("t", self.st(), tutti, cfg, set(), adesso=self.adesso), ["b"])
        cfg["senza_ok"]["da_rifare"] = [{"numeri": [120], "creati_prima": "2026-12-22T10:00"},
                                        {"numeri": [121], "creati_prima": "2026-12-31T00:00"}]  # date diverse per numero
        self.assertEqual(pubblica.senza_ok("t", self.st(), tutti, cfg, set(), adesso=self.adesso), [])

    def test_prima_dell_orario_niente(self):
        tutti = {"a": self.g("a")}
        self.assertEqual(pubblica.senza_ok("t", self.st(), tutti, self.cfg("17:00"), set(), adesso=self.adesso), [])

    def test_spento(self):
        cfg = self.cfg()
        cfg["senza_ok"] = {}
        self.assertEqual(pubblica.senza_ok("t", self.st(), {"a": self.g("a")}, cfg, set(), adesso=self.adesso), [])


if __name__ == "__main__":
    unittest.main()
