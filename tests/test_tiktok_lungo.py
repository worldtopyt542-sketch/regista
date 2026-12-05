import json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import buffer, pubblica, scrittore  # noqa: E402


def script(n_testo=12, n_extra=17, extra=True):
    it = [{"label": f"#{5 - i}", "nome": "X", "testo": " ".join(["w"] * n_testo), "query": "q",
           **({"extra": " ".join(["e"] * n_extra)} if extra else {})} for i in range(5)]
    return {"titolo": "t", "descrizione": "d", "hook": "a b c d e f g h", "hook_query": "q",
            "finale": "like and follow for more", "items": it, "hashtags": ["#a"]}


class VersioneLunga(unittest.TestCase):
    def test_frasi_lunghe(self):
        f = scrittore.frasi_lunghe(script())
        self.assertEqual(len(f), 7)
        self.assertEqual(len(f[1].split()), 12 + 17)
        self.assertEqual(f[0], "a b c d e f g h")

    def test_senza_extra_niente_versione_lunga(self):
        self.assertIsNone(scrittore.frasi_lunghe(script(extra=False)))
        self.assertTrue(scrittore.errori_lungo(script(extra=False)))

    def test_lunghezza_da_65_75_secondi(self):
        self.assertFalse(scrittore.errori_lungo(script()))  # 73 + 85 = 158 parole
        self.assertTrue(scrittore.errori_lungo(script(n_extra=5)))  # 98 parole: sotto il minuto

    def test_corto_resta_valido_anche_con_extra(self):
        self.assertFalse(scrittore.valida(script()))

    def test_scrivi_usa_lo_script_corto_se_la_lunga_non_riesce(self):
        risposta = {"candidates": [{"content": {"parts": [{"text": json.dumps(script(extra=False))}]}}]}
        scrittore.ULTIMO_BUONO = None
        with mock.patch.object(scrittore, "modelli_candidati", return_value=["m"]), \
                mock.patch.object(scrittore, "_post", return_value=risposta):
            s = scrittore.scrivi("k", "tema", [], lungo=True)
        self.assertEqual(len(s["items"]), 5)
        self.assertIsNone(scrittore.frasi_lunghe(s))


class PubblicaTikTokLungo(unittest.TestCase):
    def _pubblica(self, lungo, cfg):
        chiamate = []

        def finto(url, titolo, testo, servizi, ammessi, privacy):
            chiamate.append((url, list(servizi)))
            return [{"servizio": s, "ok": True, "id": "1"} for s in servizi]
        with mock.patch.object(pubblica, "url_pubblico", side_effect=lambda p, n: "url:" + p), \
                mock.patch.object(buffer, "pubblica", side_effect=finto), \
                mock.patch.object(pubblica, "canali_lingua", return_value=None):
            pubblica.pubblica_buffer("corto.mp4", "T", "d", "#a", "", "en", cfg, lungo)
        return chiamate

    def test_lungo_solo_su_tiktok(self):
        c = self._pubblica("lungo.mp4", {"piattaforme": ["tiktok", "instagram", "youtube"]})
        self.assertIn(("url:corto.mp4", ["instagram", "youtube"]), c)
        self.assertIn(("url:lungo.mp4", ["tiktok"]), c)

    def test_senza_lungo_come_prima(self):
        c = self._pubblica(None, {"piattaforme": ["tiktok", "instagram", "youtube"]})
        self.assertEqual(c, [("url:corto.mp4", ["tiktok", "instagram", "youtube"])])

    def test_prova_ignora_tiktok(self):
        c = self._pubblica("lungo.mp4", {"prova": True})
        self.assertEqual(c, [("url:corto.mp4", ["youtube"])])


if __name__ == "__main__":
    unittest.main()
