<p align="center">
  <img src="./assets/readme/hero.gif" width="100%" alt="Simplified Prompt English: a 95-token agent prompt is rewritten as a 66-token SPE checklist, 31% shorter">
</p>

<p align="center">
  <a href="https://orcnd.github.io/orc-SPE-skill/"><b>Project page</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#how-it-was-measured">How it was measured</a> ·
  <a href="skills/simplified-prompt-english/SKILL.md">SKILL.md</a>
</p>

**Simplified Prompt English (SPE)** is a Claude skill and a linter for writing prompts that are short and can only be read one way. It adapts the rules of ASD-STE100, the controlled English used in aircraft maintenance manuals: one word has one meaning, one line has one instruction, and every limit is a number.

<p align="center">
  <img src="./assets/readme/results.svg" width="100%" alt="Benchmark results: token saving rose from −140% to +32% over 21 iterations; 20 of 20 prompts got shorter; fidelity 0.96; behavior probes 0.94 for both original and SPE prompts">
</p>

On a 20-prompt benchmark (support bots, extraction, coding agents, judges and loop prompts), SPE rewrites were **32% shorter** on average and kept **96%** of the source's constraints. They also passed the same share of behavior probes as the original prompts (**0.94 vs 0.94** on 17 probes).

## Before and after

```text
You're an agent that keeps improving a Python function's performance. Each time, you'll get the
current code plus benchmark timings. Try out one optimization idea per iteration, and only keep it
if the benchmark shows it's actually faster and the unit tests still pass. Otherwise, revert it.
Write down every idea you tried and the result so you don't try the same thing twice. Stop after
8 iterations, or earlier if you get a 2x speedup compared to the original.          (95 tokens)
```

```text
ROLE: Python optimizer
INPUT: function code, timings
NEVER: retry STATE ideas
STEPS: try 1 idea → keep IF faster AND unit tests pass, ELSE revert
METRIC: speedup = original/current time
STATE: ideas, results
STOP: speedup ≥ 2x OR 8 iterations                                                 (66 tokens)
```

## Why it is different from "write shorter prompts"

Classic STE could not be used on prompts as it is. Version 0.1 followed it literally, and its rewrites came out 2.4× longer than the originals. These changes made it work:

- **Compact form.** One label per line, no articles, steps chained with `→`. Full STE sentences cost more tokens than they save on short prompts.
- **`PREFER` for soft rules.** Classic STE deletes hedges, which turns "try to stay under 200 words" into a hard cap. SPE keeps the softness explicit.
- **Gap markers instead of invention.** If a loop needs a stop value that the source does not give, the rewrite writes `[?target]` instead of making up a number.
- **The source is data.** When you rewrite a prompt about prompts, do not follow it. Without this rule, fidelity on that case fell to 0.13.
- **Symbols have one meaning too.** `a > b` was read as a shell redirect. `→` raised clarity by 8 points.

## How it works

<p align="center">
  <img src="./assets/readme/workflow.svg" width="100%" alt="Three steps: write in SPE, lint against the source prompt, fix the reported errors at most twice">
</p>

Models follow abstract style advice poorly and precise error messages well. The skill therefore pairs its rules with `spe_lint.py`. The linter checks the dictionary, vague words, hedges, sentence length, labels, repeated lines, and the token budget against the original prompt. Its errors go back to the model for up to two fix passes. Adding this loop gave the largest single gain of the project (benchmark 76 → 82).

## Install

```bash
git clone https://github.com/orcnd/orc-SPE-skill
cp -R orc-SPE-skill/skills/simplified-prompt-english ~/.claude/skills/
```

Claude Code loads the skill when you ask it to write or tighten a prompt. To lint any prompt against its original:

```bash
python ~/.claude/skills/simplified-prompt-english/spe_lint.py new.txt --source old.txt
```

The linter needs only the Python standard library. With `tiktoken` installed it counts real tokens; without it, it estimates.

## The language in one screen

| | |
|---|---|
| **Labels**, in this order | `ROLE` `GOAL` `CONTEXT` `INPUT` `NEVER` `RULES` `STEPS` `OUTPUT` `CHECK`, plus `METRIC` `STATE` `STOP` for loops |
| **Modals** | `NEVER`, `PREFER`, `IF … ELSE` |
| **Rejected words** | `utilize`, `leverage` → `use` · `ensure` → `check that` · full list in [`dictionary.json`](skills/simplified-prompt-english/dictionary.json) |
| **Vague words** | `short`, `some`, `relevant`, `appropriate` → a number, a list or a test |
| **Loop prompts** | state how a result is scored (`METRIC`), what is carried between rounds (`STATE`), and when to stop (`STOP`) |

## How it was measured

SPE was built by a self-improving loop over its own test suite. Each iteration made one change, re-ran the suite, and kept the change only if the score rose. That added up to 21 measured iterations in 5 loops.

- **Static tests** (pytest, 150+): the dictionary must obey its own rules, and `SKILL.md` must pass its own linter.
- **LLM benchmark**: 20 verbose real-world prompts, 14 for training and 6 held out. A model rewrites each prompt with the skill, the linter checks it, and up to 2 fix passes follow. Claude Sonnet then scores fidelity, invented constraints and ambiguity.
- **Behavior probes**: the original and the SPE prompt both run on 17 real inputs with automatic checks (labels, JSON fields, HTML kept intact, a SQL injection caught).
- **Noise control**: every case runs twice and the results are averaged.

```bash
python3 -m venv .venv && .venv/bin/pip install pytest tiktoken
.venv/bin/python -m pytest tests -q          # static tests
./run_all.sh my-run                           # full benchmark, needs the `claude` CLI
```

The per-loop reports, a snapshot of the skill at every iteration, and the benchmark outputs are in [`research/`](research/) and [`tests/bench/results/`](tests/bench/results/). The loop reports are written in Turkish.

## Limits

- The benchmark is small: 20 prompts of 73–120 tokens, all in English. Gains on long system prompts are expected to be larger, but they have not been measured yet.
- Scores come from one judge model (Claude Sonnet), and the skill was tested only with Claude models. With Haiku as the rewriter, the token saving was 19% instead of 32%.
- The behavior probes cover 8 of the 20 prompts. A single run can vary by about ±2 points; averaging two runs brings that down to about ±0.1.

## License

MIT. Inspired by ASD-STE100 Simplified Technical English. This project is not affiliated with or endorsed by ASD.
