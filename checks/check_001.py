"""Acceptance check for work order 2026-12-13-001 (written by Claude, the reviewer).

Compares output/notes.json, output/mcml_piano.mid and output/mcml_piano.musicxml with the
piano part Claude read from input/score.pdf (glyph positions, 2026-12-13).
Run:  .venv/Scripts/python.exe checks/check_001.py      -> last line "check_001: 0 failure(s)"
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
fails = []


def fail(msg):
    fails.append(msg)
    print("FAIL", msg)


def ok(msg):
    print("ok  ", msg)


STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):  # "Eb6" -> 87 (C4 = 60)
    n, rest = name[0], name[1:]
    acc = -1 if rest.startswith("b") else 0
    octave = int(rest.lstrip("b"))
    return 12 * (octave + 1) + STEP[n] + acc


# ---- Expected piano part (onset/duration in eighth notes inside a 12/8 bar) ----
P1 = "F6 Eb6 F6 Bb6 F6 Eb6 F6 Eb6 F6 Bb6 F6 Eb6"
P2 = "F6 Eb6 F6 Ab6 F6 Eb6 F6 Eb6 F6 Ab6 F6 Eb6"
P3 = "Eb6 Db6 Eb6 Ab6 Eb6 Db6 Eb6 Db6 Eb6 Ab6 Eb6 Db6"
P4 = "Eb6 Db6 Eb6 Ab6 Eb6 Db6 C6 Bb5 C6 F6 C6 Bb5"
P7 = "Eb6 Db6 Eb6 C7 Eb6 Db6 Ab6 Eb6 Db6 C7 Eb6 Db6"
RH = {1: P1, 2: P2, 3: P3, 4: P4, 5: P1, 6: P2, 7: P7, 8: P7, 9: P1, 10: P2, 11: P3, 12: P4}
RH_EXTRA = {(12, 0): ["C6"]}  # bar 12 starts with the dyad C6+Eb6

# LH: (onset, duration, [pitches])
LH = {
    1: [(0, 12, "Gb5 Ab5 Bb5 Db6")],
    2: [(0, 12, "Gb5 Ab5 C6")],
    3: [(0, 12, "F5 Ab5 C6")],
    4: [(0, 6, "Bb4 F5 Ab5"), (6, 6, "Ab4 Db5 F5")],
    5: [(0, 12, "Gb5 Ab5 Bb5 Db6")],
    6: [(0, 12, "Gb5 Ab5 C6")],
    7: [(0, 12, "F5 Ab5 C6")],
    8: [(0, 12, "Bb4 F5 Ab5")],
    9: [(0, 12, "Gb4 Bb4 Db5 F5"), (3, 6, "Bb5"), (9, 3, "Bb5")],
    10: [(0, 12, "Gb4 Bb4 C5 F5"), (3, 6, "Ab5"), (9, 3, "Ab5")],
    11: [(0, 12, "F4 Ab4 C5 Eb5"), (3, 6, "Ab5"), (9, 3, "Ab5")],
    12: [(0, 6, "Bb4 F5 Ab5"), (6, 6, "Ab4 Db5 F5")],
}
CHORDS = {1: ["Gbmaj7"], 2: ["Ab/Gb"], 3: ["Fm7"], 4: ["Bbm7", "Db/Ab"],
          5: ["Gbmaj7"], 6: ["Ab/Gb"], 7: ["Fm7"], 8: ["Bbm7"],
          9: ["Gbmaj7"], 10: ["Ab/Gb"], 11: ["Fm7"], 12: ["Bbm7", "Db/Ab"]}


def expected_onsets():
    """{(bar, hand, onset): set(midi)}"""
    exp = {}
    for bar, pat in RH.items():
        for i, p in enumerate(pat.split()):
            exp.setdefault((bar, "R", i), set()).add(midi(p))
    for (bar, on), ps in RH_EXTRA.items():
        exp[(bar, "R", on)].update(midi(p) for p in ps)
    for bar, evs in LH.items():
        for on, _dur, ps in evs:
            exp.setdefault((bar, "L", on), set()).update(midi(p) for p in ps.split())
    return exp


def check_json():
    f = OUT / "notes.json"
    if not f.exists():
        fail("output/notes.json missing")
        return None
    data = json.loads(f.read_text(encoding="utf-8"))
    meta = data.get("meta", {})
    for k, v in (("bars", 12), ("time", "12/8"), ("key_fifths", -5), ("tempo_dotted_quarter", 60)):
        (ok if meta.get(k) == v else fail)(f"meta.{k} == {v!r} (got {meta.get(k)!r})")
    notes = data.get("notes", [])
    need = {"bar", "onset", "dur", "midi", "name", "hand"}
    bad = [n for n in notes if not need <= set(n)]
    (ok if notes and not bad else fail)(f"every note has {sorted(need)} ({len(bad)} bad of {len(notes)})")
    if bad:
        return data
    (ok if all(1 <= n["bar"] <= 12 for n in notes) else fail)("all notes in bars 1-12")
    got = {}
    for n in notes:
        got.setdefault((n["bar"], n["hand"], n["onset"]), set()).add(n["midi"])
        if n["onset"] + n["dur"] > 12:
            fail(f"note crosses barline: {n}")
    exp = expected_onsets()
    missing = sorted(set(exp) - set(got))
    extra = sorted(set(got) - set(exp))
    wrong = sorted(k for k in set(exp) & set(got) if exp[k] != got[k])
    (ok if not missing else fail)(f"no missing onsets ({missing[:5]})")
    (ok if not extra else fail)(f"no extra onsets ({extra[:5]})")
    (ok if not wrong else fail)(f"pitch sets match at every onset ({[(k, sorted(exp[k]), sorted(got[k])) for k in wrong[:3]]})")
    # LH durations
    for bar, evs in LH.items():
        for on, dur, ps in evs:
            for p in ps.split():
                m = [n for n in notes if n["bar"] == bar and n["hand"] == "L" and n["onset"] == on and n["midi"] == midi(p)]
                if not m or max(x["dur"] for x in m) != dur:
                    fail(f"LH bar {bar} onset {on} {p} dur {dur} (got {[x['dur'] for x in m]})")
    ok("LH durations checked")
    # names match midi
    badname = [n for n in notes if midi(n["name"]) != n["midi"]]
    (ok if not badname else fail)(f"name agrees with midi, flats spelled as in the key ({badname[:3]})")
    # hands are never decided by pitch alone: the overlap must exist (LH up to Db6, RH down to Bb5)
    lh_top = max(n["midi"] for n in notes if n["hand"] == "L")
    rh_low = min(n["midi"] for n in notes if n["hand"] == "R")
    (ok if lh_top == midi("Db6") and rh_low == midi("Bb5") else fail)(f"hand ranges LH top Db6 / RH low Bb5 (got {lh_top}/{rh_low})")
    (ok if max(n["midi"] for n in notes) == midi("C7") and min(n["midi"] for n in notes) == midi("F4") else fail)("overall range F4..C7")
    # chords
    bars = {b["bar"]: b for b in data.get("bars", [])}
    for bar, names in CHORDS.items():
        got_names = [c["name"] for c in bars.get(bar, {}).get("chords", [])]
        if got_names != names:
            fail(f"bar {bar} chords {names} (got {got_names})")
    ok("chord symbols checked")
    dyn = {b: bars.get(b, {}).get("dynamic") for b in (1, 5, 9)}
    (ok if dyn == {1: "pp", 5: "pp", 9: "p"} else fail)(f"dynamics bar1 pp, bar5 pp, bar9 p (got {dyn})")
    return data


def check_midi(data):
    f = OUT / "mcml_piano.mid"
    if not f.exists():
        fail("output/mcml_piano.mid missing")
        return
    import mido
    mf = mido.MidiFile(str(f))
    names = [t.name for t in mf.tracks]
    (ok if "RH" in names and "LH" in names else fail)(f"tracks named RH and LH (got {names})")
    tempos = [m.tempo for t in mf.tracks for m in t if m.type == "set_tempo"]
    (ok if tempos and tempos[0] == 666667 else fail)(f"tempo 666667 us/quarter = dotted quarter 60 (got {tempos[:2]})")
    tpq = mf.ticks_per_beat
    eighth = tpq // 2
    for tname, hand in (("RH", "R"), ("LH", "L")):
        tr = next((t for t in mf.tracks if t.name == tname), None)
        if tr is None:
            continue
        t, ons = 0, []
        for m in tr:
            t += m.time
            if m.type == "note_on" and m.velocity > 0:
                ons.append((t // (12 * eighth) + 1, (t % (12 * eighth)) / eighth, m.note))
        got = {}
        for bar, on, note in ons:
            got.setdefault((bar, hand, on), set()).add(note)
        exp = {k: v for k, v in expected_onsets().items() if k[1] == hand}
        exp = {(b, h, float(o)): v for (b, h, o), v in exp.items()}
        got = {(b, h, float(o)): v for (b, h, o), v in got.items()}
        (ok if got == exp else fail)(f"MIDI {tname} onsets and pitches match ({len(got)} onsets, expected {len(exp)})")


def check_musicxml():
    f = OUT / "mcml_piano.musicxml"
    if not f.exists():
        fail("output/mcml_piano.musicxml missing")
        return
    root = ET.parse(f).getroot()
    parts = root.findall("part")
    (ok if len(parts) == 1 else fail)(f"one part (piano only) (got {len(parts)})")
    if not parts:
        return
    ms = parts[0].findall("measure")
    (ok if [m.get("number") for m in ms] == [str(i) for i in range(1, 13)] else fail)("measures numbered 1..12")
    a = ms[0].find("attributes")
    vals = (a.findtext("key/fifths"), a.findtext("time/beats"), a.findtext("time/beat-type"), a.findtext("staves"))
    (ok if vals == ("-5", "12", "8", "2") else fail)(f"key -5, time 12/8, 2 staves (got {vals})")
    clefs = [c.findtext("sign") for c in a.findall("clef")]
    (ok if clefs == ["G", "G"] else fail)(f"both staves treble clef (got {clefs})")
    n = sum(1 for m in ms for x in m.findall("note") if x.find("rest") is None)
    exp = sum(len(v) for v in expected_onsets().values())
    (ok if n >= exp else fail)(f"MusicXML has at least {exp} sounding notes (got {n})")


data = check_json()
check_midi(data)
check_musicxml()
print(f"check_001: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
