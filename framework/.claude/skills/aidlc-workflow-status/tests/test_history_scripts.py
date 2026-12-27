#!/usr/bin/env python3
"""Tests for what the second look at two real projects showed. Run: python3 test_history_scripts.py

One project held twenty features that were built and on main while the status said "not started"; another held code filed
under tasks that were done long ago. Their criteria, test cases and requirements were written in a shape one checker
could read and the next could not. Standard library only.
"""
import json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "scripts")]
from test_aidlc_scripts import Fixture  # noqa: E402
from test_develop_scripts import Develop, G  # noqa: E402
import aidlc_specs as S  # noqa: E402

MODEL = "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
F = "aidlc/specs/001-demo/"
LOG, TASKS, STORIES, CASES, REQS = (F + x for x in ("gates.md", "construction/tasks.md", "inception/user-stories.md", "qa/test-cases.md", "inception/requirements.md"))
CODE = "src/server/orders/cancel.ts"


class Readers(Fixture):
    """Every checker reads through one reader, so a shape is read everywhere or nowhere."""

    def story(self, body):
        self.write(STORIES, "# User stories\n\n## US-001: Cancel\n**Priority:** Must | **Traces to:** FR-001\n\n" + body)
        return S.stories(self.F)["US-001"]["acs"]

    def test_criteria_that_carry_their_own_id_are_read(self):
        self.assertEqual(self.story("1. US-001.1 Given a, when b, then c.\n2. US-001.2 Given d, when e, then f.\n"),
                         {"US-001.1": "Given a, when b, then c.", "US-001.2": "Given d, when e, then f."})
        self.assertEqual(list(self.story("- **US-001.3**: Given a, when b, then c.\n")), ["US-001.3"])

    def test_numbered_given_items_are_criteria_without_the_heading(self):
        self.assertEqual(list(self.story("1. Given a, when b, then c.\n2. Given d, when e, then f.\n")), ["US-001.1", "US-001.2"])

    def test_a_list_under_notes_is_no_criterion(self):
        body = "**Acceptance criteria**\n1. Given a, when b, then c.\n\n**Notes:**\n1. Ask Lan.\n2. Given time, add more.\n"
        self.assertEqual(self.story(body), {"US-001.1": "Given a, when b, then c."})

    def test_requirements_written_as_a_list_are_read(self):
        for a, b in (("Functional", "Non-functional"), ("4. Functional requirements", "5. Non-functional requirements")):
            with self.subTest(heading=a):
                self.write(REQS, f"# R\n\n## {a}\n\n- FR-001 Cancel an order\n  within 15 minutes. Must\n- **FR-002**: Show it.\n\n## {b}\n\n- NFR-001 Read-only.\n\n"
                                 "## Assumptions\n\n- FR-009 is out.\n")
                got = S.requirements(self.F)
                self.assertEqual(list(got), ["FR-001", "FR-002", "NFR-001"])
                self.assertEqual(got["FR-001"], {"text": "Cancel an order within 15 minutes. Must", "priority": "Must"})

    def test_a_proves_column_covers_as_a_covers_column_does(self):
        self.edit(CASES, "| ID | Covers |", "| ID | Proves |")
        self.assertEqual(S.test_cases(self.F)[2]["covers"], ["US-001.2", "NFR-001"])
        code, out = self.run_script("aidlc-test-case-design", "tc_check.py", "--root", "001")
        self.assertEqual(code, 0, out)

    def test_a_story_nobody_ranked_is_not_optional(self):
        self.edit(STORIES, "**Priority:** Must | ", "")
        self.edit(CASES, "US-001.2, NFR-001", "NFR-001")
        code, out = self.run_script("aidlc-test-case-design", "tc_check.py", "--root", "001")
        self.assertEqual(code, 1, out)
        self.assertIn("US-001.2", out)

    def test_criteria_nobody_can_read_fail_the_checks_that_count_them(self):
        self.story("It cancels.\n")
        code, out = self.run_script("aidlc-test-case-design", "tc_check.py", "--root", "001")
        self.assertEqual(code, 1, out)
        self.assertIn("no acceptance criterion can be read", out)
        self.assertIn("no Must criterion can be read", self.run_script("aidlc-release-readiness", "release_gate.py", "--root", "001")[1])
        self.assertIn("no acceptance criterion can be read in US-001", self.ws("aidlc_doctor.py", "--scope", "specs")[1])

    def test_the_doctor_names_test_cases_and_requirements_it_cannot_use(self):
        self.edit(CASES, "| TC-002 | US-001.1 |", "| TC-002 | US-001 |")
        self.write(REQS, "# R\nStatus: Draft\n\n## What we need\n\nFR-001 and FR-002 let people cancel.\n")
        out = self.ws("aidlc_doctor.py", "--scope", "specs")[1]
        self.assertIn("1 test case(s) name no criterion or NFR in a Covers or Proves column: TC-002", out)
        self.assertIn("names 2 FR and NFR ids, but none can be read", out)


class Packs(Develop):
    def rows(self, *args):
        return {r["check"]: r for r in json.loads(self.ws("aidlc_gate.py", *args, "--root", "001", "--format", "json")[1])["checks"]}

    def test_g1_reads_out_the_assumptions_nobody_confirmed(self):
        self.assertNotIn("Assumptions confirmed", self.rows("G1"))
        self.edit(REQS, "## 8. Open questions", "## 7. Assumptions\n- A-1 Orders are never merged.\n- A-2 Prices include tax. Confirmed by Lan.\n"
                                                "- A-3 One currency. Not confirmed.\n\n## 8. Open questions")
        row = self.rows("G1")["Assumptions confirmed"]
        self.assertEqual(row["result"], "MANUAL")
        self.assertIn("2 nobody has confirmed: A-1, A-3.", row["detail"])

    def test_a_flag_that_lets_open_tasks_through_is_on_the_page(self):
        self.assertNotIn("Nothing let through by a flag", self.rows("G4"))
        self.assertEqual(self.rows("G4", "--allow-open-tasks")["Nothing let through by a flag"]["result"], "WARN")
        out = self.run_script("aidlc-release-readiness", "release_gate.py", "--root", "001", "--allow-open-tasks")[1]
        self.assertIn("let through by --allow-open-tasks", out)

    def test_the_diff_guard_row_says_what_it_found(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        name = "Diff guard (secrets, debug code, conflict markers)"
        row = lambda: self.rows("G3", "--scope", "T-002", "--base", "main")[name]
        self.assertEqual((row()["result"], row()["detail"]), ("PASS", "`diff_guard.py`: no blockers"))
        self.commit("feat: more\n\nTask: 001/T-002" + MODEL, body="<<<<<<< HEAD\n")
        self.assertEqual(row()["result"], "FAIL")
        self.assertIn("cancel.ts", row()["detail"])

    def test_the_release_checks_take_the_number_and_refuse_an_unknown_one(self):
        for skill, script in (("aidlc-release-readiness", "release_gate.py"), ("aidlc-deployment-plan", "predeploy_check.py")):
            with self.subTest(script=script):
                self.assertEqual(self.run_skill(skill, script, "--root", "001")[1], self.run_skill(skill, script, "--root", F.rstrip("/"))[1])
                code, out = self.run_skill(skill, script, "--root", "404")
                self.assertEqual(code, 1)
                self.assertIn("no feature matches '404'", out)

    def test_a_ticket_still_passes_once_its_new_file_is_built(self):
        self.edit(G + "tickets/T-002.md", f"| `{CODE}` | change |", "| `src/server/orders/late.ts` | create |")
        check = lambda: self.run_skill("aidlc-ticket-contract", "ticket_check.py", "--root", "001", "--ticket", "T-002")
        self.repo()
        self.commit("feat: late\n\nTask: 001/T-002" + MODEL, path="src/server/orders/late.ts")
        code, out = check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("marked create", out)

    def test_a_ticket_that_creates_a_file_from_before_the_feature_fails(self):
        self.edit(G + "tickets/T-002.md", f"| `{CODE}` | change |", f"| `{CODE}` | create |")
        self.repo()
        code, out = self.run_skill("aidlc-ticket-contract", "ticket_check.py", "--root", "001", "--ticket", "T-002")
        self.assertEqual(code, 1, out)
        self.assertIn(CODE, out)

    def test_a_stacked_branch_is_told_which_base_to_use(self):
        self.repo()
        self.commit("feat: the branch below\n\nTask: 001/T-001" + MODEL)
        self.commit("feat: this one\n\nTask: 001/T-002" + MODEL)
        out = self.run_skill("aidlc-agent-run", "batch_check.py", "--root", "001", "--ticket", "T-002", "--base", "main")[1]
        self.assertIn("1 commit(s) of this branch belong to other work (001/T-001)", out)
        self.assertIn("--base <its branch>", out)

    def test_the_merge_page_lists_the_commits_in_no_lane(self):
        self.repo()
        self.commit("feat: in a lane\n\nTask: 001/T-002" + MODEL)
        self.assertNotIn("in no lane", self.ws("aidlc_gate.py", "merge", "--base", "main")[1])
        self.commit("feat: ten more")
        self.assertIn("1 commit(s) with product code are in no lane", self.ws("aidlc_gate.py", "merge", "--base", "main")[1])


class Built(Develop):
    """A feature built in one go has no task list and no gate, so its documents alone say "not started"."""

    def feature(self, path="src/server/orders/audit.ts", trailer=""):
        self.repo()
        self.git("checkout", "-q", "main")
        self.write("aidlc/specs/002-audit/inception/requirements.md", "# Requirements\nStatus: Draft\n")
        self.commit("feat: audit trail" + trailer, path=path)

    def test_code_in_the_commit_that_brought_the_folder_means_built(self):
        self.feature()
        out = self.ws("aidlc_status.py")[1]
        self.assertRegex(out, r"\| 002-audit \| none \| Built / a person reviews what was built \(1 commit\(s\), no G2\)")
        self.assertRegex(out, r"Built before Spec Freeze \(R1\): .*002 \(no G2 approval, and its code is in commits\)")
        out = self.ws("aidlc_doctor.py", "--scope", "specs")[1]
        self.assertRegex(out, r"002-audit\*\*: its code is in 1 commit\(s\)")
        self.assertIn("its code is in 1 commit(s)", self.ws("aidlc_gate.py", "all", "--root", "002")[1])

    def test_tests_and_documents_are_not_the_build(self):
        self.feature(path="src/server/orders/audit.test.ts")
        self.assertNotIn("Built", self.ws("aidlc_status.py")[1])

    def test_a_task_line_says_whose_code_it_is_before_the_folder_does(self):
        self.feature(trailer="\n\nTask: 001/T-002" + MODEL)
        self.assertNotRegex(self.ws("aidlc_status.py")[1], r"\| 002-audit \| none \| Built")

    def test_released_means_done_even_when_an_early_document_is_missing(self):
        os.remove(os.path.join(self.tmp, F, "construction/architecture.md"))
        with open(os.path.join(self.tmp, LOG), "a", encoding="utf-8") as f:
            f.write("".join(f"| {g} | 2026-01-0{d} | approved | Lan | whole feature | page | |\n" for g, d in (("G3", 6), ("G4", 7), ("G5", 8))))
        self.edit(TASKS, "| todo |", "| done |")
        self.assertRegex(self.ws("aidlc_status.py")[1], r"\| 001-demo \| G5 \| done \|")
        self.assertIn("Approved without:", self.ws("aidlc_status.py", "--root", "001")[1])

    def test_the_overview_names_the_tasks_that_lag_behind_the_commits(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        self.assertIn("Tasks still todo that a commit names: 001 (T-002)", self.ws("aidlc_status.py")[1])


class Merged(Develop):
    """lane_check.py --merged: what is already on the default branch, which the branch check never sees again."""

    def merged(self):
        return self.ws("lane_check.py", "--merged")

    def start(self):
        self.repo()
        self.git("checkout", "-q", "main")

    def test_code_with_no_task_fails_and_the_overview_counts_it(self):
        self.start()
        self.commit("feat: in a lane\n\nTask: 001/T-002" + MODEL)
        self.assertEqual(self.merged()[0], 0, self.merged()[1])
        self.assertNotIn("Already on the default branch", self.ws("aidlc_status.py")[1])
        self.commit("feat: ten more")
        code, out = self.merged()
        self.assertEqual(code, 1)
        self.assertIn("2 commit(s) with product code", out)
        self.assertIn("1 in no lane", out)
        self.assertRegex(self.ws("aidlc_status.py")[1], r"of 2 commit\(s\) with product code since the framework came in, 1 in no lane \(")

    def test_work_under_a_finished_task_is_to_look_at_and_no_failure(self):
        self.start()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        self.edit(TASKS, "| todo |", "| done |")
        self.commit("feat: the last of it\n\nTask: 001/T-002" + MODEL)      # sets the status in the same commit
        self.commit("feat: something else\n\nTask: 001/T-002" + MODEL)
        code, out = self.merged()
        self.assertEqual(code, 0, out)
        self.assertIn("1 name a task that was already done", out)
        self.assertRegex(out, r"LOOK: \w+ 'feat: something else' .*001/T-002 was already done")
        self.assertIn("1 filed under a task that was already done", self.ws("aidlc_status.py")[1])

    def test_an_open_task_named_beside_a_finished_one_is_a_lane(self):
        self.start()
        self.commit("feat: both\n\nTask: 001/T-001, 001/T-002" + MODEL)      # T-001 is done from the start
        self.assertNotIn("LOOK", self.merged()[1])

    def test_the_owner_can_start_the_count_later(self):
        self.start()
        self.commit("feat: before we agreed")
        self.assertEqual(self.merged()[0], 1)
        sha = self.git("rev-parse", "HEAD").stdout.strip()
        self.edit("aidlc/config.toml", "[people]", f'[develop]\nlane_since = "{sha}"\n[people]')
        code, out = self.merged()
        self.assertEqual(code, 0, out)
        self.assertIn("0 commit(s)", out)


class Doctor(Fixture):
    def test_documents_left_in_draft_are_one_line_a_gate(self):
        for path in (F + "qa/test-plan.md", CASES):
            self.edit(path, "Status: Validated on 2026-01-03", "Status: Draft")
        out = self.ws("aidlc_doctor.py", "--scope", "specs")[1]
        self.assertIn("G2 was approved on 2026-01-03, but 2 document(s) still say Draft", out)
        self.assertEqual(out.count("still say Draft"), 1)


if __name__ == "__main__":
    unittest.main()
