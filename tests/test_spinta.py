import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ammiraglia, pubblica

CFG = {"pubblica": {"ammiraglia": {"lingua": "hi", "massimo": 12, "parole_forti": ["hottest"], "parole_top": ["hottest"]},
                    "spinta": {"lingua": "it", "servizi": ["youtube"], "quanti": 2, "massimo": 3,
                               "orari": {"tz": "Europe/Rome", "ore": ["10:30", "16:00"]}}}}
VOCI = [{"n": 1, "titolo": "Top 5 hottest places"}, {"n": 2, "titolo": "Moons"}, {"n": 3, "titolo": "Hottest stars"},
        {"n": 4, "titolo": "Comets"}]


class TestSpinta(unittest.TestCase):
    def test_scelta_solo_mai_fatti_e_massimo(self):
        arch = {"scaletta_fatte": [1], "fatte_lingua": {"it": [2]}, "spinta_fatte": []}
        scelte = ammiraglia.scelta(arch, 5, CFG, stat={}, voci=VOCI, spinta=True)
        self.assertEqual([v["n"] for v in scelte], [3, 4])  # 1 gia' fatto ovunque, 2 gia' in IT; prima l'estremo
        arch["spinta_fatte"] = [5, 6, 7]  # massimo 3 raggiunto
        self.assertEqual(ammiraglia.scelta(arch, 5, CFG, stat={}, voci=VOCI, spinta=True), [])

    def test_programma_solo_youtube_negli_orari_in_piu(self):
        g = {"id": "g1", "spinta": True, "versioni": {"it": {"file_id": "f", "msg": "1:2"}}}
        st = {"programmati": [], "gruppi_fatti": []}
        cfg = dict(CFG["pubblica"], orari={"it": {"tz": "Europe/Rome", "ore": ["07:45"]}})
        with mock.patch.object(pubblica, "ha_destinazione", lambda l, c: True), \
                mock.patch.object(pubblica, "segna_gruppo", lambda *a: None), \
                mock.patch.object(pubblica, "ore_imparate", lambda l, o: None):
            pubblica.programma_gruppo("t", st, g, cfg, set())
        p = st["programmati"][0]
        self.assertEqual(p["solo"], ["youtube"])
        self.assertTrue(p["slot"].startswith("it+|"))  # orari suoi: non toglie posto ai video IT normali
        self.assertIn(p["quando"][11:16], {"09:30", "15:00"})  # 10:30 / 16:00 a Roma (UTC+1)

    def test_gruppo_normale_invariato(self):
        g = {"id": "g2", "versioni": {"it": {"file_id": "f", "msg": "1:2"}}}
        st = {"programmati": [], "gruppi_fatti": []}
        cfg = dict(CFG["pubblica"], orari={"it": {"tz": "Europe/Rome", "ore": ["07:45"]}})
        with mock.patch.object(pubblica, "ha_destinazione", lambda l, c: True), \
                mock.patch.object(pubblica, "segna_gruppo", lambda *a: None), \
                mock.patch.object(pubblica, "ore_imparate", lambda l, o: None):
            pubblica.programma_gruppo("t", st, g, cfg, set())
        self.assertNotIn("solo", st["programmati"][0])
        self.assertTrue(st["programmati"][0]["slot"].startswith("it|"))

    def test_copertina_piu_lunga_solo_su_youtube(self):
        self.assertEqual(pubblica.fotogrammi_copertina("youtube", {"secondi_copertina_youtube": 0.5}), 15)
        self.assertEqual(pubblica.fotogrammi_copertina("instagram", {"secondi_copertina_youtube": 0.5}),
                         pubblica.FOTOGRAMMI_COPERTINA)
        self.assertEqual(pubblica.fotogrammi_copertina("youtube", {}), 15)


if __name__ == "__main__":
    unittest.main()
