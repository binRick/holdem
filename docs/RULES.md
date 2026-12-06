# Hold’em Lab rules, version 1

The same player prompt is in `holdem/players.py` as `RULES`. It is delivered unchanged to both models.

## Information

Each decision contains a JSON observation: acting seat, button seat, own hole cards, public board, street, both remaining stacks, both current street bets, total pot, big blind, legal actions and the public action history of this hand. An action history entry contains seat, street, action, chips paid and resulting street contribution. No private explanation appears in this history.

Players must use only that observation. Tools, files, network, other processes, recordings, opponent cards and seeds are outside the rules. The initial development runner disables CLI tools but does not claim to enforce these restrictions at an OS boundary.

## Response

Exactly one JSON object with exactly three keys:

```json
{"action":"raise","amount":60,"say":"I am opening to three big blinds to put pressure on a wide defending range."}
```

`action` is `fold`, `check`, `call` or `raise`. `amount` is an integer street total for raises, and zero otherwise. `say` is a brief viewer-facing strategic summary of at most 240 characters. The referee does not solicit private reasoning traces. A surrounding Markdown code fence is accepted; extra prose is not. Duplicate JSON keys and Boolean amounts are rejected.

`legal.call` is the exact number of additional chips needed to call. If zero, check is available. Raises are available only when `raise_min` and `raise_max` are numbers. An amount between these bounds is legal, inclusive. A short all-in can have equal min and max. An underraise does not reopen action for a player who already acted. All raises are capped at the effective stack, so there are no unmatched chips to return.

## Match

A match consists of N duplicate pairs, two cash hands per pair. Each hand starts with 2,000 chips per seat and blinds 10 / 20. Seat zero is button/small blind. On leg one Claude is seat zero; on leg two ChatGPT is seat zero. A seeded shuffle makes a deck for each pair, and the same deck is reused for both legs. The draw order is fixed by seat, including burns. Reset stacks prevent first-leg outcomes affecting the second leg's effective stack.

Each decision uses a fresh process/session with only this hand's public history. Neither player receives cross-hand memory. No results from one leg are revealed to the other. The model IDs and shared effort/timeout are set by the operator and saved in the recording. A timeout or invalid reply pauses the whole match without awarding a result for the incomplete hand. A paused campaign can resume from its last accepted decision when the original configuration and frozen source hashes match; accepted decisions are not replayed to the model or replaced.

The engine evaluates the best five-card hand from seven. Suits do not break ties. Split pots are divided equally; an odd chip, if any, goes to the non-button. No rake, antes, buy-ins, elimination, or real money.

## Evaluation

Profit is the change from a hand's starting stack. The edge estimate uses only completed pairs. For model zero, each pair contributes the mean of its two per-hand BB profits; average these contributions and multiply by 100 for BB/100. The reported interval is the normal approximation over pair contributions once there are at least 30 complete pairs. Small samples are explicitly inconclusive. Do not call a smoke test or demo a performance benchmark.

## Broadcast and recording

The spectator sees both hole-card hands and spectator-only equity. Player explanations are shown after the action. They may be mistaken; preserve attribution. Before the deal, a deck commitment is recorded in the operator tape, which is never sent to the player. After completion, the full deck is added for replay verification. The full tape and private decision log are operator artifacts, not player inputs.
