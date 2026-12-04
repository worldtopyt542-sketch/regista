import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import telegram


class Risposta:
    def __init__(self, j):
        self.j = j

    def json(self):
        return self.j


class TestTroppeRichieste(unittest.TestCase):
    def test_riprova_dopo_429(self):
        risposte = [Risposta({"ok": False, "error_code": 429, "parameters": {"retry_after": 2}}),
                    Risposta({"ok": True, "result": {"message_id": 7}})]
        with mock.patch.object(telegram.requests, "post", side_effect=risposte), \
                mock.patch("time.sleep") as dorme:
            self.assertEqual(telegram._chiama("t", "sendMessage", chat_id=1, text="x"), {"message_id": 7})
        dorme.assert_called_once_with(3)

    def test_errore_vero_non_riprova(self):
        with mock.patch.object(telegram.requests, "post",
                               return_value=Risposta({"ok": False, "error_code": 400, "description": "no"})):
            with self.assertRaises(RuntimeError):
                telegram._chiama("t", "sendMessage", chat_id=1, text="x")


if __name__ == "__main__":
    unittest.main()
