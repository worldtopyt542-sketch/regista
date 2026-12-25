import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import fonti


def _item(nid, titolo):
    return {"href": "https://x/" + nid, "data": [{"nasa_id": nid, "title": titolo}]}


class TestSuoni(unittest.TestCase):
    def test_query_dalla_precisa_alla_larga(self):
        q = fonti.query_suono("Saturn's radio emissions")
        self.assertEqual(q[0], "Saturn's radio emissions")
        self.assertIn("saturn radio emissions", q)
        self.assertIn("saturn sonification", q)
        self.assertEqual(len(q), len(set(q)))
        self.assertIn("pulsar beat", fonti.query_suono("a pulsar's beat"))

    def test_ripiega_su_ricerca_larga_e_su_video_sonificazione(self):
        chiamate = []

        def finto_json(url, headers=None):
            chiamate.append(url)
            if "search" in url and "media_type=video" in url and "q=pulsar+sonification" in url:
                return {"collection": {"items": [_item("v1", "Pulsar talk with music"),
                                                 _item("v2", "Pulsar Sonification")]}}
            if "search" in url:
                return {"collection": {"items": []}}
            return ["https://x/v2~orig.mp4", "https://x/v2~small.mp4"]

        scaricati = []
        with mock.patch.object(fonti, "_get_json", finto_json), \
                mock.patch.object(fonti, "scarica", lambda u, d, max_mb=0: scaricati.append(u)), \
                mock.patch.object(fonti, "taglia_suono", lambda *a: None):
            wav, info = fonti.nasa_suono("a pulsar's beat", set(), "/tmp/s.wav")
        self.assertEqual(wav, "/tmp/s.wav")
        self.assertEqual(info["id"], "nasa:v2")  # il video senza sonificazione (musica/voce) e' scartato
        self.assertEqual(scaricati, ["https://x/v2~small.mp4"])
        self.assertTrue(any("media_type=audio" in c for c in chiamate))  # prima prova gli audio

    def test_nessun_suono(self):
        with mock.patch.object(fonti, "_get_json", lambda url, headers=None: {"collection": {"items": []}}):
            self.assertEqual(fonti.nasa_suono("nothing", set(), "/tmp/s.wav"), (None, None))

    def test_podcast_e_soggetto_sbagliato_scartati(self):
        # n098 (16/12): puntate del podcast NASA prese come suoni di Saturno, Giove e Terra
        self.assertFalse(fonti.pertinente({"title": "HWHAP Ep432 ISS Stem Cells"}, "jupiter"))
        self.assertFalse(fonti.pertinente({"title": "Ep437 Cosmic Perspectives", "keywords": ["Saturn"]}, "saturn"))
        self.assertFalse(fonti.pertinente({"title": "Mars Rover Landing"}, "saturn"))
        self.assertTrue(fonti.pertinente({"title": "Saturn Radio Emissions"}, "saturn"))
        self.assertTrue(fonti.pertinente({"title": "Chorus waves", "keywords": ["Earth", "plasma"]}, "earth"))
        self.assertEqual(fonti.soggetto_suono("the Perseus black hole"), "perseus")

    def test_salta_il_podcast_e_prende_il_suono_vero(self):
        def finto_json(url, headers=None):
            if "search" in url and "media_type=audio" in url:
                return {"collection": {"items": [_item("p1", "HWHAP Ep437 Saturn"), _item("a1", "Saturn Radio Emissions")]}}
            if "search" in url:
                return {"collection": {"items": []}}
            return ["https://x/a1~orig.mp3"]

        with mock.patch.object(fonti, "_get_json", finto_json), \
                mock.patch.object(fonti, "scarica", lambda u, d, max_mb=0: None), \
                mock.patch.object(fonti, "taglia_suono", lambda *a: None):
            wav, info = fonti.nasa_suono("Saturn's radio emissions", set(), "/tmp/s.wav")
        self.assertEqual(info["id"], "nasa:a1")

    def test_riserva_svs(self):
        def finto_json(url, headers=None):
            if "images-api" in url:
                return {"collection": {"items": []}}
            if "wp-json" in url:  # SVS su science.nasa.gov (dic 2026): API WordPress, categoria SVS
                return [{"id": 1, "link": "https://science.nasa.gov/svs/pulsar-fly/", "title": {"rendered": "Pulsar fly-through"},
                         "excerpt": {"rendered": "<p>animation</p>"}},
                        {"id": 2, "link": "https://science.nasa.gov/svs/pulsar-son/", "title": {"rendered": "Sonification of a Pulsar"},
                         "excerpt": {"rendered": ""}}]
            raise AssertionError(url)

        pagina = {"media_groups": [{"items": [{"instance": {"url": "https://svs/2/pulsar_1080p.mp4", "width": 1920, "height": 1080}},
                                              {"instance": {"url": "https://svs/2/pulsar_sound.mp3"}}]}]}
        scaricati = []
        with mock.patch.object(fonti, "_get_json", finto_json), \
                mock.patch.object(fonti, "svs_pagina", lambda link: pagina), \
                mock.patch.object(fonti, "scarica", lambda u, d, max_mb=0: scaricati.append(u)), \
                mock.patch.object(fonti, "taglia_suono", lambda *a: None):
            wav, info = fonti.nasa_suono("a pulsar's beat", set(), "/tmp/s.wav")
        self.assertEqual(info["id"], "svs:2")  # la pagina senza sonificazione e' scartata
        self.assertEqual(scaricati, ["https://svs/2/pulsar_sound.mp3"])  # prima il file audio
        self.assertIn("https://science.nasa.gov/svs/pulsar-son/", info["fonte"])

    def test_svs_pagina_legge_file_e_misure(self):
        base = "https://assets.science.nasa.gov/content/dam/science/cds/svs/a013902/"
        html = (f'<a href="{base}DF_WIDE.mp4">x</a><span>DF_WIDE.mp4 (Original)</span> <span>MP4</span> 1920 × 1080'
                f'<a href="{base}DF_VERT.mp4">y</a> DF_VERT.mp4 MP4 1080 × 1920 <a href="{base}suono.mp3">z</a>'
                f'<a href="{base}DF_WIDE.mp4">di nuovo</a>')
        with mock.patch.object(fonti, "_get_text", lambda url: html):
            items = fonti.svs_pagina("https://science.nasa.gov/svs/x/")["media_groups"][0]["items"]
        self.assertEqual([(i["instance"]["url"].rsplit("/", 1)[1], i["instance"]["media_type"], i["instance"]["width"],
                           i["instance"]["height"]) for i in items],
                         [("DF_WIDE.mp4", "Movie", 1920, 1080), ("DF_VERT.mp4", "Movie", 1080, 1920), ("suono.mp3", "Audio", 0, 0)])

    def test_svs_salta_le_interviste(self):
        risultati = [{"id": 5, "link": "https://science.nasa.gov/svs/a/", "title": "NASA Interview Opportunity: Roman", "description": ""},
                     {"id": 6, "link": "https://science.nasa.gov/svs/b/", "title": "Saturn's Rings", "description": ""}]
        film = {"media_groups": [{"items": [{"instance": {"url": "https://x/ring_1080.mp4", "media_type": "Movie",
                                                           "width": 1920, "height": 1080}}]}]}
        with mock.patch.object(fonti, "svs_cerca", lambda q: risultati), mock.patch.object(fonti, "svs_pagina", lambda l: film):
            info = fonti.svs("Saturn rings", set())
        self.assertEqual(info["id"], "svs:6")
        self.assertTrue(info["fonte"].endswith("https://science.nasa.gov/svs/b/"))


if __name__ == "__main__":
    unittest.main()
