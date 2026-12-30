---
title: Adopt a project
description: What /aidlc-adopt asks you, where each answer is written, and what adoption.md records.
---

The framework is the same in every project. What makes it yours is a handful of facts only you have. Run
`/aidlc-adopt` right after installing, or any time a checker skips because something is not configured. It never
edits the framework's rules, gates or scripts.

`/aidlc-adopt scan` prints the table and stops. Otherwise it scans, then fills in each open item with you.

## The items

Each item is `todo` (the framework cannot work properly without it), `check` (the installer generated it:
confirm it), `optional` (it switches on a checker) or `done` (named in `docs/aidlc/adoption.md`).

| Item | Where the answer goes |
|---|---|
| Commands: build, test, lint, coverage, e2e, and `baseline`, the one check every change must pass (G4 runs it) | `[commands]` in `aidlc/config.toml`; delete the key for what you do not have |
| What a release is here: a merge, a pipeline, a store build | `[[environments]]`; `ai_may_deploy` stays `false` (R9) |
| Who approves each gate | `[people]`; names are hints, an approval is recorded only when that person says it (R4) |
| Solo or team: team turns strict mode on and reads G3 from the pull request | `[project] mode`, `solo` by default; land `team` on the default branch |
| Where G3 reads the human approval | `[review] source`: `pull_request` for a team on GitHub, `record` when one person works alone or the host is not GitHub |
| Strict mode: may a gate be approved in advance, and may a change merge without one? | `[gates] strict`, off by default; land it on the default branch. See [strict mode](/aidlc-framework/gates/#strict-mode) |
| What the project decides about its use of AI: policy owner, approved agents and services, data, exceptions, who hears about an incident | `docs/aidlc/policy.md`; each line has a default. See [what each project decides](/aidlc-framework/framework/policy/#13-what-each-project-decides) |
| What the product must never do and always do | the Forbidden and Mandated sections of the instruction file; never invented, you say them. An empty section stays `todo` |
| The paths a person must line-review | `docs/aidlc/risk-tiers.md`; Tier 3 means a threat model at G2 and a line-by-line review at G3, and the mutation gate. Not TypeScript with Vitest: also set `[develop] mutation_command` |
| Optional checkers | `[smoke]` (checks for the release smoke test), `[docs]` (a usage file and route files for the docs-drift check), `[logs]` (field names for the log scan) |

Claude first reads `README.md`, the build file, the CI workflow and the instruction file, so it asks only for
what it cannot read. It shows you the diff of each file and waits for your approval before the next item. Optional
checkers are offered, never pushed: one that is not configured prints `skipped: <why>`, never a silent pass.

## What it records

Only for items you approved, it writes `docs/aidlc/adoption.md`: the date, the owner, and one line per item with
its name in backticks. Claude does not write your approval for you (R4). Then it runs `aidlc_config.py validate`
and the scan again, and reports what is left.

## Rules

- Never remove a rule, a gate or a check to make adoption easier.
- Numbers in `aidlc/config.toml` may be tightened, never relaxed to let a change through (R8).
- Editing an installed framework file is allowed, but prefer config: `upgrade` keeps your edit and writes the new
  upstream version beside it as `<file>.new`.

When adoption is done, start a feature with `/aidlc-new <intent>`; see [Run your first feature](/aidlc-framework/start/first-feature/).
