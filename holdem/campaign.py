"""Predeclared multi-seed pilot. Independent matches may run concurrently."""

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from .match import fingerprint, run, save, score, verify
from .players import RULES, CLIPlayer


def aggregate(out):
    out = Path(out)
    plan = json.loads((out / "plan.json").read_text())
    combined = []
    lanes = []
    for lane, seed in enumerate(plan["seeds"]):
        path = out / f"seed-{seed}" / "match.json"
        if not path.exists():
            continue
        tape = json.loads(path.read_text())
        lanes.append(
            {
                "seed": seed,
                "status": tape["status"],
                "hands": sum(h["complete"] for h in tape["hands"]),
                "score": tape["score"],
                "error": tape.get("error"),
            }
        )
        for h in tape["hands"]:
            # Offset pair IDs between seeds; never pair two unrelated single legs.
            h = {**h, "pair": lane * plan["pairs_per_seed"] + h["pair"]}
            combined.append(h)
    result = {
        "status": "complete"
        if len(lanes) == len(plan["seeds"])
        and all(entry["status"] == "complete" for entry in lanes)
        else "incomplete",
        "planned_hands": 2 * plan["pairs_per_seed"] * len(plan["seeds"]),
        "completed_hands": sum(entry["hands"] for entry in lanes),
        "players": plan["models"],
        "score": score(combined),
        "lanes": lanes,
    }
    save(out / "results.json", result)
    return result


def campaign(
    out,
    models,
    seeds=(271828, 314159, 161803),
    pairs=10,
    effort="low",
    timeout=90,
    workers=3,
    resume=False,
):
    out = Path(out)
    if out.exists() and not resume:
        raise ValueError("Campaign output exists; use --resume for a paused campaign")
    out.mkdir(parents=True, exist_ok=resume)
    plan = {
        "version": 1,
        "seeds": list(seeds),
        "pairs_per_seed": pairs,
        "models": list(models),
        "effort": effort,
        "timeout": timeout,
        "source": fingerprint(),
        "prompt_sha256": hashlib.sha256(RULES.encode()).hexdigest(),
        "stopping_rule": "Finish every planned pair; no winner-dependent stopping or seed replacement.",
        "isolation": "Fresh sessions; redacted observations; CLI tools disabled; no OS-level adversarial isolation.",
    }
    if resume:
        original = json.loads((out / "plan.json").read_text())
        if any(original.get(k) != v for k, v in plan.items()):
            raise ValueError("Campaign configuration or frozen source changed")
    else:
        plan["registered_at"] = datetime.now(timezone.utc).isoformat()
        plan["commit"] = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        save(out / "plan.json", plan)

    def lane(seed):
        dest = out / f"seed-{seed}"
        if dest.exists():
            current = json.loads((dest / "match.json").read_text())
            if current["status"] == "complete":
                return verify(dest / "match.json")
            if current["status"] == "running":
                raise ValueError(f"{dest} is marked running; inspect before resuming")
        players = [
            CLIPlayer("claude", models[0], effort, timeout),
            CLIPlayer("codex", models[1], effort, timeout),
        ]
        run(
            players,
            ["Claude", "ChatGPT"],
            list(models),
            pairs,
            seed,
            dest,
            resume=dest.exists(),
        )
        return verify(dest / "match.json")

    failures = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(lane, seed): seed for seed in seeds}
        for future in as_completed(pending):
            seed = pending[future]
            try:
                print(f"Seed {seed}: verified {future.result()} hands", flush=True)
            except Exception as e:
                failures.append(f"{seed}: {e}")
                print(f"Seed {seed} paused: {e}", flush=True)
            aggregate(out)
    result = aggregate(out)
    if failures:
        raise ValueError("Campaign incomplete. " + "; ".join(failures))
    return result
