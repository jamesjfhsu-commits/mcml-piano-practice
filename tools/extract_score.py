"""Extract the piano staves from this Sibelius Opus engraving (PDF points)."""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import mido
import pymupdf

META = dict(title="Merry Christmas Mr Lawrence", arranger="張華桔", part="Piano",
            bars=32, key_fifths=-5, tempo_dotted_quarter=60,
            source="input/score.pdf", unit="eighth")


def pitch(top, spacing, y, clef="G"):
    octave, step = divmod({"G":38, "F":26}[clef] + round(2 * (top - y) / spacing), 7)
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
    vertical = [(a.x, a.y, b.y) for a,b in lines
                if abs(a.x-b.x) < .1 and abs(a.y-b.y) > 9]
    curves = [d["rect"] for d in drawings if any(t[0]=="c" for t in d["items"])]
    beams = [d["rect"] for d in drawings if d["type"] == "f" and
             d["rect"].width > 20 and 2 < d["rect"].height < 10
             and not any(t[0]=="c" for t in d["items"])]
    glyphs = [(*c["origin"], c["c"], span["font"])
              for block in page.get_text("rawdict")["blocks"]
              for line in block.get("lines", []) for span in line["spans"]
              for c in span["chars"] if c["c"].strip()]
    staves = []
    i = 0
    while i+5 <= len(ys):
        group = ys[i:i+5]
        if all(4.5 < b-a < 5.5 for a,b in zip(group,group[1:])):
            staves.append(group)
            i += 5
        else:
            i += 1
    for i in range(0,len(staves),4):
        violin, _, rh, lh = staves[i:i+4]
        right, left = rh[0], lh[0]
        edges = []
        for x,a,b in sorted(vertical):
            if min(a,b) <= right+.2 and abs(max(a,b)-lh[-1]) < .2:
                if not edges or x-edges[-1]>4:
                    edges.append(x)
        shift = any(right-24 < y < right-17 for y in ys)
        # Chord labels can straddle a barline. Assign the complete label by center.
        labels = list(chord_groups(g for g in glyphs if violin[0]-40 < g[1] < violin[0]))
        for j,(start,end) in enumerate(zip(edges, edges[1:])):
            area = [(x,y,c,font) for x,y,c,font in glyphs
                    if bar_index(edges,x) == j and violin[0]-40 < y < left+44]
            box = dict(page=page.number+1, x0=start, y0=right-36, x1=end, y1=left+42)
            chords = [(x,name) for x,name in labels if start<=x<end]
            yield box, area, chords, right, left, (lh[-1]-left)/4, vertical, beams, curves, shift


def chord_groups(area):
    groups = []
    for x,y,c,font in sorted(area):
        if font == "OpusChordsStd":
            if not groups or x-groups[-1][-1][0] > 15:
                groups.append([])
            groups[-1].append((x,c))
    for group in groups:
        center = (group[0][0]+group[-1][0])/2
        name = "".join(c for x,c in group).replace("¨","b").replace("Œ„Š","maj").replace("‹","m")
        yield center,name


def symbols(area, right, xs, labels):
    chords = [dict(name=name,onset=min(range(len(xs)),key=lambda i:abs(xs[i]-center)))
              for center,name in labels]
    dynamic = "".join(c for x,y,c,font in area if right+20 < y and
                      font.endswith("ItalicMT") and c == "p")
    return chords, dynamic or None


def stem_beams(group, stems, beams):
    for x,y,c in group:
        for sx,a,b in stems:
            # Opus stems originate just inside the outer head.
            if abs(a-y)<1.6 and (abs(sx-x)<.6 or abs(sx-x-6.5)<.6):
                for beam in beams:
                    if beam.x0-.6<sx<beam.x1+.6 and beam.y0-.6<b<beam.y1+.6:
                        yield beam


def read_bar(number, area, right, left, spacing, stems, beams, length, clefs):
    heads = {"R":[], "L":[]}
    for x,y,c,font in area:
        if font!="OpusStd" or c not in "œ˙wŒ‰" or y < right-25:
            continue
        head = (x,y,c)
        upper = y < (right+4*spacing+left)/2
        if not upper and any(b.y1 < right+4*spacing for b in stem_beams([head],stems,beams)):
            upper = True
        heads["R" if upper else "L"].append(head)
    notes, anchors = [], {}
    for hand,top in (("R",right), ("L",left)):
        cursor = {1:0, 2:0}
        layered = hand=="L" and any(c=="w" for x,y,c in heads[hand])
        for group in clusters(heads[hand]):
            x = group[-1][0]
            dotted = any(c=="™" and 6<dx-x<15 and any(abs(y-dy)<5.4 for _,y,_ in group)
                         for dx,dy,c,_ in area)
            flagged = any(c in "jJ" and abs(dx-x)<7 and
                          any(abs(y-dy)<16 for _,y,_ in group) for dx,dy,c,_ in area)
            short = flagged or any(stem_beams(group,stems,beams))
            double = hand=="R" and len(group)==2 and group[0][1]==group[1][1]
            for k,(hx,y,c) in enumerate(group):
                voice = 2 if (double and k or layered and c!="w") else 1
                if double and voice==2 and not cursor[2]:
                    cursor[2] = cursor[1]
                dur = {"œ":2,"Œ":2,"‰":1,"˙":4,"w":8}[c]
                if c=="œ" and short and voice==1:
                    dur = 1
                elif dotted:
                    dur += dur//2
                name,midi = pitch(top,spacing,y,clefs[hand]) if c not in "Œ‰" else (None,None)
                onset = cursor[voice]
                anchors.setdefault(onset,group[0][0]+3.5)
                notes.append(dict(bar=number,hand=hand,onset=onset,dur=dur,
                                  name=name,midi=midi,voice=voice,x=hx,y=y))
            for v in {n["voice"] for n in notes[-len(group):]}:
                cursor[v] += next(n["dur"] for n in reversed(notes) if n["hand"]==hand and n["voice"]==v)
        for v,total in cursor.items():
            if (v==1 or total) and total!=length:
                raise ValueError((number,hand,v,total,length))
    return notes,anchors


def connect_ties(notes, curves):
    for i,n in enumerate(notes):
        if not n["name"]:
            continue
        for m in notes[i+1:]:
            if (n["hand"],n["voice"]) != (m["hand"],m["voice"]):
                continue
            if m["bar"] == n["bar"]:
                if m["onset"] != n["onset"] + n["dur"]:
                    continue
            elif m["bar"] != n["bar"]+1 or m["onset"] or n["onset"]+n["dur"]!=n["length"]:
                continue
            if n["midi"]==m["midi"] and any(
                    2 < r.x0-n["x"] < 14 and abs(r.x1-m["x"])<4 and
                    min(abs(r.y0-n["y"]),abs(r.y1-n["y"]))<5
                    for r in curves):
                n["start"] = m["stop"] = True
                break



def interpolate(anchors, end, length):
    anchors[length] = end
    xs = []
    times = sorted(anchors)
    for a,b in zip(times,times[1:]):
        xs.extend(anchors[a]+(anchors[b]-anchors[a])*i/(b-a) for i in range(b-a))
    if len(xs)!=length or any(a>=b for a,b in zip(xs,xs[1:])):
        raise ValueError(anchors)
    return xs


def extract(path):
    bars, written = [], []
    clefs = {}
    meter = None
    with pymupdf.open(path) as doc:
        system = 0
        for page in doc:
            page_notes = []
            for box,area,labels,right,left,spacing,stems,beams,curves,shift in systems(page):
                if not bars or box["y0"] != bars[-1]["bbox"]["y0"] or page.number+1 != bars[-1]["page"]:
                    system += 1
                number = len(bars)+1
                first = min(x for x,y,c,f in area if f=="OpusStd" and c in "œ˙w" and y>right-25)
                for hand,top in (("R",right),("L",left)):
                    signs = sorted((x,c) for x,y,c,f in area if f=="OpusStd" and
                                   c in "&?" and top-2<y<top+22 and x<first)
                    if signs:
                        clefs[hand] = "G" if signs[-1][1]=="&" else "F"
                digits = sorted((round(y-right),x,c) for x,y,c,f in area if
                                f=="OpusStd" and c.isdigit() and right<y<right+20 and x<first)
                if digits:
                    meter = "/".join("".join(c for y,x,c in digits if (y<10)==upper)
                                     for upper in (True,False))
                beats,unit = map(int,meter.split("/"))
                length = beats*8//unit
                notes,anchors = read_bar(number,area,right,left,spacing,stems,beams,length,clefs)
                xs = interpolate(anchors,box["x1"],length)
                chords,dynamic = symbols(area,right,xs,labels)
                bars.append(dict(bar=number,page=page.number+1,system=system,bbox=box,
                                 time=meter,eighths=length,clef_lh=clefs["L"],octave_rh=shift,
                                 chords=chords,dynamic=dynamic,onsets_x=xs))
                for n in notes:
                    n["length"] = length
                    n["shift"] = shift and n["hand"]=="R"
                page_notes.extend(notes)
                if number == META["bars"]:
                    break
            connect_ties(page_notes,curves)
            written.extend(page_notes)
            if len(bars)==META["bars"]:
                return bars,written
    raise ValueError("Incomplete score")


def playback(written):
    unique = {}
    last = {}
    for source in written:
        if not source["name"]:
            continue
        n = {k:source[k] for k in ("bar","hand","onset","dur","name","midi","voice")}
        if source["shift"]:
            n["midi"] += 12
            n["name"] = n["name"][:-1]+str(int(n["name"][-1])+1)
        key = (n["hand"],n["midi"])
        if source.get("stop"):
            if n["onset"]:
                last[key]["dur"] += n["dur"]
                continue
            n["tied"] = True
        last[key] = n
        event = (n["bar"],n["onset"],key)
        if event not in unique or unique[event]["dur"]<=n["dur"]:
            unique[event] = n
    return list(unique.values())


def write_midi(path, notes, bars):
    file = mido.MidiFile(type=1,ticks_per_beat=480)
    conductor = file.add_track()
    conductor.append(mido.MetaMessage("set_tempo",tempo=666667))
    starts = {}
    t = previous = 0
    meter = None
    for bar in bars:
        starts[bar["bar"]] = t
        if meter != bar["time"]:
            meter = bar["time"]
            num,den = map(int,meter.split("/"))
            conductor.append(mido.MetaMessage("time_signature",numerator=num,denominator=den,
                             clocks_per_click=36 if den==8 else 24,time=(t-previous)*240))
            previous = t
        t += bar["eighths"]
    for ch,hand in enumerate("RL"):
        track = file.add_track(hand+"H")
        track.append(mido.Message("program_change",channel=ch,program=0))
        events = []
        holds = {(starts[n["bar"]],n["midi"]):n["dur"] for n in notes
                 if n["hand"]==hand and n.get("tied")}
        for n in notes:
            if n["hand"] == hand and not n.get("tied"):
                t = starts[n["bar"]]+n["onset"]
                end = t+n["dur"]
                end += holds.get((end,n["midi"]),0)
                events.extend([(t,"note_on",n["midi"]), (end,"note_off",n["midi"])])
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
    tag(h,"kind",{"":"major","maj7":"major-seventh","m7":"minor-seventh",
                  "maj9":"major-ninth","6":"major-sixth","9":"dominant-ninth","m":"minor"}[suffix],text=suffix)
    if bass:
        b = tag(h,"bass")
        tag(b,"bass-step",bass[0])
        if bass.endswith("b"):
            tag(b,"bass-alter",-1)
    tag(h,"offset",chord["onset"])
    tag(h,"staff",1)


def octave(measure, kind):
    direction = tag(measure,"direction",placement="above")
    tag(tag(direction,"direction-type"),"octave-shift",type=kind,size="8")
    tag(direction,"staff",1)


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
        elif bar["time"] != bars[bar["bar"]-2]["time"]:
            a = tag(m,"attributes")
            time = tag(a,"time")
            beats,unit = bar["time"].split("/")
            tag(time,"beats",beats)
            tag(time,"beat-type",unit)
            clef = tag(a,"clef",number="2")
            tag(clef,"sign",bar["clef_lh"])
            tag(clef,"line",4)
        if bar["octave_rh"] and bar["bar"]==1:
            octave(m,"down")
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
                tag(tag(m,"backup"),"duration",bar["eighths"])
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
                ties = [k for k in ("stop","start") if n.get(k)]
                for kind in ties:
                    tag(note,"tie",type=kind)
                tag(note,"voice",voice+4*(staff-1))
                tag(note,"type",{1:"eighth",2:"quarter",3:"quarter",4:"half",6:"half",8:"whole",12:"whole"}[n["dur"]])
                if n["dur"] in (3,6,12):
                    tag(note,"dot")
                if staff==1 and (1,2) in voices and name:
                    tag(note,"stem","down" if voice==1 else "up")
                tag(note,"staff",staff)
                if ties:
                    notation = tag(note,"notations")
                    for kind in ties:
                        tag(notation,"tied",type=kind)
            if staff==1 and voice==1 and bar["octave_rh"] and not bars[bar["bar"]]["octave_rh"]:
                octave(m,"stop")
    ET.indent(root)
    ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)


def report(bars,notes):
    rows = ["# Piano by bar", "", "Pitch@onset/duration in eighths. Dynamics show printed changes.",
            "", "| Bar | Time | RH | LH | Chords | Dynamic |","|---|---|---|---|---|---|"]
    for b in bars:
        cells = [str(b["bar"]), b["time"]]
        for hand in "RL":
            cells.append(" ".join(("~" if n.get("tied") else "") + f"{n['name']}@{n['onset']}/{n['dur']}" for n in notes
                                  if n["hand"]==hand and n["bar"]==b["bar"]))
        cells.append(" ".join(f"{c['name']}@{c['onset']}" for c in b["chords"]))
        cells.append(b["dynamic"] or "—")
        rows.append("| " + " | ".join(cells) + " |")
    rows.extend(["","## Uncertain items","",
                 "- Confirm with James whether the eighth stays constant at bar 17. "
                 "Playback maintains the initial tempo.",
                 "- A tilde marks a held continuation. Doubled RH unisons in bars 7, 8, "
                 "15 and 16 are shown once using the sustained voice."])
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
    changes = [dict(bar=b["bar"],time=b["time"]) for i,b in enumerate(bars)
               if not i or b["time"]!=bars[i-1]["time"]]
    data = dict(meta=dict(META,time_changes=changes),bars=bars,notes=notes)
    (out/"notes.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    write_midi(out/"mcml_piano.mid",notes,bars)
    write_xml(out/"mcml_piano.musicxml",bars,written)
    (out/"report_bars.md").write_text(report(bars,notes),encoding="utf-8")
    print(f"{len(bars)} bars, {len(notes)} note entries, every voice in every bar adds up to its bar length")


if __name__ == "__main__":
    main()
