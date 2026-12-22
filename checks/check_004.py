"""Acceptance check for work order 2026-12-13-004 (written by Claude, the reviewer).

James's feedback after the first GO:KEYS 5 session:
  1. wait mode judges a whole bar (pitch AND timing); any mistake -> the bar is played again
  2. pedal indicator removed
  3. loop 4-6 must play only bars 4-6
  4. playhead / beat timing follows the heard audio (latency; sync fixed at 0 ms, no slider since order 006)
  5. clearer metronome (accent, optional eighth subdivision, own volume)
Run:  .venv/Scripts/python.exe checks/check_004.py      -> last line "check_004: 0 failure(s)"
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "output" / "practice.html"
data = json.loads((ROOT / "output" / "notes.json").read_text(encoding="utf-8"))
fails = []
EIGHTH_MS_100 = 1000 / 3  # 100% tempo: dotted quarter = 60 -> eighth = 333.3 ms


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def rh(bar):
    return sorted((n["onset"], n["midi"]) for n in data["notes"] if n["bar"] == bar and n["hand"] == "R")


def wait_for(pg, js, timeout):
    try:
        pg.wait_for_function(js, timeout=timeout * 1000, polling=20)
        return True
    except Exception:
        return False


if not PAGE.exists():
    print("FAIL output/practice.html missing")
    print("check_004: 1 failure(s)")
    sys.exit(1)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(PAGE.as_uri())
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)
    missing = pg.evaluate("['setSync','setTolerance','setLoop','setWait','noteOn'].filter(f => typeof mcml[f] !== 'function')")
    if missing:
        print(f"FAIL window.mcml is missing {missing}")
        print("check_004: 1 failure(s)")
        sys.exit(1)

    def now_ms():
        return pg.evaluate("performance.now()")

    def play_notes(bar_start, notes, shift=None, skip=(), extra=()):
        """Call mcml.noteOn(midi, t) once each note's time has passed; t is the exact intended time."""
        shift = shift or {}
        events = [(bar_start + on * EIGHTH_MS_100 + 30 + shift.get(i, 0), m)
                  for i, (on, m) in enumerate(notes) if i not in skip]
        events += [(bar_start + on * EIGHTH_MS_100 + 30, m) for on, m in extra]
        for t, m in sorted(events):
            while now_ms() < t:
                time.sleep(0.005)
            pg.evaluate(f"mcml.noteOn({m}, {t}); mcml.noteOff({m})")

    # --- 2. pedal indicator removed ---
    check(pg.evaluate("!document.getElementById('pedal')"), "pedal indicator removed (#pedal absent)")

    # --- 5. metronome controls ---
    ui = pg.evaluate("['metro','metro-sub','metro-vol','tolerance'].map(id => !!document.getElementById(id))")
    check(all(ui), f"controls #metro #metro-sub #metro-vol #tolerance exist (got {ui})")
    check(pg.evaluate("!document.getElementById('sync') && !/畫面同步/.test(document.body.innerText)"), "no sync slider or 畫面同步 text on the page")
    m = pg.evaluate("mcml.state().metronome")
    check(isinstance(m, dict) and {"on", "sub", "volume"} <= set(m), f"state().metronome has on/sub/volume (got {m})")

    # --- 3. loop 4-6 through the real dropdowns ---
    pg.select_option("#from", "4")
    pg.select_option("#to", "6")
    s = pg.evaluate("mcml.state()")
    check(s["loop"] == [4, 6] and s["bar"] == 4, f"after choosing 4-6 in the dropdowns: loop [4,6] at bar 4 (got {s['loop']}, bar {s['bar']})")
    pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.play()")
    seen = []
    t0 = time.time()
    while time.time() - t0 < 14:
        bar = pg.evaluate("mcml.state().bar")
        if not seen or seen[-1] != bar:
            seen.append(bar)
        time.sleep(0.05)
    pg.evaluate("mcml.pause()")
    check(set(seen) <= {4, 5, 6} and seen[:4] == [4, 5, 6, 4], f"loop 4-6 plays only 4,5,6 then wraps to 4 (saw {seen})")
    pg.evaluate("mcml.seek(5)")
    pg.evaluate("mcml.setLoop(4, 6)")
    check(pg.evaluate("mcml.state().bar") == 4, "setting a loop always moves to the loop's first bar")
    pg.evaluate("mcml.seek(2)")
    s = pg.evaluate("mcml.state()")
    check(s["bar"] == 2 and s["loop"] == [1, 32], f"seeking outside the loop resets the loop to 1-32 (got bar {s['bar']}, loop {s['loop']})")

    # --- 4. sync offset ---
    check(pg.evaluate("mcml.state().syncMs") == 0, "sync defaults to 0 ms")
    pg.evaluate("localStorage.setItem('mcml.syncMs', '120')")
    pg.reload()
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)
    check(pg.evaluate("mcml.state().syncMs") == 0, "an old saved sync value is ignored after reload (fixed 0 ms)")
    pg.evaluate("mcml.setSync(120)")
    check(pg.evaluate("mcml.state().syncMs") == 120, "mcml.setSync stays as a test-only API")
    pg.evaluate("mcml.setSync(0)")

    # playhead consistent with barStartMs while playing (bar 1, 100%)
    pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.setLoop(1, 12); mcml.play()")
    time.sleep(0.6)
    bad = []
    xs = data["bars"][0]["onsets_x"]
    bb = data["bars"][0]["bbox"]
    for _ in range(15):
        r = pg.evaluate("""() => {const s = mcml.state(), img = document.querySelector('#score-crop').getBoundingClientRect(),
            ph = document.querySelector('#playhead').getBoundingClientRect();
            return {t: performance.now(), start: s.barStartMs, bar: s.bar, frac: (ph.left + ph.width / 2 - img.left) / img.width};}""")
        if r["bar"] == 1 and r["start"] is not None:
            k = (r["t"] - r["start"]) / EIGHTH_MS_100
            if 0.15 < k % 1 < 0.85 and 0 <= k < 11:  # away from the eighth boundaries
                lo = (xs[int(k)] - bb["x0"]) / (bb["x1"] - bb["x0"]) - 0.01
                hi = (xs[int(k) + 1] - bb["x0"]) / (bb["x1"] - bb["x0"]) + 0.01
                if not lo <= r["frac"] <= hi:
                    bad.append((round(k, 2), round(r["frac"], 3), round(lo, 3), round(hi, 3)))
        time.sleep(0.12)
    pg.evaluate("mcml.pause()")
    check(not bad, f"playhead is between the notes of the eighth being heard (barStartMs-based) {bad[:3]}")

    # --- 1. bar-based wait mode: right hand, loop 1-2, 100%, normal tolerance ---
    pg.evaluate("mcml.setTolerance('normal')")
    check(pg.evaluate("mcml.state().tolMs") == 150, "normal tolerance = ±150 ms")
    pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.setHands('R'); mcml.setLoop(1, 2); mcml.setWait(true)")
    check(pg.evaluate("mcml.state().metronome.on"), "wait mode turns the metronome on")
    pg.evaluate("mcml.play()")
    ok = wait_for(pg, "mcml.state().barStartMs !== null && mcml.state().bar === 1", 3)
    start = pg.evaluate("mcml.state().barStartMs")
    s = pg.evaluate("mcml.state()")
    check(ok and s["attempt"] == 1, f"wait mode starts bar 1 attempt 1 (got bar {s['bar']}, attempt {s.get('attempt')})")

    # bar 1 correct (every note 30 ms late, inside ±150) -> pass, move on to bar 2
    play_notes(start, rh(1))
    ok = wait_for(pg, "mcml.state().lastResult && mcml.state().lastResult.bar === 1", 3)
    res = pg.evaluate("mcml.state().lastResult")
    check(ok and res["ok"], f"bar 1 played right -> passes (got {res})")
    ok = wait_for(pg, "mcml.state().bar === 2", 2)
    check(ok and pg.evaluate("mcml.state().attempt") == 1, "after a pass the page continues with bar 2")

    # bar 2 attempt 1: skip the first note, add a wrong key (E6 = 88) -> fail, repeat bar 2
    start = pg.evaluate("mcml.state().barStartMs")
    notes2 = rh(2)
    play_notes(start, notes2, skip={0}, extra=[(5, 88)])
    ok = wait_for(pg, "mcml.state().lastResult && mcml.state().lastResult.bar === 2", 3)
    res = pg.evaluate("mcml.state().lastResult")
    check(ok and not res["ok"] and notes2[0][1] in res["missed"] and 88 in res["wrong"],
          f"missed note + wrong key -> bar 2 fails, missed/wrong listed (got {res})")
    ok = wait_for(pg, "mcml.state().bar === 2 && mcml.state().attempt === 2", 8)
    check(ok, "failed bar is played again (bar 2, attempt 2), not bar 3 or bar 1")
    fb = pg.inner_text("#feedback")
    check("2" in fb and ("重" in fb or "再" in fb), f"feedback tells James to replay the bar (got '{fb}')")

    # bar 2 attempt 2: right keys but one note 400 ms late -> fail on timing
    ok = wait_for(pg, "mcml.state().barStartMs > performance.now() - 200", 6)
    start = pg.evaluate("mcml.state().barStartMs")
    play_notes(start, notes2, shift={3: 400})
    ok = wait_for(pg, "mcml.state().lastResult && mcml.state().lastResult.attempt === 2", 4)
    res = pg.evaluate("mcml.state().lastResult")
    check(ok and not res["ok"] and notes2[3][1] in (res.get("offTime", []) + res.get("missed", [])),
          f"right key 400 ms late -> bar fails on timing (got {res})")

    # bar 2 attempt 3: correct -> pass, loop wraps to bar 1
    ok = wait_for(pg, "mcml.state().attempt === 3 && mcml.state().barStartMs > performance.now() - 200", 8)
    start = pg.evaluate("mcml.state().barStartMs")
    play_notes(start, notes2)
    ok = wait_for(pg, "mcml.state().lastResult && mcml.state().lastResult.attempt === 3", 4)
    res = pg.evaluate("mcml.state().lastResult")
    check(ok and res["ok"], f"bar 2 attempt 3 played right -> passes (got {res})")
    ok = wait_for(pg, "mcml.state().bar === 1 && mcml.state().attempt === 1", 3)
    check(ok, "after bar 2 passes, loop 1-2 wraps to bar 1 attempt 1")
    pg.evaluate("mcml.pause(); mcml.setWait(false)")

    check(not errors, f"no console errors ({errors[:3]})")
    b.close()

print(f"check_004: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
