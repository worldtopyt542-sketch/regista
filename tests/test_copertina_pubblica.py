import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica  # noqa: E402


class TestNomeCopertina(unittest.TestCase):
    def test_salvata_nel_gruppo(self):
        g = {"versioni": {"it": {"copertina": "2026-12-12_n030_it.jpg"}}}
        self.assertEqual(pubblica.nome_copertina(g, "it"), "2026-12-12_n030_it.jpg")
        self.assertEqual(pubblica.nome_copertina(g, "it", tiktok=True), "2026-12-12_n030_it_tiktok.jpg")

    def test_gruppo_vecchio_per_numero_e_giorno(self):
        nomi = ["2026-11-28_n015_it.jpg", "2026-12-10_n015_it.jpg", "2026-12-10_n015_m1_it.jpg", "2026-12-12_n015_it.jpg"]
        g = {"scaletta": 15, "creato": "2026-12-10T19:30:00", "versioni": {"it": {}}}
        self.assertEqual(pubblica.nome_copertina(g, "it", nomi=nomi), "2026-12-10_n015_it.jpg")
        g["modifica"] = 1
        self.assertEqual(pubblica.nome_copertina(g, "it", nomi=nomi), "2026-12-10_n015_m1_it.jpg")

    def test_senza_copertina(self):
        self.assertIsNone(pubblica.nome_copertina({"versioni": {}}, "it", nomi=[]))
        self.assertEqual(pubblica.con_copertina("/x.mp4", None), "/x.mp4")


if __name__ == "__main__":
    unittest.main()
