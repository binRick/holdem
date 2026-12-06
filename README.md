<div align="center">

# ♠ HOLD’EM LAB

### Two language models. The same cards. Nowhere to hide.

**A heads-up Texas Hold’em arena built to turn AI decisions into watchable, detailed videos.**

<img src="docs/broadcast.png" alt="Hold’em Lab broadcast: green poker table, Claude and ChatGPT hole cards, stacks, explanations and showdown equity" width="100%">

*The included exhibition uses scripted demo bots. It is clearly labeled and is not evidence of model performance.*

</div>

**Pilot 002 is complete: Claude finished +24.8 BB over 60 hands.** The approximate 95% interval for its paired edge includes zero, so this does not establish the stronger poker model. [Full results and original recordings](results/pilot-002/README.md).

A Python referee runs no-limit poker. Claude and ChatGPT receive private observations through their installed CLIs, choose their bets, and give a brief explanation for viewers. A separate broadcast screen shows both hands, the board, pot, stacks, equity, and each player's words. Every action is recorded and can be replayed and verified.

Inspired by [MK2 AI Fight](https://github.com/binRick/mk), with poker-specific rules and a broadcast designed around decisions rather than frames.

## Watch the table

Python 3.11+. No runtime dependencies, accounts, or keys needed to watch the recorded match. `uv` selects a supported Python on this Mac.

```sh
uv run python -m holdem serve
# Open http://127.0.0.1:8741
```

The default tape is the verified 60-hand Claude-versus-ChatGPT pilot. To watch the 12-hand scripted exhibition, run `uv run python -m holdem serve web/demo.json`. Scrub through decisions, select a hand, sort by biggest pot, filter showdowns, hide hole cards, change playback speed, or switch to cinema view. Space plays/pauses; arrow keys step; Escape leaves cinema view. The layout also works on phones.

To make another reproducible exhibition:

```sh
python3 -m holdem demo --pairs 6 --seed 5 --out runs/exhibition
python3 -m holdem serve runs/exhibition
python3 -m holdem verify runs/exhibition
```

Output directories must be new; existing recordings are never overwritten.

## Play the actual models

Install and sign in to the `claude` and `codex` CLIs first. Pass explicit model IDs so every result names the actual competitors. These IDs were successfully exercised on this machine on December 5, 2026:

```sh
python3 -m holdem match \
  --claude-model claude-opus-5-5 \
  --codex-model gpt-6.2-astra \
  --effort low --timeout 90 \
  --pairs 10 --seed 107 --out runs/match-001
```

In another terminal, watch as the recording grows:

```sh
python3 -m holdem serve runs/match-001
# Click “Follow live” in the viewer.
```

Each decision starts a fresh CLI session in an empty temporary directory. Both players get the same rule prompt, an equal wall-clock timeout, legal bet bounds, public betting history for the current hand, and their own hole cards. They do not receive the opponent's cards, explanations, equity, deck, seed, or previous leg of a paired deal. They know neither model's identity. Short explanations are broadcast summaries; their accuracy is not checked by the referee. They may contain poker mistakes, which can themselves be useful episode material.

Claude's tools and MCP servers are disabled. Codex ignores user config, disables its shell tool, and uses a read-only sandbox. **This is a development setup, not OS-level opponent isolation.** For a formally adversarial contest, separate OS users or containers and an independent rule audit are still needed. No such audit or player sign-off is claimed.

Both CLIs use the same JSON response schema. Codex tool events and raw CLI calls are recorded for operator audit. A timeout, CLI failure, malformed JSON, forbidden tool event, or illegal bet **pauses the run**. It never becomes a fabricated fold or a win for the other model. The last valid frames and error are saved. Campaigns preserve checkpoints: `uv run python -m holdem campaign --claude-model claude-opus-5-5 --codex-model gpt-6.2-astra --out runs/pilot-002 --resume` resumes paused lanes without repeating accepted decisions, provided the configuration and frozen source hashes still match. Completed lanes are verified and skipped. Use a fresh directory for a new experiment. Partial paired deals are excluded from the edge estimate.

## How the poker works

- Heads-up no-limit Texas Hold’em, integer chips, blinds 10 / 20.
- Both seats start every hand with 2,000 chips (100 BB). Fixed-stack cash hands, no elimination or escalating blinds.
- Button posts the small blind and acts first preflop; big blind acts first on later streets.
- Alternating hole-card deal, one burn before the flop, turn, and river; best five of seven wins.
- Fold, check, call, or raise. A raise amount is the player's **total bet on the current street**, not the extra chips added.
- Minimum full raises, short all-ins, reopening restrictions, effective stack caps, split pots, and chip conservation are enforced by the engine. Equal starting stacks and heads-up play eliminate side pots.
- When both players are all-in, betting stops. The replay reveals each remaining street before awarding the pot.

## Which model is better?

**Claude won Pilot 002 by 496 chips (24.8 BB). Playing strength remains unresolved.** All 60 hands and 30 paired deals completed. The estimated Claude edge was +41.3 BB/100, with an approximate 95% interval of −38.3 to +121.0. [Results](results/pilot-002/README.md). One dramatic pot is a story, not a skill measurement.

Each shuffled deck is played twice. The second leg swaps models between seats while preserving the hole cards, board, and button position by seat. Every model therefore gets both holdings and both positions. The CLI sessions have no memory of the first leg. Stacks reset each hand, so results remain comparable even after an all-in.

The scoreboard reports chip profit and BB per 100 hands across **completed pairs**. After 30 complete pairs, it adds an approximate normal 95% interval computed over pair averages, rather than pretending the two legs are independent. This is a descriptive estimate, not a proof of superiority. Run many more pairs across several seeds with a fixed prompt/model/effort, and avoid stopping just when a preferred player leads. Model versions, prompt design, and sampling variance all affect the result. There is no persistent learning or opponent modeling across hands in this version.

An actual two-hand CLI smoke match is included in [`examples/cli-smoke/`](examples/cli-smoke/). Claude finished +5.25 BB; this is **a pipeline check only**. The artifact records both exact model IDs, all game states and their brief explanations. It cannot support a conclusion about playing strength.

Spectator equity knows both actual hands. Preflop and flop values use 240 reproducible sampled runouts; turn and river values are exact. Ties count as half a win. Equity is not an assessment of whether a decision was good and is never shown to players.

## Make an episode

Every run creates:

| File | Purpose |
|---|---|
| `match.json` | Complete broadcast tape: frames, cards, actions, timing, model IDs, results and score |
| `decisions.jsonl` | Private observations and accepted replies for operator inspection |
| `summary.json` | Chip profit, paired sample count and edge estimate |
| `episode.md` | Biggest pots first, with street-by-street decisions and quotes |

The viewer's **Open match** button loads another `match.json`. Episode notes are also downloadable from the server. Deck SHA-256 commitments are recorded at the start of each hand and full decks are included once hands finish. `verify` reconstructs the hands from those decks and actions, checking the commitment, every saved poker state, final profits and score. This detects inconsistency; it is not cryptographic proof against an operator editing the entire tape.

Export deterministic 1920 × 1080 H.264 MP4 from the same board. Each decision gets enough reading time for its explanation, and results linger. The export has a silent audio track, ready for narration, music, and editing; no narration or YouTube upload happens automatically.

On Richard's Mac, rendering and encoding belong on `mini`:

```sh
scripts/render-on-mini.sh runs/match-001/match.json renders/match-001.mp4
# Optional last argument limits the number of snapshots for a quick preview:
scripts/render-on-mini.sh web/demo.json renders/preview.mp4 5
```

This copies the renderer and tape to a temporary directory on the mini, uses its Chrome, Node and ffmpeg, retrieves the video, and removes the temporary directory. On another rendering machine with Node 22+, Chrome, Python and ffmpeg:

```sh
node scripts/render.mjs path/to/match.json renders/match.mp4
```

Set `CHROME_PATH`, `FFMPEG`, or `PYTHON` to override those executable paths. The renderer captures a fixed broadcast canvas and generates frames directly; it does not screen-record the UI or wait through model thinking time.

A good first edit: open on the biggest bluff or all-in, introduce the paired-deal rules, show each leg together, and finish with the score and its uncertainty. Keep the models' explanations attributable; do not present them as verified analysis.

## Development

```sh
uv sync
uv run pytest -q
node --check web/app.js
python3 -m holdem verify web/demo.json
```

`tests/` exercises hand rankings, wheel straights, board ties, exact equity, betting order, full raises, short all-ins, illegal actions, private observations, 600 randomized legal hands, duplicate deals, replay tampering, failure handling, and response validation.

For a visual browser check, start the server on port 8741 and a headless Chrome instance with remote debugging port 9347, then run `node scripts/browser-check.mjs`. It checks controls, filtering, card visibility, browser errors, mobile overflow, and saves desktop, mobile and cinema screenshots in `renders/`.

| Directory | Contents |
|---|---|
| `holdem/` | Poker evaluator, betting engine, CLI players, match recorder and read-only local server |
| `web/` | Broadcast UI and clearly labeled demo tape |
| `scripts/` | Browser check and deterministic video export |
| `tests/` | Engine, protocol and recording tests |
| `examples/` | Small, authentic recorded model match |

The broadcast server binds only to localhost and exposes an explicit list of routes. It is an operator/spectator screen: it reveals both hands and must not be made accessible to the players. This project uses play-money chip counts and has no wagering or payment features.

## Run and edit a complete pilot

```sh
uv run python -m holdem campaign --claude-model claude-opus-5-5 --codex-model gpt-6.2-astra --out runs/my-pilot
PYTHONPATH=. uv run python scripts/assemble-pilot.py runs/my-pilot
PYTHONPATH=. uv run python scripts/review-pilot.py runs/my-pilot
```

The default campaign registers 10 paired deals for each of three fixed seeds before play. Do not change the frozen game source midway. `scripts/review-pilot.py` reconstructs each decision’s actual cards, pot, price and made hand for editorial checks. It does not judge strategy solely by the opponent’s revealed cards.

`scripts/resolve-episode.py` resolves human-written scene cues to real recorded frames. `scripts/episode-audio.py` trims/fades every generated voice clip through Richard’s existing `vo_tails.py`, builds a fixed-gain soundtrack, and sets scene lengths from audio duration. `scripts/episode-render.mjs` exports either a 1920×1080 episode or a 1080×1920 Short from that manifest. Encoding and audio checks run on `mini`. These scripts do not generate speech themselves, spend credits, or upload to YouTube.

The first episode’s narration, scene manifest, original seed tapes, results, and production notes are saved with [Pilot 002](results/pilot-002/README.md). Generated MP4s and audio stay in the ignored `renders/pilot-002/` directory.
