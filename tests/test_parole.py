import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import editor  # noqa: E402


class TestParole(unittest.TestCase):
    def test_asterisco_attaccato(self):
        parole = [(0.0, 0.5, "Sagittarius"), (0.5, 0.8, "A"), (0.8, 0.9, "*"), (1.0, 1.4, "holds")]
        g = editor.gruppi_parole(parole, "", 2.0)
        self.assertEqual([w for gr in g for _, _, w in gr], ["Sagittarius", "A*", "holds"])

    def test_parole_normali(self):
        parole = [(0.0, 0.5, "M87*"), (0.5, 1.0, "holds"), (1.0, 1.5, "40")]
        g = editor.gruppi_parole(parole, "", 2.0)
        self.assertEqual([w for gr in g for _, _, w in gr], ["M87*", "holds", "40"])


if __name__ == "__main__":
    unittest.main()
