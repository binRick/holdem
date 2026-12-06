"""Combine complete seed lanes without changing decisions; preserve input hashes."""

import argparse
import hashlib
import json
from pathlib import Path

from holdem.campaign import aggregate
from holdem.match import save, verify

p = argparse.ArgumentParser()
p.add_argument("campaign", type=Path)
args = p.parse_args()
result = aggregate(args.campaign)
if result["status"] != "complete":
    raise SystemExit("All predeclared lanes must finish first")
plan = json.loads((args.campaign / "plan.json").read_text())
hands = []
sources = []
merged = None
for seed in plan["seeds"]:
    path = args.campaign / f"seed-{seed}" / "match.json"
    verify(path)
    tape = json.loads(path.read_text())
    if merged is None:
        merged = {
            k: v
            for k, v in tape.items()
            if k not in {"hands", "seed", "seed_commitment", "interruptions"}
        }
    sources.append(
        {
            "seed": seed,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "file": str(path.relative_to(args.campaign)),
        }
    )
    for h in tape["hands"]:
        h = {
            **h,
            "source_seed": seed,
            "source_hand": h["number"],
            "number": len(hands) + 1,
            "pair": len(hands) // 2 + 1,
        }
        hands.append(h)
merged.update(
    {
        "hands": hands,
        "requested_pairs": len(hands) // 2,
        "score": result["score"],
        "source_tapes": sources,
        "seeds": plan["seeds"],
        "title": "PILOT 002 / 60-HAND MODEL MATCH",
    }
)
save(args.campaign / "match.json", merged)
print(f"Combined and verified {verify(args.campaign / 'match.json')} hands")
