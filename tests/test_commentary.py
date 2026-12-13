import unittest

from tools.build_page import render_commentary


class CommentaryTests(unittest.TestCase):
    def test_bars_page_build(self):
        html = render_commentary()
        for n in range(1, 13):
            with self.subTest(bar=n):
                self.assertIn(f'href="#bar-{n}"', html)
                self.assertEqual(html.count(f'id="bar-{n}"'), 1)
                self.assertIn(f'src="score-large/bar{n:02}.png"', html)
                self.assertIn(f'href="practice.html?bar={n}"', html)
