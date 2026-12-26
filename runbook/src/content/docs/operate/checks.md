---
title: Checks
description: Every check you can run, what it answers, and when to run it.
---

## Your project

The commands your project runs are the ones in `[commands]` in `aidlc/config.toml` (build, test, lint, typecheck,
coverage, and e2e where you have them). Read them with `aidlc_config.py show`. `/aidlc-adopt` fills them in.

| Command | Answers | Run it |
|---|---|---|
| `[commands]` build, lint, typecheck, test, coverage | Does the project still build and pass its own checks? | Before every commit |
| `[commands]` e2e and any integration command | Does the change work across components? | When the change touches them |
| `/aidlc-develop-check NNN T-nnn` | Every Phase 3 checker, then the G3 pack | Before G3 |
| `/aidlc-launch-check NNN` | The Launch exit criteria | Before closing Launch |

Tests should never touch real production systems or a person's own state files.

## AI-DLC

`S=.claude/skills/aidlc-workflow-status/scripts`

| Command | Answers |
|---|---|
| `python3 $S/aidlc_status.py [--root 003] [--worktrees]` | Where is each feature, and what is next? `--worktrees` adds the features in your other git worktrees |
| `python3 $S/aidlc_gate.py G2 --root 003` | Is this gate ready to present? |
| `python3 $S/aidlc_gate.py all --root 003` | Which gates up to G4 are still open, and what needs attention in each? |
| `python3 $S/aidlc_gate.py merge [--base origin/main] [--strict]` | What do the features this branch touches still lack? It informs. In [strict mode](/aidlc-framework/gates/#strict-mode) it exits 1 when product code lacks a gate; `--strict` exits 1 when anything is missing |
| `python3 $S/aidlc_config.py strict` | Is strict mode on, and where was it set? |
| `python3 $S/aidlc_config.py next` | Which feature, ADR and port numbers are free in every worktree and branch? Run `git fetch` first |
| `python3 $S/aidlc_trace.py --root 003 [--gaps-only] [--id US-004.2]` | Is every criterion and NFR covered end to end? What cites one ID? |
| `python3 $S/aidlc_doctor.py [--scope framework\|specs\|all]` | Are the framework files and the specs consistent? |
| `python3 $S/aidlc_metrics.py` | How did the cycles go, in numbers? |
| `python3 .claude/skills/aidlc-delivery-metrics/scripts/curate_dashboard.py [--log ~/app.log] --check` | The Curate exit criteria: post-incident reviews, learned rules, instruction file, docs; `--write` saves the dashboard |
| `python3 .claude/skills/aidlc-learn-loop/scripts/rule_eval.py --diff main` | Does this branch break a learned review rule? Active rules fail, proposed ones warn |
| `python3 .claude/skills/aidlc-living-docs/scripts/doc_drift.py --base main` | Do README and the docs still match the code? (configure `[docs]` first) |
| `python3 .claude/skills/aidlc-instruction-review/scripts/instruction_check.py` | Does everything `CLAUDE.md` cites still exist? Is its review due? |
| `python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py check` | Is the knowledge hub current? (`build` regenerates it) |

Each skill has its own checker: see [Checkers](/aidlc-framework/reference/checkers/).

## The framework's own tests

```sh
python3 .claude/skills/aidlc-workflow-status/tests/test_aidlc_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_ideate_scripts.py   # needs PyYAML
python3 .claude/skills/aidlc-workflow-status/tests/test_develop_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_launch_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_curate_scripts.py
python3 .claude/skills/aidlc-knowledge-hub/tests/test_kb_build.py
```
