import datetime as dt, os, sys, unittest
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import buffer, comune, pubblica  # noqa: E402


class ViaPubblico(unittest.TestCase):
    def cfg(self):
        return comune.carica(comune.CONFIG, {}).get("pubblica", {})

    def test_modalita_prova_spenta(self):
        self.assertFalse(self.cfg().get("prova"))

    def test_youtube_diretto_spento(self):
        # senza la verifica di Google i video caricati via API restano privati: si passa da Buffer
        self.assertNotIn("youtube", self.cfg().get("diretto") or [])

    def test_uscite_al_giorno_nelle_fasce_di_punta(self):
        cfg = self.cfg()
        for lingua in ("en", "it", "es"):
            o = cfg["orari"][lingua]
            self.assertTrue(3 <= len(o["ore"]) <= 5, lingua)  # Andrea 13/12: EN 5, IT/ES 4
            quando, slot = pubblica.prossimo_slot(lingua, set(), cfg)
            locale = quando.astimezone(ZoneInfo(o["tz"]))
            self.assertIn(f"{locale:%H:%M}", pubblica.ore_del_giorno(o, locale.date()))  # sab/dom: orari del weekend
            for giorno in (o.get("giorni") or {}).values():
                self.assertEqual(len(giorno), len(o["ore"]), lingua)  # Andrea 21/12: weekend come i feriali
            self.assertGreater(quando, dt.datetime.now(dt.timezone.utc))

    def test_pubblico_su_tutte_le_piattaforme(self):
        chiamate = []

        def finto(url, titolo, testo, servizi, ammessi, privacy):
            chiamate.append((list(servizi), privacy))
            return [{"servizio": s, "ok": True, "id": "1"} for s in servizi]
        with mock.patch.object(pubblica, "url_pubblico", return_value="url"), \
                mock.patch.object(buffer, "pubblica", side_effect=finto), \
                mock.patch.object(pubblica, "canali_lingua", return_value=None):
            pubblica.pubblica_buffer("v.mp4", "T", "d", "#a", "", "it", self.cfg())
        self.assertEqual(chiamate, [(["tiktok", "instagram", "youtube"], "public")])


if __name__ == "__main__":
    unittest.main()
