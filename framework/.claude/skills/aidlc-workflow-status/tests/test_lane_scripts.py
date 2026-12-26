#!/usr/bin/env python3
"""Tests for the checks added by framework review AR-2026-12-26. Run: python3 test_lane_scripts.py

Each one is a thing that went unnoticed in features 001 to 003: code filed under another feature's finished task, code
in no lane at all, gates approved by delegation, tasks done with no G3, an audit that reported $0.00 and no finding,
extra tests the mutation gate skipped in silence, and a feature number taken on another branch. Standard library only.
"""
import csv, json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "scripts")]
from test_aidlc_scripts import Fixture  # noqa: E402
from test_develop_scripts import Develop  # noqa: E402

MODEL = "\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
DELEGATED = "Lan (owner), by standing delegation"


class Lane(Develop):
    def lane(self, *args):
        return self.ws("lane_check.py", *args)

    def test_a_task_of_an_approved_feature_is_a_lane(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        code, out = self.lane()
        self.assertEqual(code, 0, out)
        self.assertIn("Result: PASS", out)

    def test_code_that_names_no_task_fails_but_records_and_tests_do_not_count(self):
        self.repo()
        self.commit("docs: a note", path="aidlc/specs/001-demo/note.md")
        self.commit("test: one more", path="src/server/orders/cancel.test.ts")
        self.assertEqual(self.lane()[0], 0)
        self.commit("feat: ten more features" + "\n" + MODEL)
        code, out = self.lane()
        self.assertEqual(code, 1)
        self.assertIn("names no task or defect", out)

    def test_a_task_finished_before_the_change_does_not_cover_it(self):
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        self.repo()
        self.commit("feat: something else\n\nTask: 001/T-002" + MODEL)
        code, out = self.lane()
        self.assertEqual(code, 1)
        self.assertIn("001/T-002 was already done before this change", out)
        code, out = self.run_skill("aidlc-agent-run", "batch_check.py", "--root", "001", "--ticket", "T-002", "--base", "main")
        self.assertEqual(code, 1)
        self.assertIn("already done before this change", out)

    def test_a_fast_lane_page_covers_its_code_until_its_g3(self):
        log = ("# Gate log\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n"
               "| G1 | 2026-01-02 | approved | Lan | T-001 | page | |\n| G2 | 2026-01-02 | approved | Lan | T-001 | page | |\n")
        self.write("aidlc/specs/002-sort/change.md", "# Sort\n")
        self.write("aidlc/specs/002-sort/gates.md", log)
        self.repo()
        self.commit("feat: sort\n\nTask: 002/T-001" + MODEL)
        self.assertEqual(self.lane()[0], 0, self.lane()[1])
        self.write("aidlc/specs/002-sort/gates.md", log + "| G3 | 2026-01-03 | approved | Lan | T-001 | review | |\n")
        self.commit("docs: G3")
        self.git("checkout", "-q", "-b", "feat/later")
        self.commit("feat: more\n\nTask: 002/T-001" + MODEL)
        code, out = self.lane("--base", "feat/001-cancel")
        self.assertEqual(code, 1)
        self.assertIn("002/T-001 was already done before this change", out)

    def test_a_task_finished_in_the_change_covers_it(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        self.commit("feat: the rest\n\nTask: 001/T-002" + MODEL)
        self.assertEqual(self.lane()[0], 0, self.lane()[1])

    def test_unknown_task_feature_without_g2_and_unknown_defect_fail(self):
        self.write("aidlc/specs/002-late/gates.md", "# Gate log\n")
        self.write("aidlc/specs/002-late/construction/tasks.md",
                   "| ID | Title | Est | Depends | Status |\n|---|---|---|---|---|\n| T-001 | x | S | - | todo |\n")
        self.repo()
        self.commit("feat: a\n\nTask: 001/T-099" + MODEL)
        self.commit("feat: b\n\nTask: 002/T-001" + MODEL)
        self.commit("fix: c\n\nFixes: DEF-0404" + MODEL)
        code, out = self.lane()
        self.assertEqual(code, 1)
        self.assertIn("001/T-099 is not a task", out)
        self.assertIn("002-late has no approved G2", out)
        self.assertIn("DEF-0404 is not logged", out)

    def test_the_doctor_warns_and_fails_only_when_the_owner_says_so(self):
        self.repo()
        self.commit("feat: no lane")
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 0, out)
        self.assertIn("1 of 1 commit(s) with product code are in no lane", out)
        self.edit("aidlc/config.toml", "[people]", '[develop]\nlane = "fail"\n[people]')
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 1, out)

    def test_the_status_overview_says_so_too(self):
        self.repo()
        self.commit("feat: no lane")
        self.assertIn("in no lane", self.ws("aidlc_status.py")[1])


class LaneBase(Develop):
    """What the change is compared with: the cases where a wrong base passes in silence or blames the wrong commit."""
    TASKS = "aidlc/specs/001-demo/construction/tasks.md"
    lane = Lane.lane

    def fail_mode(self):
        self.edit("aidlc/config.toml", "[people]", '[develop]\nlane = "fail"\n[people]')

    def doctor(self):
        return self.ws("aidlc_doctor.py", "--scope", "specs")

    def test_no_base_to_compare_with_is_said_and_fails_in_fail_mode(self):
        self.repo()
        self.commit("feat: no lane")
        self.git("branch", "-D", "main")
        code, out = self.doctor()
        self.assertEqual(code, 0, out)
        self.assertIn("lanes not checked: no commit named main or origin/main", out)
        self.fail_mode()
        self.assertEqual(self.doctor()[0], 1)

    def test_a_shallow_clone_is_said(self):
        self.repo()
        self.commit("feat: no lane")
        tree = os.path.join(self.tmp, "shallow")
        self.git("clone", "-q", "--depth", "1", "--no-single-branch", "file://" + self.tmp, tree)
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "scripts", "lane_check.py")], cwd=tree, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not checked", r.stdout + r.stderr)

    def test_unpushed_commits_on_main_are_checked_against_origin(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.commit("feat: straight on main")
        self.assertEqual(self.lane()[0], 1)

    def test_a_stale_local_main_does_not_blame_merged_work(self):
        self.repo()
        self.commit("feat: a colleague's, already merged")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.commit("feat: mine\n\nTask: 001/T-002" + MODEL)
        code, out = self.lane()
        self.assertEqual(code, 0, out)
        self.assertIn("1 commit(s)", out)

    def test_done_means_done_when_the_change_began_not_on_main_today(self):
        self.repo()
        self.commit("feat: mine\n\nTask: 001/T-002" + MODEL)
        self.git("checkout", "-q", "main")
        self.edit(self.TASKS, "| todo |", "| done |")
        self.git("commit", "-qam", "docs: done elsewhere")
        self.git("checkout", "-q", "feat/001-cancel")
        self.assertEqual(self.lane()[0], 0, self.lane()[1])
        # A pull request run in CI: a detached merge commit whose first parent is main.
        self.git("checkout", "-q", "--detach", "main")
        self.git("merge", "-q", "--no-ff", "--no-edit", "feat/001-cancel")
        self.assertEqual(self.lane()[0], 0, self.lane()[1])
        self.assertIn("1 commit(s)", self.lane()[1])
        self.git("checkout", "-q", "feat/001-cancel")
        self.git("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.lane()[0], 0, self.lane()[1])

    def test_renaming_the_folder_does_not_reopen_a_finished_task(self):
        self.edit(self.TASKS, "| todo |", "| done |")
        self.repo()
        self.git("mv", "aidlc/specs/001-demo", "aidlc/specs/001-renamed")
        self.commit("feat: more\n\nTask: 001/T-002" + MODEL)
        self.assertIn("001/T-002 was already done", self.lane()[1])

    def test_another_branch_is_judged_by_its_own_specs(self):
        self.repo()
        self.git("mv", "aidlc/specs/001-demo", "aidlc/specs/005-demo")
        self.commit("feat: five\n\nTask: 005/T-002" + MODEL)
        self.git("checkout", "-q", "main")
        code, out = self.lane("--head", "feat/001-cancel")
        self.assertEqual(code, 0, out)

    def test_a_revert_is_a_lane_only_when_it_really_undoes_the_commit(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        self.git("revert", "--no-edit", "HEAD")
        self.assertEqual(self.lane()[0], 0, self.lane()[1])
        sha = self.git("rev-parse", "HEAD~1").stdout.strip()
        self.commit(f"feat: new\n\nThis reverts commit {sha}.", body="export const y = 1;\nexport const z = 2;\n")
        self.assertEqual(self.lane()[0], 1)

    def test_names_with_accents_keep_their_kind(self):
        self.repo()
        self.commit("test: x", path="src/server/orders/café.test.ts")
        self.assertIn("0 commit(s)", self.lane()[1])

    def test_a_defect_closed_before_the_change_does_not_cover_it(self):
        name = "aidlc/specs/001-demo/qa/defects/DEF-0077-x.md"
        self.write(name, "# DEF-0077: x\n\nStatus: open\nSeverity: minor\n")
        self.repo()
        self.commit("fix: x\n\nFixes: DEF-0077" + MODEL)
        self.assertEqual(self.lane()[0], 0, self.lane()[1])
        self.edit(name, "Status: open", "Status: closed")
        self.commit("docs: closed")
        self.git("checkout", "-q", "-b", "feat/later")
        self.commit("feat: more\n\nFixes: DEF-0077" + MODEL)
        self.assertIn("DEF-0077 was already closed before this change", self.lane("--base", "feat/001-cancel")[1])

    def test_an_unknown_setting_is_an_error(self):
        self.edit("aidlc/config.toml", "[people]", '[develop]\nlane = "error"\n[people]')
        code, out = self.ws("aidlc_config.py", "validate")
        self.assertEqual(code, 1)
        self.assertIn("develop.lane 'error' must be warn or fail", out)

    def test_status_and_doctor_work_without_git(self):
        self.repo()
        path, os.environ["PATH"] = os.environ["PATH"], self.tmp
        try:
            self.assertEqual(self.ws("aidlc_status.py")[0], 0, self.ws("aidlc_status.py")[1])
            self.assertEqual(self.doctor()[0], 0, self.doctor()[1])
        finally:
            os.environ["PATH"] = path


class Delegation(Fixture):
    LOG = "aidlc/specs/001-demo/gates.md"

    def test_only_an_approval_given_in_advance_counts(self):
        import aidlc_specs as S
        row = lambda who, notes="": {"gate": "G2", "decision": "approved", "scope": "UOW-1", "approver": who, "notes": notes}
        for r in (row("Lan, by standing delegation"), row("Lan (PO), by delegation"), row("Lan, standing approval"), row("Minh, by proxy"),
                  row("Lan", "No person read the design")):
            self.assertTrue(S.delegated(r), r)
        for r in (row("Lan", "Load test delegated to QA, due Friday"), row("Lan", "Read in full; not by delegation"),
                  row("Lan", "TM-004: permission delegation reviewed line by line"), row("Minh (Architect), delegated by Lan (PO)")):
            self.assertFalse(S.delegated(r), r)

    def test_a_later_row_by_a_person_clears_it_for_its_scope(self):
        import aidlc_specs as S
        row = lambda who, scope: {"gate": "G2", "decision": "approved", "scope": scope, "approver": who, "notes": ""}
        first = row(DELEGATED, "UOW-1")
        self.assertEqual(S.unread([first]), [first])
        self.assertEqual(S.unread([first, row("Lan", "UOW-1")]), [])
        self.assertEqual(S.unread([first, row("Lan", "whole feature")]), [])
        self.assertEqual(S.unread([first, row("Lan", "UOW-2")]), [first])

    def setUp(self):
        super().setUp()
        self.edit(self.LOG, "Minh (Architect), Lan (PO) |", DELEGATED + " |")

    def test_metrics_count_a_delegated_approval_and_the_missing_reviews(self):
        out = self.ws("aidlc_metrics.py")[1]
        self.assertIn("| Approved by delegation, read by nobody | 1 |", out)
        self.assertRegex(out, r"\| Code reviews recorded \(G3\) / tasks done \| 0 / \d+ \|")

    def test_the_next_gate_pack_and_the_doctor_say_nobody_read_it(self):
        self.assertIn("approved by delegation: no person read it", self.ws("aidlc_gate.py", "G4", "--root", "001")[1])
        self.assertIn("approved by delegation: no person read it", self.ws("aidlc_doctor.py", "--scope", "specs")[1])

    def test_done_tasks_without_a_g3_are_a_warning(self):
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        self.assertIn("no approved G3 is recorded", self.ws("aidlc_doctor.py", "--scope", "specs")[1])

    def test_a_plain_approval_is_not_flagged(self):
        self.edit(self.LOG, DELEGATED, "Lan (PO)")
        self.assertIn("| Approved by delegation, read by nobody | 0 |", self.ws("aidlc_metrics.py")[1])
        self.assertNotIn("by delegation", self.ws("aidlc_doctor.py", "--scope", "specs")[1])


class UnpricedAudit(Fixture):
    """Sessions with no cost record: the share is measured in output tokens, and nothing is called $0.00."""

    def collect(self, outside, branch="feat/009-demo"):
        n = [0]

        def rec(kind, content, out=0):
            n[0] += 1
            r = {"type": kind, "timestamp": f"2026-01-05T10:{n[0]:02d}:00Z", "isSidechain": False, "gitBranch": branch,
                 "message": {"role": kind, "content": content}}
            if out:
                r["message"].update({"id": f"m{n[0]}", "model": "m1", "usage": {"input_tokens": 1, "output_tokens": out}})
            return r
        use = lambda name, inp: [{"type": "tool_use", "id": f"t{n[0]}", "name": name, "input": inp}]
        recs = [rec("user", "add dark mode"), rec("assistant", use("Edit", {"file_path": "/r/src/a.ts"}), outside),
                rec("user", "write the plan"), rec("assistant", use("Skill", {"skill": "aidlc-test-strategy"}), 100)]
        self.write("t/s1.jsonl", "\n".join(json.dumps(r) for r in recs) + "\n")
        self.write("aidlc/config.toml", open(os.path.join(self.tmp, "aidlc/config.toml")).read() + "[audit]\nmin_aidlc_share = 0.5\n")
        self.run_script("aidlc-audit", "audit.py", "collect", "--transcripts", os.path.join(self.tmp, "t"))
        return self.run_script("aidlc-audit", "audit.py", "report")[1]

    def test_work_outside_is_found_from_tokens(self):
        out = self.collect(900)
        self.assertIn("work outside AI-DLC", out)
        self.assertIn("10% of product output tokens", out)
        self.assertNotIn("$0.00", out)

    def test_work_inside_is_no_finding(self):
        self.assertNotIn("work outside AI-DLC", self.collect(50))

    def test_a_branch_belongs_to_the_folder_of_its_name_before_its_number(self):
        self.write("aidlc/specs/009-other/gates.md", "# Gate log\n")
        self.collect(50)
        with open(os.path.join(self.tmp, "aidlc/audit/runs.csv")) as f:
            self.assertEqual([r["feature"] for r in csv.DictReader(f)], ["001"])


class PartlyPriced(Fixture):
    """Some sessions priced, some not, some collected before the token columns existed."""
    HEAD = "session,start,end,cost_usd,aidlc_cost_usd,framework_cost_usd,output_tokens,aidlc_output_tokens,framework_output_tokens,runs\n"

    def report(self, *rows):
        self.write("aidlc/config.toml", open(os.path.join(self.tmp, "aidlc/config.toml")).read() + "[audit]\nmin_aidlc_share = 0.5\n")
        self.write("aidlc/audit/sessions.csv", self.HEAD + "".join(f"s{i},2026-01-05T10:00:00,2026-01-05T11:00:00,{r}\n" for i, r in enumerate(rows)))
        self.write("aidlc/audit/runs.csv", "run,session,start,end,active_min,kind,name,feature,phase,model,api_calls,input_tokens,cache_write_tokens,"
                   "cache_read_tokens,output_tokens,cost_usd,subagents,tool_calls,tool_errors,user_turns,files_changed,turns_left_out\n"
                   "s1-1,s1,2026-01-05T10:00:00,2026-01-05T11:00:00,5,skill,aidlc-test-strategy,001,2 Ideate,m1,1,1,0,0,900,,0,1,0,1,0,0\n")
        return self.run_script("aidlc-audit", "audit.py", "report")[1]

    def test_unknown_work_inside_is_unpriced_not_zero(self):
        out = self.report("5,0,0,100,0,0,0", ",,,900,900,0,1")
        self.assertIn("inside AI-DLC skills and commands: **unpriced** (90% of product output tokens)", out)
        self.assertNotIn("**$0.00**", out)

    def test_rows_from_before_the_token_columns_still_count(self):
        out = self.report("100,1,0,5000,,,1", ",,,10,10,0,1")
        self.assertIn("work outside AI-DLC", out)
        self.assertIn("1% of product AI spend", out)
        self.assertIn("the share leaves them out too", out)


class FeatureOfBranch(unittest.TestCase):
    def test_exact_name_then_number_then_part_of_the_name(self):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "..", "aidlc-audit", "scripts"))
        import audit
        of = lambda branch, feats: audit.feature_of("", [], [branch], feats)
        self.assertEqual(of("feat/003-upload-files", {"003": "files", "007": "upload"}), "003")
        self.assertEqual(of("feat/004-ten-more", {"003": "ten-more", "004": "screens"}), "003")
        self.assertEqual(of("fix/upload-limit", {"007": "upload", "008": "up"}), "007")
        self.assertEqual(of("fix/uploads", {"007": "upload"}), "")


class MutationTests(Develop):
    """`--tests` with a stand-in for Vitest that records its arguments and runs the files it is told it has."""
    INT = "test/guard.int.test.ts"
    FAKE = """#!%s
import json, os, sys
a = sys.argv[1:]
open(os.environ["CALLS"], "a").write(json.dumps(a) + "\\n")
files = [f for f in a if f.endswith(".test.ts")]
if "--project" in a:
    files = [f for f in files if f.startswith("src/")]
files = [f for f in files if f not in os.environ.get("SKIPS", "")]
out = [x.split("=", 1)[1] for x in a if x.startswith("--outputFile=")]
if out:
    json.dump({"testResults": [{"name": os.path.join(os.getcwd(), f)} for f in files]}, open(out[0], "w"))
sys.exit("throw new" not in open("src/server/orders/guard.ts").read() and any("int" in f for f in files))
""" % sys.executable

    def setUp(self):
        super().setUp()
        self.write("src/server/orders/guard.test.ts", "it('x', () => {})\n")
        self.write(self.INT, "it('y', () => {})\n")
        self.write("node_modules/.bin/vitest", self.FAKE)
        os.chmod(os.path.join(self.tmp, "node_modules/.bin/vitest"), 0o755)
        os.environ["CALLS"] = os.path.join(self.tmp, "calls")

    def tearDown(self):
        for k in ("CALLS", "SKIPS"):
            os.environ.pop(k, None)
        super().tearDown()

    def mutate(self, *tests):
        return self.run_skill("aidlc-mutation-gate", "mutation_check.py", "--files", "src/server/orders/guard.ts", "--min", "1", "--tests", *tests)

    def test_an_integration_test_named_with_tests_is_run(self):
        code, out = self.mutate(self.INT)
        self.assertEqual(code, 0, out)       # only the integration test kills the `throw` mutant
        self.assertIn("1/3 mutants killed", out)

    def test_the_same_file_written_another_way_is_run_too(self):
        for name in ("./" + self.INT, os.path.join(self.tmp, self.INT)):
            code, out = self.mutate(name)
            self.assertEqual(code, 0, out)

    def test_tests_with_an_own_mutation_command_are_refused_not_ignored(self):
        self.edit("aidlc/config.toml", "[people]", '[develop]\nmutation_command = "echo score: 90 {file}"\n[people]')
        code, out = self.mutate(self.INT)
        self.assertEqual(code, 1)
        self.assertIn("--tests only works with the built-in tool", out)

    def test_a_named_test_that_does_not_run_or_exist_fails(self):
        os.environ["SKIPS"] = self.INT
        code, out = self.mutate(self.INT)
        self.assertEqual(code, 1)
        self.assertIn(f"{self.INT} was not run", out)
        code, out = self.mutate("test/none.int.test.ts")
        self.assertEqual(code, 1)
        self.assertIn("test/none.int.test.ts does not exist", out)


class Numbers(Develop):
    def test_a_number_taken_on_another_branch_or_worktree_is_not_reused(self):
        self.repo()
        self.write("aidlc/specs/002-elsewhere/gates.md", "# Gate log\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "docs: 002")
        self.git("checkout", "-q", "main")
        tree = os.path.join(self.tmp, "other-checkout")
        self.git("worktree", "add", "-q", "-b", "feat/x", tree)
        os.makedirs(os.path.join(tree, "aidlc/specs/003-uncommitted"))
        code, out = self.ws("aidlc_config.py", "new-feature", "wishlist")
        self.assertEqual(code, 0, out)
        self.assertIn("004-wishlist", out)


if __name__ == "__main__":
    unittest.main()
