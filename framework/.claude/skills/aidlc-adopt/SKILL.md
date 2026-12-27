---
name: aidlc-adopt
description: Any-phase skill for a project that has just installed the AI-DLC framework. The installer detects the stack and commands and writes a first risk-tier table; the rest is the owner's to say. This skill scans for what is still open (commands, what a release is here, who approves each gate, the safety rules, the paths a person must line-review, the optional checkers) and fills each in with the owner. Use right after installing the framework, when a checker skips because something is not configured, or when the user says adopt, set up, tailor or customize AI-DLC for this project.
---

# AI-DLC adopt: tell the framework about this project

The framework is the same in every project. What makes it this project's is a handful of facts only the owner has. Adoption is writing them down, once, in the places the checkers read. It does not edit the framework's rules, gates or scripts.

## 1. Scan

```bash
python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py
```

Each item is `todo` (the framework cannot work properly without it), `check` (the installer generated it: confirm it), `optional` (it switches on a checker) or `done` (named in `docs/aidlc/adoption.md`).

## 2. Fill in, one item at a time

Read `README.md`, the build file, the CI workflow and the instruction file first, then ask the owner for what is open:

- **commands**: build, test, lint, coverage, e2e in `aidlc/config.toml` `[commands]`, and `baseline`, the one check every change must pass (gate G4 fails without it). Delete the key for what the project does not have.
- **environment**: `[[environments]]`: what a release is here (a merge, a pipeline, a store build). `ai_may_deploy` stays `false` (R9).
- **people**: `[people]`: who approves each gate. Names are hints; an approval is recorded only when that person says it (R4).
- **review**: `[review] source`, where G3 reads the human approval. `pull_request` for a team on GitHub: someone who did not write the change approves it there (needs `gh`, signed in). `record` for one person or another host: the signed review record. Land it on the default branch: G3 takes the stricter of the two.
- **strict mode**: `[gates] strict`, off by default. Off: a gate may be approved in advance ("do it all, don't ask me") and a change may merge without one; both are reported. On: neither. Ask which they want. Land it on the default branch: the strictest of the two counts. To stop a merge on GitHub, a person also makes the AI-DLC check required in branch protection.
- **policy**: `docs/aidlc/policy.md`: what the project decides about its use of AI (policy owner, approved agents and services, data, agents in the pipeline, who accepts an exception, who hears about an incident). Go through the lines with the owner; each has a default. No file yet: write it from section 13 of `.claude/skills/aidlc-workflow-status/references/policy.md`. Fill "Decided by, on" only with a name and date you heard.
- **safety rules**: a Forbidden and a Mandated section in the instruction file: what the product must never do and always do. Never invent them: ask.
  An empty section is still `todo`.
- **risk tiers**: `docs/aidlc/risk-tiers.md`: the paths a person must line-review (authentication, money, personal data, secrets, migrations, deployment, CI). Tier 3 triggers a threat model at G2 and a line-by-line review at G3, and the mutation gate: when those files are not TypeScript under `src/` tested with Vitest, agree on a `[develop] mutation_command` too.
- **optional checkers**: `[smoke]` (checks for the release smoke test), `[docs]` (a usage file and route files for the docs-drift check), `[logs]` (field names for the log scan). Each skips with an explicit note when it is not configured.

Show the owner the diff of each file and wait for their approval before the next item.

## 3. Record and check

Write `docs/aidlc/adoption.md`: the date, the owner, and one line per approved item with its name in backticks (for example `` `safety rules` ``). Then:

```bash
python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py validate
python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py
```

## Rules

- Never remove a rule, a gate or a check to make adoption easier; numbers in `aidlc/config.toml` may be tightened, never relaxed to let a change through (R8).
- Never invent the project's safety rules or tiers: ask.
- The owner's approval is theirs to give (R4); do not write it in `adoption.md` for them.
- Editing an installed framework file is allowed, but prefer config: `upgrade` keeps your edit and writes the new upstream version beside it as `<file>.new`.
