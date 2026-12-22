import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

import mido

from tools.extract_score import bar_index, clusters, extract, pitch, playback


ROOT = Path(__file__).resolve().parents[1]


class ScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars, cls.written = extract(ROOT/"input/score.pdf")
        cls.notes = playback(cls.written)

    def test_second_bar_chords(self):
        for number, expected in ((2, "Ab/Gb"), (20, "Fm/Ab")):
            with self.subTest(bar=number):
                chords = self.bars[number - 1]["chords"]
                self.assertEqual([c["name"] for c in chords], [expected])

    def test_bass_pitch(self):
        self.assertEqual(pitch(100,5,100,"F"), ("Ab3",56))
        self.assertEqual(pitch(100,5,135,"F"), ("Ab1",32))

    def test_octave(self):
        expected = {(n["bar"],n["hand"],n["onset"],n["midi"]+
                     (12 if n["hand"]=="R" and n["bar"]<=12 else 0))
                    for n in self.written if n["name"] and not n.get("stop")}
        self.assertEqual(expected, {(n["bar"],n["hand"],n["onset"],n["midi"])
                                    for n in self.notes if not n.get("tied")})
        xml = ET.parse(ROOT/"output/mcml_piano.musicxml")
        self.assertEqual([(m.get("number"),o.get("type")) for m in xml.findall("part/measure")
                          for o in m.iter("octave-shift")], [("1","down"),("12","stop")])

    def test_internal_tie(self):
        self.assertEqual([(n["onset"],n["dur"]) for n in self.notes
                          if n["bar"]==17 and n["name"]=="Bb3"], [(0,7),(7,1)])
        xml = ET.parse(ROOT/"output/mcml_piano.musicxml")
        ties = [t.get("type") for t in xml.iter("tie")]
        self.assertEqual(ties,[t.get("type") for t in xml.iter("tied")])
        self.assertEqual(ties.count("start"),18)
        self.assertEqual(ties.count("stop"),18)

    def test_barline_tie(self):
        self.assertEqual([(n["bar"],n["name"],n["onset"],n["dur"]) for n in self.notes
                          if n.get("tied")], [(20,"F3",0,3),(32,"Ab3",0,1)])
        track = mido.MidiFile(str(ROOT/"output/mcml_piano.mid")).tracks[2]
        tick = 0
        for m in track:
            tick += m.time
            if m.type in ("note_off","note_on") and m.note==53 and 214*240<tick<219*240:
                self.fail("F3 interrupted at bar 20")

    def test_time_change(self):
        self.assertEqual([(b["time"],b["eighths"]) for b in self.bars],
                         [("12/8",12)]*16+[("4/4",8)]*16)

    def test_low_rh(self):
        self.assertEqual([n["hand"] for n in self.notes if n["bar"]==24 and
                          n["onset"]==7 and n["name"]=="F3"], ["R"])

    def test_onsets_x(self):
        bars, _ = extract(ROOT/"input/score.pdf")
        for bar in bars:
            with self.subTest(bar=bar["bar"]):
                xs = bar["onsets_x"]
                self.assertEqual(len(xs), bar["eighths"])
                self.assertTrue(all(a < b for a, b in zip(xs, xs[1:])))
                self.assertLess(bar["bbox"]["x0"], xs[0])
                self.assertLess(xs[-1], bar["bbox"]["x1"])

    def test_five_flats(self):
        names = [pitch(100, 5, 100-i*2.5)[0] for i in range(7)]
        self.assertEqual(names, "F5 Gb5 Ab5 Bb5 C6 Db6 Eb6".split())

    def test_displaced_second(self):
        groups = clusters([(20, 95, "w"), (11.1, 97.5, "w"), (33, 95, "w")])
        self.assertEqual(len(groups), 2)
        self.assertEqual([pitch(100, 5, y) for x,y,c in groups[0]],
                         [("Gb5",78), ("Ab5",80)])

    def test_barline(self):
        self.assertEqual([bar_index([10, 30, 50], x) for x in (29.9,30,31)], [0,1,1])

    def test_midi_tempo(self):
        file = mido.MidiFile(str(ROOT/"output/mcml_piano.mid"))
        self.assertEqual((file.type,file.ticks_per_beat), (1,480))
        self.assertEqual([m.tempo for m in file.tracks[0] if m.type=="set_tempo"], [666667])

    def test_unison_playback(self):
        _, written = extract(ROOT/"input/score.pdf")
        notes = playback(written)
        for bar in (7,8,15,16):
            for on in (3,6,9):
                self.assertEqual([(n["voice"],n["dur"]) for n in notes
                                  if (n["bar"],n["hand"],n["onset"])==(bar,"R",on)], [(2,3)])

    def test_xml_voice_lengths(self):
        tree = ET.parse(ROOT/"output/mcml_piano.musicxml")
        for measure in tree.findall("part/measure"):
            totals = {}
            for note in measure.findall("note"):
                if note.find("chord") is None:
                    key = note.findtext("voice")
                    totals[key] = totals.get(key,0) + int(note.findtext("duration"))
            self.assertEqual(set(totals.values()), {12 if int(measure.get("number"))<=16 else 8})
            self.assertEqual(len(measure.findall("backup")), len(totals)-1)
