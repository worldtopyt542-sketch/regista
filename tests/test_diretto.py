import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import diretto, instagram_diretto, tiktok_diretto  # noqa: E402


class TestDiretto(unittest.TestCase):
    def setUp(self):
        diretto.STATO, diretto.PREFISSO = {}, ""

    def test_attivi_solo_con_secret_e_config(self):
        with mock.patch.dict(os.environ, {"IG_TOKEN_IT": "x"}, clear=False):
            self.assertEqual(diretto.attivi("it", {"diretto": ["instagram"]}), ["instagram"])
            self.assertEqual(diretto.attivi("it", {"diretto": []}), [])
            self.assertEqual(diretto.attivi("es", {"diretto": ["instagram"]}), [])
            self.assertEqual(diretto.attivi("it", {"diretto": ["instagram"]}, ["youtube"]), [])

    def test_prefisso_per_altro_tema(self):
        with mock.patch.dict(os.environ, {"IG_TOKEN_CUCINA_IT": "x"}, clear=False):
            self.assertEqual(diretto.attivi("it", {"diretto": ["instagram"], "prefisso_account": "CUCINA_"}), ["instagram"])
            self.assertEqual(diretto.suffisso("it"), "CUCINA_IT")

    def test_token_rinnovato_vince_sul_secret(self):
        with mock.patch.dict(os.environ, {"IG_TOKEN_EN": "vecchio"}, clear=False):
            diretto.salva_token("ig_en", {"token": "nuovo"})
            self.assertEqual(instagram_diretto.token("en"), "nuovo")

    def test_reel_copertina(self):
        p = instagram_diretto.parametri_reel("u", "t", "c.jpg")
        self.assertEqual(p["cover_url"], "c.jpg")
        self.assertNotIn("thumb_offset", p)
        p = instagram_diretto.parametri_reel("u", "t", cfg={"instagram_trial": True})
        self.assertEqual(p["thumb_offset"], "0")
        self.assertIn("SS_PERFORMANCE", p["trial_params"])

    def test_tiktok_privato_senza_audit(self):
        self.assertEqual(tiktok_diretto.privacy(["PUBLIC_TO_EVERYONE", "SELF_ONLY"], False, False), "SELF_ONLY")
        self.assertEqual(tiktok_diretto.privacy(["PUBLIC_TO_EVERYONE"], False, True), "PUBLIC_TO_EVERYONE")
        self.assertEqual(tiktok_diretto.privacy(["PUBLIC_TO_EVERYONE"], True, True), "SELF_ONLY")

    def test_tiktok_pezzi(self):
        self.assertEqual(tiktok_diretto.pezzi(20_000_000), (20_000_000, 1))
        chunk, n = tiktok_diretto.pezzi(150 * 1024 * 1024)
        self.assertEqual((chunk, n), (64 * 1024 * 1024, 2))

    def test_errore_diventa_esito(self):
        with mock.patch.object(instagram_diretto, "carica", side_effect=RuntimeError("no")):
            e = diretto.pubblica("instagram", "v.mp4", "t", "x", [], "it")
        self.assertFalse(e["ok"])
        self.assertTrue(e["diretto"])


if __name__ == "__main__":
    unittest.main()
