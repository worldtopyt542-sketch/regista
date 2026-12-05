import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ambient, musica


class Ambient(unittest.TestCase):
    def test_viaggi_validi(self):
        cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json"), encoding="utf-8"))
        a = cfg["ambient"]
        self.assertTrue(a["viaggi"])
        for v in a["viaggi"]:
            self.assertIn(v.get("musica", a["musica"]), musica.TEMI)
            for sc in v["scene"]:
                self.assertIn(sc["tipo"], ("galassia", "nebulosa", "pianeta", "foto"))
                if sc["tipo"] == "foto":
                    self.assertTrue(sc["query"])
        self.assertIs(ambient.prossimo_viaggio(a, len(a["viaggi"])), a["viaggi"][0])

    def test_galassia_e_camera(self):
        from PIL import Image
        g = ambient.galassia(1, lato=256)
        self.assertEqual(g.size, (256, 256))
        fr = list(ambient.camera(g, 3, w=90, h=160))
        self.assertEqual([f.size for f in fr], [(90, 160)] * 3)

    def test_stelle_mai_fuori_bordo(self):
        for seme in range(40):  # col vecchio margine di 8 px un seme su pochi faceva crashare il giro su Actions
            self.assertEqual(ambient.stelle_rgba(seme, 64, 96, quante=300).size, (64, 96))

    def test_post_dice_che_e_animazione(self):
        t = ambient.testi_post("it", {}, [], True)
        self.assertIn("animazioni artistiche", t["descrizione"])
        v = {"scene": [{"tipo": "galassia"}, {"tipo": "pianeta", "nome": {"en": "Saturn"}}]}
        t = ambient.testi_post("en", v, ["NASA, Carina"], False)
        self.assertIn("public domain", t["descrizione"])
        self.assertIn("Saturn", t["titolo"])
        tags = ambient.comune.hashtag(t)
        for h in ("#space", "#nasa", "#stars", "#universe", "#planetoffscale"):
            self.assertIn(h, tags)
        self.assertNotIn("nasa", ambient.testi_post("en", v, [], True)["hashtags"])

    def test_scritte(self):
        with tempfile.TemporaryDirectory() as d:
            p = ambient.scritte_ass(os.path.join(d, "s.ass"), [(1, 5, "Saturno"), (6, 9, "")], "DejaVu Sans", "Alza il volume")
            testo = open(p, encoding="utf-8").read()
            self.assertIn("SATURNO", testo)
            self.assertIn("Alza il volume", testo)
            self.assertEqual(testo.count("Dialogue:"), 2)


if __name__ == "__main__":
    unittest.main()
