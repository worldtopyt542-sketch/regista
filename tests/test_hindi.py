import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune, editor, pubblica, testi_post  # noqa: E402


class Hindi(unittest.TestCase):
    def test_font_devanagari_per_hi(self):
        self.assertEqual(editor.font_lingua("hi"), "Mukta ExtraBold")
        self.assertTrue(os.path.exists(editor.file_font("Mukta ExtraBold")))
        self.assertEqual(editor.font_lingua("en"), editor.FONT)

    def test_colore_hi_distinto(self):
        colori = comune.brand()["colori_lingua"]
        self.assertIn(colori["hi"], editor.PALETTE)
        self.assertEqual(len(set(colori.values())), len(colori))

    def test_testi_post_hi(self):
        _, testo = testi_post.per_piattaforma("youtube", "सबसे बड़े ब्लैक होल", "", "#blackhole #space", "", lingua="hi")
        self.assertIn("#अंतरिक्ष", testo)
        self.assertIn(testi_post.DOMANDA["hi"], testo)
        self.assertEqual(testi_post.emoji("मंगल ग्रह"), "🪐")
        _, en = testi_post.per_piattaforma("tiktok", "x", "", "#a #b #c #d #e", "", lingua="en")
        self.assertIn("#d", en)  # EN invariato: nessun hashtag di lingua

    def test_hi_spento_senza_chiave_buffer(self):
        cfg = comune.carica(comune.CONFIG, {})["pubblica"]
        with mock.patch.dict(os.environ, {"BUFFER_API_KEY_HI": ""}):
            self.assertFalse(pubblica.ha_destinazione("hi", cfg))


if __name__ == "__main__":
    unittest.main()
