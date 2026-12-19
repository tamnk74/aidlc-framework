---
title: Checks
description: Every check you can run, what it answers, and when to run it.
---

## Kestrel

| Command | Answers | Run it |
|---|---|---|
| `./init.sh` | The baseline: install, `pnpm repo:check`, lint, typecheck, unit tests with coverage | Before every commit |
| `pnpm repo:check [--scans]` | Tier 3 owners, coverage floors, AI-DLC config, framework, specs, knowledge hub; `--scans` adds gitleaks and `pnpm audit` | Before a merge |
| `pnpm test:int` | Integration tests against a disposable k3s cluster in Docker | When the change touches the cluster |
| `pnpm e2e` | playwright-bdd scenarios against k3s and the fake Google API | When the change touches the browser flow |
| `/kestrel-verify` | The Definition of Done on the branch, ending in Ready or Not ready | Before G3, and before asking for the merge |

Tests never touch real clusters, real Google Cloud or your own state files.

## AI-DLC

`S=.claude/skills/aidlc-workflow-status/scripts`

| Command | Answers |
|---|---|
| `python3 $S/aidlc_status.py [--root 003]` | Where is each feature, and what is next? |
| `python3 $S/aidlc_gate.py G2 --root 003` | Is this gate ready to present? |
| `python3 $S/aidlc_trace.py --root 003 [--gaps-only] [--id US-004.2]` | Is every criterion and NFR covered end to end? What cites one ID? |
| `python3 $S/aidlc_doctor.py [--scope framework\|specs\|all]` | Are the framework files and the specs consistent? |
| `python3 $S/aidlc_metrics.py` | How did the cycles go, in numbers? |
| `python3 .claude/skills/aidlc-delivery-metrics/scripts/curate_dashboard.py [--log ~/kestrel.log] --check` | The Curate exit criteria: post-incident reviews, learned rules, instruction file, docs; `--write` saves the dashboard |
| `python3 .claude/skills/aidlc-learn-loop/scripts/rule_eval.py --diff main` | Does this branch break a learned review rule? Active rules fail, proposed ones warn |
| `python3 .claude/skills/aidlc-living-docs/scripts/doc_drift.py --base main` | Do README, docs and this runbook still match the code? |
| `python3 .claude/skills/aidlc-instruction-review/scripts/instruction_check.py` | Does everything `CLAUDE.md` cites still exist? Is its review due? |
| `python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py check` | Is the knowledge hub current? (`build` regenerates it) |

Each skill has its own checker: see [Checkers](/reference/checkers/).

## The framework's own tests

```sh
python3 .claude/skills/aidlc-workflow-status/tests/test_aidlc_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_ideate_scripts.py   # needs PyYAML
python3 .claude/skills/aidlc-workflow-status/tests/test_develop_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_launch_scripts.py
python3 .claude/skills/aidlc-workflow-status/tests/test_curate_scripts.py
python3 .claude/skills/aidlc-knowledge-hub/tests/test_kb_build.py
```
