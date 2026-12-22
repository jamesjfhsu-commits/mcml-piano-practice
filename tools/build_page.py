"""Build the offline practice page from the reviewed transcription."""
import json
import sys
from html import escape
from math import ceil
from pathlib import Path
from string import Template

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def render_bar(bar):
    n = bar["bar"]
    chord = escape(bar["chord"])
    tips = "".join(f"<li>{escape(tip)}</li>" for tip in bar["tips"])
    return f"""<section id="bar-{n}">
    <div class="row">
      <h2>第 {n} 小節　<strong>{chord}</strong></h2>
      <span>{escape(bar['tones'])}</span>
      <a href="practice.html?bar={n}">在練習頁練這小節 →</a>
    </div>
    <img src="score-large/bar{n:02}.png" alt="第 {n} 小節鋼琴譜">
    <h3>{escape(bar['title'])}</h3>
    <p>{escape(bar['text'])}</p>
    <ul>{tips}</ul>
    </section>"""


def render_commentary():
    content = json.loads((ROOT / "content/commentary.json").read_text(encoding="utf-8"))
    template = Template((ROOT / "web/bars.html").read_text(encoding="utf-8"))
    return template.substitute(
        links="".join(f'<a href="#bar-{b["bar"]}">{b["bar"]}</a>' for b in content["bars"]),
        overview="\n".join(
            f"<div><h3>{escape(o['title'])}</h3><p>{escape(o['text'])}</p></div>"
            for o in content["overview"]
        ),
        cards="\n".join(map(render_bar, content["bars"])),
    )


def build(notes, score, output):
    data = json.loads(notes.read_text(encoding="utf-8"))
    (output / "score").mkdir(parents=True, exist_ok=True)
    (output / "score-large").mkdir(exist_ok=True)
    data["crops"] = {}
    with pymupdf.open(score) as pdf:
        for bar in data["bars"]:
            box = bar["bbox"]
            rect = pymupdf.Rect(*(box[k] for k in ("x0", "y0", "x1", "y1")))
            page = pdf[box["page"] - 1]
            number = bar["bar"]
            path = f"score/bar{number:02}.png"
            page.get_pixmap(clip=rect, dpi=200).save(output / path)
            # Enlarge narrow bars from vector data to reach 1300 px at 400 dpi.
            dpi = max(400, ceil(1300 * 72 / rect.width))
            large = page.get_pixmap(clip=rect, dpi=dpi)
            large.set_dpi(400, 400)
            large.save(output / f"score-large/bar{number:02}.png")
            data["crops"][str(number)] = path

    payload = json.dumps(data, ensure_ascii=False)
    (output / "practice-data.js").write_text(
        f"window.MCML_DATA = {payload};\n", encoding="utf-8"
    )
    source = ROOT / "web/practice.html"
    (output / "practice.html").write_bytes(source.read_bytes())
    (output / "bars.html").write_text(render_commentary(), encoding="utf-8")
    print(f"Built practice.html, practice-data.js, bars.html and {len(data['crops'])} crop pairs")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build(ROOT / "output/notes.json", ROOT / "input/score.pdf", ROOT / "output")
    else:
        build(*map(Path, sys.argv[1:]))
