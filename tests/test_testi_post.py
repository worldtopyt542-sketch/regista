import datetime as dt, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import testi_post as t

DESC = "The biggest black hole weighs 66 billion suns. Which one scares you most?"
TAGS = "#space #blackhole #astronomy #universe #nasa #shorts #planetoffscale"
CRED = "🎥 Footage: NASA (public domain)"


class TestiPost(unittest.TestCase):
    def test_emoji(self):
        self.assertEqual(t.emoji("5 Biggest Black Holes Ever Found"), "🕳️")
        self.assertEqual(t.emoji("I 5 buchi neri più grandi"), "🕳️")
        self.assertEqual(t.emoji("Start here"), "🌌")  # "star" non scatta su "start"
        self.assertEqual(t.emoji("La galaxia más lejana"), "🌌")
        self.assertEqual(t.emoji("Rocket launch at night"), "🚀")

    def test_youtube(self):
        tit, testo = t.per_piattaforma("youtube", "5 Biggest Black Holes", DESC, TAGS, CRED)
        self.assertTrue(tit.endswith("🕳️") and len(tit) <= 100)
        righe = [r for r in testo.split("\n") if r.startswith("#")]
        self.assertTrue(righe[0].startswith("#shorts #space #blackhole"))  # i primi 3 li mostra YouTube
        self.assertIn("🎥 Video: NASA", testo)

    def test_tiktok_instagram(self):
        for s in ("tiktok", "instagram"):
            _, testo = t.per_piattaforma(s, "5 Biggest Black Holes", DESC, TAGS, CRED, "it")
            self.assertTrue(testo.startswith("🕳️ 5 Biggest Black Holes"))
            self.assertNotIn("#shorts", testo)
            self.assertLessEqual(testo.count("#"), 5)
            self.assertIn("#planetoffscale", testo)
            self.assertIn("🎥 Video: NASA", testo)
        _, ig = t.per_piattaforma("instagram", "X", DESC, TAGS, CRED, "it")
        self.assertIn("Salvalo", ig)

    def test_tutti(self):
        d = t.tutti(["youtube", "tiktok"], "Titolo", DESC, TAGS, CRED)
        self.assertEqual(set(d), {"youtube", "tiktok"})


    def test_fonti_breve(self):
        """Fra 14/12: fonti in due righe corte, distinte, con licenza e link dei CC BY; niente URL NASA lunghi."""
        cred = ("🎥 Footage:\n- NASA, Black hole: https://images.nasa.gov/details/A\n"
                "- NASA's Scientific Visualization Studio, Sgr A*: https://svs.gsfc.nasa.gov/14523/\n"
                "- ESA/Hubble (heic1902a), CC BY 4.0, modified: https://esahubble.org/videos/heic1902a/\n"
                "NASA footage is public domain. NASA does not endorse this channel.")
        desc = "66 billion suns.\n\n📚 Sources: nasa.gov, en.wikipedia.org, esa.int, science.nasa.gov"
        _, ig = t.per_piattaforma("instagram", "Biggest Black Holes", desc, TAGS, cred, "en")
        self.assertIn("📚 Sources: NASA, Wikipedia, ESA\n🎥 Video: NASA (public domain), ESA/Hubble (CC BY 4.0, edited, "
                      "esahubble.org/videos/heic1902a) · not endorsed by NASA", ig)
        self.assertNotIn("images.nasa.gov", ig)
        self.assertEqual(ig.count("📚"), 1)
        self.assertIn("🤯 Bonus fact:", ig)
        clip = ('🎥 Original: "Timelapse" by AstroCam — https://www.youtube.com/watch?v=abc\n'
                "License: CC BY 4.0 (creativecommons.org/licenses/by/4.0) · edited (cut, captions, music levels)")
        self.assertEqual(t.fonti_breve(clip, [], "it"), "🎥 Video: AstroCam (CC BY 4.0, modificato, youtube.com/watch?v=abc)")

    def test_bonus_tutte_le_lingue(self):
        for lingua in ("en", "it", "es", "hi"):
            b = t.bonus("5 Biggest Black Holes", "", lingua)
            self.assertTrue(b.startswith("🤯 ") and len(b) > 30, lingua)
        self.assertEqual(t.bonus("Saturn rings"), t.bonus("Saturn rings"))  # stesso video, stessa curiosita'

    def test_evento_capodanno(self):
        """Andrea 01/01: frase e hashtag di Capodanno solo in quei giorni, nell'ora del canale, senza sforare i 5 hashtag."""
        festa = dt.datetime(2027, 1, 1, 12, tzinfo=dt.timezone.utc)
        for lingua in ("en", "it", "es", "hi"):
            frase, tag = t.evento("Titolo", lingua, festa)
            self.assertTrue(frase.startswith("🎆") and len(tag) == 2, lingua)
            self.assertEqual(t.evento("Titolo", lingua, dt.datetime(2027, 1, 10, tzinfo=dt.timezone.utc)), ("", []))
            with mock.patch.object(t, "evento", return_value=(frase, tag)):
                for s in ("youtube", "tiktok", "instagram"):
                    _, testo = t.per_piattaforma(s, "5 Biggest Black Holes", DESC, TAGS, CRED, lingua)
                    self.assertIn(frase, testo)
                    self.assertIn(tag[0], testo)
                    self.assertLessEqual(testo.count("#"), 5)
                    self.assertIn("#planetoffscale", testo)
                _, lungo = t.per_piattaforma("instagram", "X", "d" * 1750, TAGS, CRED, lingua, vede="v" * 300)
                self.assertTrue(lungo.endswith("#planetoffscale"))  # crediti e hashtag mai tagliati per la frase
        fine = dt.datetime(2027, 1, 4, 3, tzinfo=dt.timezone.utc)  # a New York e' ancora il 3, a Roma il 4
        self.assertTrue(t.evento("Titolo", "en", fine)[0])
        self.assertEqual(t.evento("Titolo", "it", fine), ("", []))


if __name__ == "__main__":
    unittest.main()
