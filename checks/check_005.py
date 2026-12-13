"""Acceptance check for work order 2026-12-13-005 (004 revise 1), written by Claude.

Bug: on the first play the AudioContext clock has not started yet when the page computes its
audio->performance.now() origin, so playhead / beat dots / judging ran 0.6-1 s AHEAD of the sound.
This check compares the page's origin with the audio device's own timestamp (getOutputTimestamp),
which check_004 could not see because it compared the playhead with barStartMs (same origin).
Run:  .venv/Scripts/python.exe checks/check_005.py      -> last line "check_005: 0 failure(s)"
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "output" / "practice.html"
fails = []
TOL_MS = 25

# Device truth: perf-ms at which context time 0 is heard.
TRUTH = """() => { const s = ctx.getOutputTimestamp();
  return s.contextTime > 0 ? s.performanceTime - 1000 * s.contextTime : null; }"""


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def errors_over(pg, label, seconds=3.0):
    errs = []
    t0 = time.time()
    while time.time() - t0 < seconds:
        time.sleep(0.25)
        truth = pg.evaluate(TRUTH)
        page = pg.evaluate("mcml.state().audioOriginMs")
        if truth is not None and page is not None:
            errs.append(round(page - truth, 1))
    bad = [e for e in errs if abs(e) > TOL_MS]
    check(errs and not bad, f"{label}: page origin within ±{TOL_MS} ms of the audio device clock (errors ms {errs})")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    for run in range(2):  # two fresh pages: the bug shows on the very first play
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(PAGE.as_uri())
        pg.wait_for_function("window.mcml && mcml.state", timeout=10000)
        check("audioOriginMs" in pg.evaluate("mcml.state()"), "state() exposes audioOriginMs (perf ms of audio time 0 as heard, without syncMs)")
        pg.evaluate("mcml.setSync(0); mcml.setCountIn(true); mcml.setTempo(50); mcml.setLoop(1, 12); mcml.seek(1)")
        pg.evaluate("mcml.play()")
        errors_over(pg, f"page {run + 1}, first play with count-in")
        pg.evaluate("mcml.pause()")
        time.sleep(0.5)
        pg.evaluate("mcml.setCountIn(false); mcml.play()")
        errors_over(pg, f"page {run + 1}, play after pause", 2.0)
        pg.evaluate("mcml.pause()")
        # syncMs must still be added on top of the corrected origin
        pg.evaluate("mcml.setSync(100); mcml.seek(3); mcml.play()")
        time.sleep(1.5)
        s = pg.evaluate("mcml.state()")
        check(s["syncMs"] == 100 and s.get("audioOriginMs") is not None, "sync 100 ms kept while origin is reported")
        pg.evaluate("mcml.pause(); mcml.setSync(0)")
        check(not errors, f"no page errors ({errors[:3]})")
        pg.close()
    b.close()

print(f"check_005: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
