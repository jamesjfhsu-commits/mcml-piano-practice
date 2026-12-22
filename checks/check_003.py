"""Acceptance check for work order 2026-12-13-003 (written by Claude, the reviewer).

The red score playhead must sit on the actual notes, not be spread linearly over the bar.
Run:  .venv/Scripts/python.exe checks/check_003.py      -> last line "check_003: 0 failure(s)"
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
fails = []


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


data = json.loads((ROOT / "output" / "notes.json").read_text(encoding="utf-8"))
bars = {b["bar"]: b for b in data["bars"]}

# --- data: 12 onset x positions per bar, in PDF points, inside the bbox, increasing ---
for n, b in bars.items():
    xs = b.get("onsets_x")
    bb = b["bbox"]
    good = (isinstance(xs, list) and len(xs) == b.get("eighths", 12)
            and all(isinstance(x, (int, float)) for x in xs)
            and all(bb["x0"] < x < bb["x1"] for x in xs)
            and all(a < c for a, c in zip(xs, xs[1:])))
    check(good, f"bar {n}: onsets_x has one increasing value per eighth (12 or 8) inside bbox ({xs if not good else 'ok'})")

# Glyph origins Claude measured in the PDF (left edge of the notehead); centre is ~3.5 pt to the right.
# Full score (2026-12-23): bar 12 moved to page 3; bars 17+ are 4/4 (8 eighths).
MEASURED = {(1, 0): 181, (1, 3): 227, (2, 0): 376, (9, 3): 179, (9, 11): 320, (12, 0): 347,
            (17, 0): 136, (20, 4): 463, (24, 7): 531}
for (bar, on), x in MEASURED.items():
    got = bars[bar].get("onsets_x", [None] * 12)[on]
    check(got is not None and x - 1 <= got <= x + 9, f"bar {bar} onset {on} x near notehead at {x} pt (got {got})")
x0 = bars[1]["bbox"]["x0"]
check(bars[1].get("onsets_x", [0])[0] - x0 > 60, "bar 1 onset 0 is after clef/key/time signature, not at the barline")

# --- page: playhead position on the displayed crop ---
JS_POS = """() => {
  const img = document.querySelector('#score-crop');
  const ph = document.querySelector('#playhead');
  if (!img || !ph) return null;
  const r = img.getBoundingClientRect(), p = ph.getBoundingClientRect();
  const fit = getComputedStyle(img).objectFit;
  let left = r.left, width = r.width;
  if (fit === 'contain' || fit === 'scale-down') {
    const s = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight);
    width = img.naturalWidth * s; left = r.left + (r.width - width) / 2;
  }
  return {phx: p.left + p.width / 2, left, width, bar: img.dataset.bar, vis: getComputedStyle(ph).display !== 'none'};
}"""


def expected_px(pos, bar, x):
    bb = bars[bar]["bbox"]
    return pos["left"] + (x - bb["x0"]) / (bb["x1"] - bb["x0"]) * pos["width"]


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto((ROOT / "output" / "practice.html").as_uri())
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)

    for bar, on in ((9, 3), (1, 0), (1, 6), (4, 9), (12, 11)):
        pg.evaluate(f"mcml.seek({bar}, {on})")
        pg.wait_for_timeout(150)
        pos = pg.evaluate(JS_POS)
        if not pos:
            check(False, "#score-crop and #playhead exist")
            break
        want = expected_px(pos, bar, bars[bar]["onsets_x"][on])
        check(pos["vis"] and pos["bar"] == str(bar) and abs(pos["phx"] - want) <= 4,
              f"seek({bar},{on}): playhead at {pos['phx']:.0f}px, expected {want:.0f}px ±4")

    # while playing at 100% from bar 1, the playhead moves forward along the notes
    pg.evaluate("mcml.setCountIn(false); mcml.setWait(false); mcml.setTempo(100); mcml.setLoop(1, 12); mcml.seek(1, 0); mcml.play()")
    xs = []
    for _ in range(6):
        time.sleep(0.25)
        pos = pg.evaluate(JS_POS)
        xs.append(pos["phx"] if pos else 0)
    pg.evaluate("mcml.pause()")
    st = pg.evaluate("[mcml.state().bar, mcml.state().onset]") if pos else [0, 0]
    check(all(a <= c for a, c in zip(xs, xs[1:])) and xs[-1] - xs[0] > 40, f"playhead moves forward while playing ({[round(x) for x in xs]})")
    if st[0] == 1:
        pos = pg.evaluate(JS_POS)
        on = st[1]
        lo = expected_px(pos, 1, bars[1]["onsets_x"][on]) - 4
        hi = expected_px(pos, 1, bars[1]["onsets_x"][on + 1] if on < 11 else bars[1]["bbox"]["x1"]) + 4
        check(lo <= pos["phx"] <= hi, f"paused at onset {on}: playhead between that note and the next ({pos['phx']:.0f} in {lo:.0f}..{hi:.0f})")

    # earlier checks must still pass: just confirm the API is intact
    check(not errors, f"no console errors ({errors[:3]})")
    b.close()

print(f"check_003: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
