import pytest

from holdem.cards import equity, evaluate


@pytest.mark.parametrize(
    "cards,expected",
    [
        ("As Ks Qs Js Ts 2d 3c", (8, 14)),
        ("As 2s 3s 4s 5s 9d Tc", (8, 5)),
        ("Ah Ac Ad As Kc 2s 3s", (7, 14, 13)),
        ("Kh Kc Kd Qh Qs Qd 2c", (6, 13, 12)),
        ("Ah Jh 9h 5h 2h Ks Kd", (5, 14, 11, 9, 5, 2)),
        ("As 2c 3d 4h 5s Kd Qs", (4, 5)),
        ("As Ad Ac Kd Qd 2s 3s", (3, 14, 13, 12)),
        ("As Ad Ks Kc Qd Qs 2s", (2, 14, 13, 12)),
        ("As Ad Kc Qc Jd 2s 3s", (1, 14, 13, 12, 11)),
        ("As Kd Qc Js 9h 5d 3s", (0, 14, 13, 12, 11, 9)),
    ],
)
def test_rank(cards, expected):
    assert evaluate(cards.split()) == expected


def test_board_plays():
    assert evaluate("2s 3s As Kd Qc Jh Tc".split()) == evaluate(
        "4s 5s As Kd Qc Jh Tc".split()
    )


def test_equity_tie_and_lock():
    assert equity([["2s", "3s"], ["4d", "5d"]], "As Kd Qc Jh Tc".split()) == [50, 50]
    assert equity([["As", "Ad"], ["Ks", "Kd"]], "Ac Ah 2c 3c".split()) == [100, 0]


def test_invalid():
    with pytest.raises(ValueError):
        evaluate(["As"] * 5)
