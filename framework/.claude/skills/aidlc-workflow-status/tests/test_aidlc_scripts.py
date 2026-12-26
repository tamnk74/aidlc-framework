#!/usr/bin/env python3
"""Tests for the AI-DLC orchestrator scripts. Run: python3 test_aidlc_scripts.py

Each test builds a small feature in a temp folder (one story, two criteria, one NFR, test cases,
tasks, results, a gate log) and runs the real scripts against it, the way a person would.
Standard library only.
"""
import json, os, shutil, subprocess, sys, tempfile, textwrap, unittest

SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
AGENTS = os.path.join(os.path.dirname(SKILLS), "agents")
WS = os.path.join(SKILLS, "aidlc-workflow-status", "scripts")
sys.path.insert(0, WS)
import aidlc_specs as S  # noqa: E402

FILES = {
    "aidlc/specs/README.md": "# Specs\n\n## Features\n\n| # | Feature |\n|---|---|\n| [001](001-demo/) | Demo |\n",
    "aidlc/specs/system/glossary.md": "# Glossary\n",
    "aidlc/specs/system/adr/README.md": "[0001](0001-use-postgres.md)\n",
    "aidlc/specs/system/adr/0001-use-postgres.md": "# ADR-0001: Use Postgres\n\nStatus: accepted (2026-01-02, Lan)\n",
    "aidlc/specs/001-demo/gates.md": """\
        # Gate log

        | Gate | Date | Decision | Approver | Scope | Evidence | Notes |
        |---|---|---|---|---|---|---|
        | G1 | 2026-01-01 | approved | Lan (PO) | cycle 1 | requirements.md | |
        | G2 | 2026-01-03 | approved | Minh (Architect), Lan (PO) | UOW-1 | tc_check PASS | |
        """,
    "aidlc/specs/001-demo/inception/intent.md": "# Intent\nLet customers cancel an order.\n",
    "aidlc/specs/001-demo/inception/requirements.md": """\
        # Requirements
        Status: Validated on 2026-01-01

        ## 4. Functional requirements
        | ID | Requirement | Priority | Source |
        |---|---|---|---|
        | FR-001 | The system shall let a customer cancel an order within 15 minutes. | Must | intent |

        ## 5. Non-functional requirements
        | ID | Category | Requirement | Applies to |
        |---|---|---|---|
        | NFR-001 | Security | Only the owner can cancel; another user's order returns 404. | orders |

        ## 8. Open questions
        | # | Question | Owner | Blocks |
        |---|---|---|---|
        | OQ-1 | Resolved (Lan): 15 minutes. | Lan | none |
        """,
    "aidlc/specs/001-demo/inception/user-stories.md": """\
        # User stories

        ## US-001: Cancel an order
        **As a** customer, **I want** to cancel **so that** I am not charged.
        **Priority:** Must | **Size:** M | **Traces to:** FR-001, NFR-001

        **Acceptance criteria**
        1. Given an order under 15 minutes old, when I cancel, then it shows Cancelled.
        2. Given another user's order, when I cancel it, then I get 404.

        **Notes:** none
        """,
    "aidlc/specs/001-demo/inception/units-of-work.md": """\
        # Units of work

        ## UOW-1: Cancel end to end  (build order: 1)
        **Stories:** US-001
        **Applicable NFRs:** NFR-001
        """,
    "aidlc/specs/001-demo/construction/architecture.md": "# Architecture\nStatus: Validated on 2026-01-03\n",
    "aidlc/specs/001-demo/construction/UOW-1/domain-model.md": "# Domain model\nStatus: Validated on 2026-01-03\n",
    "aidlc/specs/001-demo/construction/tasks.md": """\
        # Tasks
        Status: Validated on 2026-01-03

        ## Tasks
        | ID | Title | Unit | Stories | NFRs | Depends | Est | Type | Refs | Status |
        |---|---|---|---|---|---|---|---|---|---|
        | T-001 | Cancel endpoint | UOW-1 | US-001 | NFR-001 | - | M | backend | TC-001..TC-003 | done |
        | T-002 | Cancel button | UOW-1 | US-001 | - | T-001 | S | frontend | TC-001 | todo |
        """,
    "aidlc/specs/001-demo/construction/threat-model.md": """\
        # Threat model
        Status: Validated on 2026-01-03

        ## 4. Threats
        | ID | Threat | STRIDE | Component | Risk | Mitigation | Verified by | Owner | Status |
        |---|---|---|---|---|---|---|---|---|
        | TM-001 | User B cancels user A's order | S, E | orders | High | Owner check (NFR-001) | TC-003 | - | mitigated |
        | TM-002 | A cancel is replayed many times | T, D | orders | Low | Idempotent update | T-001 | - | mitigated |

        Categories not applicable: R (cancels are logged already), I (no new data leaves the service).
        """,
    "aidlc/specs/001-demo/qa/test-plan.md": "# Test plan\nStatus: Validated on 2026-01-03\n",
    "aidlc/specs/001-demo/qa/test-cases.md": """\
        # Test cases
        Status: Validated on 2026-01-03

        | ID | Covers | Title | Level | Type | Priority | Auto | Preconditions | Steps | Expected |
        |---|---|---|---|---|---|---|---|---|---|
        | TC-001 | US-001.1 | Cancel in time | API | positive | Must | smoke.sh | order | POST cancel | 200, Cancelled |
        | TC-002 | US-001.1 | Cancel too late | API | negative | Must | smoke.sh | old order | POST cancel | 409 |
        | TC-003 | US-001.2, NFR-001 | Cancel a foreign order | API | security | Must | smoke.sh | B's token | POST cancel | 404 |
        """,
    "aidlc/specs/001-demo/qa/results.csv": """\
        run,date,tc,result,build,env,defect,note
        R-1,2026-01-05,TC-001,PASS,abc1234,local,,
        R-1,2026-01-05,TC-002,PASS,abc1234,local,,
        R-1,2026-01-05,TC-003,PASS,abc1234,local,,
        """,
}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="aidlc-test-")
        cfg = f"""\
            [project]
            name = "Demo"
            [framework]
            skills_dir = "{SKILLS}"
            agents_dir = "{AGENTS}"
            mirror_dirs = []
            [people]
            product_owner = "Lan"
            """
        for rel, body in {**FILES, "aidlc/config.toml": cfg}.items():
            self.write(rel, textwrap.dedent(body))
        self.F = os.path.join(self.tmp, "aidlc", "specs", "001-demo")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, body):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)

    def edit(self, rel, old, new):
        path = os.path.join(self.tmp, rel)
        text = S.read(path)
        self.assertIn(old, text)
        self.write(rel, text.replace(old, new))

    def run_script(self, skill, script, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")}
        p = subprocess.run([sys.executable, os.path.join(SKILLS, skill, "scripts", script), *args],
                           cwd=self.tmp, capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def ws(self, script, *args):
        return self.run_script("aidlc-workflow-status", script, *args)


class Run(Fixture):
    """aidlc_run.py: what a run does now, where it stops, and the log of its rounds."""
    D = "aidlc/specs/001-demo/"

    def setUp(self):
        super().setUp()
        for sub in ("inception", "construction", "qa"):
            shutil.rmtree(os.path.join(self.F, sub))
        self.gates("")

    def gates(self, rows):
        self.write(self.D + "gates.md", "# Gate log\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n" + rows)

    def plan(self, *args):
        code, out = self.ws("aidlc_run.py", "plan", "--root", "001", "--format", "json", *args)
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def names(self, p):
        return [i["name"].split(",")[0].split(":")[0] for i in p["now"]]

    def round(self, name, by="Lan"):
        self.assertEqual(self.ws("aidlc_run.py", "asked", "--root", "001", "--round", name, "--items", "3 | items")[0], 0)
        p = self.plan()
        self.assertEqual((p["state"], p["stop"]["name"]), ("waiting", name))
        code, out = self.ws("aidlc_run.py", "answered", "--root", "001", "--round", name, "--by", by)
        self.assertEqual(code, 0, out)

    def put(self, *rels):
        for rel in rels:
            self.write(self.D + rel, textwrap.dedent(FILES.get(self.D + rel, "# x\nStatus: Draft\n")).replace("Status: Validated on 2026-01-01", "Status: Draft")
                       .replace("Status: Validated on 2026-01-03", "Status: Draft"))

    def test_analyze_stops_twice_and_ends_at_the_g1_pack(self):
        p = self.plan()
        self.assertEqual((p["gate"], self.names(p), p["stop"]["name"]), ("G1", ["Restate the intent; register"], "questions"))
        self.put("inception/intent.md")
        self.assertEqual(self.plan()["now"], [])
        self.round("questions")
        p = self.plan()
        self.assertEqual(self.names(p), ["Draft the requirements", "Risks", "Stories and units", "Gaps"])
        self.assertEqual(p["stop"]["name"], "review")
        self.put("inception/requirements.md", "inception/user-stories.md", "inception/units-of-work.md", "inception/gap-analysis.md")
        self.edit(self.D + "inception/requirements.md", "## 8. Open questions", "## 9. Risks\n| ID | Risk |\n|---|---|\n| RK-01 | x |\n\n## 8. Open questions")
        self.assertEqual((self.plan()["now"], self.plan()["stop"]["name"]), ([], "review"))
        self.round("review")
        p = self.plan()
        self.assertEqual((self.names(p), p["stop"]), (["Record the review and correct what it changed", "Requirements brief"], None))
        self.put("inception/validation.md", "inception/requirements-brief.md")
        p = self.plan()
        self.assertEqual(p["state"], "fix")                      # the empty brief fails its checker, and the plan says so
        self.assertTrue(any("brief" in x for x in p["fix"]), p["fix"])
        os.remove(os.path.join(self.F, "inception", "gap-analysis.md"))
        self.assertEqual(self.names(self.plan()), ["Gaps"], "a file taken away puts its step back")

    def test_ideate_asks_once_for_every_decision_and_never_moves_past_an_open_one(self):
        self.put("inception/intent.md", "inception/requirements.md", "inception/user-stories.md", "inception/units-of-work.md")
        self.gates("| G1 | 2026-01-01 | approved | Lan (PO) | all | x | |\n")
        note = "# Design note\nStatus: Draft\n\n## Decisions\n\n| ID | Decision | Drives | Tier 3 | ADR needed | Status | Choice | ADR |\n|---|---|---|---|---|---|---|---|\n"
        self.assertEqual((self.plan()["gate"], self.plan()["stop"]["name"]), ("G2", "decisions"))
        self.write(self.D + "construction/design-note.md", note + "| D-1 | x | FR-001 | yes | yes | open | - | - |\n")
        self.assertEqual(len(self.plan()["now"]), 1, "an open decision still needs its options")
        self.write(self.D + "construction/design-note.md", note + "| D-1 | x | FR-001 | yes | yes | proposed | A | - |\n")
        self.assertEqual((self.plan()["now"], self.plan()["stop"]["name"]), ([], "decisions"))
        self.round("decisions")
        self.assertEqual(self.names(self.plan())[0], "Record the choices and their ADRs", "answered, but not written down yet")
        self.write(self.D + "construction/design-note.md", note + "| D-1 | x | FR-001 | yes | yes | chosen | A | ADR-0001 |\n")
        self.assertEqual(self.names(self.plan("--ui", "yes"))[0], "Design")
        self.assertEqual(self.names(self.plan("--ui", "no")), ["Domain model and contract", "Threat model", "Test plan", "Test cases", "One spec per unit", "Task breakdown"])
        self.put("construction/UOW-1/domain-model.md", "construction/UOW-1/spec.md", "construction/threat-model.md", "construction/tasks.md", "qa/test-plan.md", "qa/test-cases.md")
        p = self.plan()
        self.assertEqual((p["now"], p["stop"], p["state"]), ([], None, "fix"))

    def test_a_small_change_has_one_round_and_the_lane_is_remembered(self):
        p = self.plan("--lane", "small")
        self.assertEqual((len(p["now"]), p["stop"]["name"]), (5, "review"))
        self.assertEqual(self.plan()["lane"], "small")

    def test_a_feature_begun_step_by_step_is_not_asked_again(self):
        self.put("inception/intent.md", "inception/requirements.md")
        self.assertNotIn("questions", [self.plan()["stop"]["name"]])

    def test_rounds_need_a_person_one_at_a_time_and_are_measured(self):
        run = lambda *a: self.ws("aidlc_run.py", *a, "--root", "001")
        for who in ("Claude", "", "<name>", "the agent"):
            self.ws("aidlc_run.py", "asked", "--root", "001", "--round", "questions", "--items", "x")
            self.assertEqual(run("answered", "--round", "questions", "--by", who)[0], 1, who)
        self.assertIn("one round at a time", run("asked", "--round", "extra", "--items", "x")[1])
        self.assertIn("is not waiting", run("answered", "--round", "review", "--by", "Lan")[1])
        self.edit(self.D + "run.md", S.table_rows(S.read(os.path.join(self.F, "run.md")), "^questions$")[0]["asked"], "2026-01-01T09:00")
        self.assertEqual(run("answered", "--round", "questions", "--by", "Lan")[0], 0)
        text = S.read(os.path.join(self.F, "run.md"))
        self.write(self.D + "run.md", text.replace(text.split("| Lan | ")[1].split(" ")[0], "2026-01-01T11:30"))
        self.assertIn("| Rounds asked in runs / hours waited for a person | 1 / 2.5 |", self.ws("aidlc_metrics.py", "--root", "001")[1])
        self.assertEqual(run("asked", "--round", "extra", "--items", "restricted data")[0], 0)
        self.assertEqual((self.plan()["state"], self.plan()["stop"]["name"]), ("waiting", "extra"))

    def test_a_run_ends_at_g2_and_repeats_a_rejection(self):
        self.gates("| G1 | 2026-01-01 | approved | Lan | a | x | |\n| G2 | 2026-01-02 | approved | Lan | a | x | |\n")
        self.assertIn("/aidlc-develop 001", self.plan()["say"])
        self.gates("| G1 | 2026-01-01 | rejected | Lan | a | x | no error cases |\n")
        for rel in ("intent", "requirements", "user-stories", "units-of-work", "gap-analysis", "validation", "requirements-brief"):
            self.put(f"inception/{rel}.md")
        self.edit(self.D + "inception/requirements.md", "## 8. Open questions", "## 9. Risks\n| ID | Risk |\n|---|---|\n| RK-01 | x |\n\n## 8. Open questions")
        self.assertIn("rejected on 2026-01-01 (no error cases)", self.plan()["say"])


class Readers(Fixture):
    def test_ids_expand_ranges_and_keep_criteria_apart_from_stories(self):
        self.assertEqual(sorted(S.ids("tc", "TC-030..TC-032, TC-040")), ["TC-030", "TC-031", "TC-032", "TC-040"])
        self.assertEqual(S.ids("us", "US-001, US-002.3"), ["US-001"])
        self.assertEqual(S.ids("ac", "US-001, US-002.3, 002/US-009.1"), ["US-002.3"])

    def test_feature_is_read(self):
        st = S.stories(self.F)
        self.assertEqual(list(st["US-001"]["acs"]), ["US-001.1", "US-001.2"])
        self.assertEqual(st["US-001"]["traces"], ["FR-001", "NFR-001"])
        self.assertEqual(S.units(self.F)["UOW-1"]["stories"], ["US-001"])
        self.assertEqual([t["covers"] for t in S.test_cases(self.F)][2], ["US-001.2", "NFR-001"])
        self.assertEqual(S.open_questions(self.F), [])
        self.assertEqual(os.path.basename(S.resolve_feature("001", os.path.dirname(self.F))), "001-demo")


class Trace(Fixture):
    def test_complete_chain_passes(self):
        code, out = self.ws("aidlc_trace.py", "--root", "001", "--strict")
        self.assertEqual(code, 0, out)
        self.assertIn("Result: PASS", out)
        self.assertIn("| AC → test case | 2/2 | 100% |", out)

    def test_a_criterion_without_a_test_case_is_a_gap(self):
        self.edit("aidlc/specs/001-demo/qa/test-cases.md", "| US-001.2, NFR-001 |", "| NFR-001 |")
        code, out = self.ws("aidlc_trace.py", "--root", "001", "--strict")
        self.assertEqual(code, 1, out)
        self.assertIn("US-001.2", out.split("Result:")[1])

    def test_owner_notes_turn_a_gap_into_not_applicable(self):
        self.write("aidlc/specs/001-demo/design/screens/UOW-1/SCR-001-list.md", "# SCR-001\nNo criteria here.\n")
        self.write("aidlc/specs/001-demo/construction/UOW-1/openapi.yaml",
                   "paths:\n  /x:\n    get:\n      operationId: other\n      x-story: [US-009]\n")
        code, out = self.ws("aidlc_trace.py", "--root", self.F)
        self.assertIn("| AC → screen | 0/2 | 0% |", out)
        self.assertIn("| story → API operation | 0/1 | 0% |", out)
        self.write("aidlc/specs/001-demo/design/flows.md", "- US-001: no screen (the API does it)\n")
        self.write("aidlc/specs/001-demo/construction/trace-notes.md", "- US-001: no API (a batch job)\n")
        code, out = self.ws("aidlc_trace.py", "--root", self.F)
        self.assertNotIn("AC → screen", out)
        self.assertNotIn("story → API operation", out)
        self.assertIn("no screen: US-001; no API: US-001.", out)
        self.edit("aidlc/specs/001-demo/inception/requirements.md", "| Must | intent |\n",
                  "| Must | intent |\n| FR-099 | Build the units in order. | Must | intent |\n")
        code, out = self.ws("aidlc_trace.py", "--root", self.F)
        self.assertIn("| FR → story | 1/2 | 50% |", out)
        self.write("aidlc/specs/001-demo/inception/trace-notes.md", "- FR-099: no story (a build-order constraint)\n")
        code, out = self.ws("aidlc_trace.py", "--root", self.F)
        self.assertIn("| FR → story | 1/1 | 100% |", out)
        self.assertIn("no story: FR-099;", out)
        self.write("aidlc/specs/001-demo/construction/trace-notes.md", "- UOW-1: no unit design (docs only)\n")
        code, out = self.ws("aidlc_status.py", "--root", self.F)
        self.assertIn("(+1 need none)", out)

    def test_status_flags_a_todo_task_a_commit_names(self):
        git = lambda *a: subprocess.run(["git", "-C", self.tmp, "-c", "user.name=t", "-c", "user.email=t@t",
                                         *a], capture_output=True, text=True, check=True)
        git("init", "-q", "-b", "main")
        git("add", "-A")
        git("commit", "-q", "-m", "Specs")
        self.write("app.txt", "x\n")
        git("add", "-A")
        git("commit", "-q", "-m", "Gateway: fix T-002 typo in another feature")  # bare ID, no spec file: not ours
        code, out = self.ws("aidlc_status.py", "--root", self.F)
        self.assertNotIn("may have drifted", out)
        self.write("app.txt", "y\n")
        git("add", "-A")
        git("commit", "-q", "-m", "Cancel button on the order page\n\nTask: 001/T-002\nTask: 001/T-001")
        code, out = self.ws("aidlc_status.py", "--root", self.F)
        self.assertIn("Task status may have drifted: T-002 (", out)
        self.assertNotIn("T-001 (", out)  # done already: no drift

    def test_impact_lists_what_cites_an_id(self):
        code, out = self.ws("aidlc_trace.py", "--root", "001", "--id", "US-001.2")
        self.assertEqual(code, 0, out)
        self.assertIn("**test cases:** TC-003", out)
        self.assertIn("T-001 (done)", out)
        self.assertIn("qa/test-cases.md", out)


class Gate(Fixture):
    def test_g1_and_g2_packs_are_ready(self):
        for gate in ("G1", "G2"):
            code, out = self.ws("aidlc_gate.py", gate, "--root", "001")
            self.assertEqual(code, 0, out)
            self.assertNotIn("| FAIL |", out)
            self.assertIn("Only a row in the gate log is an approval", out)

    def test_g2_fails_without_g1_and_never_writes_the_log(self):
        self.edit("aidlc/specs/001-demo/gates.md", "| G1 | 2026-01-01 | approved |", "| G1 | 2026-01-01 | rejected |")
        before = S.read(os.path.join(self.F, "gates.md"))
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001")
        self.assertEqual(code, 1, out)
        self.assertIn("| G1 Requirements Signoff approved | FAIL |", out)
        self.assertEqual(before, S.read(os.path.join(self.F, "gates.md")))

    def test_g5_fails_on_an_open_high_threat(self):
        self.edit("aidlc/specs/001-demo/construction/threat-model.md", "| TC-003 | - | mitigated |", "| TC-003 | - | open |")
        code, out = self.ws("aidlc_gate.py", "G5", "--root", "001")
        self.assertEqual(code, 1)
        self.assertIn("| No open High threat | FAIL | TM-001 |", out)


    def test_all_shows_the_open_gates_on_one_page(self):
        code, out = self.ws("aidlc_gate.py", "all", "--root", "001")
        self.assertNotIn("## G1", out)  # already approved
        self.assertIn("## G3 Code Review", out)
        self.assertIn("## G4 Release Readiness", out)
        self.assertNotIn("Built before", out)

    def test_a_build_without_g2_is_reported_everywhere(self):
        self.write("aidlc/specs/001-demo/gates.md", "# Gate log\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n")
        self.write("aidlc/specs/001-demo/construction/tasks.md",
                   "# Tasks\n\n| ID | Task | Stories | Depends on | Status |\n|---|---|---|---|---|\n| T-001 | Cancel | US-001 | - | done |\n")
        self.assertEqual(S.built_before_freeze(self.F), "no G2 approval")  # also in the small-change table
        self.assertIn("Built before Spec Freeze", self.ws("aidlc_status.py", "--root", "001")[1])
        self.assertIn("| Built before Spec Freeze (R1) | no G2 approval |", self.ws("aidlc_metrics.py", "--root", "001")[1])
        code, out = self.ws("aidlc_gate.py", "all", "--root", "001")
        self.assertIn("Decided before the build (R1)", out)
        self.assertIn("after the build;", out)

    def test_g2_after_the_first_result_or_the_build_is_late(self):
        self.write("aidlc/specs/001-demo/construction/tasks.md",
                   "# Tasks\n\n| ID | Task | Depends on | Status |\n|---|---|---|---|\n| T-001 | Cancel | - | done |\n")
        self.write("aidlc/specs/001-demo/qa/results.csv", "run,date,tc,result\nR1,2026-01-03,TC-001,PASS\n")
        self.assertEqual(S.built_before_freeze(self.F), "")  # same day: files can't tell, so no claim
        self.write("aidlc/specs/001-demo/qa/results.csv", "run,date,tc,result\nR1,2026-01-02,TC-001,PASS\n")
        self.assertIn("first test result on 2026-01-02", S.built_before_freeze(self.F))

    def test_g2_names_only_the_proposed_adrs_this_feature_cites(self):
        self.write("aidlc/specs/system/adr/0002-other.md", "# ADR-0002: Other\n\nStatus: proposed\n")
        self.assertNotIn("ADR-0002", self.ws("aidlc_gate.py", "G2", "--root", "001")[1])
        self.write("aidlc/specs/001-demo/construction/notes.md", "See ADR-0002.\n")
        self.assertIn("proposed: ADR-0002", self.ws("aidlc_gate.py", "G2", "--root", "001")[1])

    def git(self, *args):
        subprocess.run(["git", "-C", self.tmp, "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)

    def test_merge_lists_what_the_branch_lacks_and_blocks_only_when_strict(self):
        self.git("init", "-q", "-b", "main"); self.git("add", "-A"); self.git("commit", "-qm", "base")
        self.git("checkout", "-qb", "feature/001-demo")
        out = self.ws("aidlc_gate.py", "merge", "--base", "main")[1]
        self.assertIn("(0 changed files against main)", out)
        self.assertIn("No feature and no code changes", out)
        self.write("services/orders/a.ts", "x\n")
        code, out = self.ws("aidlc_gate.py", "merge", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("no feature folder does", out)
        self.write("aidlc/specs/001-demo/construction/tasks.md",
                   "# Tasks\n\n| ID | Task | Depends on | Status |\n|---|---|---|---|\n| T-001 | Cancel | - | done |\n")
        code, out = self.ws("aidlc_gate.py", "merge", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("G3 Code Review is not approved", out)
        self.assertNotIn("G2 Spec Freeze is not approved", out)
        self.assertEqual(self.ws("aidlc_gate.py", "merge", "--base", "main", "--strict")[0], 1)
        self.assertEqual(self.ws("aidlc_gate.py", "merge", "--base", "nowhere")[0], 1)

    def test_merge_says_when_code_changes_but_no_task_is_done(self):
        self.git("init", "-q", "-b", "main"); self.git("add", "-A"); self.git("commit", "-qm", "base")
        self.git("checkout", "-qb", "feature/002-two")
        self.write("services/orders/a.ts", "x\n")
        self.write("aidlc/specs/002-two/construction/tasks.md",
                   "# Tasks\n\n| ID | Task | Depends on | Status |\n|---|---|---|---|\n| T-001 | Two | - | todo |\n")
        self.assertIn("no task of 002 is done", self.ws("aidlc_gate.py", "merge", "--base", "main")[1])

    def test_g3_reads_every_tests_folder(self):
        self.write("a/x.spec.ts", "it('US-001.1 cancels')\n")
        self.write("b/y.spec.ts", "it('US-001.2 is not found')\n")
        one = self.ws("aidlc_gate.py", "G3", "--root", "001", "--tests", "a")[1]
        self.assertIn("Covered 1/2 criteria", one)
        both = self.ws("aidlc_gate.py", "G3", "--root", "001", "--tests", "a", "b")[1]
        self.assertIn("| Criteria have tests in code | PASS |", both)

    def test_g4_says_when_results_are_from_other_code(self):
        self.git("init", "-q", "-b", "main"); self.git("add", "-A"); self.git("commit", "-qm", "base")
        sha = subprocess.run(["git", "-C", self.tmp, "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip()
        def pack(build):
            self.write("aidlc/specs/001-demo/qa/results.csv", f"run,date,tc,result,build\nR1,2026-01-04,TC-001,PASS,{build}\n")
            return next(l for l in self.ws("aidlc_gate.py", "G4", "--root", "001")[1].splitlines() if "Results are from this code" in l)
        self.assertIn("| PASS |", pack(sha))
        self.assertIn("not in this branch's history", pack("abcdef1"))
        self.assertIn("tested before the commit", pack(sha + "+uncommitted"))
        self.write("services/orders/a.ts", "x\n"); self.git("add", "-A"); self.git("commit", "-qm", "more")
        self.assertIn("1 code file(s) changed since", pack(sha))

    def test_status_reads_the_features_of_other_worktrees(self):
        self.git("init", "-q", "-b", "main"); self.git("add", "-A"); self.git("commit", "-qm", "base")
        other = self.tmp + "-002"
        self.addCleanup(shutil.rmtree, other, True)
        self.git("worktree", "add", "-q", "-b", "feature/002-two", other)
        shutil.copytree(os.path.join(other, "aidlc", "specs", "001-demo"), os.path.join(other, "aidlc", "specs", "002-two"))
        self.assertNotIn("002-two", self.ws("aidlc_status.py")[1])
        out = self.ws("aidlc_status.py", "--worktrees")[1]
        self.assertIn(f"| 002-two | {os.path.basename(other)} |", out)
        self.assertEqual(out.count("| 001-demo |"), 1)


class Doctor(Fixture):
    def test_clean_specs_pass(self):
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 0, out)

    def test_validated_without_a_gate_is_an_error(self):
        self.write("aidlc/specs/001-demo/qa/release-readiness.md", "# Readiness\nStatus: Validated on 2026-01-06\n")
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 1)
        self.assertIn("says Validated, but the gate log has no approved G4", out)

    def test_duplicate_adr_number_and_unnamed_approver_are_errors(self):
        self.write("aidlc/specs/system/adr/0001-use-redis.md", "# ADR-0001: Use Redis\n\nStatus: proposed\n")
        self.edit("aidlc/specs/001-demo/gates.md", "Lan (PO) | cycle 1", "the AI | cycle 1")
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 1)
        self.assertIn("number 0001 is used twice", out)
        self.assertIn("is not a named person (R4)", out)

    def test_reference_to_a_missing_id_is_an_error(self):
        self.edit("aidlc/specs/001-demo/qa/test-cases.md", "| TC-002 | US-001.1 |", "| TC-002 | US-009.4 |")
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 1)
        self.assertIn("TC-002 covers US-009.4, which does not exist", out)

    @unittest.skipUnless(os.path.isfile(os.path.join(SKILLS, "aidlc-code-review", "references", "learned-rules.md")),
                         "the framework's own source: the installer writes learned-rules.md, and test_install.py runs this there")
    def test_installed_framework_is_consistent(self):
        code, out = self.ws("aidlc_doctor.py", "--scope", "framework")
        self.assertEqual(code, 0, out)

    def test_sync_mirror_copies_and_then_matches(self):
        self.write("fw/skills/aidlc-demo/SKILL.md", "---\nname: aidlc-demo\ndescription: demo\n---\n")
        os.makedirs(os.path.join(self.tmp, "fw", "agents"))
        os.makedirs(os.path.join(self.tmp, "copy"))
        self.edit("aidlc/config.toml", f'skills_dir = "{SKILLS}"', 'skills_dir = "fw/skills"')
        self.edit("aidlc/config.toml", f'agents_dir = "{AGENTS}"', 'agents_dir = "fw/agents"')
        self.edit("aidlc/config.toml", "mirror_dirs = []", 'mirror_dirs = ["copy"]')
        code, out = self.ws("aidlc_doctor.py", "--scope", "framework")
        self.assertIn("copy/skills differs from fw/skills", out)
        self.assertEqual(self.ws("aidlc_doctor.py", "--sync-mirror")[0], 0)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "copy", "skills", "aidlc-demo", "SKILL.md")))
        self.assertNotIn("differs", self.ws("aidlc_doctor.py", "--scope", "framework")[1])


class ChangeRequest(Fixture):
    def cr(self, *args):
        return self.run_script("aidlc-change-request", "cr_tool.py", *args)

    def test_a_change_request_needs_a_named_person(self):
        code, out = self.cr("new", "--root", "001", "Window becomes 30 minutes", "--driver", "support data", "--ids", "US-001.1")
        self.assertEqual(code, 0, out)
        log = S.read(os.path.join(self.F, "inception", "change-requests.md"))
        self.assertIn("| CR-001 |", log)
        self.assertIn("test cases TC-001, TC-002", log)
        self.assertIn("| proposed | - |", log)
        code, out = self.cr("status", "--root", "001", "CR-001", "approved")
        self.assertNotEqual(code, 0)
        self.assertIn("R4", out)
        self.assertEqual(self.cr("status", "--root", "001", "CR-001", "built")[0] != 0, True)  # not approved yet
        self.assertEqual(self.cr("status", "--root", "001", "CR-001", "approved", "--by", "Lan (PO)")[0], 0)
        code, out = self.cr("check", "--root", "001")
        self.assertEqual(code, 0, out)
        self.assertIn("approved, not built yet", out)

    def test_check_lists_results_older_than_the_change(self):
        self.write("aidlc/specs/001-demo/inception/change-requests.md",
                   "| CR | Date | Change | Driver | Affects | Status | Approved by | Notes |\n|---|---|---|---|---|---|---|---|\n"
                   "| CR-001 | 2026-01-10 | Window 30 min | data | US-001.1 | built | Lan (PO), 2026-01-10 | |\n")
        code, out = self.cr("check", "--root", "001")
        self.assertIn("2 test case(s) passed before the change and need a new run: TC-001, TC-002", out)

    def test_impact_names_the_checks_to_rerun(self):
        code, out = self.cr("impact", "--root", "001", "--ids", "NFR-001", "--contract")
        self.assertEqual(code, 0, out)
        self.assertIn("TC-003", out)
        self.assertIn("the Architect co-approves", out)


class TestProof(Fixture):
    """IDs repeat in every feature: a test proves only the feature it names."""

    def setUp(self):
        super().setUp()
        self.write("aidlc/specs/002-other/gates.md", "# Gate log\n")

    def refs(self, text):
        self.write("e2e/a.spec.ts", text)
        weak = set()
        return set(S.code_tests([os.path.join(self.tmp, "e2e")], self.F, weak=weak)), weak

    def test_an_id_belongs_to_the_feature_its_line_names(self):
        self.assertEqual(self.refs("it('001/US-001.1 US-001.2 cancels')\n"), ({"US-001.1", "US-001.2"}, set()))
        self.assertEqual(self.refs("it('002/US-001.1 other')\n"), (set(), set()))

    def test_a_feature_named_above_covers_the_lines_below_until_the_next_one(self):
        text = "describe('other (002)')\n it('US-001.1')\ndescribe('cancel (001)')\n it('US-001.2')\n"
        self.assertEqual(self.refs(text), ({"US-001.2"}, set()))

    def test_a_link_to_another_feature_does_not_move_the_lines_below(self):
        self.assertEqual(self.refs("// (001)\n// see 002/DEF-0001\nit('US-001.1')\n"), ({"US-001.1"}, set()))

    def test_no_feature_named_counts_but_is_reported(self):
        self.assertEqual(self.refs("it('TC-002 US-001.1 (404)')\n"), ({"US-001.1"}, {"US-001.1"}))
        _, out = self.ws("aidlc_trace.py", "--root", "001", "--tests", "e2e")
        self.assertIn("Weak proof: 1 criteria", out)

    def test_the_g3_checker_reads_several_folders_and_follows_the_same_rule(self):
        self.write("e2e/a.spec.ts", "it('001/US-001.1')\n")
        self.write("smoke/b.sh", "# 002/US-001.2\n")
        args = ("--stories", "aidlc/specs/001-demo/inception/user-stories.md", "--tests", "e2e", "smoke")
        code, out = self.run_script("aidlc-tdd-acceptance", "ac_test_coverage.py", *args)
        self.assertEqual(code, 1, out)
        self.assertIn("Covered 1/2", out)
        self.write("smoke/b.sh", "# 001/US-001.2\n")
        self.assertEqual(self.run_script("aidlc-tdd-acceptance", "ac_test_coverage.py", *args)[0], 0)

    def test_the_g3_checker_reads_criteria_written_without_the_heading(self):
        stories = "aidlc/specs/001-demo/inception/user-stories.md"
        self.edit(stories, "**Acceptance criteria**\n", "")
        self.write("e2e/a.spec.ts", "it('001/US-001.1')\n")
        code, out = self.run_script("aidlc-tdd-acceptance", "ac_test_coverage.py", "--stories", stories, "--tests", "e2e")
        self.assertEqual(code, 1, out)
        self.assertIn("Covered 1/2", out)

    def test_the_g3_checker_fails_when_no_criterion_can_be_read(self):
        stories = "aidlc/specs/001-demo/inception/user-stories.md"
        self.edit(stories, "**Acceptance criteria**\n", "")
        self.edit(stories, "1. Given an order", "1. An order")
        self.edit(stories, "2. Given another", "2. Another")
        self.write("e2e/a.spec.ts", "it('001/US-001.1')\n")
        code, out = self.run_script("aidlc-tdd-acceptance", "ac_test_coverage.py", "--stories", stories, "--tests", "e2e")
        self.assertEqual(code, 1, out)
        self.assertIn("no criterion in scope could be read", out)

    def test_a_mistyped_tests_folder_is_an_error_not_a_gap(self):
        code, out = self.ws("aidlc_trace.py", "--root", "001", "--tests", "e2e,smoke")
        self.assertEqual(code, 2)
        self.assertIn("no such tests folder: e2e,smoke", out)


class Numbering(Fixture):
    """Features are built in parallel: a number is free only if no worktree and no branch has it."""

    def git(self, *args, cwd=None):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=cwd or self.tmp,
                       check=True, capture_output=True)

    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-qm", "start")
        # a branch with feature 004 and ADR-0006, and a worktree with an uncommitted 007 and port 3001
        self.git("checkout", "-qb", "feature/004-wish")
        self.write("aidlc/specs/004-wish/gates.md", "# Gate log\n")
        self.write("aidlc/specs/system/adr/0006-wish.md", "# ADR-0006: Wish\n\nStatus: proposed\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "wish")
        self.git("checkout", "-q", "main")
        self.other = self.tmp + "-other"
        self.addCleanup(shutil.rmtree, self.other, ignore_errors=True)
        self.git("worktree", "add", "-q", "-b", "feature/007-gift", self.other)
        os.makedirs(os.path.join(self.other, "aidlc", "specs", "007-gift"))
        with open(os.path.join(self.other, "aidlc", "config.toml"), "a") as f:
            f.write('[[services]]\nname = "gift"\nport = 3001\n')

    def test_next_looks_at_worktrees_and_branches(self):
        _, out = self.ws("aidlc_config.py", "next")
        self.assertRegex(out, r"feature\s+008 .*demo-008, host ports 20800-20899")
        self.assertRegex(out, r"ADR\s+0007")
        self.assertRegex(out, r"service port\s+3002")

    def test_a_new_feature_and_a_new_adr_take_the_free_numbers(self):
        self.ws("aidlc_config.py", "new-feature", "gift card")
        self.assertTrue(os.path.isdir(os.path.join(self.tmp, "aidlc", "specs", "008-gift-card")))
        self.run_script("aidlc-adr-records", "adr_new.py", "aidlc/specs/system/adr", "Use a queue")
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "aidlc", "specs", "system", "adr", "0007-use-a-queue.md")))

    def test_doctor_warns_about_a_number_another_branch_uses(self):
        self.assertNotIn("**parallel**", self.ws("aidlc_doctor.py", "--scope", "specs")[1])
        self.write("aidlc/specs/system/adr/0006-queue.md", "# ADR-0006: Queue\n\nStatus: proposed\n")
        self.write("aidlc/specs/007-queue/gates.md", "# Gate log\n")
        _, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertIn("ADR 0006 is 0006-queue.md here but also 0006-wish.md (feature/004-wish)", out)
        self.assertIn("feature 007 is 007-queue here but also 007-gift", out)


class RootOption(Fixture):
    def test_every_checker_takes_the_feature_number(self):
        for skill, script in (("aidlc-test-case-design", "tc_check.py"), ("aidlc-task-breakdown", "tasks_check.py")):
            code, out = self.run_script(skill, script, "--root", "001")
            self.assertEqual(code, 0, out)
        out = self.run_script("aidlc-design-traceability", "design_trace.py", "--root", "001")[1]
        self.assertIn("US-001.1", out)

    def test_paths_still_work_and_a_missing_one_is_named(self):
        F = "aidlc/specs/001-demo/"
        code, out = self.run_script("aidlc-test-case-design", "tc_check.py", F + "qa/test-cases.md",
                                    "--stories", F + "inception/user-stories.md")
        self.assertEqual(code, 0, out)
        code, out = self.run_script("aidlc-test-case-design", "tc_check.py", F + "qa/test-cases.md")
        self.assertEqual(code, 2)
        self.assertIn("give --root NNN, or: stories", out)


class ThreatModel(Fixture):
    def check(self):
        return self.run_script("aidlc-threat-model", "threat_check.py", "--root", "001")

    def test_proven_mitigations_pass(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("Result: PASS", out)

    def test_unproven_or_unowned_rows_fail(self):
        rel = "aidlc/specs/001-demo/construction/threat-model.md"
        self.edit(rel, "| TC-003 | - | mitigated |", "| TC-099 | - | mitigated |")
        self.edit(rel, "| T-001 | - | mitigated |", "| - | - | accepted |")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("TM-001: Verified by TC-099, which is not in this feature", out)
        self.assertIn("TM-002: accepted, but no owner is named", out)


class RetroAndMetrics(Fixture):
    def test_retro_starts_with_facts_and_checks_actions(self):
        retro = lambda *a: self.run_script("aidlc-retrospective", "retro_new.py", "--root", "001", *a)
        self.assertEqual(retro("--scope", "UOW-1")[0], 0)
        path = os.path.join(self.F, "operations", "retro.md")
        text = S.read(path)
        self.assertIn("| Test cases / run / pass rate | 3 / 3 / 100% |", text)
        self.assertNotIn("{facts}", text)
        self.assertNotEqual(retro()[0], 0)  # does not overwrite
        self.write("aidlc/specs/001-demo/operations/retro.md",
                   text.replace("| <name> | <T-nnn, ADR-nnnn, CR-nnn, FB-nnn, PR or commit> | proposed |", "| - | - | done |"))
        code, out = retro("--check")
        self.assertEqual(code, 1)
        self.assertIn("RA-1: done, but has no owner", out)

    def test_metrics_count_the_files(self):
        code, out = self.ws("aidlc_metrics.py")
        self.assertEqual(code, 0, out)
        self.assertIn("| Days G1 → G2 (spec) | 2 |", out)
        self.assertIn("| Pass rate (target > 95%) | 100% |", out)
        self.assertIn("| Threats open / total | 0 / 2 |", out)

    def test_status_lists_the_new_steps(self):
        code, out = self.ws("aidlc_status.py", "--root", self.F)
        self.assertEqual(code, 0, out)
        self.assertIn("| 2 Ideate | Threat model (optional) | validated | 2 threats, 0 open |", out)
        self.assertIn("Retrospective (optional)", out)


class Audit(Fixture):
    """aidlc-audit on a made-up transcript: one skill run with a subagent, one status run, one unrelated turn."""

    def transcript(self):
        def rec(t, kind, content, mid=None, usage=None, side=False):
            r = {"type": kind, "timestamp": f"2026-01-05T10:{t:02d}:00Z", "isSidechain": side, "sessionId": "s1"}
            r["message"] = {"role": kind, "content": content}
            if mid:
                r["message"].update({"id": mid, "model": "m1", "usage": usage})
            return r
        u = lambda out: {"input_tokens": 10, "output_tokens": out, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
        skill = [{"type": "tool_use", "id": "tu1", "name": "Skill", "input": {"skill": "aidlc-test-case-design", "args": "001"}}]
        agent = [{"type": "tool_use", "id": "tu2", "name": "Agent", "input": {"subagent_type": "x"}}]
        main = [
            rec(0, "user", "design the test cases"),
            rec(1, "assistant", skill, "a1", u(100)),
            rec(2, "user", [{"type": "tool_result", "tool_use_id": "tu1", "content": "ok"}]),
            rec(3, "assistant", agent, "a2", u(100)),
            rec(4, "user", [{"type": "tool_result", "tool_use_id": "tu2", "content": "boom", "is_error": True}]),
            rec(5, "user", "yes, use defaults"),
            rec(6, "assistant", [{"type": "text", "text": "done"}], "a3", u(100)),
            rec(7, "user", "<command-name>/aidlc</command-name><command-args></command-args>"),
            rec(8, "assistant", [{"type": "text", "text": "status"}], "a4", u(100)),
            rec(9, "user", "now fix the website"),
            rec(10, "assistant", [{"type": "text", "text": "fixed"}], "a5", u(600)),
            rec(11, "user", "tidy the framework"),
            rec(12, "assistant", [{"type": "tool_use", "id": "tu3", "name": "Edit",
                                   "input": {"file_path": "/repo/.claude/skills/x/SKILL.md"}}], "a6", u(100)),
            {"type": "cost-state", "modelUsage": {"m1": {"inputTokens": 70, "outputTokens": 1200, "costUSD": 6.07}}},
        ]
        d = os.path.join(self.tmp, "transcripts")
        self.write("transcripts/s1.jsonl", "\n".join(__import__("json").dumps(r) for r in main) + "\n")
        self.write("transcripts/s1/subagents/agent-x.meta.json", '{"toolUseId": "tu2"}')
        self.write("transcripts/s1/subagents/agent-x.jsonl", __import__("json").dumps(rec(3, "assistant", [], "b1", u(100), side=True)) + "\n")
        return d

    def audit(self, *args):
        return self.run_script("aidlc-audit", "audit.py", *args)

    def test_runs_are_cut_priced_and_kept_private(self):
        code, out = self.audit("collect", "--transcripts", self.transcript())
        self.assertEqual(code, 0, out)
        rows = list(__import__("csv").DictReader(open(os.path.join(self.tmp, "aidlc", "audit", "runs.csv"))))
        self.assertEqual([r["name"] for r in rows], ["aidlc-test-case-design", "aidlc"])
        tc, st = rows
        self.assertEqual((tc["feature"], tc["phase"], tc["subagents"], tc["tool_errors"], tc["user_turns"]),
                         ("001", "2 Ideate", "1", "1", "1"))
        self.assertEqual(tc["output_tokens"], "400")  # 3 messages + the subagent's one
        self.assertAlmostEqual(float(tc["cost_usd"]), 2.04, places=2)  # 4 messages x 510 weighted tokens, at $5.56 / 5560 weighted tokens
        self.assertEqual(st["output_tokens"], "100")  # the status run ends at the next prompt
        data = open(os.path.join(self.tmp, "aidlc", "audit", "runs.csv")).read()
        self.assertNotIn("use defaults", data)
        sess = next(__import__("csv").DictReader(open(os.path.join(self.tmp, "aidlc", "audit", "sessions.csv"))))
        self.assertEqual(sess["cost_usd"], "6.07")
        self.assertEqual(sess["framework_cost_usd"], "0.51")  # the .claude/ edit outside any run (AR-5)

    def rows(self):
        with open(os.path.join(self.tmp, "aidlc", "audit", "runs.csv")) as f:
            return list(__import__("csv").DictReader(f))

    def test_a_forked_session_counts_once(self):
        d = self.transcript()
        shutil.copy(os.path.join(d, "s1.jsonl"), os.path.join(d, "s2.jsonl"))
        code, out = self.audit("collect", "--transcripts", d)
        self.assertIn("1 only copies of another", out)
        self.assertEqual(len(self.rows()), 2)

    def test_spec_work_without_a_skill_is_a_run_and_not_part_of_the_share(self):
        rec = lambda t, kind, content, mid=None: {"type": kind, "timestamp": f"2026-01-06T10:{t:02d}:00Z", "gitBranch": "feature/other",
                                                  "message": {"role": kind, "content": content, **({"id": mid, "model": "m1", "usage": {
                                                      "input_tokens": 0, "output_tokens": 100}} if mid else {})}}
        edit = [{"type": "tool_use", "id": "e", "name": "Write", "input": {"file_path": "/r/aidlc/specs/001-demo/inception/intent.md"}}]
        d = self.transcript()
        self.write("transcripts/s3.jsonl", "\n".join(__import__("json").dumps(r) for r in [
            rec(0, "user", "act as all roles and build it"), rec(1, "assistant", edit, "z1")]) + "\n")
        self.audit("collect", "--transcripts", d)
        run = next(r for r in self.rows() if r["name"] == "(no skill)")
        self.assertEqual((run["feature"], run["phase"], run["cost_usd"]), ("001", "No skill", ""))
        self.assertAlmostEqual(float(run["cost_est_usd"]), 0.5, places=1)  # m1's rate from the session that has a cost record
        code, out = self.audit("report")
        self.assertIn("on spec folders without a skill: unpriced", out)  # unknown is never $0.00; the estimate is in Total
        self.assertIn("~$", out)
        self.assertNotIn("skills not loaded", out)  # 001 also has a run of an Ideate skill

    def test_report_and_review(self):
        self.audit("collect", "--transcripts", self.transcript())
        self.write("aidlc/config.toml", open(os.path.join(self.tmp, "aidlc", "config.toml")).read()
                   + "[audit]\nmax_tool_error_rate = 0.1\nmin_aidlc_share = 0.9\n")
        code, out = self.audit("report")
        self.assertEqual(code, 0, out)
        self.assertIn("| aidlc-test-case-design | 2 Ideate | 1 |", out)
        self.assertIn("work outside AI-DLC", out)
        code, out = self.audit("review")
        self.assertEqual(code, 0, out)
        review = glob_one(os.path.join(self.tmp, "aidlc", "audit", "reviews", "AR-*.md"))
        text = open(review).read()
        self.assertIn("## 5. Actions", text)
        self.assertNotIn("{report}", text)
        code, out = self.audit("review", "--check", review)
        self.assertEqual(code, 0, out)
        self.write(os.path.relpath(review, self.tmp), text.replace("| <name> | <PR, commit, T-nnn, ADR-nnnn> | proposed |", "| - | - | done |"))
        code, out = self.audit("review", "--check", review)
        self.assertEqual(code, 1)
        self.assertIn("AR-1: done, but has no owner", out)

    def boundary_transcript(self):
        """A skill run with off-topic, ID-named and test-running turns, then a Develop run that changes branch."""
        import json
        n = [0]
        def rec(kind, content, branch, out=0, tools=()):
            n[0] += 1
            r = {"type": kind, "timestamp": f"2026-01-06T10:{n[0]:02d}:00Z", "isSidechain": False, "gitBranch": branch,
                 "message": {"role": kind, "content": content}}
            if kind == "assistant":
                r["message"].update({"id": f"m{n[0]}", "model": "m1", "usage": {"input_tokens": 0, "output_tokens": out}})
                r["message"]["content"] = [{"type": "tool_use", "id": f"t{n[0]}{i}", "name": nm, "input": inp}
                                           for i, (nm, inp) in enumerate(tools)] or content
            return r
        skill = ("Skill", {"skill": "aidlc-test-strategy"})
        edit = ("Edit", {"file_path": "/repo/frontend/home.tsx"})
        recs = [
            rec("user", "plan the tests", "feature/demo"),
            rec("assistant", None, "feature/demo", 10, [skill, ("Read", {"file_path": "/repo/aidlc/specs/x"})]),
            rec("user", "now help me with the homepage", "feature/demo"),
            rec("assistant", None, "feature/demo", 1000, [edit, edit, edit, edit, ("Read", {"file_path": "/repo/aidlc/x"})]),  # 1 in 5 < 25%
            rec("user", "re-run the UOW-1 suites", "feature/demo"),
            rec("assistant", None, "feature/demo", 20, [("Bash", {"command": "docker compose ps"})]),
            rec("user", "ok", "feature/demo"),
            rec("assistant", None, "feature/demo", 30, [("Bash", {"command": "./scripts/smoke.sh"})]),
            rec("user", "build it", "feature/demo"),
            rec("assistant", None, "feature/demo", 5, [("Skill", {"skill": "aidlc-task-implementation", "args": "001"})]),
            rec("assistant", None, "feature/demo", 7, [("Edit", {"file_path": "/repo/services/a.ts"})]),
            rec("assistant", None, "chore/other", 500, [("Edit", {"file_path": "/repo/services/b.ts"})]),
        ]
        self.write("t2/s2.jsonl", "\n".join(json.dumps(r) for r in recs) + "\n")
        return os.path.join(self.tmp, "t2")

    def test_runs_keep_only_the_work_they_served(self):
        code, out = self.audit("collect", "--transcripts", self.boundary_transcript())
        self.assertEqual(code, 0, out)
        rows = {r["name"]: r for r in __import__("csv").DictReader(open(os.path.join(self.tmp, "aidlc", "audit", "runs.csv")))}
        ts = rows["aidlc-test-strategy"]
        self.assertEqual(ts["output_tokens"], "60")  # the homepage turn (1000) is left out; IDs and test runs stay
        self.assertEqual(ts["turns_left_out"], "1")
        self.assertEqual(ts["feature"], "001")  # from the branch name: feature/demo matches 001-demo
        dev = rows["aidlc-task-implementation"]
        self.assertEqual(dev["output_tokens"], "12")  # ends when the branch changes, nothing trimmed
        self.assertEqual(dev["turns_left_out"], "0")


class Analyze(Fixture):
    """Phase 1: extraction, synthesis, risks, gaps, validation, the Requirements Brief, and their place in G1 and the status."""
    INC = "aidlc/specs/001-demo/inception/"

    def phase1(self):
        self.write(self.INC + "sources.md", textwrap.dedent("""\
            # Sources
            Status: Draft

            | ID | Source | Type | From / when | Access | Classification | Notes |
            |---|---|---|---|---|---|---|
            | SRC-01 | Call with the shop owner | conversation | Lan (PO), 2026-01-01 | inception/sources/call.md | internal | |
            | SRC-02 | Support ticket | ticket | a customer, 2025-12-20 | https://example.test/t/1 | public | |
            """))
        self.write(self.INC + "extracted.md", textwrap.dedent("""\
            # Extracted statements
            Status: Draft

            | ID | Kind | Stated | Priority | Statement | Source | Speaker | Quote | Confidence | Used by |
            |---|---|---|---|---|---|---|---|---|---|
            | EX-001 | need | explicit | Must | Customers want to undo an order placed by mistake. | SRC-01 L3; SRC-02 | Lan (PO) | "people order twice" | high | FR-001 |
            | EX-002 | risk | implicit (from EX-001) | Must | Another customer's order must stay untouchable. | SRC-01 L9 | Lan (PO) | "never someone else's" | high | NFR-001, RK-01 |
            """))
        self.write(self.INC + "research-synthesis.md", textwrap.dedent("""\
            # Research synthesis
            Status: Draft

            ## Themes
            | ID | Theme | Evidence | Sources | Strength | Implication |
            |---|---|---|---|---|---|
            | TH-1 | Mistaken orders need an undo | EX-001 | SRC-01, SRC-02 | moderate | FR-001 |

            ## Contradictions
            | ID | Topic | Side A | Side B | Owner to decide | Status |
            |---|---|---|---|---|---|
            | CON-1 | Window length | EX-001 (15 min) | EX-001 (1 h) | Lan (PO) | decided (DEC-1) |
            """))
        self.write(self.INC + "gap-analysis.md", textwrap.dedent("""\
            # Gap analysis
            Status: Draft

            ## Gaps
            | ID | Lens | Gap | Evidence | Severity | Route | Status |
            |---|---|---|---|---|---|---|
            | GAP-01 | Errors and recovery | Nothing says what happens after the window | FR-001 | high | OQ-1 | routed |
            """))
        self.write(self.INC + "validation.md", textwrap.dedent("""\
            # Validation
            Status: Draft

            ## Human review
            Nothing struck.

            ## Read-backs
            | Stakeholder | Sent / presented | Items | Reply | Date |
            |---|---|---|---|---|
            | Lan (PO) | call | FR-001, NFR-001 | confirmed | 2026-01-01 |

            ## Decisions
            | ID | Conflict or question | Options | Decision | Decided by | Date | Why |
            |---|---|---|---|---|---|---|
            | DEC-1 | CON-1 window length | 15 min; 1 h | 15 min | Lan (PO) | 2026-01-01 | fewer refunds |
            """))
        self.edit(self.INC + "requirements.md", "| Must | intent |", "| Must | intent; EX-001 |")
        self.write(self.INC + "requirements.md", S.read(os.path.join(self.tmp, self.INC, "requirements.md")) + textwrap.dedent("""\

            ## 9. Risks
            | ID | Risk | Category | Likelihood | Impact | Mitigation | Owner | Status | Rests on |
            |---|---|---|---|---|---|---|---|---|
            | RK-01 | Ownership check missed on one path | security | medium | high | A test per path (NFR-001) | Minh (Architect) | open | NFR-001 |
            | RK-02 | Payment refund API not ready | dependency | low | medium | Ship cancel without refund first | Lan (PO) | open | FR-001 |
            """))
        self.write(self.INC + "requirements-brief.md", textwrap.dedent("""\
            # Requirements brief: Cancel an order
            Status: Validated on 2026-01-01

            ## Problem statement
            Customers order twice by mistake (TH-1, SRC-01).

            ## Users
            Customers of the shop.

            ## Scope
            In: FR-001, NFR-001. Out: refunds.

            ## Acceptance criteria
            ### US-001: Cancel an order (Must)
            1. US-001.1 Given an order under 15 minutes old, when I cancel, then it shows Cancelled.
            2. US-001.2 Given another user's order, when I cancel it, then I get 404.

            ## Constraints
            Data classification: internal (orders). No new third-party write.

            ## Decisions
            DEC-1: the window is 15 minutes (Lan).

            ## Open questions
            None.

            ## Risks
            RK-01 (security, impact high): a test per path.

            ## Readiness
            Ready.

            ## Sign-off
            Approved by Lan (PO), 2026-01-01.
            """))

    def src(self):
        return self.run_script("aidlc-requirements-extraction", "source_check.py", "--root", "001")

    def gap(self):
        return self.run_script("aidlc-gap-analysis", "gap_check.py", "--root", "001")

    def risk(self, *extra):
        return self.run_script("aidlc-risk-identification", "risk_check.py", "--root", "001", *extra)

    def brief(self, *extra):
        return self.run_script("aidlc-requirements-brief", "brief_check.py", "--root", "001", *extra)

    def test_classified_quoted_sources_pass(self):
        self.phase1()
        code, out = self.src()
        self.assertEqual(code, 0, out)
        self.assertIn("Statements used: 2/2", out)
        self.assertIn("Result: PASS", out)

    def test_unknown_sources_bad_fields_overclaimed_themes_and_secrets_fail(self):
        self.phase1()
        self.edit(self.INC + "extracted.md", "| SRC-01 L9 |", "| SRC-09 |")
        self.edit(self.INC + "extracted.md", "| NFR-001, RK-01 |", "| NFR-007 |")
        self.edit(self.INC + "extracted.md", "| implicit (from EX-001) | Must |", "| implicit | Maybe |")
        self.edit(self.INC + "sources.md", "| public |", "| secret-ish |")
        self.edit(self.INC + "research-synthesis.md", "| moderate |", "| strong |")
        self.edit(self.INC + "research-synthesis.md", "decided (DEC-1)", "decided (DEC-4)")
        self.write(self.INC + "sources/call.md", "the admin password: hunter2hunter2\n")
        code, out = self.src()
        self.assertEqual(code, 1, out)
        self.assertIn("EX-002: cites SRC-09, which is not in sources.md", out)
        self.assertIn("EX-002: used by NFR-007, which requirements.md does not define", out)
        self.assertIn("EX-002: implicit, but it names no explicit statement it follows from", out)
        self.assertIn("EX-002: priority 'Maybe' is not Must, Should, Could or ?", out)
        self.assertIn("SRC-02: classification 'secret-ish' is not public, internal, confidential or restricted", out)
        self.assertIn("TH-1: called strong, but its statements come from 2 source(s) (needs 3)", out)
        self.assertIn("CON-1: decided by DEC-4, which validation.md does not record", out)
        self.assertIn("sources/call.md line 1: looks like a credential assignment", out)

    def test_risk_check_ranks_and_passes(self):
        self.phase1()
        code, out = self.risk("--top", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("2 risks: 1 dependency, 1 security", out)
        self.assertIn("## Top 1", out)
        self.assertIn("| 1 | RK-01 | 6 |", out)
        self.assertNotIn("| 2 | RK-02 |", out)
        self.assertIn("Result: PASS", out)

    def test_unowned_unmitigated_and_unnamed_risks_fail(self):
        self.phase1()
        self.edit(self.INC + "requirements.md",
                  "| A test per path (NFR-001) | Minh (Architect) | open | NFR-001 |", "| - | - | accepted | NFR-009 |")
        self.edit(self.INC + "requirements.md", "| dependency | low | medium |", "| blocker | high | high |")
        code, out = self.risk()
        self.assertEqual(code, 1, out)
        self.assertIn("RK-01: no owner", out)
        self.assertIn("RK-01: impact is high, but there is no mitigation", out)
        self.assertIn("RK-01: accepted, but by nobody named (R4)", out)
        self.assertIn("RK-01: cites NFR-009, which this feature does not define", out)
        self.assertIn("RK-02: open blocker", out)
        self.assertIn("RK-02: high likelihood and high impact, still open", out)

    def test_gap_check_passes_and_measures_ambiguity(self):
        self.phase1()
        code, out = self.gap()
        self.assertEqual(code, 0, out)
        self.assertIn("Ambiguity: 0 open questions / 2 requirements = 0%", out)

    def test_open_high_gaps_and_dangling_ids_fail(self):
        self.phase1()
        self.edit(self.INC + "gap-analysis.md", "| high | OQ-1 | routed |", "| high | OQ-7 | open |")
        self.edit(self.INC + "requirements.md", "| Must | intent; EX-001 |", "| Must | intent; EX-005 |")
        self.write(self.INC + "intent.md", "# Intent\nLet customers cancel an order (see FR-002).\n")
        code, out = self.gap()
        self.assertEqual(code, 1, out)
        self.assertIn("GAP-01: routed to OQ-7, which requirements.md does not define", out)
        self.assertIn("GAP-01: high gap still open", out)
        self.assertIn("FR-001: Source cites EX-005, which is not in extracted.md", out)
        self.assertIn("intent.md cites FR-002, which requirements.md does not define", out)

    def test_vague_requirements_ambiguity_and_unvalidated_assumptions_warn(self):
        self.edit(self.INC + "requirements.md", "within 15 minutes.", "quickly and easily.")
        self.edit(self.INC + "requirements.md", "| OQ-1 | Resolved (Lan): 15 minutes. |", "| OQ-1 | How long is the window? |")
        self.write(self.INC + "requirements.md", S.read(os.path.join(self.tmp, self.INC, "requirements.md")) + textwrap.dedent("""\

            ## 7. Assumptions
            | ID | Assumption | Why | Risk if wrong | Owner | Validated |
            |---|---|---|---|---|---|
            | A-1 | Orders are cancelled before shipping | Lan said so | refunds | Lan | no |
            """))
        code, out = self.gap()
        self.assertEqual(code, 0, out)
        self.assertIn("FR-001: vague without a number (quickly, easily)", out)
        self.assertIn("ambiguity 50% is at or above the 10% target", out)
        self.assertIn("assumptions not yet validated: A-1", out)
        self.assertIn("no gap-analysis.md yet", out)

    def test_brief_and_validation_pass(self):
        self.phase1()
        code, out = self.brief()
        self.assertEqual(code, 0, out)
        self.assertIn("Result: PASS (0 error(s), 0 warning(s))", out)
        code, out = self.brief("--validation")
        self.assertEqual(code, 0, out)
        self.assertIn("# Validation check", out)

    def test_brief_missing_parts_and_unheard_signoff_fail(self):
        self.phase1()
        self.edit(self.INC + "requirements-brief.md", "2. US-001.2 Given another user's order, when I cancel it, then I get 404.\n", "")
        self.edit(self.INC + "requirements-brief.md", "RK-01 (security, impact high): a test per path.", "See the register.")
        self.edit(self.INC + "requirements-brief.md", "## Readiness\nReady.\n\n", "")
        self.edit(self.INC + "requirements-brief.md", "DEC-1: the window", "DEC-3: the window")
        self.edit(self.INC + "requirements-brief.md", "Data classification: internal (orders). ", "")
        self.edit("aidlc/specs/001-demo/gates.md", "| G1 | 2026-01-01 | approved |", "| G1 | 2026-01-01 | rejected |")
        code, out = self.brief()
        self.assertEqual(code, 1, out)
        self.assertIn("US-001 (Must): criteria US-001.2 are not in the brief", out)
        self.assertIn("RK-01 has high likelihood or impact and is not in the risk list", out)
        self.assertIn("section '## Readiness' is missing", out)
        self.assertIn("the brief cites DEC-3, which the feature does not define", out)
        self.assertIn("Constraints do not state the data classification", out)
        self.assertIn("the brief records a sign-off, but gates.md has no approved G1 row (R4)", out)

    def test_validation_needs_a_named_decider_and_date(self):
        self.phase1()
        self.edit(self.INC + "validation.md", "| Lan (PO) | 2026-01-01 | fewer refunds |", "| - | soon | fewer refunds |")
        self.edit(self.INC + "validation.md", "| CON-1 window length |", "| CON-5 window length |")
        self.edit(self.INC + "validation.md", "| confirmed | 2026-01-01 |", "| pending | |")
        code, out = self.brief("--validation")
        self.assertEqual(code, 1, out)
        self.assertIn("DEC-1: no decider (R4: a named person decides)", out)
        self.assertIn("DEC-1: no date", out)
        self.assertIn("DEC-1: decides CON-5, which research-synthesis.md does not define", out)
        self.assertIn("read-back to Lan (PO) still pending", out)

    def test_g1_pack_and_status_include_phase_1_steps(self):
        self.phase1()
        code, out = self.ws("aidlc_gate.py", "G1", "--root", "001")
        self.assertIn("| Sources classified, cited and used | PASS |", out)
        self.assertIn("| Risks owned and mitigated | PASS |", out)
        self.assertIn("| Gaps routed, IDs resolve, ambiguity | PASS |", out)
        self.assertIn("| Requirements brief complete; validation recorded | PASS |", out)
        code, out = self.ws("aidlc_status.py", "--root", self.F)
        self.assertIn("| 1 Analyze | Sources and extracted statements (optional) | draft | 2 sources, 2 statements, 0 pending |", out)
        self.assertIn("| 1 Analyze | Risks, dependencies and blockers (optional) | validated | 2 risks |", out)
        self.assertIn("| 1 Analyze | Gaps and questions before design (optional) | draft | 1 gaps |", out)
        self.assertIn("| 1 Analyze | Human review and stakeholder validation (optional) | draft | 1 decisions |", out)
        self.assertIn("| 1 Analyze | Requirements brief (optional) | validated |", out)

def glob_one(pattern):
    found = __import__("glob").glob(pattern)
    assert len(found) == 1, found
    return found[0]


if __name__ == "__main__":
    unittest.main(verbosity=1)
