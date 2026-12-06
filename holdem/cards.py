"""Exact best-five evaluator and spectator-only equity sampling."""

import random
from collections import Counter
from itertools import combinations

RANKS = "23456789TJQKA"
DECK = [r + s for s in "cdhs" for r in RANKS]
NAMES = [
    "High card",
    "One pair",
    "Two pair",
    "Three of a kind",
    "Straight",
    "Flush",
    "Full house",
    "Four of a kind",
    "Straight flush",
]


def five(cards):
    ranks = sorted((RANKS.index(c[0]) + 2 for c in cards), reverse=True)
    counts = Counter(ranks)
    groups = sorted(((n, r) for r, n in counts.items()), reverse=True)
    unique = sorted(counts, reverse=True)
    straight = (
        (5 if unique == [14, 5, 4, 3, 2] else unique[0])
        if len(unique) == 5
        and (unique[0] - unique[-1] == 4 or unique == [14, 5, 4, 3, 2])
        else 0
    )
    flush = len({c[1] for c in cards}) == 1
    if straight and flush:
        return (8, straight)
    if groups[0][0] == 4:
        return (7, groups[0][1], groups[1][1])
    if [g[0] for g in groups] == [3, 2]:
        return (6, groups[0][1], groups[1][1])
    if flush:
        return (5, *ranks)
    if straight:
        return (4, straight)
    if groups[0][0] == 3:
        return (
            3,
            groups[0][1],
            *sorted((r for r in ranks if r != groups[0][1]), reverse=True),
        )
    if groups[0][0] == 2 and groups[1][0] == 2:
        pairs = sorted((groups[0][1], groups[1][1]), reverse=True)
        return (2, *pairs, next(r for r in ranks if r not in pairs))
    if groups[0][0] == 2:
        return (
            1,
            groups[0][1],
            *sorted((r for r in ranks if r != groups[0][1]), reverse=True),
        )
    return (0, *ranks)


def evaluate(cards):
    if (
        len(cards) < 5
        or len(cards) > 7
        or len(set(cards)) != len(cards)
        or any(c not in DECK for c in cards)
    ):
        raise ValueError("Expected 5–7 distinct cards")
    return max(five(c) for c in combinations(cards, 5))


def equity(holes, board, seed=0, samples=240):
    """Both actual hands known; never included in a player's observation."""
    remaining = [c for c in DECK if c not in holes[0] + holes[1] + board]
    missing = 5 - len(board)
    rng = random.Random(seed)
    boards = (
        [()]
        if not missing
        else (
            combinations(remaining, missing)
            if missing == 1
            else (rng.sample(remaining, missing) for _ in range(samples))
        )
    )
    score = total = 0
    for extra in boards:
        full = board + list(extra)
        a, b = (evaluate(h + full) for h in holes)
        score += 1 if a > b else 0.5 if a == b else 0
        total += 1
    return [round(100 * score / total, 1), round(100 * (1 - score / total), 1)]
