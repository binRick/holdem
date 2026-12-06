import argparse
import sys
from pathlib import Path

from .campaign import campaign
from .match import run, verify
from .players import CLIPlayer, DemoPlayer, PlayerError
from .server import serve


def main():
    parser = argparse.ArgumentParser(
        description="Hold’em Lab — AI poker broadcast arena"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("demo", "match"):
        p = sub.add_parser(
            command,
            help="Play a simulated exhibition"
            if command == "demo"
            else "Play actual Claude vs Codex",
        )
        p.add_argument("--pairs", type=int, default=6)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--out", type=Path, default=Path("runs") / command)
        if command == "match":
            p.add_argument("--claude-model", required=True)
            p.add_argument("--codex-model", required=True)
            p.add_argument("--effort", choices=["low", "medium", "high"], default="low")
            p.add_argument("--timeout", type=float, default=90)
    p = sub.add_parser("campaign", help="Run the predeclared 30-pair, three-seed pilot")
    p.add_argument("--out", type=Path, default=Path("runs/pilot-002"))
    p.add_argument("--claude-model", required=True)
    p.add_argument("--codex-model", required=True)
    p.add_argument("--resume", action="store_true")
    p = sub.add_parser("serve", help="Serve a live match or replay, locally")
    p.add_argument(
        "tape", nargs="?", type=Path, default=Path("results/pilot-002/match.json")
    )
    p.add_argument("--port", type=int, default=8741)
    p = sub.add_parser(
        "verify", help="Replay every action and verify recorded game states"
    )
    p.add_argument("tape", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "campaign":
            result = campaign(
                args.out, [args.claude_model, args.codex_model], resume=args.resume
            )
            print(result)
        elif args.command == "serve":
            if args.tape.is_dir():
                args.tape /= "match.json"
            serve(args.tape, args.port)
        elif args.command == "verify":
            if args.tape.is_dir():
                args.tape /= "match.json"
            print(f"Verified {verify(args.tape)} complete hands")
        else:
            if args.pairs < 1:
                parser.error("--pairs must be positive")
            if args.command == "demo":
                players = [DemoPlayer(args.seed + 1, 0), DemoPlayer(args.seed + 2, 1)]
                models = ["scripted demo · balanced", "scripted demo · aggressive"]
            else:
                if args.timeout <= 0:
                    parser.error("--timeout must be positive")
                models = [args.claude_model, args.codex_model]
                players = [
                    CLIPlayer("claude", models[0], args.effort, args.timeout),
                    CLIPlayer("codex", models[1], args.effort, args.timeout),
                ]
            tape = run(
                players,
                ["Claude", "ChatGPT"],
                models,
                args.pairs,
                args.seed,
                args.out,
                demo=args.command == "demo",
            )
            print(
                f"\nSaved {args.out}/match.json · {tape['score']['pairs']} paired deals"
            )
            print(f"Watch: python3 -m holdem serve {args.out}")
    except (PlayerError, ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
