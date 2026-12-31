#!/usr/bin/env python3
"""Tests for planning_check.py, aidlc_planning.py and the planning lines of aidlc_status.py. Run: python3 test_planning_scripts.py

One clean round (two initiatives through all five steps), then one broken variant for each rule: a check nobody has seen
fail is not a check. Each test runs the real script in a temporary project. Standard library only.
"""
import os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.normpath(os.path.join(HERE, "..", ".."))
CHECK = os.path.join(SKILLS, "aidlc-planning-round", "scripts", "planning_check.py")
PRODUCT = os.path.join(SKILLS, "aidlc-product-requirements", "scripts", "product_check.py")
STATUS = os.path.join(SKILLS, "aidlc-workflow-status", "scripts", "aidlc_status.py")
D, T, B = "shop-checkout/prd.md", "shop-checkout/assessment.md", "shop-checkout/alignment.md"
N, C, V = "planning/2027-q2/round.md", "planning/2027-q2/capacity.md", "planning/2027-q2/readiness.md"

ROUND = """\
# Planning round: 2027-q2
Status: Draft
Owner: Lan
Plans for: Q2 2027

## Steps
| Step | What | Document | Who | Deadline |
|---|---|---|---|---|
| 1 | Draft PRD and first solution review | prd | Product Owner, business owner | 2027-01-07 |
| 2 | Preliminary technical assessment | assessment | Product Owner, architect | 2027-01-12 |
| 3 | Detailed business alignment | alignment | Product Owner, business owner | 2027-01-15 |
| 4 | Final capacity and feasibility check | capacity | Product Owner, delivery manager, architect | 2027-01-20 |
| 5 | Internal review and planning readiness | readiness | Product Owner, delivery manager | 2027-01-22 |

## Items
| Item | Owner | Business owner | In round |
|---|---|---|---|
| shop-checkout | Lan | Minh | yes |
| gift-cards | Hoa | Minh | yes |
| loyalty | Hoa | Minh | no: waits for the new contract |
"""

PRD = """\
# PRD: shop checkout
Status: Approved by Lan on 2027-01-14
Reviewed with: Minh on 2027-01-06
Owner: Lan

## Problem
Buyers leave at the account step (SRC-01).

## Business value
31% of buyers finish paying today (SRC-01); each point is worth 900 orders a month.

## Users
| Persona | Situation | What they need | Evidence |
|---|---|---|---|
| Buyer | on a phone, first visit | to pay quickly | SRC-01 |

## Objectives
| ID | Outcome | Metric | Baseline | Target | By when |
|---|---|---|---|---|---|
| OBJ-1 | More buyers finish paying | paid / started | 31% (SRC-01) | 45% | 2027-06 |

## Capabilities
| ID | Capability | For | Serves | Priority | Evidence |
|---|---|---|---|---|---|
| CAP-1 | Pay without an account | Buyer | OBJ-1 | Must | SRC-01 |
| CAP-2 | Pay in parts | Buyer | OBJ-1 | Could | A-1 |

## Proposed solution and user journey
1. The buyer enters an email and pays (CAP-1).

## Systems and integrations
| System | Used for | Known or assumed |
|---|---|---|
| Payment provider | guest payment | known |

## First release
CAP-1 alone. We learn whether the account step was the cause.

## Out of scope
- Saved cards: later

## Timeline
Wanted by June 2027, before the summer sale; nobody outside fixed the date.

## Constraints
- **Data:** card data stays with the payment provider

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-1 | Buyers want to pay in parts | CAP-2 is worth little | ask fifty buyers | Lan |

## Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-1 | Which countries first? | Lan | CAP-1 |

## Sources
| ID | Source | Kind | Published | Read | Link |
|---|---|---|---|---|---|
| SRC-01 | Own analytics | internal | 2026-12 | 2026-12-11 | analytics, checkout funnel |
"""

ASSESSMENT = """\
# Technical assessment: shop checkout
Status: Approved by An on 2027-01-12
Owner: An
From: prd.md

## Summary
| Item | Preliminary assessment |
|---|---|
| Technical feasibility | Feasible with a change to the payment API |
| Complexity | High |
| Estimated development | About 4 months |
| Dependency | Payment API, ledger |
| Earliest start | 2027-02 |
| Expected go-live | Q2 2027 |
| Key constraint | the payment API is free from March |

## Architecture outline
The checkout page calls the payment API with a guest token (CAP-1).

## Options
| Option | How it works | Good at | Costs | Effort | Recommended |
|---|---|---|---|---|---|
| A | guest token | no account | a change in the payment API | 20 | yes |
| B | hidden account | no API change | personal data we do not need | 14 | no |

## Dependencies
| System or API | What we need | Owner | State | Ready by |
|---|---|---|---|---|
| Payment API | a guest token | Binh | asked | 2027-03 |

## Estimate
| Part | Low | Likely | High | Based on |
|---|---|---|---|---|
| Checkout page | 6 | 8 | 12 | the last checkout change |
| Payment service | 8 | 12 | 20 | a guess: nobody has read the code |

## Constraints
- the payment API releases once a month
"""

ALIGNMENT = """\
# Business alignment: shop checkout
Status: Approved by Minh on 2027-01-15
Owner: Lan

## Solution
Option A of the assessment: a guest token.

## Scope
| Capability | In | Why |
|---|---|---|
| CAP-1 | MVP | tests the cause |
| CAP-2 | later | rests on A-1 |

## Business rules
| Rule | Decided by |
|---|---|
| A guest order is kept for 90 days | Minh |

## Constraints and alternatives
The payment API is free from March; Minh accepts a start in February on the page alone.

## Priority and timeline
First of the round. Go-live in Q2 2027.

## Quarterly deliverables
| Quarter | Deliverable | Covers | Shown by |
|---|---|---|---|
| Q2 2027 | guests pay by card | CAP-1 | a paid order with no account |

## Decisions still open
| Decision | Owner | Needed by | If nobody decides |
|---|---|---|---|
| Which countries first (OQ-1) | Minh | 2027-01-29 | one country |
"""

CAPACITY = """\
# Capacity check: 2027-q2
Status: Approved by Lan on 2027-01-20
Unit: person-weeks

## Capacity
| Team | Quarter | People | Weeks | Time off | Ongoing work | Support and BAU | Available |
|---|---|---|---|---|---|---|---|
| Web | Q1 2027 | 5 | 8 | 4 | 16 | 8 | 12 |
| Web | Q2 2027 | 5 | 13 | 5 | 20 | 13 | 27 |
| Payments | Q2 2027 | 3 | 13 | 3 | 18 | 8 | 10 |

## Demand
| Item | Team | Quarter | Effort | Confirmed by |
|---|---|---|---|---|
| shop-checkout | Web | Q1 2027 | 8 | An |
| shop-checkout | Web | Q2 2027 | 4 | An |
| shop-checkout | Payments | Q2 2027 | 10 | Binh |
| gift-cards | Web | Q2 2027 | 20 | An |

## Dependencies
| Item | Needs | From | State | Ready by |
|---|---|---|---|---|
| shop-checkout | guest token in the payment API | Binh | agreed | 2027-03 |

## Milestones
| Item | Quarter | Milestone |
|---|---|---|
| shop-checkout | Q2 2027 | guests pay by card |
| gift-cards | Q2 2027 | a card bought and spent |

## Roadmap
| Order | Item | Decision | Start | Go-live | Why |
|---|---|---|---|---|---|
| 1 | shop-checkout | in | 2027-02 | Q2 2027 | |
| 2 | gift-cards | in | 2027-04 | 2027-06 | |
"""

READINESS = """\
# Planning readiness: 2027-q2
Status: Approved by Lan on 2027-01-22

## Verdicts
| Item | Verdict | Why |
|---|---|---|
| shop-checkout | ready with conditions | the API is agreed, not delivered |
| gift-cards | ready | every step is done |

## Conditions
| Item | Condition | Owner | Due |
|---|---|---|---|
| shop-checkout | the guest token works in the test environment | Binh | 2027-03-01 |

## Decisions needed
None: every open decision has an owner in its alignment.
"""


def other(text):
    """The second initiative, from the first: it is started later."""
    return text.replace("shop checkout", "gift cards").replace("| Earliest start | 2027-02 |", "| Earliest start | 2027-04 |")


SAMPLE = {D: PRD, T: ASSESSMENT, B: ALIGNMENT, N: ROUND, C: CAPACITY, V: READINESS}
SAMPLE |= {rel.replace("shop-checkout", "gift-cards"): other(text) for rel, text in SAMPLE.items() if rel.startswith("shop")}


class Planning(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="aidlc-planning-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.write("aidlc/config.toml", '[project]\nname = "Shop"\n')
        os.makedirs(os.path.join(self.tmp, "aidlc", "specs", "system", "adr"))
        self.sample()

    def sample(self):
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "product"), True)
        for rel, text in SAMPLE.items():
            self.put(rel, text)

    def write(self, rel, text):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def put(self, rel, text):
        self.write("aidlc/product/" + rel, text)

    def drop(self, *rels):
        for rel in rels:
            os.remove(os.path.join(self.tmp, "aidlc", "product", rel))

    def run_script(self, script, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")}
        p = subprocess.run([sys.executable, script, *args], cwd=self.tmp, capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def check(self, *args, today="2027-01-06"):
        return self.run_script(CHECK, *args, "--today", today)

    def broken(self, cases, level="FAIL"):
        """Each case is (file, old text, new text, words of the finding). The other files stay clean."""
        for rel, old, new, want in cases:
            with self.subTest(want=want):
                self.sample()
                self.assertIn(old, SAMPLE[rel], "the sample no longer holds this text")
                self.put(rel, SAMPLE[rel].replace(old, new, 1))
                code, out = self.check()
                self.assertNotIn("Traceback", out)
                self.assertRegex(out, rf"(?m)^{level}: .*{re.escape(want)}")
                self.assertEqual(code, 1 if level == "FAIL" else 0, out)

    def test_the_clean_round_passes_with_no_finding(self):
        code, out = self.check()
        self.assertEqual((code, "No findings." in out), (0, True), out)
        self.assertTrue(out.rstrip().endswith("Result: PASS (0 error(s), 0 warning(s))"), out)
        self.assertIn("| shop-checkout | done | done | done | done | done |", out)
        self.assertNotIn("| loyalty |", out)
        for step in ("prd", "assessment", "alignment", "capacity", "readiness"):
            self.assertEqual(self.check("--round", "2027-q2", "--step", step)[0], 0, step)
        code, out = self.run_script(PRODUCT)
        self.assertEqual(code, 0, out)

    def test_nothing_to_read_fails(self):
        self.assertEqual(self.check("--round", "nowhere")[0], 1)
        self.assertEqual(self.check("--item", "nowhere", "--step", "assessment")[0], 1)
        for rel in SAMPLE:
            self.sample()
            self.put(rel, "")
            code, out = self.check()
            self.assertEqual(code, 1, rel + out)
            self.assertNotIn("Traceback", out)
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "product"))
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("Result: FAIL", out)

    def test_one_step_of_one_item_needs_no_round(self):
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "product", "planning"))
        for step in ("prd", "assessment", "alignment"):
            self.assertEqual(self.check("--item", "shop-checkout", "--step", step)[0], 0, step)
        self.drop(T)
        code, out = self.check("--item", "shop-checkout", "--step", "assessment")
        self.assertEqual(code, 1, out)
        self.assertIn("shop-checkout/assessment.md does not exist", out)

    def test_a_step_asked_for_by_name_must_exist_and_an_early_round_passes(self):
        self.drop(T, B, C, V)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("| shop-checkout | done | not started | not started | not started | not started |", out)
        for step in ("assessment", "capacity"):
            self.assertEqual(self.check("--step", step)[0], 1, step)

    def test_a_missed_deadline_is_a_warning(self):
        self.drop(T, B, C, V)
        code, out = self.check(today="2027-01-13")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: 2027-q2: step 2 (assessment) was due 2027-01-12: shop-checkout is not started", out)
        self.assertNotIn("step 3", out.split("| shop-checkout")[0])
        self.assertNotIn("was due 2027-01-12", self.check(today="2027-01-12")[1])

    def test_round_rules(self):
        self.broken([
            (N, "| 2027-01-12 |", "| 12 January |", "step 2 has no deadline (YYYY-MM-DD)"),
            (N, "| 2027-01-12 |", "| 2027-01-05 |", "step 2 is due before step 1"),
            (N, "| capacity | Product Owner, delivery manager, architect |", "| capacity | |", "step 4 names nobody"),
            (N, "| capacity |", "| budget |", "step 4 document 'budget'"),
            (N, "| 5 | Internal review and planning readiness | readiness | Product Owner, delivery manager | 2027-01-22 |\n", "", "no step for readiness"),
            (N, "| gift-cards | Hoa | Minh | yes |", "| gift-cards | Hoa | | yes |", "gift-cards has no business owner"),
            (N, "| gift-cards | Hoa |", "| shop-checkout | Hoa |", "shop-checkout is listed twice"),
            (N, "| no: waits for the new contract |", "| no |", "loyalty is out of the round with no reason"),
            (N, "Status: Draft", "Status: Approved by the team", "Status: Draft"),
        ])

    def test_prd_rules_of_a_round(self):
        self.broken([
            (D, "## Business value\n", "## Money\n", "no `## ` section on 'business value'"),
            (D, "## Systems and integrations\n", "## Systems\n", "no `## ` section on 'systems and integrations'"),
            (D, "1. The buyer enters an email and pays (CAP-1).\n", "", "the section on 'proposed solution' is empty"),
            (D, "Wanted by June 2027, before the summer sale; nobody outside fixed the date.\n", "", "the section on 'timeline' is empty"),
        ])

    def test_assessment_rules(self):
        self.broken([
            (T, "| Key constraint | the payment API is free from March |\n", "", "the summary has no 'Key constraint'"),
            (T, "| Dependency | Payment API, ledger |", "| Dependency | |", "the summary has no 'Dependency'"),
            (T, "| Feasible with a change", "| Probably, with a change", "technical feasibility starts"),
            (T, "| Complexity | High |", "| Complexity | Scary |", "complexity 'Scary'"),
            (T, "| About 4 months |", "| A while |", "estimated development 'A while'"),
            (T, "| Expected go-live | Q2 2027 |", "| Expected go-live | Q2 |", "expected go-live 'Q2' names no year"),
            (T, "| Expected go-live | Q2 2027 |", "| Expected go-live | 2027-01 |", "goes live before it starts"),
            (T, "| 20 | yes |", "| 20 | no |", "0 options are recommended"),
            (T, "| Payment API | a guest token | Binh |", "| Payment API | a guest token | |", "'Payment API' has no owner"),
            (T, "| Binh | asked |", "| Binh | hopeful |", "'Payment API' state 'hopeful'"),
            (T, "| 6 | 8 | 12 |", "| 6 | 14 | 12 |", "'Checkout page' needs low, likely and high in that order"),
            (T, "| a guess: nobody has read the code |", "| |", "'Payment service' has no based on"),
            (T, "guest token (CAP-1)", "guest token (CAP-9)", "cites CAP-9"),
        ])

    def test_alignment_rules(self):
        self.broken([
            (B, "| CAP-1 | MVP | tests the cause |\n", "", "says nothing about CAP-1"),
            (B, "| CAP-1 | MVP |", "| CAP-1 | later |", "nothing is in the MVP"),
            (B, "| CAP-2 | later | rests on A-1 |", "| CAP-2 | later | |", "CAP-2 is left out with no reason"),
            (B, "| CAP-2 | later |", "| CAP-2 | perhaps |", "CAP-2 in 'perhaps'"),
            (B, "| guests pay by card | CAP-1 |", "| guests pay by card | |", "no quarter delivers CAP-1"),
            (B, "| Q2 2027 | guests", "| spring | guests", "quarter 'spring'"),
            (B, "| Which countries first (OQ-1) | Minh |", "| Which countries first (OQ-1) | |", "'Which countries first (OQ-1)' has no owner"),
            (B, "| A guest order is kept for 90 days | Minh |", "| A guest order is kept for 90 days | |", "'A guest order is kept for 90 days' has no decided by"),
        ])

    def test_an_item_already_aligned_says_where_and_skips_the_rest(self):
        short = "# Business alignment: shop checkout\nStatus: Approved by Minh on 2027-01-06\nAlready aligned: the PRD review of 2027-01-06\n"
        self.put(B, short)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: shop-checkout/alignment.md: skipped: already aligned", out)
        self.put(B, short.replace("Approved by Minh on 2027-01-06", "Draft"))
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("already aligned, but no business owner is named", out)

    def test_capacity_rules(self):
        self.broken([
            (C, "| 13 | 27 |", "| 13 | 30 |", "Web Q2 2027 has 27 available, not 30"),
            (C, "| 5 | 20 | 13 | 27 |", "| 5 | 20 | 0 | 40 |", "Web Q2 2027 keeps nothing for support"),
            (C, "| gift-cards | Web | Q2 2027 | 20 |", "| gift-cards | Web | Q2 2027 | 25 |", "Web Q2 2027 is over by 2"),
            (C, "| gift-cards | Web |", "| gift-cards | Mobile |", "no capacity row for Mobile Q2 2027"),
            (C, "| Binh |\n| gift", "| |\n| gift", "nobody from Payments confirmed"),
            (C, "| gift-cards | Web | Q2 2027 | 20 | An |\n", "", "gift-cards is in, with no demand"),
            (C, "| 2 | gift-cards | in | 2027-04 | 2027-06 | |\n", "", "gift-cards is not in the roadmap"),
            (C, "| gift-cards | in | 2027-04 |", "| gift-cards | in | 2027-07 |", "gift-cards goes live before it starts"),
            (C, "| gift-cards | in | 2027-04 |", "| gift-cards | in | 2027-03 |", "gift-cards starts before its assessment says it can (2027-04)"),
            (C, "| gift-cards | in |", "| gift-cards | later |", "gift-cards is 'later' with no reason"),
            (C, "| gift-cards | in |", "| gift-cards | perhaps |", "gift-cards decision 'perhaps'"),
            (C, "| Binh | agreed | 2027-03 |", "| Binh | agreed | 2027-08 |", "is ready after shop-checkout goes live"),
            (C, "| gift-cards | Q2 2027 | a card bought and spent |\n", "", "gift-cards is in, with no milestone"),
            (C, "Unit: person-weeks\n", "", "no `Unit:` line"),
        ])

    def test_capacity_warnings(self):
        self.broken([
            (C, "| Binh | agreed |", "| Binh | asked |", "'guest token in the payment API' is not agreed yet"),
            (C, "| shop-checkout | Payments | Q2 2027 | 10 |", "| shop-checkout | Payments | Q2 2027 | 2 |", "shop-checkout needs 14 here and 20 in its assessment"),
        ], "WARN")

    def test_an_item_left_for_later_needs_no_capacity(self):
        text = CAPACITY.replace("| gift-cards | in | 2027-04 | 2027-06 | |", "| gift-cards | later | | | the web team is full |")
        self.put(C, text.replace("| gift-cards | Web | Q2 2027 | 20 |", "| gift-cards | Web | Q2 2027 | 90 |"))
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_readiness_rules(self):
        self.broken([
            (V, "| gift-cards | ready | every step is done |\n", "", "gift-cards has no verdict"),
            (V, "| gift-cards | ready |", "| gift-cards | fine |", "gift-cards verdict 'fine'"),
            (V, "| Binh | 2027-03-01 |", "| | 2027-03-01 |", "the condition on shop-checkout has no owner"),
            (V, "| Binh | 2027-03-01 |", "| Binh | soon |", "the condition on shop-checkout has no due date"),
            (V, "| shop-checkout | the guest token works in the test environment | Binh | 2027-03-01 |\n", "", "shop-checkout is ready with conditions, and none is written"),
            (T.replace("shop-checkout", "gift-cards"), "Status: Approved by An on 2027-01-12", "Status: Draft", "gift-cards is called ready, but its assessment is draft"),
        ])

    def test_an_unfinished_step_holds_back_a_ready_with_conditions_only_with_a_condition(self):
        self.put(T, ASSESSMENT.replace("Status: Approved by An on 2027-01-12", "Status: Draft"))
        self.assertEqual(self.check()[0], 0)

    def test_the_status_shows_the_round_and_its_next_step(self):
        steps = lambda: re.findall(r"(?m)^- planning 2027-q2: .*Next: (.+)", self.run_script(STATUS)[1])
        self.assertEqual(steps(), [])                       # every step is done: a closed round is not news
        self.drop(V)
        self.assertEqual(steps(), ["/aidlc-planning-review 2027-q2"])
        self.put(C, CAPACITY.replace("Status: Approved by Lan on 2027-01-20", "Status: Draft"))
        self.assertEqual(steps(), ["planning/2027-q2/capacity.md, for review by Product Owner, delivery manager, architect"])
        self.drop(C)
        self.assertEqual(steps(), ["/aidlc-capacity 2027-q2"])
        self.drop(B)
        self.assertEqual(steps(), ["/aidlc-align shop-checkout"])
        self.drop(T)
        self.assertEqual(steps(), ["/aidlc-assess shop-checkout"])
        self.put(D, PRD.replace("Status: Approved by Lan on 2027-01-14\nReviewed with: Minh on 2027-01-06", "Status: Draft\nReviewed with: nobody yet"))
        self.assertEqual(steps(), ["shop-checkout/prd.md, for review by Product Owner, business owner"])
        self.drop(D)
        code, out = self.run_script(STATUS)
        self.assertEqual(code, 0, out)
        self.assertIn("planning 2027-q2: 2 item(s); step 1 of 5 (prd) 1 done, due 2027-01-07", out)
        self.assertEqual(steps(), ["/aidlc-prd shop-checkout"])

    def test_a_round_alone_shows_in_the_status(self):
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "product"))
        self.put(N, ROUND)
        code, out = self.run_script(STATUS)
        self.assertEqual(code, 0, out)
        self.assertIn("Next: /aidlc-prd shop-checkout", out)

    def test_the_templates_hold_every_section_and_column_the_checker_reads(self):
        """A document written from a template must be readable: the unfilled ones fail on their content, not on their shape."""
        for skill, name, rel in (("aidlc-planning-round", "round-template.md", N), ("aidlc-product-requirements", "prd-template.md", D),
                                 ("aidlc-technical-assessment", "assessment-template.md", T), ("aidlc-business-alignment", "alignment-template.md", B),
                                 ("aidlc-capacity-check", "capacity-template.md", C), ("aidlc-planning-round", "readiness-template.md", V)):
            with open(os.path.join(SKILLS, skill, "references", name), encoding="utf-8") as f:
                body = re.search(r"(?s)```markdown\n(.*?)\n```", f.read()).group(1)
            self.sample()
            self.put(rel, body)
            self.assertIn(f"{rel}: template text is still there", self.check()[1], name)
            self.put(rel, re.sub(r"<[^<>\n]+>", "something", body))
            out = self.check()[1]
            for wrong in ("no `## ` section", "can be read", "Traceback", "the summary has no", "no step for", "available, not"):
                self.assertNotIn(wrong, out, name)


if __name__ == "__main__":
    unittest.main()
