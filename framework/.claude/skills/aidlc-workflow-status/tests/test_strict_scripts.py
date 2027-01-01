#!/usr/bin/env python3
"""Tests for strict mode (`[gates] strict` in aidlc/config.toml). Run: python3 test_strict_scripts.py

Off, the default: a gate may be approved in advance and a change that lacks a gate may be merged; both are reported.
On: neither. Each rule is tried in both modes, because a switch that changes too much is as wrong as one that changes
nothing. Standard library only.
"""
import json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "scripts")]
from test_aidlc_scripts import Fixture, SKILLS  # noqa: E402
from test_develop_scripts import Develop, FastLane  # noqa: E402

MODEL = "\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
ADVANCE = "Lan (owner), by standing delegation"
LOG = "aidlc/specs/001-demo/gates.md"
TASKS = "aidlc/specs/001-demo/construction/tasks.md"
CODE = "feat: cancel\n\nTask: 001/T-002" + MODEL


class Strict(Develop):
    def config(self, text):
        """Set the [gates] table of the project file; "" takes it out."""
        path = os.path.join(self.tmp, "aidlc", "config.toml")
        with open(path, encoding="utf-8") as f:
            head = f.read().split("\n[gates]")[0].rstrip("\n")
        self.write("aidlc/config.toml", head + "\n" + (f"\n[gates]\n{text}\n" if text else ""))

    def strict(self, on=True):
        self.config(f"strict = {'true' if on else 'false'}")

    def in_advance(self, *gates):
        """Approve these gates by standing delegation instead of by a person."""
        if "G1" in gates:
            self.edit(LOG, "Lan (PO) | cycle 1", ADVANCE + " | cycle 1")
        if "G2" in gates:
            self.edit(LOG, "Minh (Architect), Lan (PO) |", ADVANCE + " |")

    def row(self, gate, scope, who="Minh (Dev)", decision="approved", date="2026-01-07"):
        with open(os.path.join(self.tmp, LOG), "a", encoding="utf-8") as f:
            f.write(f"| {gate} | {date} | {decision} | {who} | {scope} | evidence | |\n")

    def merge(self, *args):
        return self.ws("aidlc_gate.py", "merge", "--base", "main", *args)

    def pack(self, gate):
        """{check: (result, detail)} of a gate pack."""
        out = self.ws("aidlc_gate.py", gate, "--root", "001", "--format", "json")[1]
        return {c["check"]: (c["result"], c["detail"]) for c in json.loads(out)["checks"]}


class Mode(Strict):
    """`[project] mode`: team is strict mode with G3 read from the pull request; solo leaves the settings as written."""

    def mode(self, value, rel="aidlc/config.toml"):
        path = os.path.join(self.tmp, rel)
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else "[project]\n"
        lines = [x for x in text.split("\n") if not x.startswith("mode =")]
        lines.insert(lines.index("[project]") + 1, f'mode = "{value}"')
        self.write(rel, "\n".join(lines))

    def where(self):
        return self.ws("aidlc_config.py", "strict")[1].strip()

    def source(self, base="main"):
        import aidlc_config, aidlc_develop
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            return aidlc_develop.review_source(self.tmp, base, aidlc_config.load())
        finally:
            os.chdir(cwd)

    def test_solo_changes_nothing(self):
        self.mode("solo")
        self.repo()
        self.assertEqual((self.where(), self.source()), ("off", "record"))

    def test_team_is_strict_and_reads_the_pull_request(self):
        self.mode("team")
        self.repo()
        self.assertEqual((self.where(), self.source()), ("on (set in aidlc/config.toml)", "pull_request"))

    def test_neither_a_branch_nor_a_personal_file_leaves_team_mode(self):
        self.mode("team")
        self.repo()
        self.mode("solo")
        self.mode("solo", "aidlc/config.local.toml")
        self.assertEqual((self.where(), self.source()), ("on (set in main)", "pull_request"))

    def test_a_misspelt_mode_counts_as_team_and_is_named(self):
        self.mode("Team ")
        self.assertIn("on", self.where())
        code, out = self.ws("aidlc_config.py", "validate")
        self.assertNotEqual(code, 0)
        self.assertIn("project.mode", out)

    def test_the_guard_refuses_a_row_approved_in_advance_in_team_mode(self):
        hook = os.path.join(os.path.dirname(SKILLS), "hooks", "aidlc_guard.py")
        call = json.dumps({"tool_name": "Edit", "cwd": self.tmp, "tool_input": {
            "file_path": os.path.join(self.tmp, LOG), "old_string": "",
            "new_string": f"| G1 | 2026-01-07 | approved | {ADVANCE} | cycle 2 | brief | |\n"}})
        for value, expected in (("solo", '"ask"'), ("team", '"deny"')):
            self.mode(value)
            out = subprocess.run([sys.executable, hook], input=call, capture_output=True, text=True, cwd=self.tmp).stdout
            self.assertIn(expected, out, value)


class Switch(Strict):
    """Where the setting is read, and that a change cannot loosen the rules it is judged by."""
    def where(self):
        return self.ws("aidlc_config.py", "strict")[1].strip()

    def test_it_is_off_until_someone_turns_it_on(self):
        self.assertEqual(self.where(), "off")
        self.strict(False)
        self.assertEqual(self.where(), "off")
        self.strict()
        self.assertEqual(self.where(), "on (set in aidlc/config.toml)")

    def test_a_branch_cannot_switch_off_what_the_default_branch_switched_on(self):
        self.strict()
        self.repo()
        self.strict(False)
        self.assertEqual(self.where(), "on (set in main)")
        self.commit("chore: loosen")
        self.assertEqual(self.where(), "on (set in main)")

    def test_a_branch_can_switch_it_on_for_itself(self):
        self.repo()
        self.strict()
        self.assertEqual(self.where(), "on (set in aidlc/config.toml)")

    def test_it_is_off_again_once_the_default_branch_says_so(self):
        self.strict()
        self.repo()
        self.strict(False)
        self.commit("chore: loosen")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-edit", "feat/001-cancel")
        self.assertEqual(self.where(), "off")

    def test_only_origin_has_the_default_branch_as_in_ci(self):
        self.strict()
        self.repo()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("branch", "-D", "main")
        self.strict(False)
        self.assertEqual(self.where(), "on (set in origin/main)")

    def test_the_personal_file_can_tighten_and_never_loosen(self):
        self.strict()
        self.write("aidlc/config.local.toml", "[gates]\nstrict = false\n")
        self.assertEqual(self.where(), "on (set in aidlc/config.toml)")
        self.strict(False)
        self.write("aidlc/config.local.toml", "[gates]\nstrict = true\n")
        self.assertEqual(self.where(), "on (set in aidlc/config.local.toml)")

    def test_a_project_in_a_subfolder_reads_its_own_default_branch(self):
        self.strict()
        top = self.tmp
        self.git("init", "-q", "-b", "main")
        os.makedirs(os.path.join(top, "apps"))
        for name in ("aidlc", "docs", "src"):
            os.rename(os.path.join(top, name), os.path.join(top, "apps", name))
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.git("checkout", "-qb", "feat/x")
        self.addCleanup(setattr, self, "tmp", top)
        self.tmp = os.path.join(top, "apps")
        self.strict(False)
        self.assertEqual(self.where(), "on (set in main)")

    def test_a_value_that_is_not_true_or_false_is_named_and_counts_as_on(self):
        self.config('strict = "false"')
        code, out = self.ws("aidlc_config.py", "validate")
        self.assertEqual(code, 1)
        self.assertIn("gates.strict must be true or false", out)
        self.assertTrue(self.where().startswith("on"))


class InAdvance(Strict):
    """An approval given in advance: counts when strict mode is off, and not when it is on."""
    def test_off_the_next_gate_accepts_it_and_says_nobody_read_it(self):
        self.in_advance("G1", "G2")
        p = self.pack("G3")
        self.assertEqual(p["G2 Spec Freeze approved"][0], "PASS")
        self.assertEqual(p["Earlier gates read by a person"][0], "WARN")
        self.assertNotIn("Strict mode", self.ws("aidlc_gate.py", "G3", "--root", "001")[1])

    def test_on_the_next_gate_fails_and_says_why(self):
        self.in_advance("G1", "G2")
        self.strict()
        p = self.pack("G3")
        self.assertEqual(p["G2 Spec Freeze approved"][0], "FAIL")
        self.assertIn("approved in advance on 2026-01-03 by " + ADVANCE, p["G2 Spec Freeze approved"][1])
        self.assertEqual(p["Earlier gates read by a person"], ("FAIL", "G1 approved in advance, which strict mode does not accept: a named "
                                                               "person decides on them first"))
        self.assertIn("Strict mode is on (set in aidlc/config.toml)", self.ws("aidlc_gate.py", "G3", "--root", "001")[1])

    def test_on_a_plain_approval_counts_as_before(self):
        before = self.pack("G3")
        self.strict()
        self.assertEqual(self.pack("G3"), before)

    def test_on_the_gate_itself_is_open_again_until_a_person_approves(self):
        self.in_advance("G1")
        self.strict()
        self.assertEqual(self.pack("G1")["Approved in advance"][0], "MANUAL")
        self.assertIn("## G1 Requirements Signoff", self.ws("aidlc_gate.py", "all", "--root", "001")[1])
        self.assertEqual(self.pack("G2")["G1 Requirements Signoff approved"][0], "FAIL")
        self.row("G1", "cycle 1", "Lan (PO)", date="2026-01-08")
        self.assertEqual(self.pack("G2")["G1 Requirements Signoff approved"][0], "PASS")
        self.assertNotIn("Approved in advance", self.pack("G1"))
        self.assertNotIn("## G1 Requirements Signoff", self.ws("aidlc_gate.py", "all", "--root", "001")[1])

    def test_the_status_sends_people_back_to_the_gate_only_in_strict_mode(self):
        self.in_advance("G1")
        self.assertNotIn("Next step: G1", self.ws("aidlc_status.py", "--root", "001")[1])
        self.strict()
        out = self.ws("aidlc_status.py", "--root", "001")[1]
        self.assertIn("Next step: G1 Requirements Signoff", out)
        self.assertIn("which strict mode does not accept", out)

    def test_the_status_points_at_every_open_gate_when_the_code_is_there_already(self):
        self.in_advance("G1", "G2")
        self.repo()
        self.commit(CODE)
        self.strict()
        self.assertIn("One page with every open gate: aidlc_gate.py all --root 001", self.ws("aidlc_status.py", "--root", "001")[1])
        self.assertIn("Built / a person reviews what was built", self.ws("aidlc_status.py")[1])

    def test_code_under_a_g2_given_in_advance_is_in_no_lane_only_in_strict_mode(self):
        self.in_advance("G2")
        self.repo()
        self.commit(CODE)
        self.assertEqual(self.ws("lane_check.py")[0], 0)
        self.strict()
        code, out = self.ws("lane_check.py")
        self.assertEqual(code, 1)
        self.assertIn("001-demo has no approved G2 (given in advance, and strict mode is on)", out)

    def test_a_ticket_does_not_start_on_it(self):
        self.in_advance("G2")
        entry = lambda: self.run_skill("aidlc-ticket-contract", "ticket_check.py", "--root", "001", "--ticket", "T-002", "--entry")
        self.assertEqual(entry()[0], 0, entry()[1])
        self.strict()
        self.assertEqual(entry()[0], 1)
        self.assertIn("given in advance, and strict mode is on", entry()[1])

    def test_history_stays_as_it_was_written(self):
        self.in_advance("G1", "G2")
        before = self.ws("aidlc_metrics.py", "--root", "001", "--format", "json")[1]
        self.strict()
        after = self.ws("aidlc_metrics.py", "--root", "001", "--format", "json")[1]
        facts = lambda t: {k: v for k, v in json.loads(t)["features"][0]["gates"].items() if k != "built_before_freeze"}
        self.assertEqual(facts(after), facts(before))
        self.assertEqual(facts(after)["delegated"], 2)

    def test_the_doctor_warns_about_an_old_one_and_stays_green(self):
        self.in_advance("G1", "G2")
        self.strict()
        self.repo()
        code, out = self.ws("aidlc_doctor.py", "--scope", "specs")
        self.assertEqual(code, 0, out)
        self.assertIn("Strict mode is on (aidlc/config.toml), so it does not count", out)


class Merge(Strict):
    """aidlc_gate.py merge: informs when strict mode is off, and stops product code that lacks a gate when it is on."""
    def blocked(self, *want):
        code, out = self.merge()
        self.assertEqual(code, 1, out)
        for w in want:
            self.assertIn(w, out.split("These stop the merge:")[1])
        return out

    def free(self):
        code, out = self.merge()
        self.assertEqual(code, 0, out)
        return out

    def test_a_missing_review_is_reported_and_stops_the_merge_only_in_strict_mode(self):
        self.repo()
        self.commit(CODE)
        self.assertNotIn("Strict mode", self.free())
        self.strict()
        self.blocked("001-demo: G3 Code Review of T-002: not approved")
        self.row("G3", "T-002, PR #7")
        self.assertIn("No gate is missing", self.free())

    def test_a_review_of_another_task_or_a_rejection_is_not_this_ones(self):
        self.strict()
        self.repo()
        self.commit(CODE)
        self.row("G3", "T-001")
        self.blocked("G3 Code Review of T-002")
        self.row("G3", "T-002", decision="rejected")
        self.blocked("G3 Code Review of T-002: rejected on 2026-01-07 by Minh (Dev)")

    def test_the_last_decision_counts(self):
        self.strict()
        self.repo()
        self.commit(CODE)
        self.row("G3", "T-002")
        self.free()
        self.row("G3", "T-002", decision="rejected", date="2026-01-08")
        self.row("G3", "T-001", date="2026-01-09")                          # another task's review changes nothing
        self.blocked("G3 Code Review of T-002: rejected on 2026-01-08")
        self.row("G3", "T-002", date="2026-01-10")
        self.free()
        self.row("G2", "UOW-1", "Lan (PO)", "rejected", "2026-01-11")
        self.blocked("G2 Spec Freeze of UOW-1: rejected on 2026-01-11")

    def test_gates_given_in_advance_do_not_let_code_through(self):
        self.in_advance("G1", "G2")
        self.repo()
        self.commit(CODE)
        self.row("G3", "T-002", ADVANCE)
        self.free()
        self.strict()
        self.blocked("in no lane")                                   # G2 does not count, so its code has no lane
        self.row("G2", "UOW-1", "Minh (Architect)")
        self.blocked("G1 Requirements Signoff: approved in advance", "G3 Code Review of T-002: approved in advance")
        self.row("G1", "cycle 1", "Lan (PO)")
        self.row("G3", "T-002")
        self.free()

    def test_a_g2_for_another_unit_does_not_cover_this_one(self):
        self.edit(TASKS, "| T-002 | Cancel button | UOW-1 |", "| T-002 | Cancel button | UOW-2 |")
        self.strict()
        self.repo()
        self.commit(CODE)
        self.row("G3", "T-002")
        self.blocked("G2 Spec Freeze of UOW-2: not approved")
        self.row("G2", "UOW-2")
        self.free()

    def test_code_in_no_lane_is_stopped_only_in_strict_mode(self):
        self.repo()
        self.commit("feat: ten more things")
        self.free()
        self.strict()
        self.blocked("1 commit(s) with product code are in no lane")

    def test_documents_alone_are_never_stopped(self):
        self.edit(LOG, "| G2 | 2026-01-03 | approved |", "| G2 | 2026-01-03 | rejected |")
        self.strict()
        self.repo()
        self.commit("docs: a story", path="aidlc/specs/001-demo/inception/notes.md")
        self.assertIn("G2 Spec Freeze is not approved", self.free())        # still listed

    def test_missing_evidence_informs_and_the_flag_still_stops_it(self):
        self.repo()
        self.edit(TASKS, "| todo |", "| done |")
        self.commit(CODE)
        self.row("G3", "T-002")
        self.assertEqual(self.merge("--strict")[0], 1)                       # as before, in either mode
        self.strict()
        self.assertIn("no release readiness report", self.free())
        self.assertEqual(self.merge("--strict")[0], 1)

    def test_a_fix_needs_a_review_that_names_the_defect(self):
        self.write("aidlc/specs/001-demo/qa/defects/DEF-0004-late.md", "# DEF-0004: Late\n\nStatus: open\nSeverity: Major\n")
        self.strict()
        self.repo()
        self.commit("fix: late\n\nFixes: DEF-0004" + MODEL)
        self.blocked("001-demo: G3 Code Review of DEF-0004: not approved")
        self.row("G3", "DEF-0004")
        self.free()

    def test_a_plain_revert_is_not_held_up(self):
        self.strict()
        self.repo()
        self.git("commit", "-qm", "wip", "--allow-empty")
        self.git("checkout", "-q", "main")
        self.commit(CODE)
        self.git("checkout", "-qb", "fix/undo")
        self.git("revert", "--no-edit", "HEAD")
        self.free()

    def test_on_github_the_review_is_left_to_branch_protection(self):
        self.edit("aidlc/config.toml", "[people]", '[review]\nsource = "pull_request"\n[people]')
        self.strict()
        self.repo()
        self.commit(CODE)
        self.assertIn("held by branch protection", self.free())
        self.edit(LOG, "| G1 | 2026-01-01 | approved |", "| G1 | 2026-01-01 | rejected |")
        self.blocked("G1 Requirements Signoff: rejected on 2026-01-01")

    def test_a_change_cannot_loosen_its_own_merge(self):
        self.strict()
        self.repo()
        self.strict(False)
        self.commit(CODE)
        self.assertIn("Strict mode is on (set in main)", self.blocked("G3 Code Review of T-002"))

    def test_the_branch_it_merges_into_decides_too(self):
        self.repo()
        self.git("checkout", "-qb", "release/1")
        self.strict()
        self.git("commit", "-qam", "chore: strict")
        self.git("checkout", "-q", "feat/001-cancel")
        self.commit(CODE)
        self.assertEqual(self.merge()[0], 0)
        code, out = self.ws("aidlc_gate.py", "merge", "--base", "release/1")
        self.assertEqual(code, 1, out)
        self.assertIn("Strict mode is on (set in release/1)", out)

    def test_code_not_committed_yet_is_said_to_be_unjudged(self):
        self.strict()
        self.repo()
        self.write("src/server/orders/new.ts", "export const y = 1;\n")
        self.assertIn("Code that is not committed yet was not judged", self.free())


class Lanes(Strict):
    def test_the_doctor_turns_red_for_code_in_no_lane(self):
        self.repo()
        self.commit("feat: no lane")
        self.assertEqual(self.ws("aidlc_doctor.py", "--scope", "specs")[0], 0)
        self.strict()
        self.assertEqual(self.ws("aidlc_doctor.py", "--scope", "specs")[0], 1)

    def test_strict_mode_wins_over_lane_warn(self):
        self.edit("aidlc/config.toml", "[people]", '[develop]\nlane = "warn"\n[people]')
        self.strict()
        self.repo()
        self.commit("feat: no lane")
        self.assertEqual(self.ws("aidlc_doctor.py", "--scope", "specs")[0], 1)


class FastPage(FastLane):
    """The one approval of a fast-lane page, given in advance."""
    def test_a_page_approved_in_advance_opens_the_lane_only_when_strict_mode_is_off(self):
        self.page()
        self.approve(ADVANCE)
        self.assertEqual(self.cc("--require-approved")[0], 0, self.cc("--require-approved")[1])
        with open(os.path.join(self.tmp, "aidlc", "config.toml"), "a", encoding="utf-8") as f:
            f.write("\n[gates]\nstrict = true\n")
        code, out = self.cc("--require-approved")
        self.assertEqual(code, 1)
        self.assertIn("it was given in advance, which strict mode does not accept", out)
        self.assertIn("which strict mode does not accept", self.ws("aidlc_status.py", "--root", "002")[1])


# Only what is new here: the inherited tests run in their own suite
for name in [n for n in dir(FastLane) if n.startswith("test_")]:
    setattr(FastPage, name, None)

class StrictCommand(Develop):
    def switch(self, *args):
        return self.run_skill("aidlc-workflow-status", "aidlc_config.py", "strict", *args)

    def config(self):
        with open(os.path.join(self.tmp, "aidlc/config.toml"), encoding="utf-8") as f:
            return f.read()

    def test_on_and_off_change_the_one_line_and_keep_the_rest(self):
        self.write("aidlc/config.toml", '# mine\n[project]\nname = "x"\n\n# about gates\n[gates]\nstrict = false   # keep\n\n[qa]\nmin_pass_all = 90\n')
        code, out = self.switch("on")
        self.assertEqual(code, 0, out)
        self.assertIn("strict = true   # keep", self.config())
        self.assertIn("# mine", self.config())
        self.assertIn("min_pass_all = 90", self.config())
        self.assertIn("on (set in", self.switch()[1])
        self.assertEqual(self.switch("off")[0], 0)
        self.assertIn("strict = false   # keep", self.config())

    def test_a_config_without_the_line_or_the_table_gets_it(self):
        for text in ('[project]\nname = "x"\n', '[gates]\n\n[qa]\nmin_pass_all = 90\n'):
            self.write("aidlc/config.toml", text)
            self.assertEqual(self.switch("on")[0], 0, text)
            self.assertIn("on (set in", self.switch()[1], text)
            self.assertEqual(self.config().count("[gates]"), 1)

    def test_off_says_why_it_is_still_on(self):
        self.write("aidlc/config.toml", '[project]\nmode = "team"\n[gates]\nstrict = true\n')
        code, out = self.switch("off")
        self.assertEqual(code, 1, out)
        self.assertIn("still on", out)

    def test_another_word_is_refused_and_changes_nothing(self):
        self.write("aidlc/config.toml", "[gates]\nstrict = false\n")
        self.assertNotEqual(self.switch("maybe")[0], 0)
        self.assertEqual(self.config(), "[gates]\nstrict = false\n")


if __name__ == "__main__":
    unittest.main()
