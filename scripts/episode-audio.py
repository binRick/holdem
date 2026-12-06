"""Trim/fade each narrated scene, build a quiet-edged mix and set scene durations.

Run on mini with numpy and soundfile; VO_TAILS points to the existing skill helper.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000


def main():
    p = argparse.ArgumentParser()
    p.add_argument("episode", type=Path)
    args = p.parse_args()
    root = args.episode.resolve().parent
    episode = json.loads(args.episode.read_text())
    clips = []
    for index, scene in enumerate(episode["scenes"]):
        source = root / scene["voice"]
        dest = root / "clean" / args.episode.stem / f"{index:03}.wav"
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [sys.executable, os.environ["VO_TAILS"], "trim", str(source), str(dest)],
            check=True,
        )
        a, sr = sf.read(dest, dtype="float32", always_2d=True)
        assert sr == SR
        scene["duration"] = round(
            max(scene.get("min_duration", 0), len(a) / SR + 1.1), 3
        )
        scene["start"] = round(sum(s["duration"] for s in episode["scenes"][:index]), 3)
        scene["clean_voice"] = str(dest.relative_to(root))
        clips.append(a.mean(axis=1))
    total = sum(s["duration"] for s in episode["scenes"])
    mix = np.zeros(int((total + 0.1) * SR), dtype="float32")
    for scene, a in zip(episode["scenes"], clips, strict=True):
        start = int((scene["start"] + 0.35) * SR)
        mix[start : start + len(a)] += a
    # One constant gain, with peak headroom; no automatic gain riding in pauses.
    rms = float(np.sqrt(np.mean(mix * mix)))
    desired = 10 ** (-20 / 20) / max(rms, 1e-8)
    peak_gain = 10 ** (-2 / 20) / max(float(np.max(np.abs(mix))), 1e-8)
    gain = min(desired, peak_gain)
    mix *= gain
    tail = min(int(1.5 * SR), len(mix))
    mix[-tail:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, tail))
    mix_name = f"{args.episode.stem}-mix.wav"
    sf.write(root / mix_name, mix, SR, subtype="FLOAT")
    episode["mix"] = mix_name
    episode["audio_gain_db"] = round(20 * np.log10(gain), 2)
    args.episode.write_text(json.dumps(episode, indent=2) + "\n")
    print(
        f"Mixed {len(clips)} scenes, {total:.1f}s, fixed gain {episode['audio_gain_db']} dB"
    )


if __name__ == "__main__":
    main()
