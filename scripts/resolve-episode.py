"""Resolve editorial cues to actual recorded frames; no invented game state."""

import argparse
import json
import shutil
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("draft", type=Path)
    parser.add_argument("tape", type=Path)
    args = parser.parse_args()
    root = args.draft.resolve().parent
    tape = json.loads(args.tape.read_text())
    if tape["status"] != "complete" or tape["demo"]:
        raise ValueError("Use a completed real-model tape")
    lookup = {}
    offset = 0
    for hand in tape["hands"]:
        lookup[(hand["source_seed"], hand["source_hand"])] = (hand, offset)
        offset += len(hand["frames"])
    total_frames = offset
    draft = json.loads(args.draft.read_text())
    for scene in draft["scenes"]:
        indices = []
        for cue in scene["cues"]:
            hand, offset = lookup[(cue["seed"], cue["hand"])]
            decision = cue["decision"]
            if decision == "last":
                index = len(hand["frames"]) - 1
            elif decision == 0:
                index = 0
            else:
                decisions = [i for i, f in enumerate(hand["frames"]) if f.get("event")]
                index = decisions[decision - 1]
            indices.append(offset + index)
        scene["frames"] = indices
    if args.tape.resolve() != root / "match.json":
        shutil.copyfile(args.tape, root / "match.json")
    episode = {"tape": "match.json", "save_stills": True, "scenes": draft["scenes"]}
    (root / "episode.json").write_text(json.dumps(episode, indent=2) + "\n")
    short_scenes = [dict(s) for s in draft["scenes"][:3]]
    end = json.loads((root / "short-end.json").read_text())
    short_scenes.append(
        {
            **end,
            "frames": short_scenes[-1]["frames"],
            "callout": "Claude +24.8 BB over 60 hands · strength unresolved",
            "label": "THE FULL 60-HAND RESULT",
        }
    )
    short = {
        "tape": "match.json",
        "format": "short",
        "save_stills": True,
        "scenes": short_scenes,
    }
    (root / "short.json").write_text(json.dumps(short, indent=2) + "\n")
    (root / "narration.txt").write_text(
        "\n\n".join(s["text"] for s in draft["scenes"]) + "\n"
    )
    print(
        f"Resolved {len(draft['scenes'])} episode scenes and {len(short_scenes)} Short scenes against {total_frames} real snapshots"
    )


if __name__ == "__main__":
    main()
