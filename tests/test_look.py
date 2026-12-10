import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune, carosello

V = {"en": {"file_id": "x"}}


class TestLook(unittest.TestCase):
    def test_solo_video_col_look_nuovo(self):
        cfg = {"pubblica": {"look_dal": "2026-12-09T19:23"}}
        self.assertFalse(comune.look_ok({"creato": "2026-12-08T10:00:00.123"}, cfg))
        self.assertTrue(comune.look_ok({"creato": "2026-12-09T21:00:00"}, cfg))
        self.assertTrue(comune.look_ok({}, cfg))
        self.assertTrue(comune.look_ok({"creato": "2020-01-01"}, {"pubblica": {}}))

    def test_il_carosello_non_mostra_i_vecchi(self):
        self.assertFalse(carosello.votabile({"creato": "2026-12-01T00:00:00", "versioni": V}))
        self.assertTrue(carosello.votabile({"creato": "2026-12-10T00:00:00", "versioni": V}))


if __name__ == "__main__":
    unittest.main()
