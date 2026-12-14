import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import carosello  # noqa: E402
import pubblica  # noqa: E402


def gruppo(gid, punti=0):
    return {"id": gid, "titolo": gid, "formato": "facts", "creato": "2026-12-10T10:00", "revisione": {"punteggio": punti},
            "versioni": {"it": {"titolo": gid, "file_id": "F"}}}


class TestVotaUnico(unittest.TestCase):
    def setUp(self):
        self.tutti = {"a": gruppo("a"), "b": gruppo("b", 9), "c": gruppo("c", 1), "d": gruppo("d"), "e": gruppo("e")}
        self.st = {"gruppi_fatti": ["e"], "in_attesa": [], "carosello": {},
                   "feedback": [{"gruppo": "a", "voto": "su", "chat": 10, "chi": "Fra"},
                                {"gruppo": "d", "voto": "giu", "chat": 10, "chi": "Fra"}]}
        self.patch = [mock.patch("comune.look_ok", lambda g: True),
                      mock.patch.object(carosello, "sostituiti", lambda tutti, storico=None: set()),
                      mock.patch.object(carosello, "_tg", lambda t, m, **d: self.inviati.append(d) or {"message_id": 5})]
        self.inviati = []
        for p in self.patch:
            p.start()

    def tearDown(self):
        for p in self.patch:
            p.stop()

    def test_ordine(self):
        # prima i 👍, poi i mai votati (revisore piu' alto prima), poi gli altri; mai i gia' decisi
        self.assertEqual(pubblica.ordine_vota(self.st, self.tutti, [10]), ["a", "b", "c", "d"])

    def test_vota_e_proposta_aprono_lo_stesso_carosello(self):
        n = pubblica.vota("t", self.st, 10, self.tutti, [10])
        self.assertEqual(n, 4)
        self.assertEqual(self.st["carosello"]["10"]["coda"], ["a", "b", "c", "d"])
        self.assertIn("4 video", self.inviati[0]["text"])
        self.st["carosello"] = {}
        pubblica.proponi("t", self.st, self.tutti, [10])
        self.assertEqual(self.st["carosello"]["10"]["coda"], ["a", "b", "c", "d"])

    def test_un_solo_comando_nel_menu(self):
        nomi = [c["command"] for c in pubblica.COMANDI]
        self.assertIn("vota", nomi)
        self.assertNotIn("revisiona", nomi)
        self.assertNotIn("proponi", nomi)


if __name__ == "__main__":
    unittest.main()
