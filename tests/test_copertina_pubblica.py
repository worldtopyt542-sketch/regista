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


class TestCopertinaRifatta(unittest.TestCase):
    """Gruppi creati prima di pubblica.copertine_centrate_dal: la copertina si rifa' dal video (Fra 12/12)."""

    def _prova(self, creato):
        chiamate = []
        import copertina
        vero_crea, vero_scarica = copertina.crea, pubblica.scarica_copertina
        copertina.crea = lambda src, titolo, out, *a, **k: (chiamate.append(titolo), open(out, "wb").write(b"x" * 2000))
        pubblica.scarica_copertina = lambda nome: "release:" + str(nome)
        try:
            import tempfile
            video = os.path.join(tempfile.mkdtemp(), "v.mp4")
            g = {"creato": creato, "versioni": {"it": {"titolo": "Titolo IT", "copertina": "c_it.jpg"}}}
            return pubblica.copertina_per(g, "it", video, {"copertine_centrate_dal": "2026-12-11T21:05"}), chiamate
        finally:
            copertina.crea, pubblica.scarica_copertina = vero_crea, vero_scarica

    def test_vecchio_rifatto(self):
        out, chiamate = self._prova("2026-12-10T08:00:00")
        self.assertTrue(out.endswith("_cop_instagram.jpg"))
        self.assertEqual(chiamate, ["Titolo IT"])

    def test_tiktok_youtube_sempre_rifatte(self):
        for srv in ("tiktok", "youtube"):
            import copertina
            vero, pubblica.scarica_copertina = pubblica.scarica_copertina, lambda nome: "release"
            vero_crea = copertina.crea
            copertina.crea = lambda src, titolo, out, *a, **k: open(out, "wb").write(b"x" * 2000)
            try:
                import tempfile
                v = os.path.join(tempfile.mkdtemp(), "v.mp4")
                g = {"creato": "2026-12-12T03:00:00", "versioni": {"it": {"titolo": "T"}}}
                out = pubblica.copertina_per(g, "it", v, {"copertine_centrate_dal": "2026-12-11T21:05"}, piattaforma=srv)
                self.assertTrue(out.endswith(f"_cop_{srv}.jpg"))
            finally:
                pubblica.scarica_copertina, copertina.crea = vero, vero_crea

    def test_social_dalla_clip_pulita(self):
        """Video nuovi: TikTok e YouTube prendono la loro copertina dalla Release (fatta dalla clip senza scritte);
        se manca la si rifa' dal video."""
        import copertina, tempfile
        vero, vero_crea = pubblica.scarica_copertina, copertina.crea
        copertina.crea = lambda src, titolo, out, *a, **k: open(out, "wb").write(b"x" * 2000)
        g = {"creato": "2026-12-13T03:00:00", "versioni": {"hi": {"titolo": "T", "copertina": "c_hi.jpg"}}}
        cfg = {"copertine_centrate_dal": "2026-12-11T21:05"}
        try:
            for srv in ("tiktok", "youtube"):
                pubblica.scarica_copertina = lambda nome: "release:" + str(nome)
                v = os.path.join(tempfile.mkdtemp(), "v.mp4")
                self.assertEqual(pubblica.copertina_per(g, "hi", v, cfg, piattaforma=srv), f"release:c_hi_cop_{srv}.jpg")
                pubblica.scarica_copertina = lambda nome: None
                self.assertTrue(pubblica.copertina_per(g, "hi", v, cfg, piattaforma=srv).endswith(f"v_cop_{srv}.jpg"))
        finally:
            pubblica.scarica_copertina, copertina.crea = vero, vero_crea

    def test_nuovo_dalla_release(self):
        out, chiamate = self._prova("2026-12-12T03:00:00")
        self.assertEqual(out, "release:c_it.jpg")
        self.assertEqual(chiamate, [])


if __name__ == "__main__":
    unittest.main()
