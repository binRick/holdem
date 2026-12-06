"""Print factual event context for editorial review; never rank decisions by hindsight."""

import argparse
import json
from pathlib import Path

from holdem.cards import NAMES, evaluate
from holdem.engine import Hand

p = argparse.ArgumentParser()
p.add_argument("campaign", type=Path)
args = p.parse_args()
for path in sorted(args.campaign.glob("seed-*/match.json")):
    tape = json.loads(path.read_text())
    for record in tape["hands"]:
        if not record["complete"]:
            continue
        print(
            f"\n## {path.parent.name} hand {record['number']} / pair {record['pair']} leg {record['leg']} / profit {record['profit']}"
        )
        hand = Hand(record["deck"])
        print(
            "Cards:",
            hand.holes,
            "Final:",
            record["frames"][-1]["board"],
            record["frames"][-1]["caption"],
        )
        for event in record["events"]:
            seat = event["seat"]
            who = tape["players"][record["mapping"][seat]]["name"]
            if len(hand.board) >= 3:
                own, opp = (
                    evaluate(hand.holes[seat] + hand.board),
                    evaluate(hand.holes[1 - seat] + hand.board),
                )
                state = f"{NAMES[own[0]]}; opponent {NAMES[opp[0]]}; currently " + (
                    "ahead" if own > opp else "behind" if own < opp else "tied"
                )
            else:
                state = "Preflop"
            print(
                f"{who} {hand.street} {event['action']} {event['amount']}; pot {hand.pot}; call {hand.legal()['call']}; board {hand.board}; {state}"
            )
            print("  " + event["say"])
            hand.act(event["action"], event["amount"])
