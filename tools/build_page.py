"""Build the offline practice page from the reviewed transcription."""
import json
import sys
from pathlib import Path

import pymupdf


def build(notes, score, output):
    data = json.loads(notes.read_text(encoding="utf-8"))
    (output / "score").mkdir(parents=True, exist_ok=True)
    data["crops"] = {}
    with pymupdf.open(score) as pdf:
        for bar in data["bars"]:
            box = bar["bbox"]
            rect = pymupdf.Rect(*(box[k] for k in ("x0", "y0", "x1", "y1")))
            page = pdf[box["page"] - 1]
            number = bar["bar"]
            path = f"score/bar{number:02}.png"
            page.get_pixmap(clip=rect, dpi=200).save(output / path)
            data["crops"][str(number)] = path

    payload = json.dumps(data, ensure_ascii=False)
    (output / "practice-data.js").write_text(
        f"window.MCML_DATA = {payload};\n", encoding="utf-8"
    )
    source = Path(__file__).resolve().parents[1] / "web" / "practice.html"
    (output / "practice.html").write_bytes(source.read_bytes())
    print(f"Built practice.html, practice-data.js and {len(data['crops'])} crops")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
