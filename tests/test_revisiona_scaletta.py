import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import carosello  # noqa: E402
import pubblica  # noqa: E402


def gruppo(gid, titolo):
    return {"id": gid, "titolo": titolo, "formato": "facts", "creato": "2026-12-10T10:00",
            "versioni": {"it": {"titolo": titolo + " IT", "file_id": "F"}, "en": {"titolo": titolo + " EN", "file_id": "F"}}}


class TestScaletta(unittest.TestCase):
    def test_ordine_ora_italiana_e_piattaforme(self):
        tutti = {"g1": gruppo("g1", "Saturno"), "g2": gruppo("g2", "Giove")}
        st = {"programmati": [
            {"gruppo": "g2", "lingua": "en", "quando": "2026-12-12T20:15:00+00:00"},
            {"gruppo": "g1", "lingua": "it", "quando": "2026-12-12T12:15:00+00:00"},
            {"gruppo": "g1", "lingua": "it", "quando": "2026-12-01T12:15:00+00:00"}]}  # gia' passato
        cache = {"it": ["tiktok", "youtube"], "en": ["youtube"]}
        t = pubblica.testo_scaletta(st, tutti, {}, dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc), cache)
        self.assertIn("2 post", t)
        self.assertLess(t.index("13:15 IT · Saturno IT → TikTok, YouTube"), t.index("21:15 EN · Giove EN → YouTube"))
        self.assertIn("Sab 12/12", t)

    def test_vuota(self):
        self.assertIn("Niente in programma", pubblica.testo_scaletta({"programmati": []}, {}, {}))


class TestRevisiona(unittest.TestCase):
    def test_coda_con_tutti_i_da_decidere(self):
        tutti = {"g1": gruppo("g1", "A"), "g2": gruppo("g2", "B")}
        st = {"carosello": {"10": {"msg": None, "coda": [], "storia": ["g1"], "visti": [], "lingua": "it", "mostrato": None}},
              "feedback": [{"gruppo": "g1", "voto": "su", "chat": 10, "chi": "Fra"}], "gruppi_fatti": []}
        with mock.patch.object(carosello, "_tg", lambda t, m, **d: {"message_id": 5}), \
                mock.patch.object(carosello, "sostituiti", lambda tutti, storico=None: set()), \
                mock.patch("comune.look_ok", lambda g: True):
            n = carosello.revisiona("t", st, 10, tutti, [10], ["g1", "g2"])
        self.assertEqual(n, 2)
        self.assertEqual(st["carosello"]["10"]["coda"], ["g1", "g2"])  # anche g1, gia' votato 👍


if __name__ == "__main__":
    unittest.main()
