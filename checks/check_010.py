"""Acceptance check for work order 2026-12-23-010 (written by Claude, the reviewer).

Practice page for the full score: 32 bars, 12/8 (bars 1-16) then 4/4 (bars 17-32) with the eighth
note kept the same length, tied continuations, the Ab1 below the GO:KEYS 5 range.
Run:  .venv/Scripts/python.exe checks/check_010.py      -> last line "check_010: 0 failure(s)"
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
EIGHTH_MS_100 = 1000 / 3  # 100%: dotted quarter = 60 (12/8) = quarter 90 (4/4) -> eighth = 333.3 ms
fails = []


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def attacks(bar, hand):
    return sorted((n["onset"], n["midi"]) for n in data["notes"]
                  if n["bar"] == bar and n["hand"] == hand and not n.get("tied"))


def song_range(first, last):
    """Order 012 rule: keys from the nearest C or F at/below the lowest shown key to the nearest C or F
    at/above the highest, inside C2..C7. Notes outside the 61 keys count as the key they are shown on."""
    shown = [n["midi"] + 12 * ((36 - n["midi"] + 11) // 12) if n["midi"] < 36 else
             n["midi"] - 12 * ((n["midi"] - 96 + 11) // 12) if n["midi"] > 96 else n["midi"]
             for n in data["notes"] if first <= n["bar"] <= last]
    lo = max(m for m in range(36, min(shown) + 1) if m % 12 in (0, 5))
    hi = min(m for m in range(max(shown), 97) if m % 12 in (0, 5))
    return lo, hi


def wait_for(pg, js, timeout):
    try:
        pg.wait_for_function(js, timeout=timeout * 1000, polling=20)
        return True
    except Exception:
        return False


if not PAGE.exists():
    print("FAIL output/practice.html missing")
    print("check_010: 1 failure(s)")
    sys.exit(1)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(PAGE.as_uri())
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)

    def now_ms():
        return pg.evaluate("performance.now()")

    def play_notes(bar_start, notes, swap=None):
        swap = swap or {}
        for t, m in sorted((bar_start + on * EIGHTH_MS_100 + 30, swap.get(m, m)) for on, m in notes):
            while now_ms() < t:
                time.sleep(0.005)
            pg.evaluate(f"mcml.noteOn({m}, {t}); mcml.noteOff({m})")

    # --- 0. nothing pressed -> no key shows the green "pressed" mark, also after many renders ---
    PRESSED = "[...document.querySelectorAll('.key.pressed')].map(k => +k.dataset.midi)"
    got = pg.evaluate(PRESSED)
    check(got == [], f"fresh page: no key marked pressed (got {len(got)} keys)")
    pg.evaluate("for (const b of [1, 5, 17, 24, 2, 3]) mcml.seek(b)")
    got = pg.evaluate(PRESSED)
    check(got == [], f"after several seeks: no key marked pressed (got {len(got)} keys)")
    pg.evaluate("mcml.setRange('full'); mcml.seek(24, 6); mcml.noteOn(44)")
    got = pg.evaluate(PRESSED)
    check(got == [44], f"holding Ab2 at bar 24 onset 6 marks only key 44 (got {got})")
    pg.evaluate("mcml.noteOff(44); mcml.seek(1); mcml.setRange('song')")
    got = pg.evaluate(PRESSED)
    check(got == [], f"after noteOff: no key marked pressed (got {got})")

    # --- 1. 32 bars everywhere ---
    s = pg.evaluate("mcml.state()")
    check(s["loop"] == [1, 32], f"default loop 1-32 (got {s['loop']})")
    n_btn = pg.evaluate("document.querySelectorAll('#bars button').length")
    check(n_btn == 32, f"32 bar buttons (got {n_btn})")
    opts = pg.evaluate("[document.querySelectorAll('#from option').length, document.querySelectorAll('#to option').length]")
    check(opts == [32, 32], f"loop dropdowns list 32 bars (got {opts})")
    check("/ 32" in pg.inner_text("#bar"), f"bar counter shows / 32 (got '{pg.inner_text('#bar')}')")

    # --- 2. meter and tempo per bar ---
    pg.evaluate("mcml.setTempo(100); mcml.seek(1)")
    s = pg.evaluate("mcml.state()")
    check(s.get("time") == "12/8" and s.get("beatEighths") == 3 and abs(s["secondsPerBar"] - 4) < 0.01,
          f"bar 1: 12/8, beat = 3 eighths, 4 s per bar at 100% (got {s.get('time')}, {s.get('beatEighths')}, {s['secondsPerBar']})")
    sp = pg.inner_text("#speed")
    check("附點四分音符" in sp and "60" in sp, f"bar 1 speed label: 附點四分音符 = 60 (got '{sp}')")
    pg.evaluate("mcml.seek(17)")
    s = pg.evaluate("mcml.state()")
    check(s.get("time") == "4/4" and s.get("beatEighths") == 2 and abs(s["secondsPerBar"] - 8 / 3) < 0.01,
          f"bar 17: 4/4, beat = 2 eighths, 2.667 s per bar at 100% (got {s.get('time')}, {s.get('beatEighths')}, {s['secondsPerBar']})")
    sp = pg.inner_text("#speed")
    check("四分音符" in sp and "附點" not in sp and "90" in sp, f"bar 17 speed label: 四分音符 = 90 (got '{sp}')")
    pg.evaluate("mcml.seek(17, 7)")
    s = pg.evaluate("mcml.state()")
    check((s["bar"], s["onset"]) == (17, 7), f"seek(17, 7) lands on the last eighth of a 4/4 bar (got {s['bar']}, {s['onset']})")

    # --- 3. playing across the meter change: loop 16-17 at 100% ---
    pg.evaluate("mcml.setCountIn(false); mcml.setWait(false); mcml.setHands('both'); mcml.setLoop(16, 17); mcml.play()")
    wait_for(pg, "mcml.state().barStartMs !== null", 3)
    seen, t0 = [], time.time()
    while time.time() - t0 < 8:
        seen.append((time.time() - t0, pg.evaluate("mcml.state().bar")))
        time.sleep(0.04)
    pg.evaluate("mcml.pause()")
    t17 = [t for t, bar in seen if bar == 17]
    order = [bar for i, (_, bar) in enumerate(seen) if i == 0 or seen[i - 1][1] != bar]
    span = (max(t17) - min(t17)) if t17 else 0
    check(order[:3] == [16, 17, 16], f"loop 16-17 plays 16, 17, then wraps to 16 (got {order[:5]})")
    check(2.3 < span < 2.9, f"bar 17 (4/4) lasts ~2.67 s at 100% (got {span:.2f} s)")

    # --- 4. count-in in a 4/4 bar is 4 quarter beats ---
    pg.evaluate("mcml.setCountIn(true); mcml.setLoop(17, 17); mcml.seek(17)")  # seek while stopped = fresh start with count-in
    t_play = now_ms()
    pg.evaluate("mcml.play()")
    ok = wait_for(pg, "mcml.state().barStartMs !== null", 5)
    lead = (pg.evaluate("mcml.state().barStartMs") - t_play) / 1000 if ok else None
    pg.evaluate("mcml.pause()")
    check(lead is not None and 2.5 < lead < 3.2, f"count-in before bar 17 = 4 quarters = 2.67 s (+ latency) (got {lead})")

    # --- 5. tied continuation (bar 20 LH F3 from bar 19): held, lit, not an attack ---
    pg.evaluate("mcml.seek(20, 0)")
    lit = pg.evaluate("mcml.state().lit")
    check({"midi": 53, "hand": "L"} in lit, f"bar 20 onset 0: tied F3 (53) is lit as held (got {lit})")
    pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.setHands('L'); mcml.setLoop(20, 20); mcml.setWait(true); mcml.play()")
    wait_for(pg, "mcml.state().barStartMs !== null", 3)
    play_notes(pg.evaluate("mcml.state().barStartMs"), attacks(20, "L"))
    ok = wait_for(pg, "mcml.state().lastResult && mcml.state().lastResult.bar === 20", 4)
    res = pg.evaluate("mcml.state().lastResult")
    check(ok and res["ok"], f"bar 20 LH passes without re-striking the tied F3 (got {res})")
    pg.evaluate("mcml.pause(); mcml.setWait(false)")

    # --- 6. Ab1 (32) is below the 61 keys: shown an octave up, both accepted ---
    pg.evaluate("mcml.setHands('both'); mcml.setRange('full'); mcml.seek(24, 6)")
    keys = pg.evaluate("[...document.querySelectorAll('[data-midi]')].map(e => +e.dataset.midi)")
    check(min(keys) == 36 and max(keys) == 96 and len(keys) == 61, f"full range still 61 keys C2..C7 (got {min(keys)}..{max(keys)}, {len(keys)})")
    cls = pg.evaluate("document.querySelector(\"[data-midi='44']\").className")
    check("target-L" in cls and "octave-up" in cls, f"bar 24 onset 6: Ab1 shown on the Ab2 key with class octave-up (got '{cls}')")
    pg.evaluate("mcml.setLoop(17, 32); mcml.setRange('song')")
    keys = pg.evaluate("[...document.querySelectorAll('[data-midi]')].map(e => +e.dataset.midi)")
    check((min(keys), max(keys)) == song_range(17, 32), f"song range at bar 17 with loop 17-32 = bars 17-32 {song_range(17, 32)} (got {min(keys)}..{max(keys)})")
    for label, swap in (("played as Ab2 (44)", {32: 44}), ("played as Ab1 (32, keyboard octave down)", {})):
        pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.setHands('L'); mcml.setLoop(24, 24); mcml.setWait(true); mcml.play()")
        wait_for(pg, "mcml.state().barStartMs !== null", 3)
        start = pg.evaluate("mcml.state().barStartMs")
        play_notes(start, attacks(24, "L"), swap)
        # wait until this run's bar is judged: the page moves on to a new bar start (pass: loop wraps; fail: replay)
        ok = wait_for(pg, f"mcml.state().barStartMs > {start} + 2000 && mcml.state().lastResult", 8)
        res = pg.evaluate("mcml.state().lastResult")
        check(ok and res["ok"] and res["bar"] == 24, f"bar 24 LH passes with the low note {label} (got {res})")
        pg.evaluate("mcml.pause(); mcml.setWait(false)")

    # --- 8. song range follows the 16-bar section (order 013; was 8 bars in 012) ---
    KEYS = "(() => { const k = [...document.querySelectorAll('[data-midi]')].map(e => +e.dataset.midi); return [Math.min(...k), Math.max(...k)]; })()"
    pg.evaluate("mcml.pause(); mcml.setWait(false); mcml.setHands('both'); mcml.setLoop(1, 32); mcml.setRange('song')")
    for bar, sec in ((1, (1, 16)), (9, (1, 16)), (16, (1, 16)), (17, (17, 32)), (25, (17, 32)), (32, (17, 32))):
        pg.evaluate(f"mcml.seek({bar})")
        got = tuple(pg.evaluate(KEYS))
        check(got == song_range(*sec), f"loop 1-32, bar {bar}: song range = bars {sec[0]}-{sec[1]} {song_range(*sec)} (got {got})")
    check(pg.evaluate("mcml.state().range") == "song", "range mode stays 'song'")
    pg.evaluate("mcml.seek(1); document.querySelector(\"[data-midi='72']\").dataset.probe = '1'; mcml.seek(5)")
    check(pg.evaluate("!!document.querySelector(\"[data-midi='72'][data-probe='1']\")"), "moving inside the same section does not rebuild the keyboard")
    pg.evaluate("mcml.setLoop(17, 20)")
    got = tuple(pg.evaluate(KEYS))
    check(got == song_range(17, 20), f"loop 17-20 (16 bars or fewer): song range = notes of the loop {song_range(17, 20)} (got {got})")
    pg.evaluate("mcml.setLoop(5, 12)")
    got = tuple(pg.evaluate(KEYS))
    check(got == song_range(5, 12), f"loop 5-12: song range = notes of the loop {song_range(5, 12)} (got {got})")
    pg.evaluate("mcml.setLoop(5, 20)")
    got = tuple(pg.evaluate(KEYS))
    check(got == song_range(5, 20), f"loop 5-20 (16 bars): song range = notes of the loop {song_range(5, 20)} (got {got})")
    pg.evaluate("mcml.setLoop(1, 17)")
    got = tuple(pg.evaluate(KEYS))
    check(got == song_range(1, 16), f"loop 1-17 (17 bars), bar 1: song range = section 1-16 {song_range(1, 16)} (got {got})")
    # crossing a section boundary while playing: loop 1-32 from bar 16 eighth 9 at 100%
    pg.evaluate("mcml.setCountIn(false); mcml.setTempo(100); mcml.setLoop(1, 32); mcml.seek(16, 9); mcml.play()")
    ok = wait_for(pg, "mcml.state().bar === 17", 4)
    time.sleep(0.3)
    got = tuple(pg.evaluate(KEYS))
    playing = pg.evaluate("mcml.state().playing")
    pg.evaluate("mcml.pause()")
    check(ok and playing and got == song_range(17, 32), f"playing into bar 17: keyboard switches to bars 17-32 {song_range(17, 32)} and keeps playing (got {got}, playing {playing})")
    pg.evaluate("mcml.setRange('full')")
    got = tuple(pg.evaluate(KEYS))
    check(got == (36, 96), f"61 鍵 stays C2..C7 (got {got})")
    pg.evaluate("mcml.setLoop(1, 32); mcml.setRange('song')")

    # --- 7. score crops and layout ---
    for bar in (17, 24, 32):
        pg.evaluate(f"mcml.seek({bar})")
        pg.wait_for_function("(() => { const i = document.querySelector('#score-crop'); return i.complete && i.naturalWidth > 0; })()", timeout=5000)
        crop = pg.evaluate("(() => { const i = document.querySelector('#score-crop'); return [i.dataset.bar, i.naturalWidth]; })()")
        check(crop[0] == str(bar) and crop[1] >= 400, f"score crop for bar {bar} loads (got {crop})")
    over = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
    check(not over, "no horizontal overflow at 1280 px with 32 bar buttons")
    check(not errors, f"no console errors ({errors[:3]})")
    b.close()

print(f"check_010: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
