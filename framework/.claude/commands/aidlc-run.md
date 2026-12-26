---
description: AI-DLC run to the next gate. Does every Analyze or Ideate step up to G1 or G2 without stopping between them, collects its questions into one round, and stops only where a person must decide
argument-hint: "<NNN> [small] [ui|no-ui]"
disable-model-invocation: true
---

Run feature `$ARGUMENTS` to its next gate. The rules are in framework section 3, Runs. `RUN` below is
`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_run.py`.

1. `RUN plan --root <NNN>` (add `--lane small` for a one-story feature, which skips the first round, `--ui yes|no` when it is known). Say in three lines: the
   gate, the steps you will run, and what you will stop for.
   When `/aidlc-new` or an earlier step already asked the first questions, never ask them twice: log them as round `questions`
   (`asked`, then `answered` once the person has), and ask only what is new.
2. **Run every step it lists, in order, in this turn.** For each: adopt its role, load its skill, write its files as `Status:
   Draft`, run its check and fix what fails. Do not ask before the next step, and do not present each result.
   - Where a skill says to stop, ask or wait, do not: keep the item for the coming round. When a later step needs the
     answer, use the safest default, write it as an assumption (`A-n`) that names the question, and go on.
   - After the last step, plan again: the next list may be longer than the first one said.
3. **The round.** When the plan says to stop: merge everything you kept, drop duplicates, and ask all of it in one message.
   Number the items, most costly to get wrong first; give each its options, a `(suggested)` answer and what it changes.
   Offer "use defaults" for details, never for a D-n choice, a contradiction, a struck requirement or a risk to accept.
   `RUN asked --root <NNN> --round <name> --items "<what it holds>"`, then **end the turn**.
4. **The answers.** `RUN answered --root <NNN> --round <name> --by "<who answered>"`, only on hearing them (R4). Write each
   answer where its skill keeps it (`questions.md`, `validation.md` DEC-n, `Chosen by:`), correct what it changes in the drafts
   already written, set `--ui` after the decisions round, then go back to 1. Not answered: an `OQ-n` with its owner.
5. **The end.** `FIX` rows: fix them and plan again. For G2, also run the critic of `/aidlc-ideate-check` once. When the plan says
   the gate is ready, report: what was written, what you assumed (every `A-n`), what is still open, and `/aidlc-gate <G> <NNN>`
   for the person to type. A run never records a gate, a decision or a `Validated` status.

Stop at once, outside a round, only for: data classed `restricted`; an option that breaks a Forbidden or Mandated rule; a change
to what G1 already signed (R3); the same check failing after two repairs; a prototype real users must try; a visual direction to choose; anything that acts
outside this repository. Say what it is and log it as round `extra`.

The files are the memory: in a long run the person can `/clear` and type `/aidlc-run <NNN>` again; it goes on where it was.
