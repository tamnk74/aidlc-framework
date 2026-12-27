# AI policy of {{name}}

The framework's policy applies here: `.claude/skills/aidlc-workflow-status/references/policy.md`. It says who is accountable, what an
agent may do, how data is classed, and how an exception is made. This file holds what this project decides for itself.

A line with nothing under "Decided by" rests on the framework's default. `/aidlc-adopt` goes through them with the owner, and an answer
is written here only when a person gives it (R4).

| # | Decision | Answer | Decided by, on |
|---|---|---|---|
| 1 | Policy owner | The Product Owner in `[people]` (default) | |
| 2 | Approved agents, services and accounts | Claude Code, in the account the project already uses (default) | |
| 3 | Approved connectors and third-party skills | None beyond the framework (default) | |
| 4 | Material classed higher than the defaults of section 4 | None (default) | |
| 5 | Unattended work | Tier 1 and 2, with an approved plan, in its own worktree (default) | |
| 6 | Agents in the pipeline: which, with what identity and budget | None (default) | |
| 7 | Strict mode | `[gates] strict` in `aidlc/config.toml` says it | |
| 8 | Who may accept an exception | The approver of the gate it belongs to (default) | |
| 9 | Who hears about an incident with an agent or with data | The policy owner (default) | |
| 10 | Next review of the policy | 90 days after adoption (default) | |

## Stricter here than in the framework

<!-- One line each: what is stricter, and why. Example: customer names are `restricted`, because of our contracts. -->
