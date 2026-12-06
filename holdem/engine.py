"""Heads-up cash rules. Integer chips; each hand starts at 100 big blinds."""

from .cards import DECK, NAMES, evaluate


class Hand:
    def __init__(self, deck, button=0, stack=2000, small=10, big=20):
        if len(deck) != 52 or set(deck) != set(DECK):
            raise ValueError("A complete, unique deck is required")
        if not 0 < small < big <= stack or button not in (0, 1):
            raise ValueError("Invalid blinds, stack or button")
        self.deck = list(deck)
        # Deal first to the big blind (left of button); burn before each community street.
        self.holes = [[], []]
        for _ in range(2):
            for p in (1 - button, button):
                self.holes[p].append(self.deck.pop())
        self.stacks = [stack, stack]
        self.initial = stack
        self.big = big
        self.button = button
        self.board = []
        self.street = "preflop"
        self.bets = [0, 0]
        self.total = [0, 0]
        self.to_act = button
        self.pending = {0, 1}
        self.last_raise = big
        self.acted = set()
        self.history = []
        self.transitions = []
        self.done = False
        self.winner = None
        self.result = ""
        self._pay(button, small)
        self._pay(1 - button, big)

    @property
    def pot(self):
        return sum(self.total)

    def _pay(self, p, amount):
        self.stacks[p] -= amount
        self.bets[p] += amount
        self.total[p] += amount

    def legal(self):
        if self.done:
            return {}
        p, o = self.to_act, 1 - self.to_act
        call = min(max(self.bets) - self.bets[p], self.stacks[p])
        cap = min(self.bets[p] + self.stacks[p], self.bets[o] + self.stacks[o])
        minimum = max(self.bets) + self.last_raise
        can_raise = p not in self.acted and cap > max(self.bets) and self.stacks[o] > 0
        return {
            "fold": call > 0,
            "check": call == 0,
            "call": call,
            "raise_min": min(minimum, cap) if can_raise else None,
            "raise_max": cap if can_raise else None,
        }

    def observe(self, p):
        assert p == self.to_act and not self.done
        # Deliberately no seed, deck, opponent cards, spectator equity or explanations.
        return {
            "seat": p,
            "button": self.button,
            "hole_cards": self.holes[p][:],
            "board": self.board[:],
            "street": self.street,
            "stacks": self.stacks[:],
            "street_bets": self.bets[:],
            "pot": self.pot,
            "big_blind": self.big,
            "legal": self.legal(),
            "history": [dict(e) for e in self.history],
        }

    def act(self, action, amount=None):
        if self.done:
            raise ValueError("Hand is over")
        p, o, legal = self.to_act, 1 - self.to_act, self.legal()
        if action not in ("fold", "check", "call", "raise"):
            raise ValueError("Unknown action")
        if action in ("fold", "check") and not legal[action]:
            raise ValueError("Illegal action")
        if action == "call" and not legal["call"]:
            raise ValueError("Nothing to call")
        if action == "raise" and (
            type(amount) is not int
            or legal["raise_min"] is None
            or not legal["raise_min"] <= amount <= legal["raise_max"]
        ):
            raise ValueError("Raise must be a legal integer street total")
        self.transitions = []
        old_max = max(self.bets)
        paid = 0
        if action == "call":
            paid = legal["call"]
        if action == "raise":
            paid = amount - self.bets[p]
        if paid:
            self._pay(p, paid)
        self.history.append(
            {
                "seat": p,
                "street": self.street,
                "action": action,
                "amount": paid,
                "to": self.bets[p],
            }
        )
        self.acted.add(p)
        self.pending.discard(p)
        if action == "fold":
            self._finish(o, "Won uncontested")
            return
        if action == "raise":
            increment = amount - old_max
            if increment >= self.last_raise:
                self.last_raise = increment
                self.acted = {p}
            self.pending = {o}
        if self.pending and self.stacks[o] > 0:
            self.to_act = o
            return
        if 0 in self.stacks:
            self.transitions.append(self.snapshot())
        self._advance()

    def _advance(self):
        if self.street == "river":
            self._showdown()
            return
        self.deck.pop()  # burn
        n = 3 if self.street == "preflop" else 1
        self.board.extend(self.deck.pop() for _ in range(n))
        self.street = {"preflop": "flop", "flop": "turn", "turn": "river"}[self.street]
        self.bets = [0, 0]
        self.last_raise = self.big
        self.acted = set()
        self.pending = {0, 1}
        self.to_act = 1 - self.button
        if 0 in self.stacks:
            self.transitions.append(self.snapshot())
            self._advance()

    def _showdown(self):
        a, b = (evaluate(h + self.board) for h in self.holes)
        winner = 0 if a > b else 1 if b > a else None
        rank = max(a, b)
        self._finish(
            winner,
            f"Split pot · {NAMES[rank[0]]}" if winner is None else NAMES[rank[0]],
        )

    def _finish(self, winner, result):
        self.done, self.winner, self.result = True, winner, result
        if winner is None:
            self.stacks[0] += self.pot // 2
            self.stacks[1] += self.pot // 2
            self.stacks[1 - self.button] += self.pot % 2
        else:
            self.stacks[winner] += self.pot
        assert sum(self.stacks) == 2 * self.initial

    def snapshot(self):
        return {
            "holes": self.holes,
            "board": self.board[:],
            "stacks": self.stacks[:],
            "bets": self.bets[:],
            "pot": self.pot,
            "street": self.street,
            "button": self.button,
            "actor": None
            if self.done or self.stacks[self.to_act] == 0
            else self.to_act,
            "done": self.done,
            "winner": self.winner,
            "result": self.result,
            "net": [s - self.initial for s in self.stacks] if self.done else [0, 0],
        }
