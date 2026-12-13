"""Copertine (Fra 13/12): niente classifica dei Top 5 in copertina e titoli sempre dentro, in ogni social e lingua."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import copertina  # noqa: E402
import editor  # noqa: E402

FFMPEG = shutil.which("ffmpeg") is not None


@unittest.skipUnless(FFMPEG, "serve ffmpeg")
class TestCopertinaSenzaSpoiler(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def _video(self):
        """Video montato finto: fondo grigio e un blocco rosso pieno dove sta la classifica laterale."""
        v = os.path.join(self.dir, "v.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x404040:s=1080x1920:d=2:r=30",
                        "-vf", "drawbox=x=20:y=740:w=380:h=380:color=0xFF0000:t=fill", "-pix_fmt", "yuv420p", v],
                       check=True)
        return v

    def test_classifica_fuori_dalla_copertina(self):
        from PIL import Image
        v = self._video()
        for soc in copertina.PIATTAFORME:
            out = os.path.join(self.dir, f"c_{soc}.jpg")
            copertina.crea(v, "Le 5 stelle piu' grandi", out, cartella=self.dir, pulita=False, piattaforma=soc)
            px = Image.open(out).convert("RGB").getdata()
            rossi = sum(1 for r, g, b in px if r > 150 and g < 70 and b < 70)
            self.assertLess(rossi, 500, soc)

    def test_titolo_lungo_sotto_il_logo_e_dentro(self):
        lungo = "Los 5 agujeros negros mas extremos y monstruosos jamas descubiertos en el universo observable"
        for soc, g in copertina.PIATTAFORME.items():
            vecchi = {k: getattr(copertina, k) for k in g}
            for k, val in g.items():
                setattr(copertina, k, val)
            try:
                ass = copertina._ass(os.path.join(self.dir, "t.ass"), lungo, "#FFAA00", "#102040", editor.FONT)
                x0, y0, x1, y1 = copertina._ingombro(ass=ass)
                self.assertGreaterEqual(y0, copertina.LOGO_Y + copertina.ALTO_LOGO, soc)  # non sale sul logo
                self.assertLessEqual(y1, copertina.BASSO_MAX, soc)
                self.assertGreater(x0, 0, soc)
                self.assertLess(x1, copertina.W, soc)
            finally:
                for k, val in vecchi.items():
                    setattr(copertina, k, val)


if __name__ == "__main__":
    unittest.main()
