#!/usr/bin/env python3
"""Tests for the technical breakdown and spike checkers. Run: python3 test_breakdown_scripts.py

Reuses the demo feature of test_aidlc_scripts.py (one Must story, one NFR, two tasks). The passing samples are the examples
printed in the skills themselves, so an example that stops passing its own checker fails here. Standard library only.
"""
import os, re, subprocess, sys, textwrap, unittest

SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(SKILLS, "aidlc-workflow-status", "tests"))
from test_aidlc_scripts import Fixture, S  # noqa: E402

FEATURE = "aidlc/specs/001-demo/"


def example(*path):
    """The first ```markdown block of a skill file, with its IDs turned into those of the demo feature."""
    block = re.search(r"(?ms)^```markdown\n(.*?)^```", S.read(os.path.join(SKILLS, *path))).group(1)
    return re.sub(r"NFR-\d+", "NFR-001", re.sub(r"US-\d+", "US-001", block))


class Breakdown(Fixture):
    def setUp(self):
        super().setUp()
        for f in ("orders/view", "orders/refund", "jobs/settle", "reports/daily"):
            self.write(f"src/{f}.ts", "export const x = 1;\n")
        self.good = example("aidlc-technical-breakdown", "references", "breakdown-template.md")
        self.steps = example("aidlc-build-sequence", "SKILL.md")
        self.spikes = example("aidlc-spike", "references", "spike-template.md").replace("D-3", "RK-01").replace("D-4", "RK-01")
        self.edit(FEATURE + "inception/requirements.md", "## 8. Open questions", "RK-01 A risk.\n\n## 8. Open questions")
        self.no_tasks = S.read(os.path.join(self.F, "construction", "tasks.md"))
        os.remove(os.path.join(self.F, "construction", "tasks.md"))
        self.write(FEATURE + "construction/spikes.md", self.spikes)

    def check(self, text):
        self.write(FEATURE + "construction/breakdown.md", text)
        return self.run_script("aidlc-technical-breakdown", "breakdown_check.py", "--root", "001")

    def with_steps(self, steps=None):
        return self.good.split("## Steps")[0] + (steps or self.steps)

    def swap(self, text, *pairs):
        for old, new in pairs:
            self.assertIn(old, text)
            text = text.replace(old, new)
        return text

    def fails(self, text, *messages):
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        for m in messages:
            self.assertIn(m, out)
        return out

    # ---- components and seams
    def test_the_example_in_the_skill_passes_and_asks_for_steps(self):
        code, out = self.check(self.good)
        self.assertEqual(code, 0, out)
        self.assertIn("4 component(s), 3 seam(s), 0 step(s)", out)
        self.assertEqual([l for l in out.splitlines() if l.startswith("WARN")],
                         ["WARN: CMP-2: SPK-1 is answered: take it out of Unknowns, and check what the answer changes here",
                          "WARN: no steps yet: put the components in order with aidlc-build-sequence"])

    def test_nothing_to_read_fails(self):
        self.fails("# Breakdown\nStatus: Draft\n\n## Components\n\nTo be written.\n", "no component could be read")
        self.fails("", "no `Status:` line", "no component could be read")

    def test_data_with_two_owners_fails_however_it_is_written(self):
        self.fails(self.swap(self.good, ("| `refund_outbox` table |", "| `refund_outbox` table, Refunds  table |")),
                   "CMP-2: owns Refunds  table, and CMP-1 owns `refunds` table")
        self.fails(self.swap(self.good, ("| `refund_outbox` table |", "| refunds |")), "CMP-2: owns refunds, and CMP-1 owns")
        self.fails(self.swap(self.good, ("| `refund_outbox` table |", "| `refunds.sent_at` column |")), "If each owns some columns, name them")

    def test_two_components_may_share_a_table_when_each_names_its_columns(self):
        two = lambda a, b: self.swap(self.good, ("| `refunds` table |", f"| {a} |"), ("| `refund_outbox` table |", f"| {b} |"))
        code, out = self.check(two("`refunds` table (`id`; `state`)", "`refunds.sent_at` column until it is dropped"))
        self.assertEqual(code, 0, out)
        self.fails(two("`refunds` (id, state)", "`refunds` (sent_at, state)"), "CMP-2: owns `refunds` (sent_at, state), and CMP-1 owns")
        self.fails(two("`refunds` (id, state)", "`refunds`"), "CMP-2: owns `refunds`, and CMP-1 owns")

    def test_columns_in_brackets_are_not_separate_data(self):
        code, out = self.check(self.swap(self.good, ("| `refunds` table |", "| `refunds` (id, sku, state) |"), ("| `refund_outbox` table |", "| `refund_outbox` (id, sku) |")))
        self.assertEqual(code, 0, out)

    def test_the_reasoning_is_part_of_the_document(self):
        self.fails(self.swap(self.good, ("## Cuts not made", "## Other")), "`## Cuts not made` is missing or empty")
        self.fails(re.sub(r"(?s)## Today\n.*?## Components", "## Today\n\n## Components", self.good), "`## Today` is missing or empty")

    def test_a_cycle_and_a_dependency_with_no_seam_fail(self):
        self.fails(self.swap(self.good, ("US-001, NFR-001 | - | - |", "US-001, NFR-001 | CMP-3 | - |")),
                   "dependency cycle: CMP-1 -> CMP-3 -> CMP-1", "CMP-1 depends on CMP-3, but no seam says how they meet")

    def test_a_seam_that_hides_its_failure_fails(self):
        self.fails(self.swap(self.good, ("| The outbox keeps the row and retries | Contract test on `settle`, called twice |", "| - | TBD |")),
                   "SEAM-1: no `When it fails`", "SEAM-1: no `Proved by`")
        self.fails(self.swap(self.good, ("| The outbox keeps the row and retries |", "| It won't. |")), "SEAM-1: 'It won't.' is a hope")
        code, out = self.check(self.swap(self.good, ("| The outbox keeps the row and retries |", "| Never an error: the page says so |")))
        self.assertEqual(code, 0, out)

    def test_a_seam_drawn_backwards_is_named(self):
        self.fails(self.swap(self.good, ("| CMP-3 -> CMP-1 |", "| CMP-1 -> CMP-3 |")),
                   "CMP-3 depends on CMP-1, but no seam", "the arrow points the wrong way?")

    def test_invented_files_ids_and_purposes_fail(self):
        out = self.fails(self.swap(self.good, ("`src/orders/view.ts`", "`src/orders/screen.ts`"), ("| US-001, NFR-001 | CMP-1 |", "| US-009 | CMP-1 |"),
                                   ("| NFR-001 | CMP-1 | SPK-1 |", "| - | CMP-1 | nobody knows |")),
                         "CMP-3: src/orders/screen.ts does not exist", "CMP-3: Serves cites US-009", "CMP-2: Serves names no FR, NFR or US ID",
                         "CMP-2: the unknown 'nobody knows' has no SPK-n")
        self.assertNotIn("ledger.ts does not exist", out)          # marked (new)

    def test_an_unknown_may_wait_for_its_spike_until_there_are_steps(self):
        os.remove(os.path.join(self.F, "construction", "spikes.md"))
        code, out = self.check(self.good)
        self.assertEqual(code, 0, out)
        self.assertIn("CMP-2: SPK-1 has no row in construction/spikes.md yet: aidlc-spike is next", out)
        self.fails(self.with_steps(), "FAIL: CMP-2: SPK-1 has no row in construction/spikes.md")
        self.write(FEATURE + "construction/spikes.md", self.spikes.replace("| answered |", "| planned |"))
        self.assertIn("SPK-1 is not answered, and its answer can change the order", self.check(self.with_steps())[1])

    def test_a_forgotten_reader_needs_a_place_and_no_requirement(self):
        self.assertIn("keeps: finance", self.good)
        self.fails(self.swap(self.good, ("| keeps: finance's 06:00 mail |", "| finance |")), "CMP-4: Serves names no FR, NFR or US ID")
        code, out = self.check(self.swap(self.good, (", `src/jobs/settle.ts`", "")))
        self.assertIn("named under Today, but in no component: src/jobs/settle.ts", out)
        code, out = self.check(self.swap(self.good, (", `src/jobs/settle.ts`", ""), ("## Seams", "`src/jobs/settle.ts` goes away with the old column.\n\n## Seams")))
        self.assertNotIn("in no component", out)

    def test_a_must_story_nobody_serves_and_a_shared_file_warn(self):
        code, out = self.check(self.swap(self.good, ("US-001, NFR-001 |", "FR-002 |"), ("`src/refunds/provider.ts` (new)", "`src/orders/view.ts`")))
        self.assertIn("no component serves US-001, FR-001", out)
        self.assertIn("src/orders/view.ts (CMP-3) and src/orders/view.ts (CMP-2) overlap", out)
        code, out = self.check(self.swap(self.good, ("`src/refunds/provider.ts` (new)", "`src/orders/`")))
        self.assertIn("src/orders/view.ts (CMP-3) and src/orders/ (CMP-2) overlap", out)
        code, out = self.check(self.swap(self.good, ("US-001, NFR-001 |", "FR-001 |")))      # the story traces to FR-001
        self.assertEqual(code, 0, out)
        self.assertNotIn("no component serves", out)

    # ---- steps
    def test_the_steps_example_passes_and_names_the_one_way_step(self):
        code, out = self.check(self.with_steps())
        self.assertEqual(code, 0, out)
        self.assertIn("4 step(s)", out)
        self.assertIn("WARN: STEP-4 is one-way", out)
        self.assertNotIn("cannot be undone, and", out)
        out = self.check(self.with_steps(self.swap(self.steps, ("| Stop the second write |", "| one-way: rows are rewritten |"))))[1]
        self.assertIn("STEP-2 cannot be undone, and STEP-3 still comes after it", out)

    def test_an_order_that_cannot_work_fails(self):
        self.fails(self.with_steps(self.swap(self.steps, ("| CMP-1, CMP-2, CMP-3 |", "| CMP-1, CMP-9 |"), ("| walking skeleton | - |", "| walking skeleton | STEP-3 |"),
                                             ("| Point reads back |", "| - |"), ("| one-way: the column's data is deleted |", "| one-way |"))),
                   "STEP-1: CMP-9 is not in the components table", "STEP-1: needs STEP-3, which comes later", "STEP-3: no Undo", "STEP-4: no Undo",
                   "CMP-2: no step builds it")

    def test_a_component_built_before_what_it_needs_warns(self):
        code, out = self.check(self.with_steps(self.swap(self.steps, ("| CMP-1, CMP-2, CMP-3 |", "| CMP-2, CMP-3 |"))))
        self.assertEqual(code, 0, out)
        self.assertIn("CMP-2 is built in STEP-1, before CMP-1 (STEP-2)", out)

    # ---- tasks
    def tasks(self, *rows):
        head = "# Tasks\nStatus: Draft\n\n| ID | Title | Unit | Stories | NFRs | Depends | Est | Type | Refs |\n|---|---|---|---|---|---|---|---|---|\n"
        self.write(FEATURE + "construction/tasks.md", head + "".join(f"| {i} | x | UOW-1 | US-001 | - | {dep} | S | backend | {refs} |\n" for i, dep, refs in rows))

    def test_every_step_has_tasks_in_the_same_order(self):
        self.tasks(("T-001", "-", "STEP-1, CMP-1"), ("T-002", "T-001", "STEP-2"), ("T-003", "T-002", "STEP-3"), ("T-004", "T-003", "STEP-4"))
        code, out = self.check(self.with_steps())
        self.assertEqual(code, 0, out)
        self.tasks(("T-001", "T-003", "STEP-1, CMP-8"), ("T-002", "-", "STEP-2"), ("T-003", "-", "STEP-3"), ("T-005", "-", "-"))
        out = self.fails(self.with_steps(), "T-001 (STEP-1) depends on T-003, which is in a later step (STEP-3)", "T-001: Refs cites CMP-8", "STEP-4: no task builds it")
        self.assertIn("1 task(s) name no STEP-n in Refs: T-005", out)

    def test_tasks_with_no_order_fail(self):
        self.tasks(("T-001", "-", "CMP-1"))
        self.fails(self.good, "the components have no `## Steps`")

    # ---- spikes
    def spike(self, text=None):
        self.write(FEATURE + "construction/breakdown.md", self.good)
        self.write(FEATURE + "construction/spikes.md", text if text is not None else self.spikes)
        return self.run_script("aidlc-spike", "spike_check.py", "--root", "001")

    def test_the_spike_example_passes_and_the_open_one_warns(self):
        code, out = self.spike()
        self.assertEqual(code, 0, out)
        self.assertIn("2 spike(s): 1 planned, 1 answered", out)
        self.assertIn("WARN: SPK-2: planned; G2 cannot freeze what it blocks (NFR-001)", out)

    def test_a_spike_that_cannot_end_fails(self):
        code, out = self.spike(self.swap(self.spikes, ("Can the ledger answer in 50 ms with 20 million rows?", "Look into ledger speed"), ("| p95 under 50 ms |", "| - |"),
                                         ("| 6h |", "| 3 days |"), ("| SPK-2 | ", "| SPK-2 | "), ("**If no:** a read model, and RK-01 is reopened.", "")))
        self.assertEqual(code, 1, out)
        for m in ("SPK-2: the question is not a question", "SPK-2: no Pass mark", "SPK-2: a time box of 24 h is over 16 h", "does not say what the plan does `If no`"):
            self.assertIn(m, out)

    def test_an_answer_without_evidence_fails(self):
        gone = re.sub(r"(?s)### Evidence.*?### Answer", "### Answer", self.spikes)
        code, out = self.spike(gone)
        self.assertEqual(code, 1, out)
        self.assertIn("SPK-1: answered with no `### Evidence`", out)
        code, out = self.spike(re.sub(r"(?s)### Evidence.*?### Answer", "### Evidence\nIt felt fast.\n\n### Answer", self.spikes))
        self.assertIn("WARN: SPK-1: the evidence shows no command with its output", out)
        code, out = self.spike(re.sub(r"(?s)### Answer.*?### What", "### Answer\nLooks promising.\n\n### What", self.spikes))
        self.assertIn("WARN: SPK-1: the answer is not yes, no or a number", out)

    def test_an_inconclusive_spike_says_what_happens_now(self):
        code, out = self.spike(re.sub(r"(?s)### Answer.*?### What", "### Answer\n\n### What", self.spikes).replace("| answered |", "| inconclusive |"))
        self.assertEqual(code, 1, out)
        self.assertIn("say what happens now without the answer", out)

    def test_a_decision_chosen_before_its_spike_is_answered_fails(self):
        self.write(FEATURE + "construction/design-note.md", "# Note\n\n## Decisions\n\n| ID | Decision | Status |\n|---|---|---|\n| D-1 | Cache | chosen |\n")
        code, out = self.spike(self.swap(self.spikes, ("20 million rows? | NFR-001 |", "20 million rows? | D-1 |")))
        self.assertEqual(code, 1, out)
        self.assertIn("D-1 is chosen, but SPK-2, which it waits for, is not answered", out)

    def test_no_spikes_and_no_reason_fail_and_the_lane_may_block_the_intent(self):
        code, out = self.spike("# Spikes\nStatus: Draft\n")
        self.assertEqual((code, "no spike could be read" in out), (1, True), out)
        code, out = self.spike(self.swap(self.spikes, ("20 million rows? | NFR-001 |", "20 million rows? | - |")))
        self.assertEqual((code, "so there is no reason to run it" in out), (1, True), out)
        code, out = self.spike(self.swap(self.spikes, ("20 million rows? | NFR-001 |", "20 million rows? | intent |")))
        self.assertEqual(code, 0, out)

    def test_a_spike_in_its_own_folder_is_done_when_it_is_answered(self):
        os.remove(os.path.join(self.F, "inception", "requirements.md"))
        self.write(FEATURE + "gates.md", "# Gate log\n")
        status = lambda *a: self.ws("aidlc_status.py", *a)[1]
        self.assertIn("Next step: SPK-2 (draft). Type /aidlc-spike 001.", status("--root", "001"))
        self.assertIn("| 001-demo | none | Spike / SPK-2 (draft) |", status())
        self.write(FEATURE + "construction/spikes.md", self.spikes.replace("| planned | - |", "| answered | Yes |"))
        self.assertIn("Done: every question has its answer", status("--root", "001"))
        self.assertIn("| 001-demo | none | done |", status())
        self.write(FEATURE + "inception/requirements.md", "# Requirements\nStatus: Draft\n")          # it grew into a feature
        self.assertNotIn("Spike lane", status("--root", "001"))

    # ---- the gate, the run and the history
    def test_g2_runs_both_checks_only_when_the_files_exist(self):
        self.write(FEATURE + "construction/breakdown.md", self.with_steps())
        out = self.ws("aidlc_gate.py", "G2", "--root", "001")[1]
        self.assertIn("| Technical breakdown: owners, seams and steps hold together | PASS |", out)
        self.assertIn("| Spikes answered with evidence | PASS |", out)
        self.assertIn("| No spike still open | WARN | SPK-2", out)
        for f in ("breakdown.md", "spikes.md"):
            os.remove(os.path.join(self.F, "construction", f))
        out = self.ws("aidlc_gate.py", "G2", "--root", "001")[1]
        self.assertNotIn("breakdown: owners", out)
        self.assertNotIn("pike", out)

    def test_a_run_finishes_a_breakdown_that_was_started(self):
        self.write(FEATURE + "gates.md", "| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n| G1 | 2026-01-01 | approved | Lan | - | - | |\n")
        self.write(FEATURE + "construction/design-note.md", "# Note\nNo open decision.\n")
        plan = lambda: self.ws("aidlc_run.py", "plan", "--root", "001", "--ui", "no")[1]
        self.assertNotIn("Technical breakdown", plan())
        self.write(FEATURE + "construction/breakdown.md", self.good)
        self.assertIn("| 1 | Technical breakdown", plan())
        self.write(FEATURE + "construction/breakdown.md", self.with_steps())
        self.assertRegex(plan(), r"Done: .*Technical breakdown")

    def test_files_that_change_together_are_listed(self):
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=self.tmp, check=True, capture_output=True)
        git("init", "-q", "-b", "main")
        for n in range(3):
            for f in ("src/a.py", "lib/b.py") if n else ("src/a.py", "lib/c.py"):
                self.write(f, str(n))
            git("add", "src", "lib")
            git("commit", "-qm", str(n))
        code, out = self.run_script("aidlc-technical-breakdown", "cochange.py", "src/")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"2x 100%  lib/b\.py  \+  src/a\.py")
        self.assertNotIn("lib/c.py", out)                # once is no pattern
        code, out = self.run_script("aidlc-technical-breakdown", "cochange.py", "nowhere")
        self.assertEqual((code, "nothing to read" in out), (1, True), out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
