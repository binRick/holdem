"""Create readable captions from the narration and measured scene timings."""

import argparse
import json
import textwrap
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("manifest", type=Path)
a = p.parse_args()
episode = json.loads(a.manifest.read_text())
root = a.manifest.parent


def stamp(seconds, ass=False):
    if ass:
        centis = round(seconds * 100)
        h, centis = divmod(centis, 360000)
        m, centis = divmod(centis, 6000)
        s, cs = divmod(centis, 100)
        return f"{h}:{m:02}:{s:02}.{cs:02}"
    millis = round(seconds * 1000)
    h, millis = divmod(millis, 3600000)
    m, millis = divmod(millis, 60000)
    s, ms = divmod(millis, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


srt = []
dialog = []
number = 0
for scene in episode["scenes"]:
    lines = textwrap.wrap(scene["text"], width=39, break_long_words=False)
    chunks = ["\n".join(lines[i : i + 2]) for i in range(0, len(lines), 2)]
    weights = [len(t.replace("\n", " ")) for t in chunks]
    total = sum(weights)
    elapsed = 0
    for text, weight in zip(chunks, weights, strict=True):
        start = scene["start"] + 0.35 + (scene["duration"] - 1.1) * elapsed / total
        elapsed += weight
        end = scene["start"] + 0.35 + (scene["duration"] - 1.1) * elapsed / total
        number += 1
        srt.append(f"{number}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
        escaped = text.replace("{", "").replace("}", "").replace("\n", "\\N")
        dialog.append(
            f"Dialogue: 0,{stamp(start, True)},{stamp(end, True)},Default,,0,0,0,,{escaped}"
        )
(root / f"{a.manifest.stem}.srt").write_text("\n".join(srt).rstrip() + "\n")
header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Arial,44,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,0,8,45,45,190,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
(root / f"{a.manifest.stem}.ass").write_text(header + "\n".join(dialog) + "\n")
if episode.get("format") == "short":
    episode["subtitles_ass"] = f"{a.manifest.stem}.ass"
    a.manifest.write_text(json.dumps(episode, indent=2) + "\n")
print(f"{number} caption segments; timings distributed within measured voice clips")
