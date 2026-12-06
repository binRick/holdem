import json

import pytest

from holdem.match import run, score, verify
from holdem.players import DemoPlayer, PlayerError, parse_reply


def test_duplicate_deal_and_verification(tmp_path):
    path = tmp_path / "match"
    tape = run(
        [DemoPlayer(1, 0), DemoPlayer(2, 1)],
        ["A", "B"],
        ["demo", "demo"],
        1,
        88,
        path,
        True,
    )
    a, b = tape["hands"]
    assert a["deck"] == b["deck"]
    assert a["mapping"] == [0, 1] and b["mapping"] == [1, 0]
    assert a["frames"][0]["holes"] == b["frames"][0]["holes"]
    assert tape["score"]["pairs"] == 1
    assert verify(path / "match.json") == 2
    tape["hands"][0]["frames"][-1]["pot"] += 1
    (path / "match.json").write_text(json.dumps(tape))
    with pytest.raises(ValueError, match="Snapshot"):
        verify(path / "match.json")


def test_player_failure_pauses_without_fake_fold(tmp_path):
    class Broken:
        def decide(self, obs):
            raise PlayerError("offline")

    path = tmp_path / "match"
    with pytest.raises(PlayerError):
        run([Broken(), Broken()], ["A", "B"], ["x", "y"], 1, 1, path)
    tape = json.loads((path / "match.json").read_text())
    assert tape["status"] == "paused"
    assert not tape["hands"][0]["complete"]
    assert tape["score"]["pairs"] == 0 and tape["score"]["profit"] == [0, 0]


def test_partial_pair_excluded_from_edge():
    result = score([{"pair": 1, "complete": True, "profit": [200, -200]}])
    assert result["pairs"] == 0 and result["bb100"] == 0 and result["interval"] is None


def test_pair_interval():
    hands = [
        {"pair": i, "complete": True, "profit": [20, -20]}
        for i in range(30)
        for _ in range(2)
    ]
    assert score(hands)["interval"] == [100, 100]


@pytest.mark.parametrize(
    "raw",
    [
        "{}",
        "[]",
        '{"action":"call","amount":true,"say":"x"}',
        '{"action":"call","amount":1,"say":"x"}',
        '{"action":"call","action":"fold","amount":0,"say":"x"}',
    ],
)
def test_protocol_rejects(raw):
    with pytest.raises(PlayerError):
        parse_reply(raw)


def test_fenced_reply():
    assert (
        parse_reply('```json\n{"action":"check","amount":0,"say":"A free card."}\n```')[
            "action"
        ]
        == "check"
    )


def test_allin_broadcast_reveals_each_street(tmp_path):
    class AllIn:
        def decide(self, obs):
            amount = obs["legal"]["raise_max"]
            return {
                "action": "raise" if amount else "call",
                "amount": amount or 0,
                "say": "All in.",
            }, 0

    path = tmp_path / "allin"
    tape = run([AllIn(), AllIn()], ["A", "B"], ["x", "y"], 1, 3, path)
    frames = tape["hands"][0]["frames"]
    runout = [f for f in frames if f["actor"] is None and not f["done"]]
    assert [len(f["board"]) for f in runout] == [0, 3, 4, 5]
    assert frames[-1]["done"] and len(frames[-1]["board"]) == 5
    assert verify(path / "match.json") == 2


def test_resume_preserves_accepted_decisions(tmp_path):
    from holdem.match import fingerprint

    class InterruptAfterOne:
        def __init__(self):
            self.calls = 0

        def decide(self, obs):
            self.calls += 1
            if self.calls == 2:
                raise PlayerError("temporary outage")
            return {
                "action": "call" if obs["legal"]["call"] else "check",
                "amount": 0,
                "say": "Continue.",
            }, 0

    path = tmp_path / "recoverable"
    player = InterruptAfterOne()
    with pytest.raises(PlayerError):
        run([player, player], ["A", "B"], ["x", "y"], 1, 33, path)
    partial = json.loads((path / "match.json").read_text())
    saved = partial["hands"][0]["events"][0]

    class CheckDown:
        def decide(self, obs):
            return {
                "action": "call" if obs["legal"]["call"] else "check",
                "amount": 0,
                "say": "Continue.",
            }, 0

    tape = run(
        [CheckDown(), CheckDown()], ["A", "B"], ["x", "y"], 1, 33, path, resume=True
    )
    assert tape["hands"][0]["events"][0] == saved
    assert tape["status"] == "complete"
    assert len(tape["interruptions"]) == 1
    assert tape["source"] == fingerprint()
    assert verify(path / "match.json") == 2
    with pytest.raises(ValueError, match="configuration"):
        run(
            [CheckDown(), CheckDown()], ["A", "B"], ["x", "y"], 1, 34, path, resume=True
        )


def test_aggregate_seeds_never_pairs_unrelated_legs(tmp_path):
    from holdem.campaign import aggregate
    from holdem.match import save

    save(
        tmp_path / "plan.json",
        {"seeds": [1, 2], "pairs_per_seed": 1, "models": ["a", "b"]},
    )
    for seed in (1, 2):
        save(
            tmp_path / f"seed-{seed}" / "match.json",
            {
                "status": "paused",
                "score": {},
                "hands": [{"pair": 1, "complete": True, "profit": [20, -20]}],
            },
        )
    result = aggregate(tmp_path)
    assert result["score"]["pairs"] == 0
    assert result["completed_hands"] == 2
