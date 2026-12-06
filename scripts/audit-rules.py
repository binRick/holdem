"""Independent evaluator cross-check. Run: uv run --with treys scripts/audit-rules.py."""

import random

from treys import Card, Evaluator

from holdem.cards import DECK, evaluate

rng = random.Random(20261206)
reference = Evaluator()
for _index in range(10000):
    cards = rng.sample(DECK, 9)
    board, a, b = cards[:5], cards[5:7], cards[7:9]
    left, right = evaluate(a + board), evaluate(b + board)
    ref_left = reference.evaluate(
        [Card.new(c) for c in board], [Card.new(c) for c in a]
    )
    ref_right = reference.evaluate(
        [Card.new(c) for c in board], [Card.new(c) for c in b]
    )
    assert (left > right) - (left < right) == (ref_right > ref_left) - (
        ref_right < ref_left
    ), cards
print("PASS: 10,000 independently evaluated seven-card matchups agree with Treys.")
