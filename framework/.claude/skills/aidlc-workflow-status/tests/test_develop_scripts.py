#!/usr/bin/env python3
"""Tests for the Phase 3 (Develop) checkers. Run: python3 test_develop_scripts.py

Reuses the demo feature of test_aidlc_scripts.py (one story with two criteria, one unit, tasks T-001 and
T-002, G2 approved for UOW-1) and adds a tiny small orders-service repository: a guard module with its test, the
risk-tier table, a ticket, a plan and a review record. Tests that need history make a real git repository
in the temp folder. Each test runs the real script, the way a person would. Standard library only; the
mutation gate's vitest run is not exercised here (only its mutant maker and --verify).
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_aidlc_scripts import Fixture, SKILLS  # noqa: E402

sys.path.insert(0, os.path.join(SKILLS, "aidlc-mutation-gate", "scripts"))
import mutation_check  # noqa: E402

AC1 = "Given an order under 15 minutes old, when I cancel, then it shows Cancelled."
AC2 = "Given another user's order, when I cancel it, then I get 404."
G = "aidlc/specs/001-demo/construction/"

REPO = {
    "docs/aidlc/risk-tiers.md": """\
        | Path glob | Tier | Why |
        |-----------|------|-----|
        | `*.md` | 1 | docs |
        | `*.test.ts` | 1 | tests only |
        | `aidlc/*` | 1 | records |
        | `src/server/orders/guard.ts` | 3 | write guards |
        """,
    "src/server/orders/cancel.ts": "export function cancel(age: number) {\n  return age < 15;\n}\n",
    "src/server/orders/cancel.test.ts": f"it('US-001.1 cancels a fresh order', () => {{}});\nit('US-001.2 hides foreign orders', () => {{}});\n",
    "src/server/orders/guard.ts": "export function guard(ro: boolean) {\n  if (!ro) return true;\n  throw new Error('disabled');\n}\n",
    "aidlc/specs/001-demo/construction/UOW-1/spec.md":
        "# Spec\nStatus: Draft\n\n## Files\n\n| File | Action |\n|---|---|\n| `src/server/orders/cancel.ts` | change |\n"
        "| `src/server/orders/cancel.test.ts` | change |\n",
}

TICKET = f"""\
    # T-002: A customer can cancel a fresh order
    Status: Ready
    Unit: UOW-1 · Spec: `construction/UOW-1/spec.md`

    ## Acceptance criteria

    | ID | Given / When / Then | Level | Test cases |
    |---|---|---|---|
    | US-001.1 | {AC1} | unit | TC-001 |
    | US-001.2 | {AC2} | unit | TC-003 |

    ## Data touched

    | Data | Access | Class |
    |---|---|---|
    | none | - | none |

    ## Files

    | File | Action | Why |
    |---|---|---|
    | `src/server/orders/cancel.ts` | change | the rule |
    | `src/server/orders/cancel.test.ts` | change | US-001.1, US-001.2 |

    ## Risk tier

    Tier: 2 · plain server module

    ## Flag

    Flag: none: a pure function, ships whole

    ## Rollback

    `git revert <sha>` on main.
    """

PLAN = """\
    # Plan: T-002
    Status: Approved
    Ticket: `construction/tickets/T-002.md`

    ## Approach

    Change the age rule in cancel.ts, copying the pattern of the existing guard.

    ## Files

    | File | Action | Tier | Why |
    |---|---|---|---|
    | `src/server/orders/cancel.ts` | change | 2 | the rule |
    | `src/server/orders/cancel.test.ts` | change | 1 | the tests |

    ## Interfaces

    None.

    ## Migrations

    None.

    ## Test surface

    | Criterion | Level | Test file | Test name | Fails first because |
    |---|---|---|---|---|
    | US-001.1 | unit | `src/server/orders/cancel.test.ts` | US-001.1 cancels a fresh order | rule missing |
    | US-001.2 | unit | `src/server/orders/cancel.test.ts` | US-001.2 hides foreign orders | rule missing |

    ## Blast radius

    Only the cancel route. Not the disabled-writes path.

    ## Rollback

    `git revert`.

    ## Agent and lane

    - Agent: claude-opus-5-5 in Claude Code, attended
    - Workspace: branch feat/001-cancel
    - Task source: /aidlc-build 001 T-002

    ## Approval

    Approved by: Lan on 2026-01-05
    """


class Develop(Fixture):
    def setUp(self):
        super().setUp()
        import textwrap
        for rel, body in REPO.items():
            self.write(rel, textwrap.dedent(body))
        self.write(G + "tickets/T-002.md", textwrap.dedent(TICKET))
        self.write(G + "plans/T-002.md", textwrap.dedent(PLAN))

    def run_skill(self, skill, script, *args):
        code, out = self.run_script(skill, script, *args)
        return code, out

    def git(self, *args, date=None):
        env = dict(os.environ)
        if date:
            env.update(GIT_AUTHOR_DATE=f"{date}T10:00:00", GIT_COMMITTER_DATE=f"{date}T10:00:00")
        return subprocess.run(["git", "-C", self.tmp, "-c", "user.name=Lan", "-c", "user.email=lan@example.test", *args],
                              capture_output=True, text=True, env=env, check=True)

    def repo(self):
        """A git repository: everything committed on main, then a feature branch."""
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base", date="2026-01-01")
        self.git("checkout", "-q", "-b", "feat/001-cancel")

    def commit(self, msg, date="2026-01-06", path="src/server/orders/cancel.ts", body="export const x = 1;\n"):
        with open(os.path.join(self.tmp, path), "a", encoding="utf-8") as f:
            f.write(body)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg, date=date)


class Ticket(Develop):
    def tc(self, *args):
        return self.run_skill("aidlc-ticket-contract", "ticket_check.py", "--root", "001", *args)

    def test_good_ticket_passes_entry(self):
        code, out = self.tc("--ticket", "T-002", "--entry")
        self.assertEqual(code, 0, out)

    def test_reworded_criterion_fails(self):
        self.edit(G + "tickets/T-002.md", "it shows Cancelled.", "it is gone.")
        code, out = self.tc("--ticket", "T-002")
        self.assertEqual(code, 1)
        self.assertIn("US-001.1 is reworded", out)

    def test_tier_below_its_files_fails(self):
        self.edit(G + "tickets/T-002.md", "| `src/server/orders/cancel.ts` | change | the rule |",
                  "| `src/server/orders/cancel.ts` | change | the rule |\n| `src/server/orders/guard.ts` | change | guard |")
        code, out = self.tc("--ticket", "T-002")
        self.assertEqual(code, 1)
        self.assertIn("declared Tier 2, but its files or data make it Tier 3", out)

    def test_new_cloud_write_and_bare_flag_fail(self):
        self.edit(G + "tickets/T-002.md", "| none | - | none |", "| Billing exports | write | cloud-write |")
        self.edit(G + "tickets/T-002.md", "Flag: none: a pure function, ships whole", "Flag: none")
        code, out = self.tc("--ticket", "T-002")
        self.assertEqual(code, 1)
        self.assertIn("not in [develop] allowed_cloud_writes", out)
        self.assertIn("needs a reason", out)

    def test_an_allowed_cloud_write_passes_that_check(self):
        self.edit("aidlc/config.toml", "[people]", '[develop]\nallowed_cloud_writes = ["billing exports"]\n[people]')
        self.edit(G + "tickets/T-002.md", "| none | - | none |", "| Billing exports | write | cloud-write |")
        code, out = self.tc("--ticket", "T-002")
        self.assertNotIn("allowed_cloud_writes", out)

    def test_the_old_class_names_still_mean_the_same(self):
        self.edit(G + "tickets/T-002.md", "| none | - | none |", "| Billing exports | write | gcp-write |")
        code, out = self.tc("--ticket", "T-002")
        self.assertNotIn("is not one of", out)
        self.assertIn("not in [develop] allowed_cloud_writes", out)

    def test_all_finds_a_criterion_in_no_ticket(self):
        self.edit(G + "tickets/T-002.md", f"| US-001.2 | {AC2} | unit | TC-003 |\n", "")
        code, out = self.tc("--all")
        self.assertEqual(code, 1)
        self.assertIn("US-001.2 is in a task's story but in no ticket", out)

    def test_entry_needs_ready_and_g2(self):
        self.edit(G + "tickets/T-002.md", "Status: Ready", "Status: Draft")
        self.edit("aidlc/specs/001-demo/gates.md", "| G2 | 2026-01-03 | approved |", "| G2 | 2026-01-03 | rejected |")
        code, out = self.tc("--ticket", "T-002", "--entry")
        self.assertEqual(code, 1)
        self.assertIn("not Ready", out)
        self.assertIn("G2 (spec and contract) is not approved", out)


class Plan(Develop):
    def pc(self, *args):
        return self.run_skill("aidlc-task-plan", "plan_check.py", "--root", "001", "--ticket", "T-002", *args)

    def test_approved_plan_passes(self):
        code, out = self.pc("--require-approved")
        self.assertEqual(code, 0, out)
        self.assertIn("approved by Lan on 2026-01-05", out)

    def test_missing_or_ai_approval_fails(self):
        self.edit(G + "plans/T-002.md", "Approved by: Lan on 2026-01-05", "Approved by: Claude on 2026-01-05")
        code, out = self.pc("--require-approved")
        self.assertEqual(code, 1)
        self.assertIn("an AI never approves", out)
        self.edit(G + "plans/T-002.md", "Approved by: Claude on 2026-01-05", "")
        code, out = self.pc("--require-approved")
        self.assertIn("a person approves the plan before code", out)

    def test_test_surface_must_cover_each_criterion_at_its_level(self):
        self.edit(G + "plans/T-002.md", "| US-001.2 | unit |", "| US-001.2 | e2e |")
        self.edit(G + "plans/T-002.md", "| US-001.1 | unit | `src/server/orders/cancel.test.ts` | US-001.1 cancels a fresh order | rule missing |\n", "")
        code, out = self.pc()
        self.assertEqual(code, 1)
        self.assertIn("US-001.1 has no row in Test surface", out)
        self.assertIn("US-001.2: the ticket asks for a unit test", out)

    def test_unattended_on_tier3_fails(self):
        self.edit(G + "plans/T-002.md", "| `src/server/orders/cancel.ts` | change | 2 | the rule |",
                  "| `src/server/orders/cancel.ts` | change | 2 | the rule |\n| `src/server/orders/guard.ts` | change | 2 | guard |")
        self.edit(G + "plans/T-002.md", "in Claude Code, attended", "as aidlc-coder-agent in a worktree, unattended")
        code, out = self.pc()
        self.assertEqual(code, 1)
        self.assertIn("planned as Tier 2, but risk-tiers.md makes it Tier 3", out)
        self.assertIn("unattended work on Tier 3", out)

    def test_code_before_approval_and_outside_the_plan(self):
        self.repo()
        self.commit("feat: early\n\nTask: 001/T-002", date="2026-01-04")
        self.commit("feat: guard\n\nTask: 001/T-002", date="2026-01-06", path="src/server/orders/guard.ts")
        code, out = self.pc("--require-approved", "--base", "main")
        self.assertEqual(code, 1)
        self.assertIn("before the plan was approved on 2026-01-05", out)
        self.assertIn("src/server/orders/guard.ts (Tier 3) changed but is not in the plan", out)


class TestFirst(Develop):
    def tf(self, *args):
        return self.run_skill("aidlc-tdd-acceptance", "test_first.py", *args)

    def test_a_javascript_project_with_its_tests_under_test_is_found(self):
        self.write("test/cancel.test.js", "it('US-001.1 cancels', () => {});\n")
        self.write("test/pay.int.test.ts", "it('US-001.2 pays', () => {});\n")
        out = self.tf("check", "--root", "001", "--ticket", "T-002")[1]
        self.assertIn("test/cancel.test.js", out)
        self.assertNotIn("test/pay.int.test.ts", out)

    def test_red_refuses_a_passing_run(self):
        code, out = self.tf("record-red", "--root", "001", "--ticket", "T-002", "--", sys.executable, "-c", "pass")
        self.assertEqual(code, 1)
        self.assertIn("passed before the implementation exists", out)
        self.assertFalse(os.path.exists(os.path.join(self.F, "construction", "evidence", "T-002-red.json")))

    def test_red_then_check_passes(self):
        code, out = self.tf("check", "--root", "001", "--ticket", "T-002")
        self.assertEqual(code, 1)
        self.assertIn("no red run recorded", out)
        code, out = self.tf("record-red", "--root", "001", "--ticket", "T-002", "--", sys.executable, "-c",
                            "print('FAIL US-001.1 cancels a fresh order'); raise SystemExit(1)")
        self.assertEqual(code, 0, out)
        code, out = self.tf("record-green", "--root", "001", "--ticket", "T-002", "--", sys.executable, "-c", "pass")
        self.assertEqual(code, 0, out)
        code, out = self.tf("check", "--root", "001", "--ticket", "T-002")
        self.assertEqual(code, 0, out)
        self.assertIn("2/2 criteria have a test at their level", out)

    def test_a_criterion_without_a_test_at_its_level_fails(self):
        self.edit(G + "tickets/T-002.md", f"| US-001.2 | {AC2} | unit |", f"| US-001.2 | {AC2} | int |")
        code, out = self.tf("check", "--root", "001", "--ticket", "T-002")
        self.assertEqual(code, 1)
        self.assertIn("US-001.2: no int test names it", out)


class Batch(Develop):
    def bc(self, *args):
        return self.run_skill("aidlc-agent-run", "batch_check.py", "--root", "001", "--ticket", "T-002", "--base", "main", *args)

    def test_a_commit_of_records_alone_needs_no_task(self):
        self.repo()
        self.commit("001: draft spec (nothing approved)", path="aidlc/specs/001-demo/run.md", body="a note\n")
        self.commit("chore: ignore a file", path=".gitignore", body="dist/\n")
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        code, out = self.bc()
        self.assertEqual(code, 0, out)
        self.assertNotIn("states no model", out)
        lane = self.ws("lane_check.py")[1]
        self.assertNotIn("ignore a file", lane)

    def test_the_new_copies_an_upgrade_leaves_do_not_count(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        self.write(".claude/skills/x/SKILL.md.new", "a line\n" * 900)
        code, out = self.bc()
        self.assertEqual(code, 0, out)

    def test_small_traced_batch_passes(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        code, out = self.bc()
        self.assertEqual(code, 0, out)

    def test_untraced_commit_other_task_and_cap_fail(self):
        self.repo()
        self.commit("feat: no trailer")
        self.commit("feat: other\n\nTask: 001/T-001\nModel: none")
        self.commit("feat: big\n\nTask: 001/T-002\nModel: none", body="x\n" * 30)
        code, out = self.bc("--cap", "10")
        self.assertEqual(code, 1)
        self.assertIn("has no `Task: NNN/T-nnn` trailer", out)
        self.assertIn("belong to other work (001/T-001)", out)
        self.assertIn("over the cap of 10", out)
        self.assertIn("states no model", out)

    def test_branch_behind_base_warns(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.commit("docs: moved on", path="README.md")
        self.git("checkout", "-q", "feat/001-cancel")
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        code, out = self.bc()
        self.assertIn("behind main", out)

    def test_on_main_fails(self):
        self.repo()
        self.git("checkout", "-q", "main")
        code, out = self.bc()
        self.assertEqual(code, 1)
        self.assertIn("on main", out)


class Tier(Develop):
    REVIEW = """\
        # Review: T-002
        Status: Draft
        Tier: 3
        AI pre-review: construction/reviews/T-002-ai.md

        ## Checklist

        {items}

        ## Line by line

        - src/server/orders/guard.ts: read every line

        ## Verified by hand

        Ran it with writes disabled and tried the write: refused.

        ## Findings

        None.

        Reviewed by: {who} on 2026-01-07
        """

    def record(self, who="Minh", drop=0):
        sys.path.insert(0, os.path.join(SKILLS, "aidlc-tier-review", "scripts"))
        import tier_check
        items = ["- [x] " + i for i in tier_check.items(3)]
        import textwrap
        self.write(G + "reviews/T-002.md", textwrap.dedent(self.REVIEW).format(items="\n".join(items[drop:]), who=who))

    def tc(self, *args):
        return self.run_skill("aidlc-tier-review", "tier_check.py", "--root", "001", "--ticket", "T-002", "--base", "main", *args)

    def test_the_change_takes_its_highest_tier(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002", path="src/server/orders/guard.ts")
        code, out = self.tc()
        self.assertEqual(code, 0, out)
        self.assertIn("Tier 3: a person who did not write it", out)
        self.assertIn("the ticket says Tier 2, the change is Tier 3", out)

    def test_complete_record_passes(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>",
                    path="src/server/orders/guard.ts")
        self.record(who="Lan")  # Lan's git identity, but the agent wrote the code: Lan may review it
        code, out = self.tc("--review")
        self.assertEqual(code, 0, out)

    def test_code_with_no_model_named_counts_as_written_by_hand(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002", path="src/server/orders/guard.ts")
        self.record(who="Lan")
        code, out = self.tc("--review")
        self.assertEqual(code, 1)
        self.assertIn("Lan wrote part of this change by hand", out)
        self.record(who="Minh")
        self.assertEqual(self.tc("--review")[0], 0)

    def test_a_hand_written_record_does_not_make_its_author_the_author_of_the_code(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", path="src/server/orders/guard.ts")
        self.commit("docs: notes\n\nTask: 001/T-002", path="aidlc/specs/001-demo/inception/user-stories.md", body="\n")
        self.record(who="Lan")
        code, out = self.tc("--review")
        self.assertEqual(code, 0, out)

    def test_unticked_item_self_review_and_ai_fail(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002\nModel: none", path="src/server/orders/guard.ts")
        self.record(who="Lan", drop=1)
        code, out = self.tc("--review")
        self.assertEqual(code, 1)
        self.assertIn("checklist item not ticked", out)
        self.assertIn("Lan wrote part of this change by hand", out)
        self.record(who="Claude")
        code, out = self.tc("--review")
        self.assertIn("an AI never approves a change", out)


class Mutation(Develop):
    def test_mutants_skip_comments_strings_and_imports(self):
        src = "import { a } from 'b';\n// if (x === y)\nconst s = 'a === b';\nif (!ro && x < 3) return true;\n"
        ops = sorted(m["op"] for m in mutation_check.mutants(src, 100))
        self.assertEqual(ops, ["&& to ||", "< to <=", "drop !", "true to false"])
        self.assertEqual(len(mutation_check.mutants(src, 2)), 2)

    def test_verify_needs_a_fresh_recorded_score(self):
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002", path="src/server/orders/guard.ts")
        mc = ("aidlc-mutation-gate", "mutation_check.py", "--root", "001", "--ticket", "T-002", "--base", "main", "--verify")
        code, out = self.run_skill(*mc)
        self.assertEqual(code, 1)
        self.assertIn("no recorded mutation result", out)
        digest = mutation_check.sha(os.path.join(self.tmp, "src/server/orders/guard.ts"))
        ev = {"at": "2026-01-06T10:00:00", "files": {"src/server/orders/guard.ts":
              {"sha256": digest, "total": 4, "killed": 4, "score": 100.0, "survived": []}}}
        self.write(G + "evidence/T-002-mutation.json", json.dumps(ev))
        code, out = self.run_skill(*mc)
        self.assertEqual(code, 0, out)
        self.commit("feat: more\n\nTask: 001/T-002", path="src/server/orders/guard.ts")
        code, out = self.run_skill(*mc)
        self.assertEqual(code, 1)
        self.assertIn("changed since the mutation run", out)

    def test_no_critical_module_means_the_gate_does_not_apply(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002")
        code, out = self.run_skill("aidlc-mutation-gate", "mutation_check.py", "--base", "main", "--verify")
        self.assertEqual(code, 0, out)
        self.assertIn("does not apply", out)

    PY_GUARD = "src/auth/guard.py"

    def python_guard(self):
        """A Tier 3 module of a stack the built-in tool does not cover."""
        self.edit("docs/aidlc/risk-tiers.md", "| `aidlc/*` | 1 | records |",
                  "| `aidlc/*` | 1 | records |\n| `*/auth*` | 3 | credentials |\n| `migrations/*` | 3 | data |\n| `Dockerfile` | 3 | image |")
        self.write(self.PY_GUARD, "def allowed(u):\n    return u == 'admin'\n")
        self.repo()
        self.commit("feat: guard\n\nTask: 001/T-002", path=self.PY_GUARD, body="# changed\n")

    def gate(self, *args):
        return self.run_skill("aidlc-mutation-gate", "mutation_check.py", "--root", "001", "--ticket", "T-002", "--base", "main", *args)

    def test_a_critical_module_no_tool_covers_fails_and_never_passes_in_silence(self):
        self.python_guard()
        for args in ((), ("--verify",)):
            code, out = self.gate(*args)
            self.assertEqual(code, 1, out)
            self.assertIn(f"FAIL: {self.PY_GUARD}: no mutation tool covers it", out)
            self.assertNotIn("does not apply", out)

    def test_the_projects_own_mutation_command_is_recorded_and_held_to_the_minimum(self):
        self.python_guard()
        self.write("mutate.py", "import sys\nassert sys.argv[1] == 'src/auth/guard.py'\nprint('score: 85%')\n")
        cfg = f'[develop]\nmutation_command = "{sys.executable} mutate.py {{file}}"\n[people]'
        self.edit("aidlc/config.toml", "[people]", cfg)
        code, out = self.gate("--verify")
        self.assertIn("no recorded mutation result", out)
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        code, out = self.gate("--verify")
        self.assertEqual(code, 0, out)
        self.assertIn("85.0%", out)
        for body, why in (("print('score: 40')", "score 40.0% is below 70%"), ("print('fine')", "printed no `score: <percent>`"),
                          ("import sys; print('score: 99'); sys.exit(3)", "exited 3"),
                          ("open('src/auth/guard.py', 'a').write('#'); print('score: 99')", "left the file changed")):
            self.write("mutate.py", body + "\n")
            code, out = self.gate()
            self.assertEqual(code, 1, out)
            self.assertIn(why, out)

    def test_tier3_files_that_are_not_program_source_are_listed_not_mutated(self):
        self.edit("docs/aidlc/risk-tiers.md", "| `aidlc/*` | 1 | records |",
                  "| `aidlc/*` | 1 | records |\n| `migrations/*` | 3 | data |\n| `Dockerfile` | 3 | image |")
        self.repo()
        self.write("migrations/0001_init.py", "x = 1\n")
        self.write("Dockerfile", "FROM scratch\n")
        code, out = self.gate("--verify")
        self.assertEqual(code, 0, out)
        self.assertIn("Dockerfile, migrations/0001_init.py", out)


PAGE = """\
# T-001: Sort orders by date
Status: Draft

## Story

As a customer, I want the newest order first, so that I find it quickly.

## Acceptance criteria

| ID | Given / When / Then | Level |
|---|---|---|
| US-001.1 | Given three orders, when I open the list, then the newest is first. | unit |

## Files

| File | Action | Tier | Why |
|---|---|---|---|
| `src/list.py` | change | 2 | the order |
| `tests/test_list.py` | create | 1 | US-001.1 |

## Approach

Sort in list.py, like the refunds list does. The API is not touched.

## Fits the fast lane

- [x] No new component or dependency
- [x] No API, event or schema contract changes for anyone else
- [x] No migration, and no new access to personal, payment or secret data
- [x] `git revert` undoes it completely

## Risk tier

Tier: 2

## Flag

Flag: none: a sort order, ships whole

## Rollback

`git revert <sha>`.

## Assumptions

Ties keep their current order.

## Agent

Agent: claude-opus-5-6 in Claude Code, attended
"""


class FastLane(Develop):
    """One page from draft to a clean G3, on a Python project, and each way out of the lane."""
    P = "aidlc/specs/002-sort/"

    def setUp(self):
        super().setUp()
        self.write("aidlc/specs/README.md", "# Specs\n\n## Features\n\n| # | Feature | Lane | Where it is | Last gate | Branch |\n|---|---|---|---|---|---|\n")
        code, out = self.ws("aidlc_config.py", "new-feature", "sort", "--title", "Sort orders", "--lane", "fast")
        self.assertEqual(code, 0, out)
        self.edit("docs/aidlc/risk-tiers.md", "| `aidlc/*` | 1 | records |", "| `aidlc/*` | 1 | records |\n| `tests/*` | 1 | tests |\n| `*/auth*` | 3 | credentials |")
        self.write("src/list.py", "def newest(x):\n    return x\n")

    def page(self, old="", new=""):
        self.assertIn(old, PAGE)
        self.write(self.P + "change.md", PAGE.replace(old, new) if old else PAGE)

    def cc(self, *args):
        return self.run_skill("aidlc-fast-lane", "change_check.py", "--root", "002", *args)

    def approve(self, who="Lan (PO)"):
        """What the gate pack prints, with a person's decision filled in."""
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "002")
        self.assertEqual(code, 0, out)
        rows = [ln for ln in out.splitlines() if ln.startswith("| G")]
        self.assertEqual([r[:5] for r in rows], ["| G1 ", "| G2 "])
        rows = [r.replace("<approved / approved-with-conditions / rejected>", "approved").replace("<name (role)>", who).replace("<conditions>", "") for r in rows]
        with open(os.path.join(self.tmp, self.P, "gates.md"), "a", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")

    def test_the_template_is_refused_until_it_is_filled_in(self):
        code, out = self.cc()
        self.assertEqual(code, 1)
        self.assertIn("still holds the template's text", out)
        self.assertIn("not ticked", out)
        self.page()
        self.assertEqual(self.cc()[0], 0, self.cc()[1])
        self.page("Sort in list.py,", "Sort in list.py behind the `<button>` in <OrderList>,")
        self.assertEqual(self.cc()[0], 0, "markup in the text is not a placeholder")
        self.page("# T-001: Sort orders by date", "# T-001: <what the user can do when this is merged>")
        self.assertIn("the title still holds", self.cc()[1])

    def test_what_does_not_fit_is_sent_to_the_feature_lane(self):
        row = "| US-001.1 | Given three orders, when I open the list, then the newest is first. | unit |\n"
        for old, new, why in (("| `src/list.py` | change | 2 |", "| `src/auth.py` | change | 2 |", "src/auth.py is Tier 3"),
                              ("- [x] No new component", "- [ ] No new component", "not ticked: No new component"),
                              ("- [x] No new component or dependency\n", "", "has 3 of its 4 lines"),
                              (row, "".join(row.replace("US-001.1", f"US-001.{i}") for i in range(1, 7)), "6 criteria, over the fast lane's five"),
                              ("| `src/list.py` | change | 2 | the order |\n", "".join(f"| `src/f{i}.py` | change | 2 | x |\n" for i in range(11)), "over [develop] fast_max_files = 10"),
                              ("Flag: none: a sort order, ships whole", "Flag: none", "Flag: name one")):
            self.page(old, new)
            code, out = self.cc()
            self.assertEqual(code, 1, why)
            self.assertIn(why, out)

    def test_from_one_approval_to_a_clean_g3(self):
        self.page()
        self.repo()
        self.assertIn("/aidlc-fast 002", self.ws("aidlc_status.py", "--root", self.P)[1])
        self.assertIn("no approved G1 row", self.cc("--require-approved")[1])
        self.approve()
        self.assertEqual(self.ws("aidlc_doctor.py", "--scope", "specs", "--root", "002")[0], 0)
        test = [sys.executable, "-c", "import sys; sys.path.insert(0, 'src'); import list as m; assert m.newest([1, 2]) == [2, 1], 'US-001.1'"]
        tf = lambda what: self.run_skill("aidlc-tdd-acceptance", "test_first.py", what, "--root", "002", "--ticket", "T-001", "--", *test)
        self.assertEqual(tf("record-red")[0], 0)
        self.write("tests/test_list.py", "def test_US_001_1_newest_first():\n    assert True\n")
        self.write("src/list.py", "def newest(x):\n    return sorted(x, reverse=True)\n")
        self.assertEqual(tf("record-green")[0], 0)
        self.commit("feat: newest order first\n\nTask: 002/T-001\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>", date="2027-01-06", path="tests/test_list.py", body="")
        sys.path.insert(0, os.path.join(SKILLS, "aidlc-tier-review", "scripts"))
        import tier_check
        self.write(self.P + "construction/reviews/T-001.md", "# Review\nTier: 2\nAI pre-review: clean\n\n## Checklist\n\n" + "\n".join("- [x] " + i for i in tier_check.items(2)) +
                   "\n\n## Verified by hand\n\nOpened the list.\n\nReviewed by: Minh on 2027-01-06\n")
        code, out = self.ws("aidlc_gate.py", "G3", "--root", "002", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("| Page approved before the code, unchanged since; diff inside it | PASS |", out)
        self.assertNotIn("Ticket contract", out)
        self.assertIn("G3 Code Review. Type /aidlc-gate G3 002 T-001", self.ws("aidlc_status.py", "--root", self.P)[1])

        # and each way to lose it
        g3 = lambda: self.ws("aidlc_gate.py", "G3", "--root", "002", "--base", "main")[1]
        self.edit(self.P + "change.md", "Status: Draft", "Status: Validated on 2027-01-06")
        self.assertNotIn("the page changed", g3())
        self.edit(self.P + "change.md", "then the newest is first", "then the oldest is first")
        self.assertIn("the page changed after Lan (PO) approved it", g3())
        self.page()
        self.write("src/other.py", "x = 1\n")
        self.assertIn("src/other.py changed but is not on the page", g3())
        os.remove(os.path.join(self.tmp, "src/other.py"))
        self.write("src/auth.py", "x = 1\n")
        self.assertIn("src/auth.py (Tier 3) changed", g3())
        os.remove(os.path.join(self.tmp, "src/auth.py"))
        self.write("src/list.py", "x = 1\n" * 201)
        self.assertIn("over the cap of 200", g3())

    def test_the_open_gates_show_the_page_as_one_decision(self):
        self.page()
        out = self.ws("aidlc_gate.py", "all", "--root", "002")[1]
        self.assertIn("## G1 and G2 Change page", out)
        self.assertIn("one named person, for G1 and G2 together", out)
        self.assertEqual(len([ln for ln in out.splitlines() if ln.startswith(("| G1 |", "| G2 |")) and "page " in ln]), 2, out)
        self.approve()
        out = self.ws("aidlc_gate.py", "all", "--root", "002")[1]
        self.assertNotIn("Change page", out)
        self.assertIn("## G3 Code Review", out)

    def test_before_merging_asks_a_page_only_for_what_its_lane_has(self):
        self.repo()
        self.page()
        self.write("src/list.py", "def newest(x):\n    return sorted(x, reverse=True)\n")
        merge = lambda: self.ws("aidlc_gate.py", "merge", "--base", "main")[1]
        out = merge()
        for g in ("G1", "G2", "G3"):
            self.assertIn(f"  - {g} ", out)
        for no in ("no test cases", "readiness", "design review"):
            self.assertNotIn(no, out)
        self.approve()
        self.assertNotIn("  - G2 ", merge())
        self.assertIn("  - G3 ", merge())
        self.edit("aidlc/config.toml", "[people]", '[review]\nsource = "pull_request"\n[people]')
        out = merge()
        self.assertNotIn("  - G3 ", out)
        self.assertIn("G3 is read from the approval on the pull request", out)

    def test_an_approval_needs_a_person_both_gates_and_the_page(self):
        self.page()
        self.approve(who="Claude")
        self.assertIn("not by a named person", self.cc("--require-approved")[1])
        log = self.P + "gates.md"
        text = open_text(os.path.join(self.tmp, log))
        self.write(log, "\n".join(ln for ln in text.replace("Claude", "Lan").splitlines() if not ln.startswith("| G2")) + "\n")
        self.assertIn("no approved G2 row", self.cc("--require-approved")[1])
        self.write(log, text.replace("Claude", "Lan").replace("page ", "pg "))
        self.assertIn("do not both name the page", self.cc("--require-approved")[1])

    def test_asking_again_after_an_edit_keeps_the_code_already_written(self):
        self.page()
        self.repo()
        self.approve()
        log = self.P + "gates.md"
        today = __import__("datetime").date.today().isoformat()
        self.write(log, open_text(os.path.join(self.tmp, log)).replace(today, "2026-01-05"))
        self.commit("feat: sort\n\nTask: 002/T-001", date="2026-01-06", path="src/list.py")
        args = ("--require-approved", "--base", "main")
        self.assertEqual(self.cc(*args)[0], 0, self.cc(*args)[1])
        self.edit(self.P + "change.md", "Ties keep", "Equal dates keep")
        self.assertIn("the page changed", self.cc(*args)[1])
        self.approve()                                             # dated today, after the commit
        self.assertEqual(self.cc(*args)[0], 0, self.cc(*args)[1])

    def test_the_release_reads_the_page_as_its_ticket(self):
        self.page()
        self.repo()
        self.commit("feat: sort\n\nTask: 002/T-001", path="src/list.py")
        code, out = self.run_skill("aidlc-release-candidate", "release_manifest.py", "build", "--root", "002", "--base", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("| T-001 | Sort orders by date | 2 | none: a sort order, ships whole |", open_text(os.path.join(self.tmp, self.P, "operations/release/manifest.md")))

    def test_moving_the_page_to_inception_leaves_the_lane(self):
        self.page()
        self.assertIn("/aidlc-fast 002", self.ws("aidlc_run.py", "plan", "--root", "002")[1])
        os.makedirs(os.path.join(self.tmp, self.P, "inception"))
        os.rename(os.path.join(self.tmp, self.P, "change.md"), os.path.join(self.tmp, self.P, "inception/change.md"))
        self.assertIn("to G1", self.ws("aidlc_run.py", "plan", "--root", "002")[1])


def open_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


FAKE_GH = """\
#!{py}
import json, re, sys
d = json.load(open({path!r}))
if d.get("error"):
    sys.exit(d["error"])
url = sys.argv[2]
for rx, key in ((r"/pulls\\?", "find"), (r"/reviews\\?", "reviews"), (r"/commits\\?", "commits"), (r"/branches/", "branch"), (r"/pulls/42$", "pr")):
    if re.search(rx, url):
        break
else:
    who = re.search(r"/collaborators/(.+)/permission$", url).group(1)
    key = None
print(json.dumps(d[key] if key else {{"permission": d["access"].get(who, "read")}}))
"""


class PullRequest(Develop):
    """pr_review_check.py against a stand-in `gh` that answers like GitHub's REST API."""

    def setUp(self):
        super().setUp()
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        self.bin = tempfile.mkdtemp(prefix="aidlc-gh-")
        self.addCleanup(shutil.rmtree, self.bin)
        path = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path)
        os.environ["PATH"] = self.bin + os.pathsep + path
        with open(os.path.join(self.bin, "gh"), "w") as f:
            f.write(FAKE_GH.format(py=sys.executable, path=os.path.join(self.bin, "d.json")))
        os.chmod(os.path.join(self.bin, "gh"), 0o755)
        self.head = self.rev()

    def rev(self):
        return self.git("rev-parse", "HEAD").stdout.strip()

    def review(self, who, state="APPROVED", at=None, kind="User"):
        return {"user": {"login": who, "type": kind}, "state": state, "commit_id": at or self.head}

    def check(self, *reviews, args=("--pr", "42"), **over):
        head = over.pop("head", self.head)
        pr = {"number": 42, "html_url": "https://example.test/42", "state": "open", "merged": False, "draft": False, "base": {"ref": "main"},
              "head": {"sha": head}, "user": {"login": "lan", "type": "User"}, "commits": 1, **over.pop("pr", {})}
        commit = {"sha": head, "author": {"login": "lan"}, "commit": {"author": {"name": "Lan"}, "message": over.pop("message", "feat: x")}}
        data = {"pr": pr, "find": [{"number": 42, "state": "open"}], "reviews": list(reviews), "commits": [commit], "branch": {"protected": True},
                "access": {"lan": "admin", "minh": "write", "hoa": "admin"}, **over}
        with open(os.path.join(self.bin, "d.json"), "w") as f:
            json.dump(data, f)
        return self.run_skill("aidlc-tier-review", "pr_review_check.py", "--base", "main", *args)

    def refused(self, why, *reviews, **over):
        code, out = self.check(*reviews, **over)
        self.assertEqual(code, 1, out)
        self.assertIn(why, out)

    def test_an_approval_by_someone_else_on_the_current_code_passes(self):
        for args in (("--pr", "42"), ()):
            code, out = self.check(self.review("Minh".lower()), args=args)
            self.assertEqual(code, 0, out)
            self.assertIn(f"approved by minh at {self.head[:9]}", out)
            self.assertNotIn("WARN", out)

    def test_who_may_not_approve(self):
        self.refused("no approval counts yet: nobody has approved it")
        self.refused("LAN opened the pull request (R6)", self.review("LAN"), access={"LAN": "admin"})
        self.refused("minh wrote commit", self.review("minh"), commits=[{"sha": self.head, "author": {"login": "Minh"}, "commit": {"author": {"name": "M"}, "message": "x"}}])
        self.refused("minh co-wrote commit", self.review("minh"), message="feat: x\n\nCo-authored-by: Minh <12+minh@users.noreply.github.com>")
        self.refused("review-bot is not a person", self.review("review-bot", kind="Bot"))
        self.refused("passer-by has no write access", self.review("passer-by"))

    def test_only_the_last_verdict_counts_and_a_comment_does_not_change_it(self):
        yes, no = self.review("minh"), self.review("minh", "CHANGES_REQUESTED")
        self.refused("minh asked for changes", yes, no)
        self.refused("minh asked for changes", self.review("hoa"), no)
        self.refused("minh's review was dismissed", self.review("minh", "DISMISSED"))
        self.assertEqual(self.check(no, yes)[0], 0)
        self.assertEqual(self.check(yes, self.review("minh", "COMMENTED"))[0], 0)
        self.assertEqual(self.check(yes, self.review("passer-by", "CHANGES_REQUESTED"))[0], 0, "a verdict without write access blocks nobody")

    def test_code_after_the_approval_voids_it_and_a_gate_row_does_not(self):
        approved = self.head
        self.commit("docs: G3 row\n\nTask: 001/T-002", path="aidlc/specs/001-demo/gates.md", body="\n")
        self.assertEqual(self.check(self.review("minh", at=approved), head=self.rev())[0], 0)
        self.commit("feat: more\n\nTask: 001/T-002")
        self.refused("code changed since (src/server/orders/cancel.ts)", self.review("minh", at=approved), head=self.rev())
        self.refused("this checkout is not what the pull request holds", self.review("minh", at=approved), head=approved)
        self.refused("is not in this checkout", self.review("minh", at="0" * 40), head=self.rev())

    def test_the_pull_request_itself(self):
        ok = self.review("minh")
        self.refused("still a draft", ok, pr={"draft": True})
        self.refused("closed without a merge", ok, pr={"state": "closed"})
        self.refused("merges into dev, not main", ok, pr={"base": {"ref": "dev"}})
        self.refused("only 1 of its 300 commits", ok, pr={"commits": 300})
        self.refused("has no pull request", args=(), find=[])
        self.refused("cannot be read from GitHub: not signed in", error="not signed in")
        self.assertEqual(self.check(ok, pr={"state": "closed", "merged": True})[0], 0)
        self.assertIn("does not report main as protected", self.check(ok, branch={"protected": False})[1])
        self.assertIn("Sam is not tied to a GitHub account", self.check(ok, message="x\n\nCo-authored-by: Sam <sam@example.test>\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")[1])

    def g3(self):
        return self.ws("aidlc_gate.py", "G3", "--root", "001", "--scope", "T-002, PR #42", "--base", "main")[1]

    def test_g3_reads_the_pull_request_when_told_to_and_a_branch_cannot_opt_out(self):
        row = "| Approved on the pull request by someone who did not write it | "
        self.check(self.review("minh"))
        self.assertIn("`Reviewed by:` is typed text", self.g3())
        cfg = "aidlc/config.toml"
        self.edit(cfg, "[people]", '[review]\nsource = "pull_request"\n[people]')
        self.assertIn(row + "PASS", self.g3())
        self.check()
        self.assertIn(row + "FAIL", self.g3())
        self.git("checkout", "-q", "main")
        self.git("commit", "-qam", "chore: review on GitHub")
        self.git("checkout", "-q", "feat/001-cancel")
        with open(os.path.join(self.tmp, cfg), encoding="utf-8") as f:
            self.assertNotIn("pull_request", f.read())
        self.assertIn(row + "FAIL", self.g3())


class GateG3(Develop):
    def test_g3_pack_runs_the_phase3_checks_for_the_named_ticket(self):
        self.repo()
        self.commit("feat: cancel\n\nTask: 001/T-002\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        code, out = self.ws("aidlc_gate.py", "G3", "--root", "001", "--scope", "T-002, PR #1", "--base", "main")
        for name in ("Ticket contract (T-002)", "Plan approved by a person", "Tests first", "Small batch",
                     "Risk tier of the change", "Mutation gate"):
            self.assertIn(name, out)
        self.assertIn("no red run recorded", out)  # tests-first evidence is missing, so the pack fails
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
