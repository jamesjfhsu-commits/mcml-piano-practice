"""Acceptance check for work order 2026-12-13-002 (written by Claude, the reviewer).

Drives output/practice.html in Edge (file://) through the window.mcml test API.
Run:  .venv/Scripts/python.exe checks/check_002.py      -> last line "check_002: 0 failure(s)"
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "output" / "practice.html"
fails = []


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def lit(pg):
    return sorted((x["midi"], x["hand"]) for x in pg.evaluate("mcml.state().lit"))


if not PAGE.exists():
    print("FAIL output/practice.html missing")
    print("check_002: 1 failure(s)")
    sys.exit(1)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(PAGE.as_uri())
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)

    s = pg.evaluate("mcml.state()")
    check(s["bar"] == 1 and s["onset"] == 0 and not s["playing"], f"starts at bar 1 onset 0, stopped (got {s['bar']},{s['onset']},{s['playing']})")
    check(s["tempoPct"] == 50, f"default tempo 50% (got {s['tempoPct']})")

    # keyboard ranges
    pg.evaluate("mcml.setRange('full')")
    keys = pg.evaluate("[...document.querySelectorAll('[data-midi]')].map(e => +e.dataset.midi)")
    check(len(keys) == 61 and min(keys) == 36 and max(keys) == 96, f"full range = 61 keys C2..C7 (got {len(keys)} {min(keys) if keys else None}..{max(keys) if keys else None})")
    pg.evaluate("mcml.setRange('song')")
    keys = pg.evaluate("[...document.querySelectorAll('[data-midi]')].map(e => +e.dataset.midi)")
    check(keys and min(keys) <= 65 and max(keys) >= 96 and len(keys) < 61, f"song range covers F4..C7 with fewer keys (got {len(keys)})")

    # what is lit at bar 9, eighth 3: RH Bb6; LH Gb4 Bb4 Db5 F5 (held) + Bb5
    pg.evaluate("mcml.seek(9, 3)")
    want = sorted([(94, "R"), (66, "L"), (70, "L"), (73, "L"), (77, "L"), (82, "L")])
    check(lit(pg) == want, f"bar 9 onset 3 lit {want} (got {lit(pg)})")
    cls = pg.evaluate("[94,70,82].map(m => document.querySelector(`[data-midi='${m}']`).className)")
    check("target-R" in cls[0] and "target-L" in cls[1] and "target-L" in cls[2], f"key classes target-R / target-L (got {cls})")

    pg.evaluate("mcml.setHands('R')")
    check(all(h == "R" for _, h in lit(pg)) and lit(pg), "hands R shows only right-hand targets")
    pg.evaluate("mcml.setHands('L')")
    check(all(h == "L" for _, h in lit(pg)) and lit(pg), "hands L shows only left-hand targets")
    pg.evaluate("mcml.setHands('both')")

    # chords and score crop
    pg.evaluate("mcml.seek(4, 0)")
    c1 = pg.evaluate("mcml.state().chord")
    pg.evaluate("mcml.seek(4, 6)")
    c2 = pg.evaluate("mcml.state().chord")
    check((c1, c2) == ("Bbm7", "Db/Ab"), f"bar 4 chords Bbm7 then Db/Ab (got {c1}, {c2})")
    pg.evaluate("mcml.seek(7, 0)")
    crop = pg.evaluate("(() => { const i = document.querySelector('#score-crop'); return i && [i.dataset.bar, i.naturalWidth, Math.round(i.getBoundingClientRect().width)]; })()")
    check(crop and crop[0] == "7" and crop[1] >= 400 and crop[2] >= 500, f"score crop shows bar 7, natural >= 400 px, shown >= 500 px wide (got {crop})")

    # tempo
    pg.evaluate("mcml.setTempo(50)")
    check(abs(pg.evaluate("mcml.state().secondsPerBar") - 8) < 0.01, "50% tempo = 8 s per bar")
    pg.evaluate("mcml.setTempo(100)")
    check(abs(pg.evaluate("mcml.state().secondsPerBar") - 4) < 0.01, "100% tempo = 4 s per bar")

    # loop: from bar 12 eighth 9 at 100%, 1 s later playback must wrap to bar 11
    pg.evaluate("mcml.setCountIn(false); mcml.setWait(false); mcml.setLoop(11, 12); mcml.seek(12, 9); mcml.play()")
    time.sleep(2.0)
    s = pg.evaluate("mcml.state()")
    check(s["playing"] and s["bar"] == 11 and s["loop"] == [11, 12], f"loop 11-12 wraps to bar 11 (got bar {s['bar']}, playing {s['playing']}, loop {s['loop']})")
    time.sleep(1.0)
    o1 = pg.evaluate("mcml.state().onset")
    time.sleep(1.0)
    o2 = pg.evaluate("mcml.state().onset")
    check(o2 > o1, f"playhead moves while playing ({o1} -> {o2})")
    pg.evaluate("mcml.pause()")
    s1 = pg.evaluate("[mcml.state().bar, mcml.state().onset]")
    time.sleep(0.8)
    s2 = pg.evaluate("[mcml.state().bar, mcml.state().onset]")
    check(s1 == s2 and not pg.evaluate("mcml.state().playing"), f"pause holds position ({s1} vs {s2})")

    # player input (same path as Web MIDI)
    pg.evaluate("mcml.noteOn(94)")
    k = pg.evaluate("document.querySelector(`[data-midi='94']`).className")
    check("pressed" in k and 94 in pg.evaluate("mcml.state().pressed"), f"noteOn marks key pressed (got '{k}')")
    pg.evaluate("mcml.noteOff(94)")
    check("pressed" not in pg.evaluate("document.querySelector(`[data-midi='94']`).className"), "noteOff clears pressed")

    # wait mode: right hand, bar 1 onset 0 needs F6 (89)
    pg.evaluate("mcml.setLoop(1, 12); mcml.setHands('R'); mcml.setWait(true); mcml.seek(1, 0); mcml.play()")
    time.sleep(1.2)
    s = pg.evaluate("[mcml.state().bar, mcml.state().onset]")
    check(s == [1, 0], f"wait mode holds at bar 1 onset 0 until played (got {s})")
    pg.evaluate("mcml.noteOn(88)")  # wrong key (E6) must not release
    time.sleep(0.6)
    check(pg.evaluate("mcml.state().onset") == 0, "wrong key does not advance")
    pg.evaluate("mcml.noteOff(88); mcml.noteOn(89)")
    time.sleep(0.8)
    pg.evaluate("mcml.noteOff(89)")
    check(pg.evaluate("mcml.state().onset") >= 1, "right key advances")
    pg.evaluate("mcml.pause()")

    check(not errors, f"no console errors ({errors[:3]})")
    b.close()

print(f"check_002: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
