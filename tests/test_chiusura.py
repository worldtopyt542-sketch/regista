import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import chiusura


class Chiusura(unittest.TestCase):
    def test_schermata(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            logo = os.path.join(d, "logo.png")
            Image.new("RGBA", (1260, 360), (255, 255, 255, 255)).save(logo)
            for cod in ("it", "en", "es", "xx"):
                out = chiusura.crea(os.path.join(d, f"c_{cod}.png"), logo, "#00E5FF", cod, "@prova")
                self.assertEqual(Image.open(out).size, (1080, 1920))


if __name__ == "__main__":
    unittest.main()
