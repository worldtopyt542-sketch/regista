import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import fonti


class TestEsa(unittest.TestCase):
    def test_salta_link_di_menu(self):
        html = ('<a href="/videos/search/"></a><a href="/videos/feed/"></a><a href="/videos/viewall/"></a>'
                '<a href="/videos/page/2/"></a><a href="https://esahubble.org/videos/heic1613a/"></a>'
                '<a href="/videos/heic1613a/"></a><a href="/videos/heic1914a/"></a>')
        self.assertEqual(fonti.esa_video_ids(html), ["heic1613a", "heic1914a"])


if __name__ == "__main__":
    unittest.main()
