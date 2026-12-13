"""Avvio del canale di punta (Fra 13/12): video gia' rifatti in hindi in un ordine studiato, pochi alla volta."""
import datetime as dt, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica


class TestAvvioPunta(unittest.TestCase):
    def setUp(self):
        self.prima = pubblica.programma_gruppo, pubblica.comune.look_ok
        self.chiamati = []

        def finto(token, st, g, cfg, avvisi, chi=""):
            self.chiamati.append(g["scaletta"])
            st["gruppi_fatti"].append(g["id"])
            st["programmati"].append({"gruppo": g["id"], "lingua": "hi",
                                      "quando": (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()})
        pubblica.programma_gruppo = finto
        pubblica.comune.look_ok = lambda g, cfg=None: True

    def tearDown(self):
        pubblica.programma_gruppo, pubblica.comune.look_ok = self.prima

    def g(self, gid, n, lingue=("hi",), creato="2026-12-12T20:00"):
        return {"id": gid, "scaletta": n, "creato": creato, "versioni": {c: {"file_id": "f"} for c in lingue}}

    def test_ordine_e_coda(self):
        tutti = {x["id"]: x for x in (self.g("a", 1), self.g("b", 106), self.g("c", 3), self.g("d", 7),
                                       self.g("e", 3, ("hi", "en", "it", "es")))}
        st = {"programmati": [], "gruppi_fatti": [], "feedback": [{"gruppo": "c", "voto": "giu"}]}
        cfg = {"avvio_punta": {"lingua": "hi", "in_coda": 2, "ordine": [106, 1, 3, 7]}}
        self.assertEqual(pubblica.avvio_punta("t", st, tutti, cfg, set()), ["b", "a"])
        self.assertEqual(pubblica.avvio_punta("t", st, tutti, cfg, set()), [])  # coda piena
        st["programmati"] = []  # usciti
        # n003 ha un 👎 e il gruppo con tutte le lingue non conta: si passa al 7
        self.assertEqual(pubblica.avvio_punta("t", st, tutti, cfg, set()), ["d"])
        self.assertEqual(self.chiamati, [106, 1, 7])

    def test_spento(self):
        self.assertEqual(pubblica.avvio_punta("t", {"programmati": [], "gruppi_fatti": []}, {}, {}, set()), [])


if __name__ == "__main__":
    unittest.main()
