import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune, link_bio  # noqa: E402


class LinkBio(unittest.TestCase):
    def test_tag_nel_link_solo_se_presente(self):
        self.assertEqual(link_bio.link("amazon.it", "lego spazio"), "https://www.amazon.it/s?k=lego+spazio")
        self.assertIn("tag=abc-21", link_bio.link("amazon.it", "lego spazio", "abc-21"))

    def test_ogni_lingua_ha_pagina_completa(self):
        cfg = comune.carica(comune.CONFIG, {})
        for lingua in comune.lingue(cfg):
            if lingua not in ("en", "it", "es", "hi"):
                continue
            dati = cfg["link_bio"][lingua]
            self.assertTrue(dati["nota"], f"{lingua}: manca la nota di trasparenza")
            self.assertGreaterEqual(len(dati["voci"]), 3)
            testo = link_bio.pagina(lingua, dati, comune.brand(cfg))
            self.assertIn('rel="sponsored', testo)
            self.assertIn(dati["mercato"], testo)


if __name__ == "__main__":
    unittest.main()
