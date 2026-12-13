import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright


class BarWaitTest(unittest.TestCase):
    def test_chord_order_and_window_edges(self):
        page_path = Path(__file__).resolve().parents[1] / "output" / "practice.html"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge")
            page = browser.new_page()
            page.goto(page_path.as_uri())
            results = page.evaluate("""() => {
              mcml.setTempo(100);
              mcml.setHands('L');
              mcml.setTolerance('strict');
              const chord = notes.filter(n => n.bar === 9 && shown(n)).reverse();
              events = chord.map(n => ({m:n.midi, t:1000+n.onset*1000/3}));
              events.filter(e => e.t === 1000).forEach(e => e.t -= 90);
              events.push({m:36,t:4910});
              const pass = judge(9,1000,5000);
              events.push({m:36,t:4909});
              return [pass.ok,judge(9,1000,5000).wrong];
            }""")
            browser.close()
        self.assertEqual(results, [True, [36]])
