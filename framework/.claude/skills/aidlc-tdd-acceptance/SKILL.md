---
name: aidlc-tdd-acceptance
description: Developer skill, AI-DLC Phase 3 (Develop). Write tests first from AI-DLC acceptance criteria (Given/When/Then), implement with red-green-refactor, tag every test with its criterion ID (for example US-001.2) and check which criteria have tests. Covers unit, API contract, UI and NFR verification tests in the project's own test framework. Use whenever the user asks for TDD, BDD, test-first development, tests from acceptance criteria or user stories, test coverage of requirements, or a test plan for a task, and as the test step of task implementation, even if they only say "write the tests".
---

# AI-DLC tests from acceptance criteria

Acceptance criteria are the validated definition of "done" for a story. Turning each one into an automated test, labeled with its ID, gives AI-DLC a mechanical bridge from requirements to running code: anyone can see which criteria are proven and which are not. Writing the tests first also forces the ambiguities in a criterion to surface before the code hides them.

## Workflow

1. **Collect the criteria** for the task's stories (from `tasks_tool.py context` in aidlc-task-implementation, or directly from `user-stories.md`). Criteria are numbered per story: `US-001.1`, `US-001.2`.
2. **Detect the test setup**: framework, runner command, folder layout, naming style, fixtures and builders already in the repo. Use them. If the repo has no tests, take the choice from the architecture/ADRs; if none exists, propose one briefly and wait for agreement rather than imposing a stack.
3. **Design the test list before writing code.** One or more tests per criterion, at the cheapest level that proves it (see `references/test-patterns.md`):
   - domain invariants and rules: unit tests on aggregates and services
   - operations: API/contract tests against the OpenAPI operation (status codes, schema, error model, authorization)
   - screens: component or UI tests for each state in the screen spec, including empty and error
   - NFRs the task lists: a performance smoke test, accessibility check, or security test as specified
   Negative-path criteria get their own tests. Show the list (criterion ID -> test name) to the user when the task is L-sized or the criteria are ambiguous.
4. **Red.** Write the tests at the level the ticket names for each criterion (`unit`, `int`, `contract`, `e2e`: a criterion that crosses an external API, a database or a state file gets more than a unit test). Run them and confirm they fail for the right reason (missing behavior, not a typo or import error). When the module does not exist yet, add an empty stub first: a run that stops at `Cannot find module` never reached the tests, and `test_first.py check` says so. In a ticketed task, record that run before writing any implementation; it refuses to record a run that passes:
   ```bash
   python3 .claude/skills/aidlc-tdd-acceptance/scripts/test_first.py record-red --root NNN --ticket T-003 -- \
     <the command that runs only the new tests>
   ```
5. **Green.** Write the minimum code to pass, one test at a time where practical. Don't build behavior no test or criterion asks for. Record the passing run with `test_first.py record-green` and the same command.
6. **Refactor** with tests green: remove duplication, clarify names, keep layers clean. Run the full relevant suite.
7. **Check criterion coverage:**
   ```bash
   python3 .claude/skills/aidlc-tdd-acceptance/scripts/ac_test_coverage.py \
     --stories aidlc/specs/NNN-slug/inception/user-stories.md --tests tests \
     --tasks aidlc/specs/NNN-slug/construction/tasks.md --task T-003
   ```
      For a ticket, also check the levels and the red run (Gate G3 runs this):
   ```bash
   python3 .claude/skills/aidlc-tdd-acceptance/scripts/test_first.py check --root NNN --ticket T-003
   ```
   (Name every folder that holds tests, separated by spaces.) `ac_test_coverage.py` lists, for the task's stories, which criteria have tests (found by their IDs in test names or comments) and which do not, plus test references to unknown IDs. Exit code 1 means at least one criterion in scope is untested.

## Tagging convention

Criterion IDs repeat in every feature, so say which feature a test belongs to: `025/US-001.2` on the line, or
`(025)` in the `describe` or the comment above, which covers the lines below it. An ID named for another
feature does not count as proof; one that names no feature counts, with a warning.

Put the criterion ID in the test name so reports and failures name the requirement. When the test automates a designed QA case, add its `TC-nnn` too (`it("TC-014 US-001.2 shows unavailable error")`), so QA's results map back: `test_US_001_2_shows_unavailable_error_when_slot_taken`, `it("US-001.2 shows unavailable error when slot is taken")`, or a comment `// AC: US-001.2` directly above the test. A test that covers several criteria lists them all.

## Quality rules

- Tests describe behavior in the criterion's own words (the Given/When/Then maps to arrange/act/assert).
- Deterministic: no real clocks, sleeps, network, or shared state; inject time and randomness.
- Test through the public interface; mock only true boundaries (external services), not your own domain code.
- One reason to fail per test; clear failure messages.
- A test that carries a `TC-nnn` does every step of that case and asserts every expected result. If it cannot, split the case or say in
  `qa/results.csv` what stays manual. A test that skips itself (no build, no device) is not a pass: make it fail, or run what it needs first.
- Don't weaken or delete a failing test to get green. If a criterion looks wrong, report it to the analyst; don't reinterpret it silently.
- If you can't run the tests (no shell), say so, write the tests anyway, and list the exact commands to run.
