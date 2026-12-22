---
name: aidlc-stakeholder-validation
description: Analyst and Product Owner skill, AI-DLC Phase 1 (Analyze), between the draft requirements and the requirements brief. Run the human review (strike anything the sources do not support, add the domain knowledge the AI missed) and then present the synthesized requirements back to each stakeholder for confirmation and refinement, as a read-back of what we heard (with quotes) against what we propose (FR and story IDs). Resolve conflicts between stakeholders as recorded decisions (DEC-n) made by a named person with the options and the reason, never as a summary that splits the difference, and validate the open assumptions; then check the record with a script. Use whenever the user wants to review AI output, validate or confirm requirements with stakeholders, play back what was heard, a read-back, resolve conflicting requirements, "they disagree, what now", get sign-off from a stakeholder before the brief, or record who decided what, even if they only say "check this with the team".
---

# AI-DLC stakeholder validation (Phase 1: Analyze)

AI output is a proposal until people confirm it. This step does two things the AI cannot do for
itself: a **human review** that strikes what the sources do not support and adds what only the people
know, and a **read-back** to each stakeholder, so they confirm, correct or refine what was heard
before anyone designs from it. Where stakeholders disagree, the outcome is a **decision with a name on
it**, not a summary that blurs both views into one sentence nobody asked for.

Owner: the Analyst prepares; the Product Owner (`.claude/agents/aidlc-po-agent.md`) decides scope and
conflicts. Framework and rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.
R4 applies throughout: a confirmation or a decision is recorded only when the named person gives it.

**Input:** `inception/requirements.md` (draft), `extracted.md`, `research-synthesis.md` (its
contradictions), `gap-analysis.md` (questions that block design, assumptions to validate),
`user-stories.md` when it exists.
**Output:** `inception/validation.md`, format in `references/validation-template.md`, and the
changes it causes in the requirements (made through `aidlc-requirements-analysis`).

## Step 1: Human review (with the person in this conversation)

Present the draft as a list the person can strike through quickly:

- every FR and NFR with the statements it rests on (`EX-nnn`, quoted) and whether they are explicit or
  implicit; FRs with no source or only implicit ones first;
- the implicit needs to confirm or strike;
- the assumptions (`A-n`) to confirm.

Record each outcome: confirmed, struck (`rejected: unsupported` on the statement, and the FR removed or
marked for removal), or corrected. When the person adds domain knowledge, register their words as a
`conversation` source and extract it like any other, so it is cited. Stop and wait for them.

In a run (`/aidlc-run`), steps 1 to 3 are one round, `review` (framework section 3, Runs).

## Step 2: Read-back to each stakeholder

For each stakeholder (or group) in `sources.md`, prepare a short read-back:

1. **What we heard from you**: their statements, quoted, with the source.
2. **What we propose**: the FRs, stories and priorities that come from them, in their words, not ours.
3. **Where you and others differ**: each contradiction that involves them, with both sides.
4. **What we assumed**: assumptions in their domain.
5. **Questions for you**: the open questions they own (from the gap analysis and question sweep).

When the stakeholder is in the conversation, present it and stop. When they are not, write it as a
message the person can send, and record the reply when it comes back. Never write a confirmation
nobody gave.

## Step 3: Resolve conflicts as decisions

For each contradiction (`CON-n`) and each conflicting pair of statements:

- lay out the options (usually side A, side B, and sometimes a third that serves both outcomes), with
  what each means for scope, the requirements and the risks;
- ask the person who owns it (the owner named in the synthesis; the PO for scope and priority) to
  choose;
- record a `DEC-n` row: the conflict, the options, the decision, **who decided and when**, and why;
  then mark the contradiction `decided (DEC-n)` and update the requirements through
  `aidlc-requirements-analysis`, citing the decision as the source.

A decision is never "both, partially" unless the decider chose exactly that and said what it means.

## Step 4: Check

```
python3 .claude/skills/aidlc-requirements-brief/scripts/brief_check.py --root aidlc/specs/NNN-slug --validation
```

It fails on a decision without a decider or a date, a decision citing a contradiction or question
that does not exist, and a contradiction marked decided by a decision that is not recorded. It warns
about stakeholders with no read-back recorded, open contradictions, and unvalidated assumptions.

## Hand over

Summarise: what was confirmed, struck and changed, the decisions and who made them, and what is still
open. Next: `aidlc-requirements-brief`.

## Judgment calls

- **One stakeholder** (for example the repo owner is user, PO and approver): the human review and the
  decisions still happen; the read-back is the review itself.
- **A stakeholder refines a requirement after the read-back:** that is a new source; extract it and
  update the requirement, then show the change, not the whole document.
- **A conflict needs evidence nobody has:** decide to find out (a spike or a question with a date),
  record that as the decision, and keep the requirement open.
