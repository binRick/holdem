"""Players receive only the referee's redacted JSON observation."""

import json
import os
import random
import signal
import subprocess
import tempfile
import time
from pathlib import Path

RULES = """You play heads-up no-limit Texas Hold'em. Maximize expected chip profit.
Each hand resets to 100 big blinds. You receive only your cards and public actions.
Choose a legal action from the supplied legal object. 'raise' amount is the TOTAL
of your contribution ON THIS STREET, not an increment. raise_min may equal
raise_max for a short all-in. Do not use tools, files, network or other information.
Return ONLY JSON: {"action":"fold|check|call|raise","amount":0,"say":"brief broadcast explanation"}.
For a raise, amount must be an integer between raise_min and raise_max. For other
actions amount is 0. 'say' is a concise strategic summary for viewers (max 240
characters); it is not sent to your opponent. Do not provide private chain of thought.
"""


REPLY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "action": {"type": "string", "enum": ["fold", "check", "call", "raise"]},
        "amount": {"type": "integer"},
        "say": {"type": "string", "maxLength": 240},
    },
    "required": ["action", "amount", "say"],
}


class PlayerError(RuntimeError):
    pass


def validate(reply):
    if not isinstance(reply, dict) or set(reply) != {"action", "amount", "say"}:
        raise PlayerError("Expected exactly action, amount, say")
    if (
        reply["action"] not in ("fold", "check", "call", "raise")
        or type(reply["amount"]) is not int
    ):
        raise PlayerError("Invalid action or integer amount")
    if reply["action"] != "raise" and reply["amount"] != 0:
        raise PlayerError("Non-raise amount must be zero")
    if not isinstance(reply["say"], str) or len(reply["say"]) > 240:
        raise PlayerError("Invalid broadcast explanation")
    return reply


def parse_reply(raw):
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError("Duplicate JSON key")
            d[k] = v
        return d

    try:
        return validate(json.loads(text, object_pairs_hook=pairs))
    except (ValueError, TypeError) as e:
        raise PlayerError(f"Invalid JSON: {e}") from e


class DemoPlayer:
    def __init__(self, seed, style):
        self.rng = random.Random(seed)
        self.style = style

    def decide(self, obs):
        start = time.monotonic()
        legal = obs["legal"]
        ranks = sorted(
            ("23456789TJQKA".index(c[0]) + 2 for c in obs["hole_cards"]), reverse=True
        )
        pair = ranks[0] == ranks[1]
        board_ranks = [c[0] for c in obs["board"]]
        hit = any(c[0] in board_ranks for c in obs["hole_cards"])
        strength = 0.7 if pair or hit else 0.45 if ranks[0] >= 12 else 0.25
        aggression = 0.30 if self.style == 0 else 0.45
        roll = self.rng.random()
        action, amount = "check", 0
        say = "I can see another card without putting more chips at risk."
        if legal["raise_min"] is not None and roll < aggression * (strength + 0.45):
            action = "raise"
            amount = max(
                legal["raise_min"],
                min(
                    legal["raise_max"],
                    max(obs["street_bets"]) + max(20, int(obs["pot"] * 0.65)),
                ),
            )
            say = "A measured bet puts pressure on weaker hands and builds the pot when I am ahead."
        elif legal["call"]:
            if legal["call"] > obs["pot"] * strength and roll > strength:
                action = "fold"
                say = "The price is too high for this holding. I will preserve chips for a better spot."
            else:
                action = "call"
                say = "The price leaves room for weaker hands in the opponent's range. I will continue."
        return {
            "action": action,
            "amount": amount,
            "say": say,
        }, time.monotonic() - start


class CLIPlayer:
    def __init__(self, provider, model, effort="low", timeout=90):
        self.provider, self.model, self.effort, self.timeout = (
            provider,
            model,
            effort,
            timeout,
        )

    def decide(self, obs):
        self.last_audit = None
        prompt = RULES + "\nOBSERVATION:\n" + json.dumps(obs)
        # No tape, repo, or match seed in this working directory. Fresh sessions prevent
        # memory of the other half of a duplicate deal. This is not an OS security boundary.
        with tempfile.TemporaryDirectory(prefix="holdem-player-") as folder:
            output = Path(folder) / "answer.txt"
            schema = Path(folder) / "reply.schema.json"
            schema.write_text(json.dumps(REPLY_SCHEMA))
            if self.provider == "codex":
                cmd = [
                    "codex",
                    "exec",
                    "--ignore-user-config",
                    "--ephemeral",
                    "--json",
                    "--output-schema",
                    str(schema),
                    "--skip-git-repo-check",
                    "-s",
                    "read-only",
                    "-m",
                    self.model,
                    "-c",
                    f'model_reasoning_effort="{self.effort}"',
                    "-c",
                    "features.shell_tool=false",
                    "-C",
                    folder,
                    "-o",
                    str(output),
                    "-",
                ]
            else:
                cmd = [
                    "claude",
                    "-p",
                    "--safe-mode",
                    "--model",
                    self.model,
                    "--effort",
                    self.effort,
                    "--tools",
                    "",
                    "--strict-mcp-config",
                    "--mcp-config",
                    '{"mcpServers":{}}',
                    "--setting-sources",
                    "",
                    "--disable-slash-commands",
                    "--no-session-persistence",
                    "--json-schema",
                    json.dumps(REPLY_SCHEMA),
                    "--output-format",
                    "json",
                ]
            start = time.monotonic()
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=folder,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    start_new_session=True,
                )
                try:
                    stdout, stderr = proc.communicate(prompt, timeout=self.timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.communicate()
                    raise PlayerError(
                        f"{self.provider} exceeded {self.timeout}s; match paused"
                    ) from None
            except OSError as e:
                raise PlayerError(f"Cannot start {self.provider}: {e}") from e
            elapsed = time.monotonic() - start
            self.last_audit = {
                "provider": self.provider,
                "model": self.model,
                "stdout": stdout,
                "stderr": stderr,
                "seconds": elapsed,
                "exit_code": proc.returncode,
            }
            if self.provider == "codex":
                for line in stdout.splitlines():
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    kind = event.get("item", {}).get("type")
                    if kind in {
                        "command_execution",
                        "mcp_tool_call",
                        "web_search",
                        "file_change",
                        "image_view",
                        "collab_tool_call",
                    }:
                        raise PlayerError(
                            f"Tool use is forbidden in this match: {kind}"
                        )
            if proc.returncode:
                raise PlayerError(
                    f"{self.provider} exited {proc.returncode}: {stderr[-800:]}"
                )
            raw = (
                output.read_text()
                if self.provider == "codex" and output.exists()
                else stdout
            )
            if self.provider == "claude":
                try:
                    envelope = json.loads(raw)
                    if envelope.get("is_error"):
                        raise PlayerError(
                            f"Claude structured response failed: {envelope.get('result')}"
                        )
                    if "structured_output" not in envelope:
                        raise PlayerError(
                            "Claude returned no validated structured output"
                        )
                    raw = json.dumps(envelope["structured_output"])
                except (ValueError, TypeError) as e:
                    raise PlayerError(f"Invalid Claude response envelope: {e}") from e
            return parse_reply(raw), elapsed
