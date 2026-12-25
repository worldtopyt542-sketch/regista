"""Viaggio lo-fi: tempi, scritte e descrizioni di viaggio.json (senza disegnare niente)."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import lungo, viaggio


class Viaggio(unittest.TestCase):
    def setUp(self):
        self.d = viaggio.piano()

    def test_i_pezzi_coprono_tutto_il_video(self):
        t = viaggio.tagli(self.d)
        self.assertEqual(t[0][0], 0)
        self.assertEqual(t[-1][1], self.d["durata"] * viaggio.FPS)
        self.assertTrue(all(a[1] == b[0] and a[1] > a[0] for a, b in zip(t, t[1:])))

    def test_ogni_parte_fa_pezzi_diversi(self):
        s = viaggio.scritte(self.d)
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(s, s[1:])), "due scritte insieme")

    def test_nomi_in_tutte_le_lingue(self):
        for p in self.d["tappe"]:
            for l in self.d["lingue"]:
                self.assertTrue(p["nome"][l])
                self.assertTrue(viaggio.sottotitolo(p, l, self.d["testi"]))

    def test_mappe_e_foto_hanno_una_fonte(self):
        nomi = {r["nome"] for r in self.d["risorse"]}
        for p in self.d["tappe"]:
            for k in ("mappa", "foto", "notte"):
                if p.get(k):
                    self.assertIn(p[k], nomi)
        for r in self.d["risorse"]:
            self.assertTrue(r["credito"])
            self.assertNotRegex(r["credito"], r"BY-(SA|NC|ND)")

    def test_descrizione_sta_su_youtube(self):
        for l in self.d["lingue"]:
            t = viaggio.descrizione(self.d, l)
            self.assertLessEqual(len(t.encode()), lungo.MAX_DESCRIZIONE)
            self.assertIn("\n0:00 ", t)
            self.assertIn("CC BY 4.0", t)
            self.assertLessEqual(len(self.d["testi"]["titolo"][l]), 100)

    def test_numeri_nella_lingua_giusta(self):
        self.assertEqual(viaggio.numero(4600000000, "it"), "4,6 miliardi di")
        self.assertEqual(viaggio.numero(4600000000, "es"), "4.600 millones de")
        self.assertEqual(viaggio.numero(161000, "hi"), "1.6 लाख")
        self.assertEqual(viaggio.numero(384400, "en"), "384,400")

    def test_rifatto_lo_stesso_giorno_sostituisce(self):
        import requests
        from unittest import mock
        nella_release, fatto = {"a.mp4": 1}, []

        def risposta(dati):
            return mock.Mock(status_code=200, json=lambda: dati)

        def get(url, **k):
            return risposta({"id": 9} if url.endswith("lunghi") else [{"name": n, "id": i} for n, i in nella_release.items()])

        def arriva(percorso, nome, tipo):
            nella_release[nome] = 2
            return "link/" + nome

        with mock.patch.object(lungo, "repo_api", lambda: "api"), mock.patch.object(lungo, "intestazioni", dict), \
                mock.patch.object(lungo, "carica_release", arriva), mock.patch.object(requests, "get", get), \
                mock.patch.object(requests, "delete", lambda url, **k: fatto.append(url) or risposta({})), \
                mock.patch.object(requests, "patch", lambda url, json, **k: fatto.append((url, json["name"])) or risposta({"browser_download_url": "link/" + json["name"]})):
            self.assertEqual(viaggio.carica_file("x", "a.mp4", "video/mp4"), ("link/a.mp4", True))
            self.assertEqual(fatto, ["api/releases/assets/1", ("api/releases/assets/2", "a.mp4")])
            self.assertEqual(viaggio.carica_file("x", "b.mp4", "video/mp4"), ("link/b.mp4", False))


if __name__ == "__main__":
    unittest.main()
