# Pilot 002 results

**Claude won the 60-hand match by 496 chips (24.8 BB). The sample does not establish which model is the stronger poker player.**

| Measure | Result |
|---|---:|
| Planned / completed hands | 60 / 60 |
| Complete paired deals | 30 |
| Claude net | +496 chips / +24.8 BB |
| ChatGPT net | −496 chips / −24.8 BB |
| Claude estimated BB/100 | +41.3 |
| Approximate 95% interval over pair averages | −38.3 to +121.0 BB/100 |
| Accepted model decisions | 342 |
| Invalid replies, tool-use violations, timeouts in this pilot | 0 |

| Fixed seed | Claude net BB | ChatGPT net BB |
|---|---:|---:|
| 271828 | +32.3 | −32.3 |
| 314159 | −7.4 | +7.4 |
| 161803 | −0.1 | +0.1 |

Claude `claude-opus-5-5` versus ChatGPT `gpt-6.2-astra`. Both used `low` effort, a 90-second decision allowance, the same prompt and schema, and fresh sessions for every action. CLI versions: Codex 0.174.0; Claude Code 2.1.337. Registered and played December 5, 2026 (America/New_York), at source commit `efde41c`. Frozen source and prompt hashes are in [plan.json](plan.json). [Protocol](../../docs/PILOT-002.md).

The interval includes zero. It is an approximate descriptive normal interval across 30 pair averages; 60 hands is small for poker, and concurrent model calls are not guaranteed independent. No claim of universal superiority, persistent learning, adversarial OS isolation, or independent third-party sign-off is made.

Preflight cross-check: 10,000 random seven-card comparisons agreed with the independent Treys evaluator. The suite at registration had 35 passing tests. Every completed seed tape was replayed and verified; the combined tape also verifies. All 342 raw CLI calls were retained privately for operator inspection; the Claude envelopes reported `claude-opus-5-5`, and the Codex event stream reported no forbidden tool activity. Private CLI stdout/stderr is not published here.

Pilot 001 was a development run voided after out-of-format prose replies. None of its outcomes count. Pilot 002 restarted from zero with native JSON-schema constraints on both players. All three predeclared seeds and every planned pair completed; no seed was replaced and there was no winner-dependent stopping.

To reproduce the verification with Python 3.11+:

```sh
uv run python -m holdem verify results/pilot-002
uv run python -m holdem verify results/pilot-002/seed-271828
uv run python -m holdem verify results/pilot-002/seed-314159
uv run python -m holdem verify results/pilot-002/seed-161803
uv run python -m holdem serve results/pilot-002
```

`match.json` combines the seed tapes for viewing, preserves each source seed/hand, and records each original tape's SHA-256. The three original seed tapes are byte-for-byte copies of the recordings. Full decks are operator artifacts included after play for verification, never model inputs. Explanations are the models' brief broadcast summaries and can contain mistakes.

## Videos

The finished local assets are a **5:56 narrated episode** and a **37-second captioned vertical Short**. Richard selected thumbnail **B**, retained as [thumbnail.jpg](thumbnail.jpg). The narration, resolved scene manifests, subtitles, description and [production notes](production.md) are included here. Video files stay in `renders/pilot-002/`; they have not been uploaded to YouTube. [Publishing package](publish.json).
