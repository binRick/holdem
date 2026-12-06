"""Recorded paired deals, snapshots for broadcasts, and conservative score reporting."""

import hashlib
import json
import math
import random
import statistics
from datetime import datetime, timezone
from pathlib import Path

from .cards import DECK, equity
from .engine import Hand
from .players import RULES, PlayerError


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(path)


def score(hands, big=20):
    pairs = {}
    for h in hands:
        if not h["complete"]:
            continue
        pairs.setdefault(h["pair"], []).append(h["profit"][0] / big)
    blocks = [sum(v) / 2 for v in pairs.values() if len(v) == 2]
    n = len(blocks)
    mean = statistics.mean(blocks) * 100 if n else 0
    # Approximate normal interval, reported only with at least 30 independent blocks.
    margin = 1.96 * statistics.stdev(blocks) / math.sqrt(n) * 100 if n >= 30 else None
    return {
        "pairs": n,
        "bb100": round(mean, 1),
        "interval": [round(mean - margin, 1), round(mean + margin, 1)]
        if margin is not None
        else None,
        "profit": [sum(h["profit"][p] for h in hands if h["complete"]) for p in (0, 1)],
    }


def fingerprint():
    root = Path(__file__).parent
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ("engine.py", "cards.py", "players.py", "match.py")
    }


def run(players, labels, models, pairs, seed, out, demo=False, resume=False):
    out = Path(out)
    if out.exists() and not resume:
        raise ValueError(f"Output already exists: {out}; choose a fresh directory")
    if resume and not (out / "checkpoint.json").exists():
        raise ValueError("This recording has no recoverable checkpoint")
    out.mkdir(parents=True, exist_ok=resume)
    rng = random.Random(seed)
    tape = {
        "version": 1,
        "title": "THE HOLD’EM EXPERIMENT",
        "demo": demo,
        "players": [
            {
                "name": labels[i],
                "model": models[i],
                "provider": getattr(players[i], "provider", "scripted-demo"),
                "effort": getattr(players[i], "effort", None),
                "timeout_seconds": getattr(players[i], "timeout", None),
            }
            for i in (0, 1)
        ],
        "created": datetime.now(timezone.utc).isoformat(),
        "big_blind": 20,
        "starting_stack": 2000,
        "requested_pairs": pairs,
        "hands": [],
        "status": "running",
        "score": score([]),
    }
    configuration = {
        "pairs": pairs,
        "seed": seed,
        "demo": demo,
        "labels": labels,
        "models": models,
        "source": fingerprint(),
        "prompt_sha256": hashlib.sha256(RULES.encode()).hexdigest(),
        "players": tape["players"],
    }
    if resume:
        original = json.loads((out / "checkpoint.json").read_text())
        if original != configuration:
            raise ValueError(
                "Resume configuration or frozen source differs from checkpoint"
            )
        tape = json.loads((out / "match.json").read_text())
        if tape["status"] != "paused":
            raise ValueError("Only a paused match can resume")
        tape.setdefault("interruptions", []).append(
            {
                "at": datetime.now(timezone.utc).isoformat(),
                "error": tape.pop("error", "unknown"),
            }
        )
        tape["status"] = "running"
    else:
        save(out / "checkpoint.json", configuration)
        tape["source"] = configuration["source"]
        tape["prompt_sha256"] = configuration["prompt_sha256"]
        tape["seed_commitment"] = hashlib.sha256(str(seed).encode()).hexdigest()
    save(out / "match.json", tape)

    def publish():
        tape["score"] = score(tape["hands"])
        save(out / "match.json", tape)

    try:
        for pair in range(pairs):
            deck = DECK[:]
            rng.shuffle(deck)
            # Each model gets both holdings and positions, on the exact same deck.
            for leg in (0, 1):
                mapping = [leg, 1 - leg]  # seat -> model
                hand = Hand(deck, button=0)
                number = pair * 2 + leg + 1
                if len(tape["hands"]) >= number:
                    record = tape["hands"][number - 1]
                    if record["complete"]:
                        continue
                    if (
                        record["deck_commitment"]
                        != hashlib.sha256(" ".join(deck).encode()).hexdigest()
                    ):
                        raise ValueError("Checkpoint deck mismatch")
                    for event in record["events"]:
                        hand.act(event["action"], event["amount"])
                else:
                    record = {
                        "number": number,
                        "pair": pair + 1,
                        "leg": leg + 1,
                        "mapping": mapping,
                        "complete": False,
                        "runout_frames": True,
                        "deal_order": "big-blind-first",
                        "profit": [0, 0],
                        "frames": [],
                        "events": [],
                        "deck_commitment": hashlib.sha256(
                            " ".join(deck).encode()
                        ).hexdigest(),
                    }
                    tape["hands"].append(record)
                eq_cache = {tuple(f["board"]): f["equity"] for f in record["frames"]}

                def frame(
                    caption,
                    event=None,
                    state=None,
                    *,
                    hand=hand,
                    record=record,
                    eq_cache=eq_cache,
                    pair=pair,
                ):
                    state = hand.snapshot() if state is None else state
                    key = tuple(state["board"])
                    if key not in eq_cache:
                        eq_cache[key] = equity(hand.holes, state["board"], seed=pair)
                    state.update(
                        {
                            "equity": eq_cache[key],
                            "caption": caption,
                            "event": event,
                            "sequence": len(record["frames"]),
                        }
                    )
                    record["frames"].append(state)
                    publish()

                if not record["frames"]:
                    frame("Blinds posted. The button acts first before the flop.")
                while not hand.done:
                    seat = hand.to_act
                    observation = hand.observe(seat)
                    player = players[mapping[seat]]
                    try:
                        reply, seconds = player.decide(observation)
                    finally:
                        audit = getattr(player, "last_audit", None)
                        if audit is not None:
                            with (out / "calls.jsonl").open("a") as log:
                                log.write(
                                    json.dumps(
                                        {
                                            "hand": number,
                                            "seat": seat,
                                            "decision": len(record["events"]),
                                            **audit,
                                        }
                                    )
                                    + "\n"
                                )
                    try:
                        hand.act(reply["action"], reply["amount"])
                    except ValueError as e:
                        raise PlayerError(f"Illegal decision: {e}; match paused") from e
                    event = {
                        **reply,
                        "seat": seat,
                        "seconds": round(seconds, 3),
                        "street": observation["street"],
                        "pot_before": observation["pot"],
                    }
                    record["events"].append(event)
                    # Full private observations are operator artifacts, never exposed to players.
                    with (out / "decisions.jsonl").open("a") as log:
                        log.write(
                            json.dumps(
                                {
                                    "hand": record["number"],
                                    "observation": observation,
                                    "reply": event,
                                }
                            )
                            + "\n"
                        )
                    caption = f"{labels[mapping[seat]]} {reply['action'] + 's'}"
                    if reply["action"] == "raise":
                        caption += f" to {reply['amount']:,}"
                    if hand.done:
                        caption = (
                            (
                                "Split pot"
                                if hand.winner is None
                                else f"{labels[mapping[hand.winner]]} wins {hand.pot:,}"
                            )
                            + " · "
                            + hand.result
                        )
                    if hand.transitions:
                        for index, state in enumerate(hand.transitions):
                            runout_caption = (
                                "All-in called. No more betting."
                                if index == 0
                                else f"{state['street'].title()} · the cards decide"
                            )
                            frame(runout_caption, event if index == 0 else None, state)
                        frame(caption)
                    else:
                        frame(caption, event)
                record["complete"] = True
                record["deck"] = (
                    deck  # revealed only in operator tape, after hand completion
                )
                for seat, model in enumerate(mapping):
                    record["profit"][model] = hand.stacks[seat] - hand.initial
                publish()
                print(
                    f"Hand {record['number']}: {record['frames'][-1]['caption']}",
                    flush=True,
                )
        tape["status"] = "complete"
        tape["seed"] = seed
    except (Exception, KeyboardInterrupt) as e:
        tape["status"] = "paused"
        tape["error"] = str(e) or "Interrupted by operator"
        raise
    finally:
        publish()
        save(out / "summary.json", tape["score"])
        write_story(out, tape)
    return tape


def write_story(out, tape):
    lines = [
        "# Hold’em episode notes",
        "",
        "SIMULATED DEMO — not model performance."
        if tape["demo"]
        else "Recorded model match.",
        "",
        f"Status: {tape['status']}. Completed duplicate pairs: {tape['score']['pairs']}.",
        "",
        "## Hands to review",
        "",
    ]
    for h in sorted(
        (h for h in tape["hands"] if h["complete"]),
        key=lambda h: h["frames"][-1]["pot"],
        reverse=True,
    ):
        lines += [
            f"### Hand {h['number']} · pair {h['pair']}, leg {h['leg']}",
            h["frames"][-1]["caption"],
            "",
        ]
        for e in h["events"]:
            name = tape["players"][h["mapping"][e["seat"]]]["name"]
            lines.append(
                f"- {e['street']}: {name} {e['action']} {e['amount'] or ''} — “{e['say']}”"
            )
        lines.append("")
    (out / "episode.md").write_text("\n".join(lines).rstrip() + "\n")


def verify(path):
    tape = json.loads(Path(path).read_text())
    if tape.get("version") != 1:
        raise ValueError("Unsupported tape version")
    count = 0
    commitments = {}
    for index, h in enumerate(tape["hands"]):
        pair, leg = index // 2 + 1, index % 2 + 1
        if (
            h["number"] != index + 1
            or h["pair"] != pair
            or h["leg"] != leg
            or h["mapping"] != [leg - 1, 2 - leg]
        ):
            raise ValueError("Duplicate seat schedule mismatch")
        if pair in commitments and commitments[pair] != h["deck_commitment"]:
            raise ValueError("Duplicate deals differ")
        commitments[pair] = h["deck_commitment"]
        if not h["complete"]:
            continue
        if (
            hashlib.sha256(" ".join(h["deck"]).encode()).hexdigest()
            != h["deck_commitment"]
        ):
            raise ValueError("Deck commitment mismatch")
        if h.get("deal_order") != "big-blind-first":
            raise ValueError("Unsupported deal order")
        hand = Hand(h["deck"])
        snapshots = [hand.snapshot()]
        if [f["event"] for f in h["frames"] if f.get("event")] != h["events"]:
            raise ValueError("Broadcast events differ from decision record")
        for event in h["events"]:
            if event["street"] != hand.street or event["pot_before"] != hand.pot:
                raise ValueError("Public decision context mismatch")
            if event["seat"] != hand.to_act:
                raise ValueError("Actor mismatch")
            hand.act(event["action"], event["amount"])
            snapshots.extend(hand.transitions)
            snapshots.append(hand.snapshot())
        if not hand.done or len(snapshots) != len(h["frames"]):
            raise ValueError("Incomplete hand")
        for actual, frame in zip(snapshots, h["frames"], strict=True):
            if any(frame[k] != v for k, v in actual.items()):
                raise ValueError("Snapshot mismatch")
        profit = [0, 0]
        for seat, model in enumerate(h["mapping"]):
            profit[model] = hand.stacks[seat] - hand.initial
        if profit != h["profit"]:
            raise ValueError("Profit mismatch")
        count += 1
    if score(tape["hands"]) != tape["score"]:
        raise ValueError("Score mismatch")
    return count
