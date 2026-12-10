import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pubblica  # noqa: E402


class TestRiordina(unittest.TestCase):
    def test_ritira_extra_cancella_copie_e_pulsanti(self):
        st = {"extra": {"g1": {"bottoni": ["10:5"], "copie": {"it": ["10:3"], "en": ["10:4", "20:7"]}}}}
        chiamate = []
        with mock.patch.object(pubblica, "tg", lambda t, m, **d: chiamate.append((m, d["chat_id"], d["message_id"]))):
            n = pubblica.ritira_extra("x", st)
        self.assertEqual(n, 4)
        self.assertEqual(sorted(c[2] for c in chiamate), [3, 4, 5, 7])
        self.assertEqual(st["extra"], {})

    def test_errore_telegram_non_blocca(self):
        st = {"extra": {"g1": {"bottoni": ["10:5", "10:6"], "copie": {}}}}

        def tg(t, m, **d):
            if d["message_id"] == 5:
                raise RuntimeError("message to delete not found")
        with mock.patch.object(pubblica, "tg", tg):
            self.assertEqual(pubblica.ritira_extra("x", st), 1)


if __name__ == "__main__":
    unittest.main()
