import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune  # noqa: E402

LIMITI = {"tiktok": 80, "instagram": 150, "youtube": 1000}


class Bio(unittest.TestCase):
    def test_bio_entro_i_limiti_delle_piattaforme(self):
        cfg = comune.carica(comune.CONFIG, {})
        bio = (cfg.get("brand") or {}).get("bio") or {}
        for lingua in ("en", "it", "es"):
            for piattaforma, limite in LIMITI.items():
                testo = (bio.get(lingua) or {}).get(piattaforma, "")
                self.assertTrue(testo, f"manca la bio {piattaforma} {lingua}")
                self.assertLessEqual(len(testo), limite, f"bio {piattaforma} {lingua}: {len(testo)} caratteri")


if __name__ == "__main__":
    unittest.main()
