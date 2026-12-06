# Pilot 002: protocol registered before play

Competitors: Claude `claude-opus-5-5` versus ChatGPT `gpt-6.2-astra`, both at `low` effort, 90 seconds per decision. Same private observation schema and player prompt. Fresh sessions for every decision. No persistent cross-hand adaptation.

The fixed schedule is 10 paired deals for each seed, in this order: **271828, 314159, 161803**. That is 30 pairs and 60 hands. Each independent seed lane may run concurrently; no player sees another lane's information. Finish all planned pairs regardless of the lead. No replacement seeds, cherry-picked hands in the final score, or winner-dependent stopping. Highlights may be selected for the video; the result includes every completed pair.

Each hand starts at 100 BB, blinds 10/20, no rake. Each deck plays twice with models swapping positions and holdings. Results are chip profit, matched-pair BB/100, and an approximate 95% interval using pair averages (30 independent blocks, not 60 independent hands). Report the result as this pilot's outcome, not proof of universal superiority. Models may be stochastic, and the sample remains small for poker.

Invalid decisions, timeouts and outages pause the affected lane. Recovery preserves every accepted decision and frozen source hash. Any change to the engine, evaluator, player prompt/runner or recorder invalidates resume. An actual rule bug discovered mid-pilot requires disclosure and a newly registered experiment, not silently continuing under different rules.

Enforcement: both players receive only their own cards and public actions. Claude tools/MCP/customizations are disabled. Codex uses an empty working directory, ignores user config, disables its shell tool, and emits JSON events; any reported tool execution pauses the match. Raw CLI outputs are saved privately for operator audit. This is a controlled cooperative model test, **not** an adversarial OS-isolated contest. No claim of a third-party audit or cheating-proof isolation is made.

Preflight: 35 tests, including 600 randomized legal hands, all-in reopening, chip conservation, private observations, paired-deal mapping, checkpoint recovery and multi-seed aggregation. Independently compared 10,000 seeded seven-card matchups with the Treys evaluator: every outcome agreed. Exact source hashes, player prompt hash, registration timestamp and Git commit are saved in `runs/pilot-002/plan.json` before play. Those frozen artifacts will accompany the results.

Pilot 001 was voided as a development run after Claude emitted prose outside strict JSON. No outcome from it counts here. Pilot 002 uses the same predeclared seeds, with native JSON-schema constraints on both CLIs; Claude’s validated structured_output is used, and Codex validates its final response against the same schema. A fresh 60-hand schedule starts from zero.
