import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

import mido

from tools.extract_score import bar_index, clusters, extract, pitch, playback


ROOT = Path(__file__).resolve().parents[1]


class ScoreTests(unittest.TestCase):
    def test_onsets_x(self):
        bars, _ = extract(ROOT/"input/score.pdf")
        for bar in bars:
            with self.subTest(bar=bar["bar"]):
                xs = bar["onsets_x"]
                self.assertEqual(len(xs), 12)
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
        for bar in (7,8):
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
            self.assertEqual(set(totals.values()), {12})
            self.assertEqual(len(measure.findall("backup")), len(totals)-1)
