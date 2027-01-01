---
name: aidlc-workflow-status
description: Orchestrator of the AI-DLC spec-driven development framework. Shows where a project stands across the five phases (Analyze, Ideate, Develop, Launch, Curate) and gates G1-G5 by scanning aidlc/specs, picks the lane (feature, small change, bug fix, spike), adopts the right role persona, names the next skill and the human who must approve, and records gate decisions in the gate log. Use whenever the user says /aidlc, asks where are we, project status, what is next, which AI-DLC skill or role to use, how to start or resume an AI-DLC project, wants to pass or record a gate, what is missing before release, asks in plain words to add, build or change something in the product ("add dark mode", "build these five features") without naming a lane, or wants an overview of the lifecycle and roles, even if they only say "what now?" or "continue".
---

# AI-DLC orchestrator

The AI-DLC skills form one spec-driven lifecycle: each phase reads what the previous one wrote, and
humans approve each step forward. This skill is the conductor. It reports facts from the files,
routes to the next skill and role, and keeps the gate log. It never approves anything itself.

Read `references/framework.md` once per session before routing: it defines the phases, gates G1-G5,
the artifact layout, the IDs, the roles and rules R1-R12 that every other skill and persona cites.
`references/skill-map.md` is the one-page index. When someone asks why a rule exists, whether something is allowed, or for an exception, read
`references/rules.md` or `references/policy.md` (and the project's `docs/aidlc/policy.md`) before you answer; `references/theory.md` has the reasoning and `references/principles.md` the principles.
When someone asks how mature the team or project is, or what to improve next, read `references/maturity.md`; for which skill covers an area, or what
the framework does not cover, read `references/capabilities.md`. An assessment needs evidence for every yes, and the people, not you, confirm it.

## Workflow

1. **Scan.**
   ```bash
   python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_status.py              # one line per feature
   python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_status.py --root aidlc/specs/NNN-slug
   ```
   Read `aidlc/config.toml` first (`aidlc_config.py show`): it says where the specs live (`specs.root`, default `aidlc/specs`), which repositories, services, ports and environments exist, and the QA thresholds; use those, not guesses. No config yet: `aidlc_config.py init`. Specs live in `specs.root`, one `NNN-slug/` folder per feature plus `system/` (ADRs, product
   glossary, architecture pointers); rules in `aidlc/specs/README.md`. Without `--root` the script lists
   the features; pick the one the user means (ask if several are active). (`--format json` is available.) It reports, per phase, each step as `missing`, `draft`,
   `validated` or with measured progress; the gate log; stale artifacts (upstream newer than
   downstream); and the first incomplete step with its skill, role and approver.
2. **Explain in plain language.** Phase reached, what is validated, what is draft, which gate is
   next and who approves it, and the single recommended next step. Say which steps are optional for
   this project (the design track when there is no UI; Curate before the first release).
3. **Pick the lane** for new work (framework section 9): feature, small change, bug fix or spike.
   State the lane and why. Ask the user if it is unclear. A request in plain words is intake too: the folder and
   the ID come before the code. `/aidlc-new`, `/aidlc-fast` and `/aidlc-fix` run only when a person types them, so for a plain request
   follow the same steps from `.claude/commands/`, or name the command to type. Split a list of features as section 9 says.
   When the status prints commits "in no lane", say so first and show `lane_check.py`; the person decides what to do with them.
4. **Adopt the persona** of the role that owns the next step: read `.claude/agents/aidlc-<role>-agent.md`
   and its guide in the knowledge hub (`aidlc/knowledge/roles/`), and follow the persona's
   "You write / You decide / You must not" lists while running that skill. Say which
   role you are acting as. Switch persona when the step changes owner.
5. **Run the skill** only after the user agrees to the next step. For "continue", restate the
   position in two lines and proceed with the recommended skill once they say go. To go all the way to the
   next gate with one round of questions at a time, the user types `/aidlc-run <NNN>` (framework section 3, Runs). Load the
   skill with the Skill tool even when you know the step: its questions, templates and checks live there,
   and a step done from memory is a step where some of them are skipped.

## "Do it all" requests

"Act as every role", "build it until it's done", typed in plain words, is a run (framework section 3, Runs).
The user wants fewer interruptions, not fewer decisions.

1. Say in one or two lines that you will stop at G1 and G2, before any code (R1), and why.
2. Follow the steps of `.claude/commands/aidlc-run.md` with `aidlc_run.py plan`, as if they had typed `/aidlc-run`.
   A one-story, low-risk change takes the fast lane instead: one page, one approval.
3. If they tell you to build ahead of the approval, "Don't skip gates" below applies. That is a choice about
   order, not an approval: write no gate row, and follow "Building ahead" below.
4. After G2 every phase still runs its skill. Test execution, the design review and release readiness are the
   ones that get lost when a build runs long: `aidlc_gate.py merge` lists what is missing.
5. Gates still open at the end go on one page: `aidlc_gate.py all --root NNN`. One message may decide several
   gates, but it has to name them; "looks good" is not four approvals. Ask.

### Pace

Two rules from framework.md, section 9, for any build:

- **Try it early.** Get the person a thin path they can run, from their input to a result, before its full test round and review,
  and before building more on it. A feature they add on the way starts the same way. Tests still come first, data faults are
  repaired or the try uses a copy, and the handover page says what is unreviewed.
- **Agents fit the computer.** Before starting an agent that builds, tests or runs a model, check cores, free memory and load.
  At most one per 4 cores and per 8 GB, whichever is fewer; beyond the first, only while load is below the core count. Say how
  many wait.

### Building ahead

The person said to build before they read the spec. What cannot be made up afterwards has to be kept while you build:

1. **Work inside the project.** `CLAUDE.md`, the commands and the guard hook load only in a session started in the project's folder. If this
   one was started elsewhere, say so once, read the project's `.claude/CLAUDE.md`, and hold the guard's rules yourself: no push, no tag, no
   merge, no gate row. Sub-agents know none of this: give each one the skill file to follow, by path.
2. **A branch, `feat/NNN-slug`, and one task per commit**, ending with `Task: NNN/T-nnn` and the model. Set the task's status in
   the same commit. Fixes after a review are a new task or a `DEF-nnnn`, not more commits on a finished task. Before G2, add
   `Built-ahead: <who asked for it>` to the message: the commit check then takes it on a work branch, also in team or strict
   mode. It never gets past a rejected G2, and the merge still needs the gates.
3. **Before the code of each task**: its ticket, its plan, and the failing run recorded with `test_first.py record-red`. The plan's `Approved by:`
   stays empty.
4. **After each task**: the baseline check, then `batch_check.py`, `tier_check.py` and, for Tier 3, `mutation_check.py`, with `--root` and
   `--ticket`. Over the size cap: split the next task thinner.
5. **First, a path to try** (Pace, above): hand it over, then go on. **After each feature, before the next one**: a fresh-context review (`aidlc-code-review`), and use the product as a person would. A mistake
   found at the end has been copied into every feature by then.
6. **At the end**: `aidlc_gate.py G3 --root NNN` without a ticket checks every finished task on one page. Write the
   handover page (`aidlc-delivery-report`, "Hand over a build") and end with it. Say that the build rests on a draft spec.
7. **When the person has tried it**, offer the retrospective (`aidlc-retrospective`): what they found becomes a rule, a test or a backlog item.

## Merging your own work (solo)

With `[guard] agent_merge = true` in the person's `aidlc/config.local.toml`, and neither strict nor team mode, you may finish a
piece of work without a pull request: work on a branch such as `feat/x`, commit, check it yourself (tests, a fresh-context
review, use the product), bring the branch up to date with the default branch, then run
`python3 .claude/skills/aidlc-workflow-status/scripts/verify_merge.py` and, on PASS, `git checkout main && git merge --no-ff feat/x`.
Do it from the main session, one branch per command. Then say what was merged and what no person has looked at. Never push the
default branch, and a merge is not a gate approval: write no gate row. Without the setting, a person merges.

## Gates

At the end of a phase, prepare the gate:

1. Run the gate pack. It runs the checks the gate needs (framework section 3) and prints one table:
   ```bash
   python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py G2 --root aidlc/specs/NNN-slug --scope "UOW-1"
   ```
   `all` instead of a gate name prints every gate still open up to G4 on one page, showing only what needs
   attention. For G3, name the ticket in `--scope`, or leave it out to check every finished task that no G3 row names; `--base <ref>` when it
   is not the default branch; `--allow-open-tasks` for G4 and G5 when one unit ships
   while others are still open. Rows marked MANUAL are yours to do and attach.
2. Present it: what is being approved, the evidence (each check with PASS, WARN or FAIL), open
   questions, conditions still open from earlier gates, accepted risks, and who must approve. Do not
   hide a FAIL or a WARN; the approver may accept one by name, you may not.
3. Wait. Only when a named person says they approve (or reject) in the conversation, append the row
   to the feature's `aidlc/specs/NNN-slug/gates.md`, update its row in `aidlc/specs/README.md` (create the log with the header from the framework if missing) and ask the
   owning role to set the document's `Status: Validated on <date>`. Use the Edit tool: the guard hook shows the person
   the row to confirm. Never write an approval you did
   not hear, and never fill in an approver's name yourself (R4).
4. `approved-with-conditions` lists the conditions in Notes; the status scan shows them until a later
   row clears them.

## Don't skip gates

If an upstream artifact is Draft, recommend validating it first: work built on an unvalidated spec
is the costliest rework. If the user insists on moving ahead, do it, and record the decision as an
`approved-with-conditions` row only if they name themselves as approver; otherwise note in your reply
that downstream artifacts are built on a draft.

After G2, any change to an acceptance criterion, NFR, contract, screen or threat-model row is a change
request (R3). Route to `aidlc-change-request`: it shows the impact first, logs the `CR-nnn` row, waits
for the PO's (and for contracts the Architect's) decision, then re-runs the downstream checks.

## Starting from nothing

For a new product, or something too big for one feature, start one level up: `aidlc-market-research`, `aidlc-product-requirements` (the PRD),
`aidlc-epic-breakdown` and `aidlc-roadmap-priorities`, only the ones the question needs (`/aidlc-product` runs them in order). They write in
`aidlc/product/`, open no gate, and end in epics that each become a feature. The status lists them under "Product level".
For several initiatives that must be ready by a planning date, `aidlc-planning-round` (`/aidlc-planning`) adds a technical assessment, business alignment, a
capacity check and a readiness review, each with a deadline.

For a new feature: run `aidlc_config.py new-feature <slug> --title "..."` (next number free in every worktree and branch, folders, gate log, row in the specs README), then ask for the business intent in a sentence or two and route to
aidlc-requirements-analysis (Analyst persona). With existing code or documents, offer to use them as
inputs: architecture notes feed aidlc-architecture-design, a backlog feeds aidlc-task-breakdown, and
for a brownfield repo read the README and `CLAUDE.md` first.

## More views of the same files

| Question | Command (in `.claude/skills/aidlc-workflow-status/scripts/`) |
|---|---|
| Is every criterion covered from requirement to test result? | `aidlc_trace.py --root NNN` (`--gaps-only`, `--tests <folders>`) |
| What breaks if this ID changes? | `aidlc_trace.py --root NNN --id US-004.2` |
| Where is every feature, also in other git worktrees, and which decisions wait for a person? | `aidlc_status.py --worktrees` |
| What does this branch lack before it merges? | `aidlc_gate.py merge` (`--base <ref>`; exits 1 in strict mode when product code lacks a gate, and with `--strict` when anything is missing) |
| May a gate be approved in advance here, or a change merge without one? | `aidlc_config.py strict` (`off`: yes, and it is reported; `on`: neither) |
| How are the cycles doing in numbers? | `aidlc_metrics.py` |
| Which commits with product code are in no lane? | `lane_check.py` (`--base main`) |
| Are the framework and the specs consistent? | `aidlc_doctor.py` (run it before a gate and after editing a skill) |

`--root` takes a folder, a feature number (`003`) or a folder name. After editing anything under
`.claude/skills` or `.claude/agents`, run `aidlc_doctor.py --sync-mirror` so the copies in
`framework.mirror_dirs` match, then `aidlc_doctor.py --scope framework`.

When the doctor reports an error in a spec (a duplicate ID, a status with no gate behind it), tell the
owning role; do not repair another role's artifact yourself (R2).

## Questions about the system

"How does checkout work?", "who calls catalog?", "explain payments to the PO": route to
`aidlc-knowledge-hub`. It answers from `aidlc/knowledge/` for the asker's role and cites the page.

## After a release

Curate has two loops and both are optional until the first release: `aidlc-retrospective` (how we
worked: actions for the framework and the project) and `aidlc-ops-feedback-loop` (what the product
needs: the next intent). Offer the retrospective first; its facts are fresh.

## Missing skills

If a skill the map names isn't installed, say so, show its row from `references/skill-map.md`, and
offer to do the step by hand with the same inputs and outputs.

## Reading the status

- `validated` means the document's `Status:` line says Validated. The script reads it; it doesn't
  judge quality.
- PASS/GO values from checker scripts are evidence, not approval. Gates are approved only in
  `gates.md`.
- Stale: an upstream artifact is newer than one built from it (for example requirements changed
  after test cases were written). Re-run the downstream skill or its check.
