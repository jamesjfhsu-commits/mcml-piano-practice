"""Acceptance check for work order 2026-12-23-008 (written by Claude, the reviewer).

Compares output/notes.json, output/mcml_piano.mid and output/mcml_piano.musicxml with the
piano part (bars 1-32) Claude read from the new full score input/score.pdf
(glyph positions plus 170 dpi renders, 2026-12-23). Pitches are SOUNDING pitches:
the RH 8va line covers bars 1-12 only.
Run:  .venv/Scripts/python.exe checks/check_008.py      -> last line "check_008: 0 failure(s)"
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
    return 12 * (int(rest.lstrip("b")) + 1) + STEP[n] + acc


BARS = 32
LEN = {b: (12 if b <= 16 else 8) for b in range(1, BARS + 1)}  # eighths per bar

# ---- bars 1-16, 12/8: RH as one pitch per eighth (sounding) ----
P1 = "F6 Eb6 F6 Bb6 F6 Eb6 F6 Eb6 F6 Bb6 F6 Eb6"
P2 = "F6 Eb6 F6 Ab6 F6 Eb6 F6 Eb6 F6 Ab6 F6 Eb6"
P3 = "Eb6 Db6 Eb6 Ab6 Eb6 Db6 Eb6 Db6 Eb6 Ab6 Eb6 Db6"
P4 = "Eb6 Db6 Eb6 Ab6 Eb6 Db6 C6 Bb5 C6 F6 C6 Bb5"
P7 = "Eb6 Db6 Eb6 C7 Eb6 Db6 Ab6 Eb6 Db6 C7 Eb6 Db6"
RH128 = {1: P1, 2: P2, 3: P3, 4: P4, 5: P1, 6: P2, 7: P7, 8: P7, 9: P1, 10: P2, 11: P3, 12: P4,
         13: "F5 Eb5 F5 Bb5 F5 Eb5 F5 Eb5 F5 Bb5 F5 Eb5",
         14: "F5 Eb5 F5 Ab5 F5 Eb5 F5 Eb5 F5 Ab5 F5 Eb5",
         15: "Eb5 Db5 Eb5 C6 Eb5 Db5 Ab5 Eb5 Db5 C6 Eb5 Db5",
         16: "Eb5 Db5 Eb5 C6 Eb5 Db5 Ab5 Eb5 Db5 C6"}          # bar 16: last C6 is a dotted quarter
RH_EXTRA = {(12, 0): ["C6"], (13, 0): ["Bb4"], (14, 0): ["C5"]}

# (onset, dur, pitches). Ties inside a bar are merged into one note.
LH = {
    1: [(0, 12, "Gb5 Ab5 Bb5 Db6")], 2: [(0, 12, "Gb5 Ab5 C6")], 3: [(0, 12, "F5 Ab5 C6")],
    4: [(0, 6, "Bb4 F5 Ab5"), (6, 6, "Ab4 Db5 F5")],
    5: [(0, 12, "Gb5 Ab5 Bb5 Db6")], 6: [(0, 12, "Gb5 Ab5 C6")], 7: [(0, 12, "F5 Ab5 C6")],
    8: [(0, 12, "Bb4 F5 Ab5")],
    9: [(0, 12, "Gb4 Bb4 Db5 F5"), (3, 6, "Bb5"), (9, 3, "Bb5")],
    10: [(0, 12, "Gb4 Bb4 C5 F5"), (3, 6, "Ab5"), (9, 3, "Ab5")],
    11: [(0, 12, "F4 Ab4 C5 Eb5"), (3, 6, "Ab5"), (9, 3, "Ab5")],
    12: [(0, 6, "Bb4 F5 Ab5"), (6, 3, "Ab4 Db5 F5"), (9, 3, "Ab3")],
    13: [(0, 12, "Gb3 Db4 Ab4")], 14: [(0, 12, "Gb3 C4 Eb4 Ab4")],
    15: [(0, 12, "F3 C4 Ab4")], 16: [(0, 12, "Bb3 F4 Ab4")],
    # ---- 4/4 from bar 17, LH in bass clef ----
    17: [(0, 5, "Gb2 Db3 Ab3"), (5, 1, "Db3"), (6, 2, "Ab3")],
    18: [(0, 8, "Ab2 Gb3")],
    19: [(0, 5, "Bb2 F3"), (5, 1, "Bb2"), (6, 2, "F3")],
    20: [(3, 1, "Bb2"), (4, 4, "Ab2 F3")],
    21: [(0, 1, "Gb2"), (1, 1, "Db3"), (2, 3, "Ab3"), (5, 1, "Db3"), (6, 2, "Ab3")],
    22: [(0, 8, "Ab2 Gb3")],
    23: [(0, 4, "Bb2"), (4, 4, "Bb3 F4")],
    24: [(0, 4, "Ab3 F4"), (4, 2, "Ab2 F3"), (6, 2, "Ab1")],
    25: [(0, 8, "Gb2 Db3")],
    26: [(0, 8, "Ab2 Gb3")],
    27: [(0, 3, "Bb2 Ab3"), (3, 5, "Bb3")],
    28: [(1, 1, "F3"), (2, 2, "Bb3"), (4, 4, "Ab2 F3")],
    29: [(0, 5, "Gb2 Db3 Ab3"), (5, 1, "Db3"), (6, 2, "Ab3")],
    30: [(0, 8, "Ab2 Gb3")],
    31: [(0, 5, "Bb2 Ab3"), (5, 3, "Ab3")],
    32: [(1, 2, "Ab3"), (3, 1, "Bb2"), (4, 1, "Ab2"), (5, 3, "F3")],
}
RH44 = {
    17: [(0, 7, "Bb3 Eb4"), (7, 1, "Bb3")],
    18: [(0, 8, "Bb3 Eb4")],
    19: [(0, 7, "Ab3 Eb4"), (7, 1, "Ab3")],
    20: [(0, 4, "Bb3 Eb4 Ab4"), (4, 1, "C4 F4 C5"), (5, 1, "Ab4"), (6, 2, "F4")],
    21: [(0, 3, "Bb3 Eb4"), (3, 1, "Bb3"), (4, 3, "Eb4 Bb4"), (7, 1, "Eb4")],
    22: [(0, 2, "Bb3 Eb4"), (2, 1, "Bb3 Eb4"), (3, 1, "C4 F4"), (4, 1, "Bb4 Eb5"), (5, 1, "C5 F5"), (6, 2, "Eb5 Ab5")],
    23: [(0, 1, "Bb3 Eb4"), (1, 1, "Ab3"), (2, 1, "Bb3"), (3, 1, "Eb4"), (4, 3, "Ab4 Bb4 Eb5"), (7, 1, "Db5")],
    24: [(i, 1, p) for i, p in enumerate("C5 Db5 C5 F4 Eb4 Db4 C4 F3".split())],
    25: [(0, 2, "Ab3 Bb3 Eb4"), (2, 1, "Eb5 Eb6"), (3, 1, "Bb4 Bb5"), (4, 4, "Eb5 Eb6")],
    26: [(0, 2, "Bb3 Eb4"), (2, 1, "Bb4 Eb5"), (3, 1, "C5 F5"), (4, 1, "Bb4 Eb5"), (5, 1, "C5 F5"), (6, 2, "Eb5 Ab5")],
    27: [(0, 1, "F4 Ab4 Eb5"), (1, 1, "F5"), (2, 2, "Eb5"), (4, 2, "F4 Db5"), (6, 1, "C5"), (7, 1, "Ab4")],
    28: [(0, 2, "F4"), (2, 2, "Db4 Db5"), (4, 1, "C4 C5"), (5, 1, "Ab4"), (6, 2, "F4")],
    29: [(0, 1, "Eb4 Eb5"), (1, 1, "F4 F5"), (2, 1, "Eb4 Eb5"), (3, 1, "Bb3 Bb4"), (4, 3, "Eb4 Eb5"), (7, 1, "Eb4 Ab4")],
    30: [(0, 2, "Bb3 Eb4"), (2, 1, "Eb4 Eb5"), (3, 1, "F4 F5"), (4, 1, "Eb4 Eb5"), (5, 1, "F4 F5"), (6, 2, "Ab4 Ab5")],
    31: [(0, 2, "Bb3 Eb4"), (2, 1, "Eb4 Eb5"), (3, 1, "Db4 Db5"), (4, 2, "Bb3 Bb4"), (6, 1, "Ab4 Ab5"), (7, 1, "F4 F5")],
    32: [(0, 2, "Eb4 Eb5"), (2, 2, "Db4 Db5"), (4, 2, "C4 C5"), (6, 2, "F4")],
}
# Notes tied over a barline: the continuation is stored in the next bar with "tied": true
# and is NOT a new attack.
TIED = {(20, "L", 0): ("F3", 3), (32, "L", 0): ("Ab3", 1)}

CHORDS = {1: ["Gbmaj7"], 2: ["Ab/Gb"], 3: ["Fm7"], 4: ["Bbm7", "Db/Ab"],
          5: ["Gbmaj7"], 6: ["Ab/Gb"], 7: ["Fm7"], 8: ["Bbm7"],
          9: ["Gbmaj7"], 10: ["Ab/Gb"], 11: ["Fm7"], 12: ["Bbm7", "Db/Ab"],
          13: ["Gbmaj9"], 14: ["Ab/Gb"], 15: ["Fm7"], 16: [],
          17: ["Gb6"], 18: ["Ab9"], 19: ["Bbm7"], 20: ["Fm/Ab"],
          21: ["Gb6"], 22: ["Ab9"], 23: ["Bbm7"], 24: ["Fm/Ab"]}
CHORDS.update({b: [] for b in range(25, 33)})
DYN = {1: "pp", 5: "pp", 9: "p", 17: "p"}


def expected_attacks():
    """{(bar, hand, onset): set(midi)} for every new attack (tied continuations excluded)."""
    exp = {}
    for bar, pat in RH128.items():
        for i, p in enumerate(pat.split()):
            exp.setdefault((bar, "R", i), set()).add(midi(p))
    for (bar, on), ps in RH_EXTRA.items():
        exp[(bar, "R", on)].update(midi(p) for p in ps)
    for table, hand in ((RH44, "R"), (LH, "L")):
        for bar, evs in table.items():
            for on, _dur, ps in evs:
                exp.setdefault((bar, hand, on), set()).update(midi(p) for p in ps.split())
    return exp


def expected_durs():
    """{(bar, hand, onset, midi): dur} where the duration was read (LH everywhere, RH in 4/4 and bar 16)."""
    d = {}
    for table, hand in ((RH44, "R"), (LH, "L")):
        for bar, evs in table.items():
            for on, dur, ps in evs:
                for p in ps.split():
                    d[(bar, hand, on, midi(p))] = dur
    d[(16, "R", 9, midi("C6"))] = 3
    return d


def check_json():
    f = OUT / "notes.json"
    if not f.exists():
        fail("output/notes.json missing")
        return None
    data = json.loads(f.read_text(encoding="utf-8"))
    meta = data.get("meta", {})
    for k, v in (("bars", 32), ("key_fifths", -5), ("tempo_dotted_quarter", 60), ("unit", "eighth")):
        (ok if meta.get(k) == v else fail)(f"meta.{k} == {v!r} (got {meta.get(k)!r})")
    bars = {b["bar"]: b for b in data.get("bars", [])}
    (ok if sorted(bars) == list(range(1, 33)) else fail)(f"bars 1..32 listed (got {sorted(bars)[:3]}..{sorted(bars)[-3:]})")
    times = {b: bars.get(b, {}).get("time") for b in bars}
    lens = {b: bars.get(b, {}).get("eighths") for b in bars}
    exp_t = {b: ("12/8" if b <= 16 else "4/4") for b in range(1, 33)}
    (ok if times == exp_t else fail)(f"bars[].time 12/8 for 1-16, 4/4 for 17-32 ({[b for b in exp_t if times.get(b) != exp_t[b]][:5]})")
    (ok if lens == LEN else fail)(f"bars[].eighths 12 / 8 ({[b for b in LEN if lens.get(b) != LEN[b]][:5]})")
    clefs = {b: bars.get(b, {}).get("clef_lh") for b in bars}
    exp_c = {b: ("G" if b <= 16 else "F") for b in range(1, 33)}
    (ok if clefs == exp_c else fail)(f"bars[].clef_lh G for 1-16, F for 17-32 ({[b for b in exp_c if clefs.get(b) != exp_c[b]][:5]})")
    for b in range(1, 33):
        bb = bars.get(b, {}).get("bbox") or {}
        if not all(k in bb for k in ("page", "x0", "y0", "x1", "y1")) or not bb["x0"] < bb["x1"] or not bb["y0"] < bb["y1"]:
            fail(f"bar {b} has a valid bbox (got {bb})")
        xs = bars.get(b, {}).get("onsets_x") or []
        if len(xs) != LEN[b] or xs != sorted(xs):
            fail(f"bar {b} onsets_x has {LEN[b]} increasing values (got {len(xs)})")
    ok("bbox and onsets_x checked for 32 bars")

    notes = data.get("notes", [])
    need = {"bar", "onset", "dur", "midi", "name", "hand"}
    bad = [n for n in notes if not need <= set(n)]
    (ok if notes and not bad else fail)(f"every note has {sorted(need)} ({len(bad)} bad of {len(notes)})")
    if bad:
        return data
    (ok if all(1 <= n["bar"] <= 32 for n in notes) else fail)("all notes in bars 1-32")
    for n in notes:
        if n["onset"] + n["dur"] > LEN.get(n["bar"], 0):
            fail(f"note crosses barline: {n}")
    attacks = [n for n in notes if not n.get("tied")]
    tied = [n for n in notes if n.get("tied")]
    got = {}
    for n in attacks:
        got.setdefault((n["bar"], n["hand"], n["onset"]), set()).add(n["midi"])
    exp = expected_attacks()
    missing = sorted(set(exp) - set(got))
    extra = sorted(set(got) - set(exp))
    wrong = sorted(k for k in set(exp) & set(got) if exp[k] != got[k])
    (ok if not missing else fail)(f"no missing onsets ({len(missing)}: {missing[:6]})")
    (ok if not extra else fail)(f"no extra onsets ({len(extra)}: {extra[:6]})")
    (ok if not wrong else fail)(f"pitch sets match at every onset ({len(wrong)}: {[(k, sorted(exp[k]), sorted(got[k])) for k in wrong[:4]]})")
    got_t = {(n["bar"], n["hand"], n["onset"]): (n["midi"], n["dur"]) for n in tied}
    exp_t2 = {k: (midi(p), d) for k, (p, d) in TIED.items()}
    (ok if got_t == exp_t2 else fail)(f"tied continuations exactly {exp_t2} (got {got_t})")
    bad_d = []
    for (bar, hand, on, m), dur in expected_durs().items():
        ds = [n["dur"] for n in attacks if (n["bar"], n["hand"], n["onset"], n["midi"]) == (bar, hand, on, m)]
        if not ds or max(ds) != dur:
            bad_d.append((bar, hand, on, m, dur, ds))
    (ok if not bad_d else fail)(f"durations match ({len(bad_d)} wrong: {bad_d[:5]})")
    badname = [n for n in notes if midi(n["name"]) != n["midi"]]
    (ok if not badname else fail)(f"name agrees with midi, flats spelled as in the key ({badname[:3]})")
    lo, hi = min(n["midi"] for n in notes), max(n["midi"] for n in notes)
    (ok if (lo, hi) == (midi("Ab1"), midi("C7")) else fail)(f"overall range Ab1..C7 (got {lo}..{hi})")
    for bar, names in CHORDS.items():
        got_names = [c["name"] for c in bars.get(bar, {}).get("chords", [])]
        if got_names != names:
            fail(f"bar {bar} chords {names} (got {got_names})")
    ok("chord symbols checked")
    dyn = {b: bars.get(b, {}).get("dynamic") for b in range(1, 33) if bars.get(b, {}).get("dynamic")}
    (ok if dyn == DYN else fail)(f"dynamics {DYN} (got {dyn})")
    return data


def bar_start_ticks(eighth):
    starts, t = {}, 0
    for b in range(1, BARS + 1):
        starts[b] = t
        t += LEN[b] * eighth
    return starts, t


def check_midi():
    f = OUT / "mcml_piano.mid"
    if not f.exists():
        fail("output/mcml_piano.mid missing")
        return
    import mido
    mf = mido.MidiFile(str(f))
    names = [t.name for t in mf.tracks]
    (ok if "RH" in names and "LH" in names else fail)(f"tracks named RH and LH (got {names})")
    tempos = [m.tempo for t in mf.tracks for m in t if m.type == "set_tempo"]
    (ok if tempos and set(tempos) == {666667} else fail)(f"tempo 666667 us/quarter throughout: eighth note stays the same (got {tempos[:3]})")
    ts = [(m.numerator, m.denominator) for t in mf.tracks for m in t if m.type == "time_signature"]
    (ok if ts[:2] == [(12, 8), (4, 4)] else fail)(f"time signatures 12/8 then 4/4 (got {ts})")
    eighth = mf.ticks_per_beat // 2
    starts, _ = bar_start_ticks(eighth)
    order = sorted(starts.items(), key=lambda kv: kv[1])
    for tname, hand in (("RH", "R"), ("LH", "L")):
        tr = next((t for t in mf.tracks if t.name == tname), None)
        if tr is None:
            continue
        t, got = 0, {}
        for m in tr:
            t += m.time
            if m.type == "note_on" and m.velocity > 0:
                bar = max(b for b, s in order if s <= t)
                got.setdefault((bar, hand, (t - starts[bar]) / eighth), set()).add(m.note)
        exp = {(b, h, float(o)): v for (b, h, o), v in expected_attacks().items() if h == hand}
        diff = sorted(set(got) ^ set(exp)) + sorted(k for k in set(got) & set(exp) if got[k] != exp[k])
        (ok if not diff else fail)(f"MIDI {tname} attacks match, tied notes not re-struck ({len(got)} onsets, expected {len(exp)}; first diffs {diff[:4]})")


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
    (ok if [m.get("number") for m in ms] == [str(i) for i in range(1, 33)] else fail)("measures numbered 1..32")
    a = ms[0].find("attributes")
    vals = (a.findtext("key/fifths"), a.findtext("time/beats"), a.findtext("time/beat-type"), a.findtext("staves"))
    (ok if vals == ("-5", "12", "8", "2") else fail)(f"measure 1: key -5, time 12/8, 2 staves (got {vals})")
    clefs = [c.findtext("sign") for c in a.findall("clef")]
    (ok if clefs == ["G", "G"] else fail)(f"measure 1: both staves treble clef (got {clefs})")
    a17 = ms[16].find("attributes") if len(ms) > 16 else None
    t17 = (a17.findtext("time/beats"), a17.findtext("time/beat-type")) if a17 is not None else None
    (ok if t17 == ("4", "4") else fail)(f"measure 17: time 4/4 (got {t17})")
    c17 = [(c.get("number"), c.findtext("sign")) for m in ms[15:17] for at in m.findall("attributes") for c in at.findall("clef")]
    (ok if ("2", "F") in c17 else fail)(f"staff 2 switches to bass clef for measure 17 (got {c17})")
    octs = [o for m in ms[:12] for d in m.iter("octave-shift")]
    (ok if octs else fail)("8va (octave-shift) written for bars 1-12")
    ties = sum(1 for m in ms for _ in m.iter("tie"))
    (ok if ties > 0 else fail)(f"ties written ({ties})")


check_json()
check_midi()
check_musicxml()
print(f"check_008: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
