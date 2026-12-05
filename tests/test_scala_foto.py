import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import scala
from PIL import Image, ImageDraw


class ScalaFoto(unittest.TestCase):
    def _foto(self, d, box, size=(1600, 1200)):
        p = os.path.join(d, "f.png")
        im = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(im).ellipse(box, fill=(200, 150, 90))
        im.save(p)
        return p

    def test_disco_intero_si_usa(self):
        with tempfile.TemporaryDirectory() as d:
            disco = scala.disco_da_foto(self._foto(d, (300, 150, 1300, 1150)), 200)
            self.assertEqual(disco.size, (200, 200))
            self.assertEqual(disco.mode, "RGBA")

    def test_disco_tagliato_o_piccolo_no(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(scala.disco_da_foto(self._foto(d, (900, 100, 1900, 1100)), 200))  # esce dal bordo
            self.assertIsNone(scala.disco_da_foto(self._foto(d, (700, 500, 1000, 800)), 200))  # troppo piccolo

    def test_sprite_senza_foto(self):
        cat = scala.catalogo()
        o = dict(cat["ceres"], foto="")
        sp, fonte = scala._crea_sprite("ceres", o, 120, 0)
        self.assertEqual(sp.size, (120, 120))
        self.assertEqual(fonte, "")
        st, _ = scala._crea_sprite("sun", dict(cat["sun"], foto=""), 120, 0)
        self.assertGreater(st.size[0], 120)  # stella: c'e' l'alone


if __name__ == "__main__":
    unittest.main()
