---
name: aidlc-risk-identification
description: Analyst skill, AI-DLC Phase 1 (Analyze), on the draft requirements and again before Gate G1. Identify the risks, dependencies and blockers early, from the requirements, the constraints (budget, deadline, compliance, data classification), the project's current tech stack and code, its safety rules, and the evidence Curate sent back (incidents, escaped defects, monitoring). Write each one into the risk register (RK-nn) with category, likelihood, impact, a mitigation a later phase can act on, an owner and a status, rank them, and check the register with a script that prints the top five. Use whenever the user asks for risks, technical risks, "what are the top 5 risks we should address", dependencies, blockers, a risk register, RAID, feasibility concerns, "what could go wrong with our stack", or wants risks surfaced before design, even if they only say "what worries you about this?".
---

# AI-DLC risk identification (Phase 1: Analyze)

A risk named in Analyze can still change the scope, add a spike or move a deadline. The same risk
found in Develop costs a rewrite, and in production an incident. This skill reads the requirements
**against the system as it is** (its tech stack, its code, its rules, its incident history) and writes
down what could stop the work or hurt users, each with an owner and a mitigation someone can act on.

Owner: the Analyst / Product Owner (`.claude/agents/aidlc-po-agent.md`), with the Architect for
technical risks. Framework and rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `inception/requirements.md` (a draft is enough), `inception/extracted.md` (its `risk`,
`constraint` and `metric` statements) and `research-synthesis.md` when present, and the system: the
tech stack and rules in `.claude/CLAUDE.md`, `package.json`, `aidlc/config.toml`
(services, repositories), the code the intent touches, and `aidlc/knowledge/` (ask
`aidlc-knowledge-hub`).
**Output:** the Risks section of `inception/requirements.md`, format in `references/risk-catalog.md`.

## Steps

1. **Read the stack and the area.** Name the parts of the system the requirements touch: modules,
   routes, views, external APIs and their quotas and scopes, local state files, the container. Read
   the code there, not only the docs. Note the versions that matter (runtime, the Kubernetes client,
   the APIs called).

2. **Walk the risk categories** in `references/risk-catalog.md`: technical, dependency, security and
   privacy, compliance and data, operational, schedule and scope, people and knowledge. For each, ask
   its question of these requirements on this stack. Add the risks Curate already proved: an incident,
   an escaped defect or a monitoring finding in the same area is a risk with a likelihood you can
   state from evidence.

3. **Dependencies and blockers** are register rows too, with category `dependency` or `blocker`: an
   API or permission we need and do not control, a decision someone else owes, a feature that must
   land first, an answer that blocks design. A blocker names who can unblock it.

4. **Write each row** (`RK-nn`): the risk as "<event> could <consequence> because <cause>",
   category, likelihood and impact (`low`, `medium`, `high`), a mitigation a later phase can act on
   (a spike, a test, a guard, a smaller scope, a decision by a date), the owner, and the status
   (`open`, `mitigated`, `accepted (<name>, <date>)`, `closed`). A `high` likelihood or impact always
   has a mitigation. Cite what the risk rests on (`EX-007`, `NFR-002`, `DEF-0004`, a file path).

5. **Check and rank**, then fix what it reports:

   ```
   python3 .claude/skills/aidlc-risk-identification/scripts/risk_check.py --root aidlc/specs/NNN-slug
   ```

   It prints the register ranked by likelihood × impact and the top five, and fails on a row without
   an owner, an unknown value, a high risk with no mitigation, an acceptance with no name, or a cited
   ID that does not exist.

## Present it

Lead with the top five: each in one line with its mitigation and owner, then the blockers and who can
unblock them. Ask the person to confirm the owners, to accept by name any risk they choose to carry,
and to say which mitigations change the scope (those become requirement changes or questions through
`aidlc-requirements-analysis`). A mitigation that needs a design choice goes to Phase 2 as an open
question owned by the Architect.

## Judgment calls

- **Kestrel reading:** the usual high-impact risks are a write that escapes `guardWrite`,
  `guardDelete` or `guardCloudWrite`, behaviour on a production context or under `--read-only`, a
  Secret value reaching the UI or a log, a Google Cloud API scope wider than read-only, and a test
  touching a real cluster. Any of them makes the change Tier 3 (`docs/aidlc/risk-tiers.md`) and asks
  for a threat model at G2.
- **Small change lane:** check the safety-rule and dependency categories only.
- **A risk that is really a missing requirement** ("nothing says what happens when the API is down")
  is a gap: route it through `aidlc-gap-analysis` instead.
- Stay in Analyze: a mitigation names a kind of control, not a design.
