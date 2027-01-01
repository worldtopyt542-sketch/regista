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

    def _parole(self, pezzi, testo):
        g = editor.gruppi_parole([(i, i + 1, w) for i, w in enumerate(pezzi)], testo, len(pezzi))
        return [w for gr in g for _, _, w in gr]

    def test_numeri_spezzati_dalla_voce(self):
        for pezzi in (["inclinada", "23.", "4", "grados"], ["inclinada", "23", ".", "4", "grados"],
                      ["inclinada", "23", ".4", "grados"]):
            self.assertEqual(self._parole(pezzi, "inclinada 23.4 grados"), ["inclinada", "23.4", "grados"])
        self.assertEqual(self._parole(["147", ",", "1", "millones"], "147,1 millones"), ["147,1", "millones"])
        self.assertEqual(self._parole(["1.", "234.", "567", "km"], "1.234.567 km"), ["1.234.567", "km"])

    def test_numero_spezzato_tiene_i_tempi(self):
        g = editor.gruppi_parole([(0.0, 0.5, "23."), (0.5, 0.9, "4"), (1.0, 1.4, "grados")], "23.4 grados", 2.0)
        self.assertEqual(g, [[(0.0, 1.0, "23.4"), (1.0, 2.0, "grados")]])

    def test_due_numeri_restano_due(self):
        self.assertEqual(self._parole(["1969.", "4", "anni"], "Nel 1969. 4 anni dopo"), ["1969.", "4", "anni"])
        self.assertEqual(self._parole(["3,", "2,", "1"], "3, 2, 1"), ["3,", "2,", "1"])


if __name__ == "__main__":
    unittest.main()
