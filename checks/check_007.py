"""Acceptance check for work order 2026-12-13-007 (written by Claude, the reviewer).

A second page output/bars.html: per-bar commentary (Claude's content/commentary.json, shown verbatim)
with an enlarged score crop, linked to and from practice.html.
Run:  .venv/Scripts/python.exe checks/check_007.py      -> last line "check_007: 0 failure(s)"
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
BARS = OUT / "bars.html"
content = json.loads((ROOT / "content" / "commentary.json").read_text(encoding="utf-8"))
fails = []


def check(cond, msg):
    print(("ok  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def squash(s):
    return "".join(s.split())


if not BARS.exists():
    print("FAIL output/bars.html missing")
    print("check_007: 1 failure(s)")
    sys.exit(1)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors, remote = [], []
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: r.url.startswith("http") and remote.append(r.url))

    # --- link from the practice page ---
    pg.goto((OUT / "practice.html").as_uri())
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)
    link = pg.locator("a[href*='bars.html']")
    check(link.count() >= 1, "practice.html has a link to bars.html")
    if link.count():
        check("解說" in link.first.inner_text(), f"link text mentions 解說 (got '{link.first.inner_text()}')")
        link.first.click()
        pg.wait_for_load_state("load")
    else:
        pg.goto(BARS.as_uri())
    check(pg.url.split("#")[0].split("?")[0].endswith("bars.html"), f"clicking the link opens bars.html (url {pg.url})")
    pg.wait_for_load_state("networkidle")
    body = squash(pg.inner_text("body"))

    # --- overview + every bar, text verbatim ---
    for o in content["overview"]:
        check(squash(o["title"]) in body and squash(o["text"]) in body, f"overview '{o['title']}' shown verbatim")
    for bar in content["bars"]:
        n = bar["bar"]
        sec = pg.locator(f"#bar-{n}")
        if not sec.count():
            check(False, f"section #bar-{n} exists")
            continue
        t = squash(sec.inner_text())
        ok = all(squash(x) in t for x in [bar["title"], bar["text"], bar["tones"], *bar["tips"]])
        check(ok, f"#bar-{n}: title, text, tones and every tip shown verbatim")
        flat = bar["chord"].replace("b", "♭")
        check(squash(flat) in t or squash(bar["chord"]) in t, f"#bar-{n}: chord name {flat} shown")
        img = sec.locator("img").first
        if not img.count():
            check(False, f"#bar-{n}: has a score image")
            continue
        img.scroll_into_view_if_needed()
        pg.wait_for_function("i => i.complete && i.naturalWidth > 0", arg=img.element_handle(), timeout=5000)
        nat, shown = img.evaluate("i => [i.naturalWidth, Math.round(i.getBoundingClientRect().width)]")
        check(nat >= 1300 and shown >= 1000, f"#bar-{n}: enlarged crop natural >= 1300 px, shown >= 1000 px (got {nat}, {shown})")
        prac = sec.locator("a[href*='practice.html']")
        check(prac.count() >= 1 and f"bar={n}" in (prac.first.get_attribute("href") or ""),
              f"#bar-{n}: link back to practice.html?bar={n}")

    over = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
    check(not over, "no horizontal overflow at 1280 px")
    back = pg.locator("a[href*='practice.html']").first
    check(back.count() == 1, "bars.html links back to the practice page")

    # --- practice.html?bar=7 opens at bar 7 ---
    pg.goto((OUT / "practice.html").as_uri() + "?bar=7")
    pg.wait_for_function("window.mcml && mcml.state", timeout=10000)
    s = pg.evaluate("mcml.state()")
    check(s["bar"] == 7 and s["onset"] == 0 and not s["playing"], f"practice.html?bar=7 opens stopped at bar 7 (got {s['bar']}, {s['onset']}, {s['playing']})")

    check(not remote, f"no network requests (offline page) {remote[:3]}")
    check(not errors, f"no console errors ({errors[:3]})")
    b.close()

print(f"check_007: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
