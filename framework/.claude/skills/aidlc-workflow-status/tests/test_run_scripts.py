#!/usr/bin/env python3
"""Tests for what five apps, each built in one go, showed. Run: python3 test_run_scripts.py

Their features were built on one branch, a commit per task, and merged before anyone looked. The checks of a ticket then compared the
default branch with itself, found nothing and passed; the checks of a branch blamed each ticket for the others. Standard library only.
"""
import json, os, shutil, sys, textwrap, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "scripts")]
from test_aidlc_scripts import Fixture  # noqa: E402
from test_develop_scripts import Develop, G  # noqa: E402
import aidlc_specs as S  # noqa: E402

MODEL = "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
F = "aidlc/specs/001-demo/"
TASKS, LOG = F + "construction/tasks.md", F + "gates.md"
GUARD, CODE = "src/server/orders/guard.ts", "src/server/orders/cancel.ts"


class Runs(Develop):
    def task(self, n, path=CODE, body="export const x = 1;\n", msg="feat: work"):
        self.commit(f"{msg}\n\nTask: 001/T-00{n}{MODEL}", path=path, body=body)

    def merge(self):
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--ff-only", "feat/001-cancel")

    def t(self, skill, script, *args, ticket="T-002", base="main"):
        return self.run_skill(skill, script, "--root", "001", "--ticket", ticket, "--base", base, *args)

    def tier(self, *args, **kw):
        return self.t("aidlc-tier-review", "tier_check.py", *args, **kw)

    def batch(self, **kw):
        return self.t("aidlc-agent-run", "batch_check.py", **kw)

    def mutation(self, **kw):
        return self.t("aidlc-mutation-gate", "mutation_check.py", "--verify", **kw)

    def pack(self, *args):
        return {r["check"]: r for r in json.loads(self.ws("aidlc_gate.py", *args, "--format", "json")[1])["checks"]}

    def score(self, tid, body, at="2026-01-06T10:00:00", value=90):
        import hashlib
        self.write(G + f"evidence/{tid}-mutation.json", json.dumps({"at": at, "files": {GUARD: {
            "sha256": hashlib.sha256(body.encode()).hexdigest(), "score": value, "total": 10, "killed": 9, "survived": [{"line": 2, "op": "drop !"}]}}}))


class MergedTicket(Runs):
    """Once the work is on the default branch the diff is empty. That is no pass."""

    def test_the_tier_and_the_size_of_a_merged_ticket_come_from_its_own_commits(self):
        self.repo()
        self.task(2, path=GUARD)
        self.merge()
        code, out = self.tier()
        self.assertEqual(code, 0, out)
        self.assertIn("1 file(s), Tier 3", out)
        self.assertIn("already on main", out)
        code, out = self.batch()
        self.assertEqual(code, 0, out)
        self.assertIn("1 lines of code", out)
        self.assertNotIn("on main: work on a branch", out)

    def test_a_merged_critical_module_still_needs_its_mutation_score(self):
        self.repo()
        self.task(2, path=GUARD)
        self.merge()
        code, out = self.mutation()
        self.assertEqual(code, 1, out)
        self.assertIn(f"{GUARD}: no recorded mutation result", out)

    def test_a_ticket_no_commit_names_is_no_pass_anywhere(self):
        self.repo()
        self.task(1)
        self.merge()
        for name, run in (("tier", self.tier), ("batch", self.batch), ("mutation", self.mutation)):
            with self.subTest(check=name):
                code, out = run()
                self.assertEqual(code, 1, out)
                self.assertIn("nothing to check for 001/T-002", out)

    def test_the_same_number_in_another_feature_is_not_this_ticket(self):
        self.repo()
        self.commit("feat: theirs\n\nTask: 002/T-002" + MODEL, path=GUARD)
        self.merge()
        self.assertIn("nothing to check for 001/T-002", self.tier()[1])

    def test_uncommitted_work_of_an_open_ticket_counts(self):
        self.repo()
        self.write(GUARD, "export const y = 2;\n")
        self.assertIn("Tier 3", self.tier()[1])

    def test_a_secret_in_a_merged_ticket_is_found(self):
        self.repo()
        self.task(2, body="const k = '" + "AKIA" + "ABCDEFGHIJKLMNOP'\n")
        self.task(2, body="const later = 1;\n")
        self.merge()
        self.edit(TASKS, "| todo |", "| done |")
        self.git("commit", "-qam", "docs: done\n\nTask: 001/T-002")
        row = self.pack("G3", "001", "--scope", "T-002")["Diff guard (secrets, debug code, conflict markers)"]
        self.assertEqual(row["result"], "FAIL", row)
        self.assertIn("AWS access key", row["detail"])

    def test_the_result_of_a_later_ticket_counts_for_a_module_as_it_is_now(self):
        self.repo()
        self.task(2, path=GUARD)
        with open(os.path.join(self.tmp, GUARD), encoding="utf-8") as f:
            self.score("T-002", f.read())
        self.assertEqual(self.mutation()[0], 0)
        self.task(1, path=GUARD)
        self.assertIn("changed since the mutation run", self.mutation()[1])
        with open(os.path.join(self.tmp, GUARD), encoding="utf-8") as f:
            self.score("T-001", f.read())
        code, out = self.mutation()
        self.assertEqual(code, 0, out)


class MixedBranch(Runs):
    """One branch, one commit per task."""

    def test_each_ticket_is_measured_by_its_own_commits(self):
        self.repo()
        self.task(1, path=GUARD, body="y\n" * 30)
        self.task(2)
        code, out = self.t("aidlc-agent-run", "batch_check.py", "--cap", "10")
        self.assertIn("1 lines of code", out)
        self.assertNotIn("over the cap", out)
        self.assertIn("1 commit(s) of this branch belong to other work (001/T-001)", out)
        self.assertIn("Tier 2", self.tier()[1].splitlines()[0])
        self.assertIn("30 changed lines of non-test code", self.t("aidlc-agent-run", "batch_check.py", "--cap", "10", ticket="T-001")[1])

    def test_a_commit_that_names_nothing_still_fails(self):
        self.repo()
        self.task(1)
        self.task(2)
        self.commit("feat: whose is this?")
        code, out = self.batch()
        self.assertEqual(code, 1)
        self.assertIn("has no `Task: NNN/T-nnn` trailer", out)

    def test_the_plan_is_compared_with_the_tickets_own_files(self):
        self.repo()
        self.task(1, path=GUARD)
        self.task(2)
        code, out = self.t("aidlc-task-plan", "plan_check.py", "--require-approved")
        self.assertEqual(code, 0, out)
        self.assertNotIn("guard.ts", out)


class Base(Runs):
    """A base that is not here makes every diff empty."""

    def test_an_unknown_base_stops_the_check(self):
        self.repo()
        self.task(2)
        for skill, script in (("aidlc-tier-review", "tier_check.py"), ("aidlc-agent-run", "batch_check.py")):
            with self.subTest(script=script):
                code, out = self.t(skill, script, base="trunk")
                self.assertEqual(code, 1)
                self.assertIn("cannot compare with 'trunk'", out)
        self.assertEqual(self.pack("G3", "001", "--scope", "T-002", "--base", "trunk")["The change can be compared with its base"]["result"], "FAIL")

    def test_origin_is_used_when_the_branch_is_only_there(self):
        self.repo()
        self.task(2, path=GUARD)
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("branch", "-q", "-D", "main")
        self.assertIn("1 file(s), Tier 3", self.tier()[1])
        self.assertEqual(self.pack("G3", "001", "--scope", "T-002")["Diff guard (secrets, debug code, conflict markers)"]["result"], "PASS")

    def test_the_diff_guard_and_the_ui_check_run_by_hand_use_origin_too(self):
        self.repo()
        self.write("web/page.html", "")
        self.task(2, path="web/page.html", body="<button></button>\n")
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("branch", "-q", "-D", "main")
        code, out = self.run_skill("aidlc-code-review", "diff_guard.py", "--repo", self.tmp, "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("Files in change: 1", out)
        self.assertIn("control-name", self.run_skill("aidlc-ui-quality", "ui_check.py", "--base", "main")[1])
        code, out = self.run_skill("aidlc-code-review", "diff_guard.py", "--repo", self.tmp, "--base", "trunk")
        self.assertEqual(code, 1)
        self.assertIn("cannot compare with 'trunk'", out)

    def test_the_pack_reads_the_branch_without_being_told_the_base(self):
        self.repo()
        self.task(2, body="<<<<<<< HEAD\n")
        self.assertEqual(self.pack("G3", "001", "--scope", "T-002")["Diff guard (secrets, debug code, conflict markers)"]["result"], "FAIL")

    def test_delivery_metrics_say_when_there_is_no_branch_to_measure(self):
        self.repo()
        code, out = self.run_skill("aidlc-delivery-metrics", "delivery_metrics.py", "--branch", "trunk")
        self.assertEqual(code, 1)
        self.assertIn("cannot measure 'trunk'", out)
        out = self.run_skill("aidlc-delivery-metrics", "delivery_metrics.py")[1]
        self.assertIn("no deploy in the window", out)
        self.assertNotIn("-%", out)


class Release(Runs):
    def manifest(self, *args):
        return self.run_skill("aidlc-release-candidate", "release_manifest.py", "check", "--root", "001", *args)

    def test_a_merged_release_is_everything_since_the_framework_came_in(self):
        self.repo()
        self.task(2)
        on_branch = self.manifest()
        self.merge()
        code, out = self.manifest()
        self.assertEqual(code, 1, out)
        self.assertIn("1 commit(s), 1 ticket(s): T-002", out)
        self.assertEqual([x for x in out.splitlines() if x.startswith("FAIL")], [x for x in on_branch[1].splitlines() if x.startswith("FAIL")])

    def test_after_a_tag_the_base_is_that_tag_and_never_the_release_itself(self):
        self.repo()
        self.task(2)
        self.merge()
        self.git("tag", "v0.1.0")
        self.assertIn("1 ticket(s): T-002", self.manifest()[1])          # the tag is this commit: compared with what came before
        self.task(1)
        self.assertIn("v0.1.0..HEAD: 1 commit(s), 1 ticket(s): T-001", self.manifest()[1])

    def test_an_empty_release_fails(self):
        self.repo()
        for skill, script, args in (("aidlc-release-candidate", "release_manifest.py", ["check"]), ("aidlc-state-migration", "migration_check.py", []),
                                    ("aidlc-deployment-plan", "rollback_rehearse.py", ["--verify"])):
            with self.subTest(script=script):
                code, out = self.run_skill(skill, script, *args, "--root", "001", "--base", "main")
                self.assertEqual(code, 1, out)
                self.assertIn("nothing in this release to check", out)


class WholeFeature(Runs):
    def done(self):
        self.edit(TASKS, "| todo |", "| done |")

    def test_without_a_ticket_every_unreviewed_task_is_checked(self):
        self.repo()
        self.task(1, path=GUARD)
        self.task(2)
        self.done()
        rows = self.pack("G3", "001")
        self.assertIn("T-001, T-002", rows["Finished tasks without a review"]["detail"])
        self.assertEqual(rows["There is a change to review"]["detail"], "all 2 tickets")
        self.assertRegex(rows["Mutation gate on critical modules"]["detail"], r"^1 of 2 \(T-001\), e\.g\. T-001: .*no recorded mutation result")
        with open(os.path.join(self.tmp, LOG), "a", encoding="utf-8") as f:
            f.write("| G3 | 2026-01-07 | approved | Minh | T-001 | page | |\n")
        self.assertNotIn("T-001", self.pack("G3", "001")["Finished tasks without a review"]["detail"])

    def test_the_folders_with_tests_are_found(self):
        self.repo()
        self.task(2)
        self.assertIn("Covered 2/2", self.pack("G3", "001", "--scope", "T-002")["Criteria have tests in code"]["detail"])

    def test_the_words_may_stand_in_either_order(self):
        want = self.ws("aidlc_gate.py", "G2", "--root", "001")
        for words in (("G2", "001"), ("001", "G2"), ("pack", "g2", "001")):
            with self.subTest(words=words):
                self.assertEqual(self.ws("aidlc_gate.py", *words), want)
        code, out = self.ws("aidlc_gate.py", "001")
        self.assertEqual(code, 2)
        self.assertIn("which gate? For example: aidlc_gate.py G4 --root 001", out)


class SpecAfterTheBuild(Runs):
    """`create` in a spec means: not there before this feature. What the feature itself built is no surprise."""

    def check(self):
        return self.run_skill("aidlc-ticket-contract", "ticket_check.py", "--root", "001", "--ticket", "T-002")

    def start(self):
        self.edit(LOG, "| G2 | 2026-01-03 | approved |", "| G2 | 2026-01-03 | rejected |")
        self.edit(G + "tickets/T-002.md", f"| `{CODE}` | change |", "| `src/server/orders/late.ts` | create |")

    def test_a_file_built_from_the_ticket_without_a_g2_is_fine(self):
        self.start()
        self.repo()
        self.task(2, path="src/server/orders/late.ts")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("marked create", out)

    def test_a_ticket_written_after_its_code_is_told_so_and_does_not_fail(self):
        os.remove(os.path.join(self.tmp, G, "tickets/T-002.md"))
        self.repo()
        self.task(2, path="src/server/orders/late.ts")
        from test_develop_scripts import TICKET
        self.write(G + "tickets/T-002.md", textwrap.dedent(TICKET))
        self.start()
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: T-002: src/server/orders/late.ts is marked create and it exists; this feature's own commit", out)

    def test_a_file_that_was_there_before_still_fails(self):
        self.edit(G + "tickets/T-002.md", f"| `{CODE}` | change |", f"| `{CODE}` | create |")
        self.repo()
        self.assertIn("FAIL: T-002: " + CODE, self.check()[1])


class NextStep(Runs):
    def note(self, adr):
        shutil.rmtree(os.path.join(self.tmp, "aidlc/specs/system/adr"), ignore_errors=True)
        os.remove(os.path.join(self.tmp, F, "construction/architecture.md"))
        self.write(F + "construction/design-note.md", "# Design note\nStatus: Validated on 2026-01-03\n\n## Decisions\n\n"
                   "| ID | Decision | Drives | Tier 3 | ADR needed | Status | Choice | ADR |\n|---|---|---|---|---|---|---|---|\n"
                   f"| D-1 | Where it lives | FR-001 | no | {adr} | chosen | A | - |\n")

    def adr_row(self):
        return next(x for x in self.ws("aidlc_status.py", "--root", "001")[1].splitlines() if "Decision records" in x)

    def test_no_decision_record_is_asked_for_when_no_decision_needs_one(self):
        self.edit(LOG, "| G2 | 2026-01-03 | approved |", "| G2 | 2026-01-03 | rejected |")
        self.note("no")
        self.assertIn("(optional)", self.adr_row())
        self.edit(F + "construction/design-note.md", "| no | no |", "| no | yes |")
        self.assertNotIn("(optional)", self.adr_row())

    def test_after_g2_and_the_build_the_review_comes_next(self):
        self.note("yes")
        self.edit(TASKS, "| todo |", "| done |")
        self.assertIn("Next step: G3 Code Review", self.ws("aidlc_status.py", "--root", "001")[1])


class Words(Fixture):
    def test_every_reader_knows_a_running_task(self):
        self.edit(TASKS, "| todo |", "| doing |")
        self.assertEqual([t["status"] for t in S.tasks(self.F)], ["done", "in-progress"])
        path = os.path.join(self.tmp, TASKS)
        self.assertRegex(self.run_script("aidlc-task-implementation", "tasks_tool.py", "next", path)[1], r"In progress:\n  T-002")
        self.assertIn("in progress 1", self.run_script("aidlc-delivery-report", "bolt_report.py", path)[1])
        self.assertEqual([S.task_status(x) for x in ("", "Finished", "In Progress", "parked")], ["todo", "done", "in-progress", "parked"])

    def test_one_runbook_beside_the_plan_is_a_runbook(self):
        self.write(F + "operations/runbook-orders.md", "# Runbook\n")
        self.write(F + "operations/runbooks/queue.md", "# Runbook\n")
        self.assertEqual([os.path.basename(p) for p in S.runbooks(self.F)], ["runbook-orders.md", "queue.md"])
        self.assertIn("2 runbook(s)", self.ws("aidlc_gate.py", "G5", "001")[1])

    def test_the_often_missed_table_wants_a_case_or_a_reason(self):
        run = lambda: self.run_script("aidlc-test-case-design", "tc_check.py", "--root", "001")
        code, out = run()
        self.assertEqual(code, 0, out)
        self.assertIn('no "Often missed" table: say for each of 10 situations', out)
        with open(os.path.join(self.tmp, F, "qa/test-cases.md"), "a", encoding="utf-8") as f:
            f.write("\n## Often missed\n\n| Situation | Cases or reason |\n|---|---|\n| Leaving in the middle | TC-001 |\n"
                    "| Cancel and repeat | TC-099 |\n| Focus and keys | none: no screen |\n| Small and narrow | none |\n")
        out = run()[1]
        listed = next(x for x in out.splitlines() if "with no case and no reason" in x)
        for name, bare in (("Leaving in the middle", False), ("Cancel and repeat", True), ("Focus and keys", False), ("Small and narrow", True), ("There and back", True)):
            self.assertEqual(name in listed, bare, name)


class FalseAlarms(Runs):
    def test_an_option_that_a_program_parses_is_known(self):
        self.write("README.md", "# Shop\n\nWrite it with `--out file` or `--outline`.\n")
        self.write("src/tool.py", "p.add_argument('--out')\n")
        self.repo()
        out = self.run_skill("aidlc-living-docs", "doc_drift.py")[1]
        self.assertNotIn("`--out`", out)
        self.assertIn("names `--outline`, which no option or script accepts", out)

    def css(self, text):
        self.write("web/style.css", text)
        return self.run_skill("aidlc-ui-quality", "ui_check.py", os.path.join(self.tmp, "web/style.css"))

    def test_the_outline_of_a_heading_is_a_warning_and_of_a_button_a_failure(self):
        code, out = self.css(".page h2 { outline: none }\n")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"WARN: .*focus-gone")
        code, out = self.css(".page button { outline: none }\n")
        self.assertEqual(code, 1, out)
        code, out = self.css("svg :focus, svg:focus { outline: none }\n.cell:focus .ring { stroke: red }\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.css(".page :focus { outline: none }\n")[0], 1)

    def test_only_the_newest_mutation_record_of_a_module_is_debt(self):
        self.repo()
        self.score("T-001", "a", at="2026-01-05T10:00:00", value=71)
        self.score("T-002", "b", at="2026-01-06T10:00:00", value=88)
        out = self.run_skill("aidlc-tech-debt", "debt_scan.py")[1]
        self.assertIn("score 88%", out)
        self.assertNotIn("score 71%", out)

    def test_design_trace_runs_live_and_specs_may_be_enough_when_the_designer_says_so(self):
        self.write(F + "design/traceability.md", "Result: PASS\n")
        self.write(F + "design/screens/SCR-001-orders.md", "# Orders\n\nUS-001.1 and US-001.2\n")
        row = lambda: self.pack("G2", "001")["Design traceability"]
        self.assertEqual(row()["result"], "FAIL")
        self.assertIn("US-001.1 screen not built (+1 more)", row()["detail"])
        self.write(F + "design/design-brief.md", "# Brief\n\nNo HTML designs: the screens reuse the ones that exist.\n")
        self.assertEqual(row()["result"], "PASS", row())
        self.write(F + "design/design-brief.md", "# Brief\n\nUS-001 has no screen: it is a job.\n")
        os.remove(os.path.join(self.tmp, F, "design/screens/SCR-001-orders.md"))
        self.assertEqual(row()["result"], "PASS", row())


if __name__ == "__main__":
    unittest.main(verbosity=1)
