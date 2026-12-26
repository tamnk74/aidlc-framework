---
name: aidlc-agent-spec
description: Architect skill, AI-DLC Phase 2 (Ideate), the last document of the architecture track before the task plan and Gate G2. Assemble one agent-executable spec per unit of work that names the goal, the context to read, every file to create or change with its sibling test, the interfaces (routes, types, components), the acceptance criteria and test cases it must satisfy, the safety rules that apply, what is out of scope and the commands that prove it is done, so a developer agent can build it without a conversation; then check it against the repository and the rest of the spec with a script. Use whenever the user asks for a technical specification, tech spec, implementation spec, build spec, engineering design doc, a spec an agent can execute, "write it up so Claude can build it", or wants to hand a unit to Develop, even if they only say "spec it".
---

# AI-DLC agent-executable spec (Phase 2: Ideate)

The requirements say what; the design note, contract and screens say how, spread over many files.
The spec puts the how for one unit on one page, in the form an agent can act on without asking: which
files, which interfaces, which criteria, what not to touch, and how to know it is done. If an agent
would need a conversation to build it, the spec is not finished.

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`), with the Developer as its first
reader. Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. Output:
`aidlc/specs/NNN-slug/construction/<unit>/spec.md`, format in `references/spec-template.md`.

## Inputs (all should exist; a missing one is a gap to name, not to fill by guessing)

- `inception/units-of-work.md` (the unit, its stories and NFRs), `user-stories.md` (criteria)
- `construction/design-note.md` (chosen decisions), `construction/architecture.md` when there is one,
  `construction/diagrams.md`, `construction/<unit>/domain-model.md`, `api.md`, `openapi.yaml`
- `design/screens/` and the chosen prototype (`design/prototypes/`) for a UI unit
- `qa/test-cases.md` (the cases for this unit's criteria), `construction/threat-model.md` when there is one
- the code: the routes file, the modules and views the unit touches, the shared types,
  and the project's `CLAUDE.md` for code style, testing and the safety contract

## Workflow

1. **Goal.** One or two sentences: what the user can do when this unit is done, citing the stories.
2. **Context.** The files the developer must read first, each with why. Prefer pointers to copies.
3. **Files.** A table of every file to `create` or `change`, with what changes. Follow the project's
   layout rules (for example a new module comes with its test file) and update the README when a
   user-visible option, view or safety rule changes. Read the files you list as `change`; don't plan changes to code you have not seen.
4. **Interfaces.** Signatures, not bodies: the routes (by `operationId`, from the contract), the
   types, the exported functions and the React components with their props. Cite D-n for each choice.
5. **Acceptance criteria.** Every criterion of the unit's stories, by ID, verbatim, each with the
   test case(s) that prove it and the test level (unit, integration, e2e).
6. **Safety rules.** The Forbidden and Mandated rules this unit touches, named one by one (for
   example: "the refund goes through the write guard with `allowProduction` true; production shows the
   warning and needs the typed order number"). Write `None touched` only when that is true.
7. **Out of scope.** What the developer must not do, even if it looks related: neighbouring
   features, refactors, new dependencies, other routes. A spec without this list invites scope creep.
8. **Done when.** The commands that must pass (the `[commands]` of `aidlc/config.toml`: the baseline check, the integration
   suite if an external system is touched, the e2e suite if the browser flow is, and the project's verify command), and the check in the running app.
9. **Open questions.** `None.` for a spec ready to build. Anything else is not ready: resolve it with
   its owner first (R10).
10. **Check it.**
    ```bash
    python3 .claude/skills/aidlc-agent-spec/scripts/spec_check.py --root aidlc/specs/NNN-slug --unit UOW-1
    ```
    FAIL: no Status line; a required section missing or empty; a `change` file that does not exist or
    a `create` file that does, unless this feature's own commit added it since the unit's G2; a new `src/server/**/x.ts` without its `x.test.ts`; a criterion of the
    unit missing; an operationId not in the unit's contract; a D-n that is not `chosen`; open questions
    other than `None.`; no command under Done when. WARN: a criterion with no TC; a contract operation
    the spec never mentions; a file under a Tier 3 path (needs the line-by-line review at G3).
11. **Present** the spec. Then `aidlc-task-breakdown` slices it into tasks (the first job of Develop
    is to slice the spec into tickets), and it is frozen with the rest at G2. After G2, a change to
    it is a change request (R3).
