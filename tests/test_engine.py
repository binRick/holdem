import random

import pytest

from holdem.cards import DECK
from holdem.engine import Hand


def hand(seed=42):
    deck = DECK[:]
    random.Random(seed).shuffle(deck)
    return Hand(deck)


def test_blinds_and_action_order():
    h = hand()
    assert h.stacks == [1990, 1980]
    deck = DECK[:]
    random.Random(42).shuffle(deck)
    assert h.holes[1][0] == deck[-1] and h.holes[0][0] == deck[-2]
    assert h.to_act == 0
    assert h.legal() == {
        "fold": True,
        "check": False,
        "call": 10,
        "raise_min": 40,
        "raise_max": 2000,
    }
    h.act("call")
    assert h.street == "preflop" and h.to_act == 1
    h.act("check")
    assert h.street == "flop" and h.to_act == 1
    assert len(h.board) == 3
    assert h.bets == [0, 0] and h.pot == 40


def test_full_raise_reopens():
    h = hand()
    h.act("raise", 60)
    assert h.legal()["raise_min"] == 100
    h.act("raise", 150)
    assert h.legal()["raise_min"] == 240
    h.act("call")
    assert h.street == "flop" and h.pot == 300


def test_short_allin_does_not_reopen():
    h = hand()
    h.act("raise", 1500)
    h.act("raise", 2000)  # 500 increment, less than last full raise of 1480
    assert h.legal()["raise_min"] is None
    assert h.legal()["call"] == 500
    h.act("call")
    assert h.done and len(h.board) == 5 and sum(h.stacks) == 4000


def test_fold():
    h = hand()
    h.act("fold")
    assert h.done and h.winner == 1 and h.stacks == [1990, 2010]
    with pytest.raises(ValueError):
        h.act("call")


def test_all_in_and_call_runout():
    h = hand()
    h.act("raise", 2000)
    assert h.snapshot()["actor"] == 1  # The covering player must still respond.
    h.act("call")
    assert h.done and h.pot == 4000 and len(h.board) == 5
    assert sum(h.stacks) == 4000


def test_checkdown_and_split():
    # Arrange both hands and five board cards to play the board.
    h = hand()
    h.holes = [["2c", "3c"], ["4c", "5c"]]
    h.act("call")
    h.act("check")
    h.board = ["As", "Ks", "Qs"]
    h.act("check")
    h.act("check")
    h.board = ["As", "Ks", "Qs", "Js"]
    h.act("check")
    h.act("check")
    h.board = ["As", "Ks", "Qs", "Js", "Ts"]
    h.act("check")
    h.act("check")
    assert h.done and h.winner is None and h.stacks == [2000, 2000]


def test_reject_without_mutation():
    h = hand()
    original = h.snapshot()
    for action, amount in [
        ("check", None),
        ("raise", 39),
        ("raise", 2001),
        ("raise", True),
        ("raise", 40.0),
        ("dance", 0),
    ]:
        with pytest.raises(ValueError):
            h.act(action, amount)
        assert h.snapshot() == original


def test_observation_is_private():
    h = hand()
    obs = h.observe(0)
    assert obs["hole_cards"] == h.holes[0]
    assert not {"holes", "deck", "seed", "equity", "say"} & obs.keys()
    assert all(c not in str(obs) for c in h.holes[1])
    obs["hole_cards"].clear()
    assert len(h.holes[0]) == 2


def test_randomized_legal_hands_conserve_chips():
    rng = random.Random(94)
    for seed in range(600):
        h = hand(seed)
        for _turn in range(500):
            legal = h.legal()
            actions = ["call"] if legal["call"] else ["check"]
            if legal["fold"]:
                actions += ["fold"]
            if legal["raise_min"] is not None:
                actions += ["raise"] * 2
            a = rng.choice(actions)
            amount = (
                rng.randint(legal["raise_min"], legal["raise_max"])
                if a == "raise"
                else None
            )
            h.act(a, amount)
            assert all(s >= 0 for s in h.stacks)
            if h.done:
                assert sum(h.stacks) == 4000
                break
            assert sum(h.stacks) + h.pot == 4000
        else:
            pytest.fail("Betting failed to terminate")
