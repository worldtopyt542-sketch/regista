import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import carosello  # noqa: E402
import fatti  # noqa: E402


def gruppo(gid):
    return {"id": gid, "titolo": "Titolo " + gid, "formato": "facts", "creato": "2026-12-10T10:00",
            "versioni": {"it": {"titolo": "T", "file_id": "F"}}}


class TestModifiche(unittest.TestCase):
    def setUp(self):
        self.tutti = {"g1": gruppo("g1"), "g2": gruppo("g2")}
        self.st = {"carosello": {"10": {"msg": 1, "coda": ["g1", "g2"], "storia": [], "visti": [], "lingua": "it",
                                        "mostrato": None}}, "feedback": [], "gruppi_fatti": []}
        self.inviati = []
        self.p = mock.patch.object(carosello, "_tg", lambda t, m, **d: self.inviati.append((m, d)) or {"message_id": 9})
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_pulsante_rotella(self):
        _, _, testo, tast = carosello.vista(self.st, 10, self.tutti, [10])
        self.assertIn("car:mod:g1", [b["callback_data"] for riga in tast for b in riga])

    def test_flusso_modifica_solo_questo_e_per_tutti(self):
        q = {"id": "q", "data": "car:mod:g1", "message": {"chat": {"id": 10}}}
        carosello.bottone("t", self.st, q, self.tutti, lambda v: None)
        s = self.st["carosello"]["10"]
        self.assertEqual(s["attesa_mod"], {"gid": "g1"})
        voce = {"data": "d1", "gruppo": "g1", "chi": "Fra", "chat": 10, "testo": "musica piu' bassa"}
        self.st["feedback"].append(voce)
        carosello.modifica_salvata("t", self.st, 10, "g1", voce)
        self.assertTrue(voce["modifica"])
        self.assertEqual(s["coda"], ["g2"])
        q2 = {"id": "q2", "data": "car:amb:tutti", "message": {"chat": {"id": 10}}}
        carosello.bottone("t", self.st, q2, self.tutti, lambda v: None)
        generale = self.st["feedback"][-1]
        self.assertIsNone(generale["gruppo"])
        self.assertTrue(generale["default"])
        self.assertIn("musica", generale["testo"])

    def test_rifinitura_senza_like(self):
        fb = [{"data": "d1", "gruppo": "g1", "chi": "Fra", "chat": 10, "testo": "musica piu' bassa", "modifica": True}]
        out = fatti.rifiniture({}, self.tutti, fb, [], 3)
        self.assertEqual([r["gid"] for r in out], ["g1"])
        self.assertEqual(out[0]["modifica"], 1)


if __name__ == "__main__":
    unittest.main()
