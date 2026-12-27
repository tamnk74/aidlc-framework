---
name: aidlc-test-case-design
description: QA skill, AI-DLC Phase 2 (Ideate), second step of the test track. Design test cases from acceptance criteria, NFRs, API contracts and screen specs before code exists, with positive, negative, boundary, security and accessibility cases, each traced to the AC or NFR it proves, then check coverage with a script, export a CSV, and get a fresh-context independent review. Use whenever the user asks for test cases, test scenarios, BDD scenarios, a test suite design, QA coverage of stories, "what should we test", or acceptance tests for a unit, even if they only say "write the test cases".
---

# AI-DLC test case design

Test cases written from the spec before the code are the sharpest part of spec-driven development:
they turn each acceptance criterion into a check that a wrong implementation would fail. They also
expose vague criteria early, while fixing them is cheap.

## Inputs

`aidlc/specs/NNN-slug/qa/test-plan.md` (levels, NFR methods, automation rules), `aidlc/specs/NNN-slug/inception/user-stories.md`
(criteria `US-nnn.n`), `requirements.md` (NFRs), `aidlc/specs/NNN-slug/construction/<unit>/openapi.yaml` and
`api.md` (operations, errors, roles), `aidlc/specs/NNN-slug/design/screens/` (states) and, when it exists,
`aidlc/specs/NNN-slug/construction/threat-model.md`: each threat the Architect marks as mitigated needs a `security`
case that proves the control, and the Architect cites your `TC-nnn` in its Verified by column. Never developer source
(R5). If the plan is missing, run aidlc-test-strategy first or state the defaults you assume.

## Workflow

1. **Pick the scope**: a unit (default: next in build order) or everything.
2. **Derive cases per criterion.** For each AC: at least one case that proves the "Then"; one per
   negative path the criterion implies; boundaries for every limit (lengths, amounts, pagination
   edges, time windows); authorization cases for each role on each operation; each screen state
   (empty, error, loading) the AC depends on. For each NFR: the case or method the plan names.
   Ask "what wrong implementation would still pass this?" and add the case that catches it.
   Then read `references/often-missed.md`: ten situations no criterion mentions, such as leaving while something is being saved, cancelling
   at a bad moment, or using a phone. Give each one a case, or the reason why it does not apply, in the table "Often missed".
   Two more kinds are easy to miss and have shipped wrong with every criterion covered:
   - **A source that cannot be read, or answers in part.** For everything a screen, command or API reads: it is refused, it
     fails, it returns a next page or a warning, or one of several sources does. The result must say what was not checked.
     It never reads as empty, zero, unchanged, healthy or "passed", and an exit code a script uses is not success.
   - **A secret on the way out.** For every new place text leaves the program (page, export, file on disk, command line, API
     response, suggested command): samples in the forms people write them (`PASSWORD=x`, name and value pairs, URL and DSN
     credentials, `-u user:x`, across lines), and one very long hostile line for any pattern that redacts them. Build the
     samples from pieces so the secret scan stays clean.
3. **Write** `aidlc/specs/NNN-slug/qa/test-cases.md` from `references/test-case-template.md`, starting with
   `Status: Draft`. One row per case: `TC-nnn`, Covers (AC and/or NFR IDs), Title, Level, Type
   (positive, negative, boundary, security, accessibility, performance), Priority (from the story),
   Auto (where the automated test will live, or `manual`), Preconditions, Steps, Expected. Expected
   results are observable facts (status code, text on screen, row in a table), never "works".
4. **Check coverage:**
   ```bash
   python3 .claude/skills/aidlc-test-case-design/scripts/tc_check.py --root NNN \
     --csv aidlc/specs/NNN-slug/qa/test-cases.csv
   ```
   It fails on Must ACs without a case, unknown IDs, duplicate IDs and cases with no expected
   result, and warns on Must stories without a negative case and NFRs without a case. Fix and re-run.
5. **Independent check.** Dispatch the `aidlc-qa-independent-agent` sub-agent (Agent tool) with the
   paths to the requirements, design, test plan and test cases. It reads no source and reports weak
   or missing cases per AC with `weak=<n> missing=<n>`. Fix what it finds or note why not.
6. **Weak criteria go back.** An AC that can't be tested as written (no observable outcome, vague
   words like "fast" or "user-friendly") is a question for the Product Owner (R2), listed at the top
   of the file. Don't reinterpret it.
7. **Present** for validation: counts per type and level, coverage, the independent check result,
   open questions. The QA lead approves as part of Gate G2.

## Handoff to Develop

Developers implement automated cases inside aidlc-tdd-acceptance; test names carry both the `TC-nnn`
and the `US-nnn.n` so results map back. If an AC changes after G2, it comes with a change request
(R3): update the affected cases and re-run the check.
