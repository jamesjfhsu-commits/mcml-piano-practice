"""Extract the piano staves from this Sibelius Opus engraving (PDF points)."""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import mido
import pymupdf

META = dict(title="Merry Christmas Mr Lawrence", arranger="張華桔", part="Piano",
            bars=12, time="12/8", key_fifths=-5, tempo_dotted_quarter=60,
            source="input/score.pdf", unit="eighth")


def pitch(top, spacing, y):
    octave, step = divmod(38 + round(2 * (top - y) / spacing), 7)
    letter = "CDEFGAB"[step]
    flat = letter in "BEADG"
    return letter + ("b" if flat else "") + str(octave), (
        12 * (octave + 1) + (0, 2, 4, 5, 7, 9, 11)[step] - flat)


def bar_index(edges, x):
    return bisect_right(edges, x) - 1


def clusters(heads):
    # A displaced whole head is 8.9 pt away. Shortest eighth gap is 13 pt.
    groups = []
    for h in sorted(heads):
        if not groups or h[0] - groups[-1][0][0] > 10:
            groups.append([])
        groups[-1].append(h)
    return groups


def systems(page):
    drawings = page.get_drawings()
    lines = [(a, b) for d in drawings for kind, *points in d["items"]
             if kind == "l" for a, b in [points]]
    ys = sorted({round(a.y, 2) for a, b in lines
                 if abs(a.y-b.y) < .1 and abs(a.x-b.x) > 200})
    vertical = [(a.x, min(a.y,b.y), max(a.y,b.y)) for a,b in lines
                if abs(a.x-b.x) < .1 and abs(a.y-b.y) > 9]
    beams = [d["rect"] for d in drawings if d["type"] == "f" and
             d["rect"].width > 20 and 2 < d["rect"].height < 10]
    glyphs = [(*c["origin"], c["c"], span["font"])
              for block in page.get_text("rawdict")["blocks"]
              for line in block.get("lines", []) for span in line["spans"]
              for c in span["chars"] if c["c"].strip()]
    for i in range(0, len(ys), 20):
        violin, right, left, bottom = (ys[i+k] for k in (0,10,15,19))
        edges = sorted(x for x,y,z in vertical if y <= right+.2 and abs(z-bottom)<.2)
        for j,(start,end) in enumerate(zip(edges, edges[1:])):
            area = [(x,y,c,font) for x,y,c,font in glyphs
                    if bar_index(edges,x) == j and violin-40 < y < bottom+5]
            box = dict(page=page.number+1, x0=start, y0=right-46, x1=end, y1=bottom)
            yield box, area, right, left, (bottom-left)/4, vertical, beams


def symbols(area, right, xs):
    groups = []
    for x,y,c,font in sorted(area):
        if font == "OpusChordsStd":
            if not groups or x-groups[-1][-1][0] > 15:
                groups.append([])
            groups[-1].append((x,c))
    chords = []
    for group in groups:
        center = (group[0][0]+group[-1][0])/2
        name = "".join(c for x,c in group).replace("¨","b").replace("Œ„Š","maj").replace("‹","m")
        chords.append(dict(name=name, onset=min(range(len(xs)), key=lambda i: abs(xs[i]-center))))
    dynamic = "".join(c for x,y,c,font in area if right+20 < y and
                      font.endswith("ItalicMT") and c == "p")
    return chords, dynamic or None


def read_bar(number, area, right, left, spacing, stems, beams):
    heads = [(x,y,c) for x,y,c,font in area if font == "OpusStd"
             and c in "œ˙wŒ" and y > right-32]
    dots = [(x,y) for x,y,c,font in area if font=="OpusSpecialStd" and c=="™"]
    notes, xs = [], []
    for hand,top in (("R",right), ("L",left)):
        groups = clusters(h for h in heads if (h[1] < right+20) == (hand=="R"))
        for group in groups:
            x = group[-1][0]
            if hand == "R":
                xs.append(group[0][0])
            onset = min(range(len(xs)), key=lambda i: abs(xs[i]-x))
            for hx,y,c in group:
                # Down stems meet the beam at their lower end. A dyad shares a stem.
                beamed = any(abs(s-hx)<.6 and a-7 < y < b and
                             any(r.x0-.5<s<r.x1+.5 and r.y0-.5<b<r.y1+.5 for r in beams)
                             for s,a,b in stems)
                # The dot column follows the rightmost head, including seconds.
                dotted = any(6 < dx-x < 14 and abs(dy-y)<5.3 for dx,dy in dots)
                dur = 1 if c == "œ" and beamed else {"œ":2,"Œ":2,"˙":4,"w":8}[c]
                if dotted and dur > 1:
                    dur += dur//2
                voice = 1
                if hand=="R" and dur>1:
                    voice = 2
                if hand=="L" and any(h[2]=="w" for g in groups for h in g) and c!="w":
                    voice = 2
                name, midi = pitch(top,spacing,y) if c!="Œ" else (None,None)
                notes.append(dict(bar=number, hand=hand, onset=onset, dur=dur,
                                  name=name, midi=midi, voice=voice))
    for hand,voice in {(n["hand"],n["voice"]) for n in notes}:
        rhythm = sorted({(n["onset"],n["dur"]) for n in notes
                         if (n["hand"],n["voice"])==(hand,voice)})
        # Upper sustained voice enters after an implicit dotted-quarter rest.
        cursor = 3 if (hand,voice)==("R",2) else 0
        for on,dur in rhythm:
            if on != cursor:
                raise ValueError((number,hand,voice,rhythm))
            cursor += dur
        if cursor != 12:
            raise ValueError((number,hand,voice,rhythm))
    # xs holds each RH group's leftmost glyph origin. Opus heads are about 7 pt wide.
    return notes, symbols(area,right,xs), [x + 3.5 for x in xs]


def extract(path):
    bars, written = [], []
    with pymupdf.open(path) as doc:
        system = 0
        for page in doc:
            for box,area,*geometry in systems(page):
                if not bars or box["y0"] != bars[-1]["bbox"]["y0"] or page.number+1 != bars[-1]["page"]:
                    system += 1
                number = len(bars)+1
                notes,(chords,dynamic),onsets_x = read_bar(number,area,*geometry)
                bars.append(dict(bar=number,page=page.number+1,system=system,bbox=box,
                                 chords=chords,dynamic=dynamic,onsets_x=onsets_x))
                written.extend(notes)
                if number == META["bars"]:
                    return bars,written
    raise ValueError("Incomplete score")


def playback(written):
    unique = {}
    for n in written:
        if n["name"]:
            key = tuple(n[k] for k in ("bar","hand","onset","midi"))
            unique[key] = max(n, unique.get(key,n), key=lambda v:v["dur"])
    return list(unique.values())


def write_midi(path, notes):
    file = mido.MidiFile(type=1,ticks_per_beat=480)
    conductor = file.add_track()
    conductor.append(mido.MetaMessage("set_tempo",tempo=666667))
    conductor.append(mido.MetaMessage("time_signature",numerator=12,denominator=8,clocks_per_click=36))
    for ch,hand in enumerate("RL"):
        track = file.add_track(hand+"H")
        track.append(mido.Message("program_change",channel=ch,program=0))
        events = []
        for n in notes:
            if n["hand"] == hand:
                t = (n["bar"]-1)*12+n["onset"]
                events.extend([(t,"note_on",n["midi"]), (t+n["dur"],"note_off",n["midi"])])
        last = 0
        for t,kind,key in sorted(events):
            track.append(mido.Message(kind,channel=ch,note=key,time=(t-last)*240))
            last = t
    file.save(str(path))


def tag(parent, key, value=None, **attrs):
    child = ET.SubElement(parent,key,attrs)
    if value is not None:
        child.text = str(value)
    return child


def harmony(measure, chord):
    h = tag(measure,"harmony")
    name,_,bass = chord["name"].partition("/")
    root = tag(h,"root")
    tag(root,"root-step",name[0])
    if name[1:].startswith("b"):
        tag(root,"root-alter",-1)
    suffix = name[1:].lstrip("b")
    tag(h,"kind",{"":"major","maj7":"major-seventh","m7":"minor-seventh"}[suffix],text=suffix)
    if bass:
        b = tag(h,"bass")
        tag(b,"bass-step",bass[0])
        if bass.endswith("b"):
            tag(b,"bass-alter",-1)
    tag(h,"offset",chord["onset"])
    tag(h,"staff",1)


def write_xml(path,bars,written):
    root = ET.Element("score-partwise",version="4.0")
    tag(tag(tag(root,"part-list"),"score-part",id="P1"),"part-name","Piano")
    part = tag(root,"part",id="P1")
    for bar in bars:
        m = tag(part,"measure",number=str(bar["bar"]))
        if bar["bar"] == 1:
            a = tag(m,"attributes")
            tag(a,"divisions",2)
            tag(tag(a,"key"),"fifths",-5)
            time = tag(a,"time")
            tag(time,"beats",12)
            tag(time,"beat-type",8)
            tag(a,"staves",2)
            for staff in "12":
                clef = tag(a,"clef",number=staff)
                tag(clef,"sign","G")
                tag(clef,"line",2)
            direction = tag(m,"direction")
            tempo = tag(tag(direction,"direction-type"),"metronome")
            tag(tempo,"beat-unit","quarter")
            tag(tempo,"beat-unit-dot")
            tag(tempo,"per-minute",60)
            tag(direction,"sound",tempo="90")
        for chord in bar["chords"]:
            harmony(m,chord)
        if bar["dynamic"]:
            direction = tag(m,"direction",placement="below")
            tag(tag(tag(direction,"direction-type"),"dynamics"),bar["dynamic"])
            tag(direction,"staff",1)
        voices = {}
        for n in written:
            if n["bar"] == bar["bar"]:
                staff = 1 if n["hand"]=="R" else 2
                voices.setdefault((staff,n["voice"]),[]).append(n)
        for i,((staff,voice),seq) in enumerate(sorted(voices.items())):
            if i:
                tag(tag(m,"backup"),"duration",12)
            if seq[0]["onset"]:
                seq.insert(0,dict(name=None,onset=0,dur=seq[0]["onset"]))
            previous = None
            for n in seq:
                note = tag(m,"note")
                if previous == n["onset"]:
                    tag(note,"chord")
                previous = n["onset"]
                name = n["name"]
                if name:
                    p = tag(note,"pitch")
                    tag(p,"step",name[0])
                    if "b" in name:
                        tag(p,"alter",-1)
                    tag(p,"octave",name[-1])
                else:
                    tag(note,"rest")
                tag(note,"duration",n["dur"])
                tag(note,"voice",voice+4*(staff-1))
                tag(note,"type",{1:"eighth",3:"quarter",6:"half",12:"whole"}[n["dur"]])
                if n["dur"] != 1:
                    tag(note,"dot")
                if staff==1 and (1,2) in voices and name:
                    tag(note,"stem","down" if voice==1 else "up")
                tag(note,"staff",staff)
    ET.indent(root)
    ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)


def report(bars,notes):
    rows = ["# Piano by bar", "", "Pitch@onset/duration in eighths. Dynamics show printed changes.",
            "", "| Bar | RH | LH | Chords | Dynamic |","|---|---|---|---|---|"]
    for b in bars:
        cells = [str(b["bar"])]
        for hand in "RL":
            cells.append(" ".join(f"{n['name']}@{n['onset']}/{n['dur']}" for n in notes
                                  if n["hand"]==hand and n["bar"]==b["bar"]))
        cells.append(" ".join(f"{c['name']}@{c['onset']}" for c in b["chords"]))
        cells.append(b["dynamic"] or "—")
        rows.append("| " + " | ".join(cells) + " |")
    rows.extend(["","## Uncertain items","",
                 "- Bars 7 and 8 RH at 3, 6 and 9 have side-by-side unisons. "
                 "The left head has a beamed down stem and the right head has an up stem "
                 "and an OpusSpecialStd ™ dot. JSON and MIDI retain one dotted quarter "
                 "(voice 2). MusicXML shows both voices with an implicit opening rest made explicit.",
                 "- Adjacent whole heads can share dot positions. The OpusSpecialStd ™ "
                 "column applies to the chord as a unit, consistent with the bar total."])
    return "\n".join(rows)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("score",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    bars,written = extract(args.score)
    notes = playback(written)
    out = args.out
    out.mkdir(exist_ok=True,parents=True)
    data = dict(meta=META,bars=bars,notes=notes)
    (out/"notes.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    write_midi(out/"mcml_piano.mid",notes)
    write_xml(out/"mcml_piano.musicxml",bars,written)
    (out/"report_bars.md").write_text(report(bars,notes),encoding="utf-8")
    print(f"{len(bars)} bars, {len(notes)} playing notes, all voices total 12 eighths")


if __name__ == "__main__":
    main()
