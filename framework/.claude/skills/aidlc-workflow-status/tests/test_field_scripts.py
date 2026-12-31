#!/usr/bin/env python3
"""Tests for what the first real product built with the framework showed. Run: python3 test_field_scripts.py

Each one is a checker that was wrong in use: it failed good work, passed on nothing, or did not see the work at all.
Standard library only.
"""
import concurrent.futures, glob, json, os, re, subprocess, sys, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "scripts")]
from test_aidlc_scripts import Fixture, SKILLS  # noqa: E402
from test_develop_scripts import Develop, G  # noqa: E402
import aidlc_specs as S  # noqa: E402

MODEL = "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
HOOK = os.path.join(os.path.dirname(SKILLS), "hooks", "aidlc_commit_msg.py")


class Tables(Develop):
    """A row the reader does not know must not become the header of the rows below it."""

    def test_an_unknown_row_is_skipped_and_the_rows_after_it_are_kept(self):
        rows = S.table_rows("| ID | Title |\n|:--|---|\n| T-001 | a |\n| later | b |\n| T-002 | c |\n", r"^T-\d+$")
        self.assertEqual([(r["id"], r["title"]) for r in rows], [("T-001", "a"), ("T-002", "c")])

    def test_two_tables_with_no_blank_line_keep_their_own_headers(self):
        rows = S.table_rows("| ID | A |\n|---|---|\n| T-001 | a |\n| ID | B |\n|---|---|\n| T-002 | b |\n", r"^T-\d+$")
        self.assertEqual(rows, [{"id": "T-001", "a": "a"}, {"id": "T-002", "b": "b"}])

    def test_a_row_of_dashes_or_a_repeated_rule_hides_no_row(self):
        for line in ("| - | - |", "|---|---|", "| -- | -- |"):
            with self.subTest(line=line):
                rows = S.table_rows(f"| ID | Status |\n|---|---|\n| T-001 | open |\n{line}\n| T-002 | todo |\n", r"^T-\d+$")
                self.assertEqual([(r["id"], r["status"]) for r in rows], [("T-001", "open"), ("T-002", "todo")])
        self.assertEqual([r["id"] for r in S.table_rows("| ID | S |\n|-|-|\n| x | |\n| - | - |\n| T-002 | a |\n", r"^T-\d+$")], ["T-002"])

    def test_an_open_high_threat_above_a_row_of_dashes_still_stops_g5(self):
        path = "aidlc/specs/001-demo/construction/threat-model.md"
        self.edit(path, "| TC-003 | - | mitigated |", "| TC-003 | - | open |\n" + "| - " * 9 + "|")
        rows = json.loads(self.ws("aidlc_gate.py", "G5", "--root", "001", "--format", "json")[1])["checks"]
        self.assertEqual({r["check"]: r["result"] for r in rows}["No open High threat"], "FAIL")

    def test_the_plan_reads_files_without_an_extension_by_itself(self):
        self.edit(G + "plans/T-002.md", "| `src/server/orders/cancel.ts` | change | 2 | the rule |",
                  "| `Dockerfile` | create | 2 | the image |\n    | `src/server/orders/cancel.ts` | change | 2 | the rule |")
        self.repo()
        out = self.run_skill("aidlc-task-plan", "plan_check.py", "--root", "001", "--ticket", "T-002")[1]
        self.assertIn("3 file(s)", out)
        self.assertIn("Dockerfile is in the plan but not in the ticket", out)

    def test_files_without_an_extension_are_files(self):
        self.edit(G + "plans/T-002.md", "| `src/server/orders/cancel.ts` | change | 2 | the rule |",
                  "| `Dockerfile` | create | 2 | the image |\n    | `app/(shop)/[id]/page.tsx` | create | 2 | a route |\n    | `src/server/orders/cancel.ts` | change | 2 | the rule |")
        self.edit(G + "tickets/T-002.md", "| `src/server/orders/cancel.ts` | change | the rule |",
                  "| `Dockerfile` | create | the image |\n    | `app/(shop)/[id]/page.tsx` | create | a route |\n    | `src/server/orders/cancel.ts` | change | the rule |")
        self.repo()
        self.commit("build: image\n\nTask: 001/T-002" + MODEL, path="Dockerfile", body="FROM scratch\n")
        code, out = self.run_skill("aidlc-task-plan", "plan_check.py", "--root", "001", "--ticket", "T-002", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertNotIn("not in the", out)

    def test_a_file_left_out_of_the_plan_still_fails(self):
        self.repo()
        self.commit("build: image\n\nTask: 001/T-002" + MODEL, path="Dockerfile", body="FROM scratch\n")
        out = self.run_skill("aidlc-task-plan", "plan_check.py", "--root", "001", "--ticket", "T-002", "--base", "main")[1]
        self.assertIn("Dockerfile", out)


class Help(unittest.TestCase):
    def test_every_script_can_say_how_it_is_used(self):
        scripts = [p for p in glob.glob(os.path.join(SKILLS, "*", "scripts", "*.*")) if p.endswith((".py", ".mjs")) and not p.endswith("_rt.mjs") and "argparse" in open(p, encoding="utf-8").read()]
        self.assertGreater(len(scripts), 30)
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            done = list(pool.map(lambda p: (p, subprocess.run([sys.executable, p, "--help"], capture_output=True, text=True)), scripts))
        self.assertEqual([os.path.basename(p) for p, r in done if r.returncode], [])


class RedRun(Develop):
    def test_a_criterion_named_early_in_a_long_output_counts(self):
        run = "print('FAIL US-001.1 cancels a fresh order'); print('at line\\n' * 100); raise SystemExit(1)"
        tf = lambda *a: self.run_skill("aidlc-tdd-acceptance", "test_first.py", a[0], "--root", "001", "--ticket", "T-002", *a[1:])
        self.assertEqual(tf("record-red", "--", sys.executable, "-c", run)[0], 0)
        self.assertNotIn("names none of the ticket's criteria", tf("check")[1])
        self.assertEqual(tf("record-red", "--", sys.executable, "-c", "print('boom'); raise SystemExit(1)")[0], 0)
        self.assertIn("names none of the ticket's criteria", tf("check")[1])

    def test_a_run_that_never_reached_the_tests_is_said_to_prove_nothing(self):
        tf = lambda *a: self.run_skill("aidlc-tdd-acceptance", "test_first.py", a[0], "--root", "001", "--ticket", "T-002", *a[1:])
        tf("record-red", "--", sys.executable, "-c", "print(\"Error: Cannot find module './cancel.ts'\"); raise SystemExit(1)")
        self.assertIn("stopped before the tests ran", tf("check")[1])
        frame = "Error: Failed to resolve import './cancel'\\n  1  |  import x\\n> 2 |  it('US-001.1 cancels', () => {"
        tf("record-red", "--", sys.executable, "-c", f'print("{frame}"); raise SystemExit(1)')
        self.assertIn("stopped before the tests ran", tf("check")[1])      # the ID is in the code frame, not in a result


class WhatABuildRanInto(Develop):
    def test_a_question_that_only_mentions_a_closing_word_is_still_open(self):
        rows = ("| ID | Question | Owner | Blocks |\n|---|---|---|---|\n"
                "| OQ-7 | What happens when the buyer has not accepted a deferred payment? | Lan | FR-001 |\n"
                "| OQ-8 | Which limit? Answered: 30 days | Lan | FR-001 |\n"
                "| OQ-9 | Which colour? | Lan | deferred to v2 |\n")
        self.write("aidlc/specs/001-demo/inception/requirements.md", "Status: Draft\n\n## Open questions\n" + rows)
        out = self.run_skill("aidlc-workflow-status", "aidlc_gate.py", "G1", "--root", "001")[1]
        self.assertIn("OQ-7", out)
        self.assertNotIn("OQ-8", out)
        self.assertNotIn("OQ-9", out)

    def test_a_spec_may_change_a_file_that_another_units_spec_creates(self):
        self.edit(G + "UOW-1/spec.md", "| `src/server/orders/cancel.ts` | change |",
                  "| `src/server/orders/cancel.ts` | change |\n| `src/server/orders/later.ts` | change |")
        check = lambda: self.run_skill("aidlc-agent-spec", "spec_check.py", "--root", "001", "--unit", "UOW-1")[1]
        self.assertIn("later.ts: marked change, but it does not exist", check())
        self.write(G + "UOW-9/spec.md", "## Files\n| File | Action | What |\n|---|---|---|\n| `src/server/orders/later.ts` | create | x |\n")
        out = check()
        self.assertNotIn("FAIL: src/server/orders/later.ts", out)
        self.assertIn("UOW-9 creates it", out)


class SpecAfterTheBuild(Develop):
    """The spec says "create"; once the code is written, the file is there. That is the spec coming true."""

    def exists_fails(self):
        out = self.run_skill("aidlc-agent-spec", "spec_check.py", "--root", "001", "--unit", "UOW-1")[1]
        return "already exists" in out

    def test_a_file_created_since_g2_is_fine_and_one_from_before_is_not(self):
        self.edit(G + "UOW-1/spec.md", "| `src/server/orders/cancel.ts` | change |",
                  "| `src/server/orders/cancel.ts` | change |\n| `src/server/orders/refund.ts` | create |")
        self.repo()
        self.assertFalse(self.exists_fails())
        self.commit("feat: refund\n\nTask: 001/T-002", date="2026-01-06", path="src/server/orders/refund.ts")
        self.assertFalse(self.exists_fails())
        self.edit(G + "UOW-1/spec.md", "| `src/server/orders/cancel.ts` | change |", "| `src/server/orders/cancel.ts` | create |")
        self.assertTrue(self.exists_fails(), "cancel.ts was there before G2")

    def create(self, path):
        self.edit(G + "UOW-1/spec.md", "| `src/server/orders/cancel.ts` | change |",
                  f"| `src/server/orders/cancel.ts` | change |\n| `{path}` | create |")

    def test_another_features_file_or_one_from_the_day_of_g2_is_not_ours(self):
        self.create("src/server/orders/theirs.ts")
        self.repo()
        self.commit("feat: theirs\n\nTask: 002/T-001", path="src/server/orders/theirs.ts")
        self.assertTrue(self.exists_fails())
        self.create("src/server/orders/sameday.ts")
        self.commit("feat: before the approval", date="2026-01-03", path="src/server/orders/sameday.ts")
        out = self.run_skill("aidlc-agent-spec", "spec_check.py", "--root", "001", "--unit", "UOW-1")[1]
        self.assertIn("FAIL: src/server/orders/sameday.ts", out)

    def test_what_git_cannot_tell_is_said(self):
        self.create("src/server/orders/local.ts")
        self.write(".gitignore", "local.ts\n")
        self.repo()
        self.write("src/server/orders/local.ts", "x\n")
        out = self.run_skill("aidlc-agent-spec", "spec_check.py", "--root", "001", "--unit", "UOW-1")[1]
        self.assertIn("WARN: src/server/orders/local.ts: marked create and it exists", out)

    def test_before_g2_an_existing_file_cannot_be_created(self):
        self.edit("aidlc/specs/001-demo/gates.md", "| G2 | 2026-01-03 | approved |", "| G2 | 2026-01-03 | rejected |")
        self.edit(G + "UOW-1/spec.md", "| `src/server/orders/cancel.ts` | change |", "| `src/server/orders/cancel.ts` | create |")
        self.repo()
        self.assertTrue(self.exists_fails())


class Verdict(Develop):
    def test_with_nothing_failed_the_manual_rows_are_still_named(self):
        self.repo()
        tf = lambda kind, code: self.run_skill("aidlc-tdd-acceptance", "test_first.py", kind, "--root", "001", "--ticket", "T-002", "--",
                                               sys.executable, "-c", f"print('US-001.1'); raise SystemExit({code})")
        tf("record-red", 1); tf("record-green", 0)
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        code, out = self.ws("aidlc_gate.py", "G3", "--root", "001", "--scope", "T-002", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"a person still checks the [1-9]\d* MANUAL row")
        self.assertNotIn("Ready to present", out)


class PassOnNothing(Fixture):
    """A check with nothing to look at has not passed."""

    def pack(self, gate, root):
        rows = json.loads(self.ws("aidlc_gate.py", gate, "--root", root, "--format", "json")[1])["checks"]
        return {r["check"]: r["result"] for r in rows}

    def test_an_empty_feature_passes_no_trace_and_no_report_check(self):
        self.write("aidlc/specs/002-empty/gates.md", "# Gate log\n")
        self.assertEqual(self.pack("G2", "002")["End-to-end trace has no Must gap"], "FAIL")
        self.assertNotEqual(self.pack("G4", "002")["Readiness report is newer than the results"], "PASS")

    def test_screens_in_the_spec_with_no_design_are_a_warning(self):
        self.assertEqual(self.pack("G2", "001")["Design traceability"], "N/A")
        self.write("aidlc/specs/001-demo/construction/UOW-1/spec.md",
                   "# Spec\nStatus: Draft\n\n## Files\n\n| File | Action |\n|---|---|\n| `src/web/App.tsx` | create |\n")
        self.assertEqual(self.pack("G2", "001")["Design traceability"], "WARN")


class DoneWithoutReview(Fixture):
    def test_the_next_step_after_the_last_task_is_the_missing_code_review(self):
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        nxt = lambda: json.loads(self.ws("aidlc_status.py", "--root", self.F, "--format", "json")[1])["next"]["step"]
        self.assertIn("G3", nxt())
        self.edit("aidlc/specs/001-demo/gates.md", "tc_check PASS | |\n", "tc_check PASS | |\n| G3 | 2026-01-05 | rejected | Minh | T-001 | review | |\n")
        self.assertIn("G3", nxt(), "a rejection is not a review that passed")
        self.assertIn("no approved G3", self.ws("aidlc_doctor.py", "--scope", "specs")[1])
        self.edit("aidlc/specs/001-demo/gates.md", "tc_check PASS | |\n", "tc_check PASS | |\n| G3 | 2026-01-06 | approved | Minh | T-001, T-002 | review | |\n")
        self.assertNotIn("G3", nxt())


class ReleaseOfOneFeature(Develop):
    def test_a_ticket_of_another_feature_is_not_read_as_ours(self):
        self.other(g3=True)
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002" + MODEL)
        self.commit("feat: theirs\n\nTask: 007/T-009" + MODEL)
        self.commit("feat: theirs again\n\nTask: 007/T-002" + MODEL)
        code, out = self.run_skill("aidlc-release-candidate", "release_manifest.py", "check", "--root", "001", "--base", "main")
        self.assertIn("1 ticket(s): T-002", out)
        self.assertNotIn("T-009: no ticket contract", out)
        self.assertEqual(out.count("name feature 007"), 1, out)
        self.assertNotIn("007/", out)

    def other(self, g3):
        self.write("aidlc/specs/007-other/construction/tasks.md", "| ID | Title | Est | Depends | Status |\n|---|---|---|---|---|\n"
                   "| T-002 | a | S | - | done |\n| T-009 | b | S | - | done |\n")
        self.write("aidlc/specs/007-other/gates.md", "| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n"
                   + ("| G3 | 2026-01-05 | approved | Minh | T-002, T-009 | review | |\n" if g3 else ""))

    def test_unreviewed_or_unknown_work_of_another_feature_does_not_ship(self):
        self.other(g3=False)
        self.repo()
        for ref in ("999/T-001", "007/T-044", "007/T-009"):
            self.commit(f"feat: x\n\nTask: {ref}" + MODEL)
        code, out = self.run_skill("aidlc-release-candidate", "release_manifest.py", "check", "--root", "001", "--base", "main")
        self.assertEqual(code, 1)
        for want in ("FAIL: 999/T-001: there is no feature 999", "FAIL: 007/T-044: not a task", "FAIL: 007/T-009: no approved G3"):
            self.assertIn(want, out)

    def test_the_migration_of_another_features_ticket_is_not_asked_of_us(self):
        self.edit(G + "plans/T-002.md", "## Migrations\n\n    None.", "## Migrations\n\n    A new column.") if "    None." in S.read(os.path.join(self.tmp, G + "plans/T-002.md")) \
            else self.edit(G + "plans/T-002.md", "## Migrations\n\nNone.", "## Migrations\n\nA new column.")
        self.repo()
        self.commit("feat: theirs\n\nTask: 007/T-002" + MODEL)
        out = self.run_skill("aidlc-state-migration", "migration_check.py", "--root", "001", "--base", "main")[1]
        self.assertNotIn("T-002: its plan declares a migration", out)
        self.commit("feat: ours\n\nTask: 001/T-002" + MODEL)
        out = self.run_skill("aidlc-state-migration", "migration_check.py", "--root", "001", "--base", "main")[1]
        self.assertIn("T-002: its plan declares a migration", out)


class AuditSeesRunsNobodyAnnounced(Fixture):
    """Agents often open a skill's SKILL.md or run its script and never call the Skill tool."""

    def collect(self, *steps, folder="t", more=()):
        recs, n = [], 0
        for kind, content in [("user", "build it"), *steps]:
            n += 1
            r = {"type": kind, "timestamp": f"2026-01-05T{10 + n // 60}:{n % 60:02d}:00Z", "isSidechain": False, "message": {"role": kind, "content": content}}
            if kind == "assistant":
                r["message"].update({"id": f"m{n}", "model": "m1", "usage": {"input_tokens": 1, "output_tokens": 10}})
            recs.append(r)
        self.write(f"{folder}/{folder}.jsonl", "\n".join(json.dumps(r) for r in recs) + "\n")
        args = [x for f in (folder, *more) for x in ("--transcripts", os.path.join(self.tmp, f))]
        out = self.run_script("aidlc-audit", "audit.py", "collect", *args)[1]
        import csv
        with open(os.path.join(self.tmp, "aidlc/audit/runs.csv"), encoding="utf-8") as f:
            return list(csv.DictReader(f)), out

    @staticmethod
    def use(name, **inp):
        return "assistant", [{"type": "tool_use", "id": "t", "name": name, "input": inp}]

    def test_reading_a_skill_or_running_its_checker_is_a_run(self):
        rows, _ = self.collect(self.use("Read", file_path="/p/.claude/skills/aidlc-threat-model/SKILL.md"), self.use("Write", file_path="/p/aidlc/specs/001-demo/construction/threat-model.md"),
                               self.use("Bash", command="python3 .claude/skills/aidlc-agent-spec/scripts/spec_check.py --root 001"))
        self.assertEqual([(r["name"], r["kind"]) for r in rows], [("aidlc-threat-model", "read"), ("aidlc-agent-spec", "read")])

    def test_product_work_after_it_is_not_counted_with_it(self):
        rows, _ = self.collect(self.use("Read", file_path="/p/.claude/skills/aidlc-threat-model/SKILL.md"),
                               *[self.use("Edit", file_path="/p/src/a.ts")] * 40)
        self.assertEqual([r["api_calls"] for r in rows], ["1"])

    def test_running_the_tests_does_not_keep_it_open(self):
        rows, _ = self.collect(self.use("Read", file_path="/p/.claude/skills/aidlc-threat-model/SKILL.md"),
                               *[self.use("Bash", command="npx vitest run")] * 40)
        self.assertEqual([r["api_calls"] for r in rows], ["1"])

    def test_a_forked_session_does_not_count_the_shared_part_twice(self):
        step = self.use("Skill", skill="aidlc-test-strategy")
        self.collect(step, folder="u")
        rows, _ = self.collect(step, self.use("Skill", skill="aidlc-adr-records"), more=("u",))
        self.assertEqual(sorted(r["name"] for r in rows), ["aidlc-adr-records", "aidlc-test-strategy"])

    def test_a_copied_cost_record_is_not_paid_twice(self):
        cost = lambda f, n: self.write(f"{f}/{f}.jsonl", S.read(os.path.join(self.tmp, f, f + ".jsonl")) + json.dumps(
            {"type": "cost-state", "modelUsage": {"m1": {"outputTokens": 10 * n, "inputTokens": n, "costUSD": 10.0 * n}}}) + "\n")
        step = self.use("Skill", skill="aidlc-test-strategy")
        self.collect(step, folder="u"); cost("u", 1)
        self.collect(step, ("assistant", "ok"), folder="v"); cost("v", 2)
        self.run_script("aidlc-audit", "audit.py", "collect", "--transcripts", os.path.join(self.tmp, "u"), os.path.join(self.tmp, "v"))
        import csv
        with open(os.path.join(self.tmp, "aidlc/audit/sessions.csv"), encoding="utf-8") as f:
            paid = {r["session"]: float(r["cost_usd"]) for r in csv.DictReader(f)}
        self.assertEqual(paid, {"v": 20.0})      # the fork's record covers the shared part too, and "u" holds nothing of its own

    def test_the_result_of_the_last_call_belongs_to_the_run(self):
        rows, _ = self.collect(self.use("Bash", command="python3 .claude/skills/aidlc-threat-model/scripts/threat_check.py --root 001"),
                               ("user", [{"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "FAIL"}]))
        self.assertEqual(rows[0]["tool_errors"], "1")

    def test_a_status_or_doctor_call_or_a_skill_being_edited_is_no_run(self):
        rows, _ = self.collect(self.use("Bash", command="python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_doctor.py"),
                               self.use("Edit", file_path="/p/.claude/skills/aidlc-threat-model/SKILL.md"),
                               self.use("Bash", command="grep -rn x .claude/skills/aidlc-threat-model/scripts/threat_check.py"))
        self.assertEqual(rows, [])

    def test_every_transcripts_folder_named_is_read(self):
        self.collect(folder="u")
        rows, out = self.collect(self.use("Skill", skill="aidlc-audit"), more=("u",))
        self.assertIn("2 session(s) read", out)

    def test_a_build_after_a_status_call_is_not_billed_to_it(self):
        status = self.use("Skill", skill="aidlc-workflow-status")
        look = self.use("Read", file_path="/p/aidlc/specs/001-demo/gates.md")
        for first_of_build in (self.use("Edit", file_path="/p/src/a.ts"), self.use("Agent", subagent_type="general-purpose", prompt="build 001")):
            rows, _ = self.collect(status, look, first_of_build, *[self.use("Edit", file_path="/p/src/a.ts")] * 5)
            self.assertEqual([(r["name"], r["api_calls"]) for r in rows if r["name"] != "(no skill)"], [("aidlc-workflow-status", "2")])

    def test_a_build_by_shell_after_a_status_call_is_not_billed_to_it(self):
        rows, _ = self.collect(self.use("Skill", skill="aidlc-workflow-status"), *[self.use("Bash", command="cat > src/a.ts")] * 40)
        self.assertEqual([r["api_calls"] for r in rows], ["1"])

    def test_sessions_of_the_claude_folder_in_use_are_read_with_the_default_one(self):
        name = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(self.tmp))
        for folder, session in (("home/.claude", "s1"), ("work", "s2")):
            self.write(f"{folder}/projects/{name}/{session}.jsonl", json.dumps(
                {"type": "user", "timestamp": "2026-01-05T10:00:00Z", "message": {"role": "user", "content": "hi"}}) + "\n")
        home = os.path.join(self.tmp, "home")
        with unittest.mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home, "CLAUDE_CONFIG_DIR": os.path.join(self.tmp, "work")}):
            out = self.run_script("aidlc-audit", "audit.py", "collect")[1]
        self.assertIn("2 session(s) read", out)


class OlderFrameworkHere(Fixture):
    """A fix reached the default branch, and the branches in use kept the old scripts without a word."""

    def manifest(self, version):
        self.write("aidlc/.framework-manifest.json", json.dumps({"version": version, "files": {}}))

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", self.tmp, *args], check=True, capture_output=True)

    def both(self):
        return [self.run_script("aidlc-workflow-status", s)[1] for s in ("aidlc_doctor.py", "aidlc_status.py")]

    def branches(self, main, here):
        self.git("init", "-q", "-b", "main")
        self.manifest(main); self.git("add", "-A"); self.git("commit", "-qm", "a")
        self.git("switch", "-qc", "work")
        self.manifest(here); self.git("commit", "-qam", "b", "--allow-empty")

    def test_a_newer_framework_on_the_default_branch_is_said(self):
        self.branches("0.3.0", "0.1.0")
        for out in self.both():
            self.assertIn("is 0.1.0, and `main` has 0.3.0", out)

    def test_a_newer_framework_in_another_worktree_is_said(self):
        self.branches("0.1.0", "0.1.0")
        other = os.path.join(self.tmp, "other")
        self.git("worktree", "add", "-q", other, "-b", "upgrade")
        self.write("other/aidlc/.framework-manifest.json", json.dumps({"version": "0.2.0"}))
        for out in self.both():
            self.assertRegex(out, r"is 0\.1\.0, and .*other.* has 0\.2\.0")

    def test_the_same_or_an_older_one_elsewhere_says_nothing(self):
        self.branches("0.2.0-dev", "0.2.0")
        for out in self.both():
            self.assertNotIn("framework here is", out)


class CommitHook(Develop):
    """git runs it for every commit in the repository, whatever folder or tool the session was started from."""

    def hook(self, msg, path="src/server/orders/cancel.ts"):
        """Runs the script the way .git/hooks/commit-msg does; test_install.py goes through a real `git commit`."""
        mine = os.path.join(self.tmp, ".claude")
        if not os.path.isdir(mine):
            os.makedirs(os.path.join(mine, "hooks"))
            os.symlink(HOOK, os.path.join(mine, "hooks", os.path.basename(HOOK)))
            os.symlink(SKILLS, os.path.join(mine, "skills"))
            self.write(".git/info/exclude", ".claude\n")
        with open(os.path.join(self.tmp, path), "a", encoding="utf-8") as f:
            f.write("export const y = 2;\n")
        self.git("add", "-A")
        self.write(".git/MSG", msg)
        p = subprocess.run([sys.executable, os.path.join(mine, "hooks", os.path.basename(HOOK)), os.path.join(self.tmp, ".git", "MSG")], cwd=self.tmp, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def strict(self):
        with open(os.path.join(self.tmp, "aidlc/config.toml"), "a", encoding="utf-8") as f:
            f.write('\n[develop]\nlane = "fail"\n')

    def test_a_commit_marked_built_ahead_is_taken_on_a_work_branch_and_still_lacks_its_gate(self):
        self.repo()
        self.strict()
        self.edit("aidlc/specs/001-demo/gates.md", "| G2 ", "| G9 ")
        message = "feat: cancel\n\nTask: 001/T-002\n"
        self.assertEqual(self.hook(message)[0], 3)                                   # no mark: refused as before
        code, out = self.hook(message + "Built-ahead: the owner asked to build before G2\n")
        self.assertEqual(code, 0, out)
        self.assertIn("built ahead", out)
        self.git("commit", "-q", "-m", message + "Built-ahead: yes")
        self.assertIn("has no approved G2", self.ws("lane_check.py")[1])             # a merge still needs the gate
        self.git("checkout", "-q", "-B", "main")
        self.assertEqual(self.hook(message + "Built-ahead: yes\n")[0], 3)

    def test_built_ahead_does_not_get_past_a_rejected_gate_or_a_task_that_is_not_one(self):
        self.repo()
        self.strict()
        self.assertEqual(self.hook("feat: x\n\nTask: 001/T-099\nBuilt-ahead: yes\n")[0], 3)
        self.edit("aidlc/specs/001-demo/gates.md", "| G2 ", "| G9 ")
        with open(os.path.join(self.tmp, "aidlc/specs/001-demo/gates.md"), "a", encoding="utf-8") as f:
            f.write("| G2 | 2026-01-05 | rejected | Lan | whole | pack | no |\n")
        self.assertEqual(self.hook("feat: x\n\nTask: 001/T-002\nBuilt-ahead: yes\n")[0], 3)

    def test_the_default_branch_is_judged_like_lane_check_does(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.strict()
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        self.commit("feat: cancel\n\nTask: 001/T-002")
        self.assertEqual(self.hook("fix: review remark\n\nTask: 001/T-002"), (0, ""))

    def test_it_warns_by_default_and_refuses_when_the_owner_says_so(self):
        self.repo()
        code, out = self.hook("feat: ten more features")
        self.assertEqual(code, 0)
        self.assertIn("names no task or defect", out)
        self.strict()
        self.assertEqual(self.hook("feat: ten more features")[0], 3)

    def test_a_task_a_test_a_record_and_a_revert_pass_in_silence(self):
        self.strict()
        self.repo()
        self.assertEqual(self.hook("feat: cancel\n\nTask: 001/T-002"), (0, ""))
        self.git("commit", "-q", "-m", "feat: cancel\n\nTask: 001/T-002")
        self.assertEqual(self.hook("test: more", "src/server/orders/cancel.test.ts"), (0, ""))
        self.assertEqual(self.hook("Revert x\n\nThis reverts commit 0123456789."), (0, ""))

    def test_a_task_finished_before_the_branch_began_is_no_lane(self):
        self.edit("aidlc/specs/001-demo/construction/tasks.md", "| todo |", "| done |")
        self.repo()
        self.assertIn("001/T-002 was already done", self.hook("feat: other work\n\nTask: 001/T-002")[1])

    def test_a_broken_setup_never_blocks_a_commit(self):
        self.repo()
        self.write("aidlc/config.toml", "not = = toml")
        self.assertEqual(self.hook("feat: x")[0], 0)


if __name__ == "__main__":
    unittest.main()
