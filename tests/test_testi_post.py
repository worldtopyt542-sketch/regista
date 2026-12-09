import os, sys, unittest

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
        self.assertIn(CRED, testo)

    def test_tiktok_instagram(self):
        for s in ("tiktok", "instagram"):
            _, testo = t.per_piattaforma(s, "5 Biggest Black Holes", DESC, TAGS, CRED, "it")
            self.assertTrue(testo.startswith("🕳️ 5 Biggest Black Holes"))
            self.assertNotIn("#shorts", testo)
            self.assertLessEqual(testo.count("#"), 5)
            self.assertIn("#planetoffscale", testo)
            self.assertIn(CRED, testo)
        _, ig = t.per_piattaforma("instagram", "X", DESC, TAGS, CRED, "it")
        self.assertIn("Salvalo", ig)

    def test_tutti(self):
        d = t.tutti(["youtube", "tiktok"], "Titolo", DESC, TAGS, CRED)
        self.assertEqual(set(d), {"youtube", "tiktok"})


if __name__ == "__main__":
    unittest.main()
