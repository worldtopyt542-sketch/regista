"""Copertine (Fra 14/12): titolo corto, al massimo 4 righe, mai tagliato."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import copertina  # noqa: E402


class TestTitoloCorto(unittest.TestCase):
    def test_corto_resta_uguale(self):
        self.assertEqual(copertina.titolo_corto("5 Moons That Could Have Life", chiave=""), "5 Moons That Could Have Life")

    def test_via_emoji_e_riempitivi(self):
        t = copertina.titolo_corto("Top 5 Coldest Places in the Universe Ranked 🥶", chiave="")
        self.assertEqual(t, "Top 5 Coldest Places")

    def test_lungo_si_accorcia_senza_puntini(self):
        for t in ["Black Hole: how we captured the first image using an Earth-sized lens",
                  "Anelli di Saturno: 280.000 km di larghezza, solo 10 metri di spessore",
                  "El corazón de Plutón: a 4.800 millones de km de distancia"]:
            c = copertina.titolo_corto(t, chiave="")
            self.assertLessEqual(len(c), copertina.MAX_CARATTERI + 8, c)
            self.assertNotIn("…", c)
            self.assertNotIn("...", c)

    def test_non_perde_il_senso(self):
        t = "Cosa succederebbe se la Terra cadesse in un buco nero"
        self.assertEqual(copertina.titolo_corto(t, chiave=""), t)


@unittest.skipUnless(shutil.which("ffmpeg"), "serve ffmpeg")
class TestMaxRighe(unittest.TestCase):
    def test_mai_piu_di_4_righe(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "t.ass")
        g = globals()
        for piatt in ("tiktok", "instagram"):
            vecchi = {k: getattr(copertina, k) for k in copertina.PIATTAFORME[piatt]}
            for k, v in copertina.PIATTAFORME[piatt].items():
                setattr(copertina, k, v)
            try:
                copertina._ass(path, "Las 5 tormentas más grandes del Sistema Solar", "#FFD000", "#0B1A33",
                               copertina.editor.FONT)
                testo = open(path, encoding="utf-8").read()
                dim = int(testo.split("Style: T,")[1].split(",")[1])
                x0, y0, x1, y1 = copertina._ingombro(ass=path)
                # il pannello e' disegnato: misuro solo il testo rifacendo la riga T
                righe = copertina._n_righe(path, copertina.editor.FONT, dim, y1 - y0 - 2 * copertina.MARGINE_Y - 38)
                self.assertLessEqual(righe, 4, piatt)
            finally:
                for k, v in vecchi.items():
                    setattr(copertina, k, v)


if __name__ == "__main__":
    unittest.main()
