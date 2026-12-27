---
title: Maintain the framework
description: Adding or changing a skill or command, and keeping the runbook, hub and checks in step.
---

## Add or change a skill

1. The skill lives in `.claude/skills/<name>/SKILL.md`, with `name:` equal to the folder and a `description:`
   that says what it does and when it triggers. A checker goes in `scripts/`, templates in `references/`.
2. Name it in `references/skill-map.md` and in `framework.md` (section 2 for its phase, section 6 for its role).
3. If it has a checker, add tests next to the others in `.claude/skills/aidlc-workflow-status/tests/`, and
   wire it into the gate it is evidence for in `aidlc_gate.py`.
4. Run `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_doctor.py --scope framework` and the project's checks.
5. List it in `docs/aidlc/COMMANDS.md`.
6. In the framework repository, framework files live under `framework/` and the installed copies under
   `.claude/`; edit the source and run `install.py upgrade --local` in each project.

## Add a command

A command is `.claude/commands/aidlc-<name>.md` with a `description:` that starts with its phase
("AI-DLC Phase 2 Ideate. ...") and an `argument-hint:`. It runs one step as its role, and stops. The doctor
checks that every skill and script it names exists.

## Change the theory, the policy or a rule

They live beside the rulebook, in `.claude/skills/aidlc-workflow-status/references/`: `theory.md`, `policy.md` and `rules.md`. The pages in
this runbook are made from them, so edit the source.

- A rule's wording is in `framework.md`, section 7. `rules.md` quotes it, and the doctor fails when the two differ.
- Section 13 of `policy.md` lists the same decisions as `templates/policy.md`, which new projects get as `docs/aidlc/policy.md`.
- When a script starts or stops holding a rule, correct "How it is held". A page that promises more than the scripts do is worse than none.

## Keep this runbook current

The reference pages and every command, skill, gate and lane table here are generated from the framework files
by `runbook/scripts/sync.mjs` on each `pnpm dev` and `pnpm build`. Only the procedures are written by hand:
when a phase's steps change, update its page in `runbook/src/content/docs/phases/`.

```sh
cd runbook
pnpm install     # once
pnpm dev         # http://127.0.0.1:4321
pnpm build       # static site in runbook/dist, with search
```

## Grow it from what went wrong

Curate feeds the framework itself:

- learned review rules (`LR-n`, with `evals/`) in `.claude/skills/aidlc-code-review/references/learned-rules.md`;
- skills made with `/aidlc-skillify`, which carry a `Learned from:` line and `evals/`;
- lines in the instruction file from `/aidlc-instructions review`, recorded in `docs/aidlc/instruction-reviews.md`.

Re-run `rule_eval.py` and `learn_metrics.py` after any change to them.

## Measure it

`/aidlc-audit` reports tokens, cost and time per skill run, against the limits in `aidlc/config.toml` `[audit]`,
and turns findings into owned actions.
