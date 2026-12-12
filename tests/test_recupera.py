import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica  # noqa: E402


class TestRecupera(unittest.TestCase):
    """Instagram ES collegato tardi (Fra 12/12): i video ES gia' usciti vanno solo su Instagram, uno ogni N ore."""

    def setUp(self):
        self.tutti = {g: {"versioni": {"es": {"file_id": "f" + g}, "it": {"file_id": "i" + g}}} for g in ("a", "b")}
        self.st = {"programmati": [], "log": [
            {"data": "2026-12-11T02:00", "lingua": "es", "esito": "ok", "gruppo": "b"},
            {"data": "2026-12-10T20:30", "lingua": "es", "esito": "ok", "gruppo": "a"},
            {"data": "2026-12-10T21:00", "lingua": "it", "esito": "ok", "gruppo": "a"},
            {"data": "2026-12-11T03:00", "lingua": "es", "esito": "errore", "gruppo": "c"}]}
        self.cfg = {"recupera": {"id": "x", "lingue": {"es": ["instagram"]}, "ogni_ore": 3}}

    def test_solo_es_in_ordine_e_una_volta(self):
        ora = dt.datetime(2026, 12, 12, 17, tzinfo=dt.timezone.utc)
        self.assertEqual(pubblica.recupera(self.st, self.tutti, self.cfg, ora), 2)
        p = self.st["programmati"]
        self.assertEqual([x["gruppo"] for x in p], ["a", "b"])
        self.assertTrue(all(x["solo"] == ["instagram"] and x["lingua"] == "es" for x in p))
        d = [dt.datetime.fromisoformat(x["quando"]) for x in p]
        self.assertEqual(d[1] - d[0], dt.timedelta(hours=3))
        self.assertEqual(pubblica.recupera(self.st, self.tutti, self.cfg, ora), 0)  # stesso id: niente


if __name__ == "__main__":
    unittest.main()
