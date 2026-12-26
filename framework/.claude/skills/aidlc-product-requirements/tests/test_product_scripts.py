#!/usr/bin/env python3
"""Tests for product_check.py, aidlc_product.py and the product lines of aidlc_status.py. Run: python3 test_product_scripts.py

One clean sample (research, PRD, epics, roadmap), then one broken variant for each rule: a check nobody has seen fail is
not a check. Each test runs the real script in a temporary project. Standard library only.
"""
import os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.normpath(os.path.join(HERE, "..", ".."))
CHECK = os.path.join(SKILLS, "aidlc-product-requirements", "scripts", "product_check.py")
STATUS = os.path.join(SKILLS, "aidlc-workflow-status", "scripts", "aidlc_status.py")
R, D, E, M = "shop-checkout/market-research.md", "shop-checkout/prd.md", "shop-checkout/epics.md", "roadmap.md"

RESEARCH = """\
# Market research: shop checkout
Status: Draft

**Decision this informs:** whether to rebuild checkout, by January

## Research questions
1. Why do buyers leave before paying?

## Sources
| ID | Source | Kind | Published | Read | Link |
|---|---|---|---|---|---|
| SRC-01 | Online shopping survey | official | 2026-03 | 2026-12-10 | https://stats.example.org/shopping |
| SRC-02 | Checkout study | research | 2025-11 | 2026-12-10 | https://study.example.org/checkout |
| SRC-03 | PayFast pricing | vendor | 2026-10 | 2026-12-10 | https://payfast.example.com/pricing |
| SRC-04 | Own analytics | internal | 2026-12 | 2026-12-11 | analytics, checkout funnel |

## Findings
| ID | Finding | Basis | Sources | Confidence | So what |
|---|---|---|---|---|---|
| MF-1 | One buyer in four leaves when an account is required | fact | SRC-01, SRC-02 | high | offer guest checkout |
| MF-2 | PayFast costs 29 EUR a month | claim | SRC-03 | medium | the price to stay under |
| MF-3 | Guest checkout matters more than price | inference | from MF-1 and MF-2 | low | build it first |

## Market size
| Figure | Value | How it is worked out | Based on |
|---|---|---|---|
| Reachable shops | 42,000 | 120,000 shops x 35% that sell online | SRC-01, A-1 |

## Competitors and alternatives
| Name | Used for | Good at | Weak at | Price | Based on |
|---|---|---|---|---|---|
| PayFast | hosted checkout | speed | no guest orders | 29 EUR | SRC-03 |
| Paying by phone | shops with no checkout | trust | slow | free | SRC-04 |

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-1 | 35% of shops sell online | the market is smaller | call twenty shops | Lan |

## What we did not find
- How often a declined card is retried

## Recommendation
Proposal: go. Buyers leave at the account step (MF-1). A price war would change it.
"""

PRD = """\
# PRD: shop checkout
Status: Approved by Lan on 2026-12-20
Owner: Lan

## Problem
Buyers leave at the account step (MF-1).

## Users
| Persona | Situation | What they need | Evidence |
|---|---|---|---|
| Buyer | on a phone, first visit | to pay quickly | MF-1 |
| Shop owner | checks orders at night | to see what failed | SRC-04 |

## Objectives
| ID | Outcome | Metric | Baseline | Target | By when |
|---|---|---|---|---|---|
| OBJ-1 | More buyers finish paying | paid / started | 31% (SRC-04) | 45% | 2027-06 |

## Capabilities
| ID | Capability | For | Serves | Priority | Evidence |
|---|---|---|---|---|---|
| CAP-1 | Pay without an account | Buyer | OBJ-1 | Must | MF-1 |
| CAP-2 | See why a payment failed | Buyer, Shop owner | OBJ-1 | Must | SRC-04, A-2 |
| CAP-3 | Pay in parts | Buyer | OBJ-1 | Could | A-2 |

## First release
CAP-1 alone. We learn whether the account step was the cause.

## Out of scope
- Loyalty points: later

## Constraints
- **Data:** card data stays with the payment provider

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-2 | Buyers try again when told why | CAP-2 is worth little | reword the message for a week | Lan |

## Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-1 | Which countries first? | Lan | CAP-1 |
"""

EPICS = """\
# Epics: shop checkout
Status: Draft
From: prd.md

## EP-1: Pay without an account
**Outcome:** a first-time buyer pays
with only an email
**Serves:** CAP-1 | **Priority:** Must
**Depends on:** none
**Done when:** a new buyer pays for one item on a phone
**Not in this epic:** saved cards
**Feature:** not started

| ID | Story | Priority | Size | Serves | Shown by |
|---|---|---|---|---|---|
| EP-1.1 | As a buyer, I want to pay with my email so that I can order quickly | Must | S | CAP-1 | a paid order with no account |
| EP-1.2 | As a buyer, I want a receipt by email so that I can prove I paid | Should | S | CAP-1 | the receipt arrives |

## EP-2: See why a payment failed
**Outcome:** a buyer whose card is refused knows what to do
**Serves:** CAP-2..CAP-3 | **Priority:** Should
**Depends on:** EP-1 (needs an order to exist)
**Done when:** a refused card shows its reason
**Feature:** not started

| ID | Story | Priority | Size | Serves | Shown by |
|---|---|---|---|---|---|
| EP-2.1 | As a buyer, I want to see why my card was refused so that I can retry | Must | M | CAP-2, CAP-3 | the reason is shown and the basket kept |
| EP-2.2 | Người mua muốn thử thẻ khác để hoàn tất đơn hàng | Should | S | CAP-2 | a second card pays the same basket |

## Order
1. EP-1: it tests the cause
2. EP-2: it needs orders

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-3 | One currency is enough | EP-1 grows | ask the ten largest shops | Lan |
"""

ROADMAP = """\
# Roadmap
Status: Draft
Reach: orders per quarter
Effort: bolts

| Rank | Item | Reach | Impact | Confidence | Effort | Score | Horizon | Evidence | Why this place |
|---|---|---|---|---|---|---|---|---|---|
| 1 | shop-checkout/EP-1 | 4,000 | 2 | 80% | 4 | 1600 | now | MF-1 | |
| 2 | backlog: Faster search | 600 | 1 | 80% | 1 | 480 | next | 001/FB-002 | two days, frees support |
| 3 | shop-checkout/EP-2 | 900 | 2 | 50% | 1 | 900 | next | | |
"""

BACKLOG = "# Improvement Backlog\n\n| Rank | Item | Evidence |\n|---|---|---|\n| 1 | Faster search | FB-002 |\n"
STORIES = "".join(ln + "\n" for ln in EPICS.splitlines() if ln.startswith("| EP-1."))
SAMPLE = {R: RESEARCH, D: PRD, E: EPICS, M: ROADMAP}


class Product(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="aidlc-product-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.put("aidlc/config.toml", '[project]\nname = "Shop"\n')
        self.put("docs/aidlc/improvement-backlog.md", BACKLOG)
        os.makedirs(os.path.join(self.tmp, "aidlc", "specs", "system", "adr"))
        self.sample()

    def sample(self):
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "specs", "001-guest"), True)
        for rel, text in SAMPLE.items():
            self.put("aidlc/product/" + rel, text)

    def put(self, rel, text):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def drop(self, rel):
        os.remove(os.path.join(self.tmp, "aidlc", "product", rel))

    def run_script(self, script, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")}
        p = subprocess.run([sys.executable, script, *args], cwd=self.tmp, capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def check(self, *args):
        return self.run_script(CHECK, *args)

    def broken(self, cases, level="FAIL"):
        """Each case is (file, old text, new text, words of the finding). The other files stay clean."""
        for rel, old, new, want in cases:
            with self.subTest(want=want):
                self.sample()
                self.assertIn(old, SAMPLE[rel], "the sample no longer holds this text")
                self.put("aidlc/product/" + rel, SAMPLE[rel].replace(old, new, 1))
                code, out = self.check()
                self.assertNotIn("Traceback", out)
                self.assertRegex(out, rf"(?m)^{level}: .*{re.escape(want)}")
                self.assertEqual(code, 1 if level == "FAIL" else 0, out)

    def test_the_clean_sample_passes_with_no_finding(self):
        code, out = self.check()
        self.assertEqual((code, "No findings." in out), (0, True), out)
        self.assertTrue(out.rstrip().endswith("Result: PASS (0 error(s), 0 warning(s))"), out)
        for only in ("research", "prd", "epics"):
            self.assertEqual(self.check("--root", "shop-checkout", "--only", only)[0], 0)
        self.assertEqual(self.check("--root", "aidlc/product/shop-checkout")[0], 0)

    def test_nothing_to_read_fails(self):
        self.assertEqual(self.check("--root", "nowhere")[0], 1)
        shutil.rmtree(os.path.join(self.tmp, "aidlc", "product"))
        for args in ((), ("--only", "roadmap"), ("--only", "prd")):
            code, out = self.check(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("Result: FAIL", out)
        for rel in SAMPLE:
            self.sample()
            self.put("aidlc/product/" + rel, "")
            self.assertEqual(self.check()[0], 1, rel)

    def test_a_document_asked_for_by_name_must_exist(self):
        self.drop(E)
        code, out = self.check("--root", "shop-checkout", "--only", "epics")
        self.assertEqual(code, 1)
        self.assertIn("shop-checkout/epics.md does not exist", out)

    def test_what_every_document_must_have(self):
        self.broken([
            (D, "Status: Approved by Lan on 2026-12-20", "Status: Approved", "Status: Draft"),
            (D, "Approved by Lan on", "Approved by Claude on", "Status: Draft"),
            (D, "Approved by Lan on", "Approved by Product Owner on", "Status: Draft"),
            (D, "## Out of scope\n- Loyalty points: later\n", "", "no `## ` section on 'out of scope'"),
            (D, "- Loyalty points: later\n", "", "the section on 'out of scope' is empty"),
            (D, "- Loyalty points: later", "- <thing>: <why, and whether later or never>", "template text is still there"),
            (D, "| MF-1 |\n| CAP-2", "| MF-9 |\n| CAP-2", "cites MF-9"),
            (E, "EP-1 (needs an order", "EP-7 (needs an order", "cites EP-7"),
            (D, "| A-2 | Buyers", "| A-1 | Buyers", "A-1 is defined in market-research.md and prd.md"),
            (D, "| reword the message for a week | Lan |", "| reword the message for a week | - |", "A-2 has no owner"),
            (D, "| Which countries first? | Lan |", "| Which countries first? | |", "OQ-1 has no owner"),
        ])

    def test_research_rules(self):
        self.broken([
            (R, "https://stats.example.org/shopping", "-", "SRC-01 has no link"),
            (R, "https://stats.example.org/shopping", "somewhere", "SRC-01 needs the address"),
            (R, "| 2026-03 | 2026-12-10 |", "| 2026-03 | December |", "SRC-01 has no date read"),
            (R, "| official |", "| website |", "kind 'website'"),
            (R, "| fact | SRC-01, SRC-02 | high |", "| fact | | medium |", "MF-1 cites no source"),
            (R, "| fact | SRC-01, SRC-02 | high |", "| fact | SRC-03 | medium |", "rests only on what a company says"),
            (R, "| fact | SRC-01, SRC-02 | high |", "| fact | SRC-01 | high |", "called high confidence"),
            (R, "| claim | SRC-03 | medium |", "| rumour | SRC-03 | medium |", "basis 'rumour'"),
            (R, "| 120,000 shops x 35% that sell online |", "| |", "market figure 'Reachable shops'"),
            (R, "| slow | free | SRC-04 |", "| slow | free | |", "'Paying by phone' is described with no source"),
            (R, "Proposal: go. Buyers leave at the account step (MF-1).", "Proposal: undecided, it could go either way (MF-1).", "the recommendation starts"),
            (R, "| call twenty shops |", "| - |", "A-1 has no cheapest test"),
        ])

    def test_research_warnings(self):
        self.broken([
            (R, "| 2025-11 | 2026-12-10 |", "| 2022 | 2026-12-10 |", "SRC-02 was over two years old"),
            (R, "| 2025-11 | 2026-12-10 |", "| | 2026-12-10 |", "SRC-02 has no publication date"),
            (R, "| 42,000 |", "| 90,000 |", "says 90,000, but its working comes to 42,000"),
        ], "WARN")

    def test_prd_rules(self):
        self.broken([
            (D, "| 45% | 2027-06 |", "| a lot more | 2027-06 |", "has no number"),
            (D, "| 45% | 2027-06 |", "| 45% | |", "OBJ-1 has no by when"),
            (D, "| 45% | 2027-06 |", "| 45% | soon |", "by when 'soon' is not a date"),
            (D, "| Must | MF-1 |", "| Must | trust me |", "evidence 'trust me' cites nothing"),
            (D, "| paid / started |", "| |", "OBJ-1 has no metric"),
            (D, "| Pay in parts | Buyer | OBJ-1 |", "| Pay in parts | Buyer | |", "CAP-3 serves no objective"),
            (D, "| Could | A-2 |", "| Could | |", "CAP-3 has no evidence"),
            (D, "| Could | A-2 |", "| Someday | A-2 |", "CAP-3 priority 'Someday'"),
            (D, "| 2027-06 |\n", "| 2027-06 |\n| OBJ-2 | Fewer calls | calls a week | 40 | 10 | 2027-06 |\n", "no capability serves OBJ-2"),
            (D, "CAP-1 alone. We learn", "The basics. We learn", "the first release names no capability"),
        ])

    def test_prd_warnings(self):
        self.broken([
            (D, "31% (SRC-04)", "unknown, measure first", "no measured baseline"),
            (D, "| Must | SRC-04, A-2 |", "| Must | A-2 |", "CAP-2 is a Must that rests only on an assumption"),
            (D, "| Pay in parts | Buyer |", "| Pay in parts | Accountant |", "'Accountant', who is not in the Users table"),
        ], "WARN")

    def test_epic_rules(self):
        self.broken([
            (E, "**Serves:** CAP-1 | ", "**Serves:** CAP-2 | ", "no epic serves CAP-1 (must)"),
            (E, "**Serves:** CAP-1 | ", "", "EP-1 serves no capability"),
            (E, "**Done when:** a refused card shows its reason\n", "", "EP-2 has no **Done when:**"),
            (E, "**Depends on:** none", "**Depends on:** EP-2", "depends on itself through"),
            (E, "From: prd.md\n", "", "no `From:` line"),
            (E, "2. EP-2: it needs orders\n", "", "EP-2 not in the numbered list"),
            (E, "1. EP-1: it tests the cause\n2. EP-2: it needs orders", "1. EP-2: first\n2. EP-1: then", "EP-2 comes before EP-1 in the order"),
            (E, "| ask the ten largest shops | Lan |", "| ask the ten largest shops | |", "A-3 has no owner"),
            (E, "**Feature:** not started", "**Feature:** 009-gone", "009-gone, which has no folder"),
            (E, "## EP-2: See", "## EP-1: See", "EP-1 is defined twice"),
            (E, "| EP-2.1 |", "| EP-1.4 |", "EP-1.4 is listed under EP-2"),
            (E, STORIES, "", "EP-1 has no story"),
            (E, "| Must | S | CAP-1 |", "| Must | XL | CAP-1 |", "size 'XL'"),
            (E, "| a paid order with no account |", "| |", "EP-1.1 has no shown by"),
        ])

    def test_epic_warnings(self):
        one = STORIES.splitlines()[1] + "\n"
        story = "| EP-1.{} | As a buyer, I want more so that I am happy | Could | S | CAP-1 | it shows |\n"
        self.broken([
            (E, "| Must | S | CAP-1 |", "| Must | L | CAP-1 |", "EP-1.1 is L"),
            (E, "## EP-1: Pay without an account", "## EP-1: Checkout database", "names a layer"),
            (E, "\n## EP-2: See", "".join(story.format(n) for n in range(3, 10)) + "\n## EP-2: See", "EP-1 has 9 stories"),
            (E, one, "", "EP-1 has one story"),
            (E, "As a buyer, I want a receipt by email so that I can prove I paid", "Build the receipts database", "EP-1.2 does not say who wants it and why"),
            (E, "| Must | M | CAP-2, CAP-3 |", "| Must | M | CAP-2 |", "EP-2 serves CAP-3, but none of its stories does"),
        ], "WARN")

    def test_epics_without_a_prd_say_that_coverage_was_not_checked(self):
        for rel in (R, D, M):
            self.drop(rel)
        alone = re.sub(r"\*\*Serves:\*\* \S+ \| |CAP-\d(, )?", "", EPICS)
        self.put("aidlc/product/" + E, alone.replace("From: prd.md", "From: buyers must be able to pay without an account"))
        code, out = self.check("--root", "shop-checkout")
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: shop-checkout/epics.md: skipped: there is no PRD", out)
        self.assertTrue(out.rstrip().endswith("Result: PASS (0 error(s), 0 warning(s))"), out)
        self.put("aidlc/product/" + E, alone)
        code, out = self.check("--root", "shop-checkout")
        self.assertEqual(code, 1, out)
        self.assertIn("comes from prd.md, but no capability", out)

    def feature(self, epics=EPICS, intent="From: shop-checkout/EP-1\n", traces="FR-001, shop-checkout/EP-1.1, shop-checkout/EP-1.2", gate=""):
        self.put("aidlc/product/" + E, epics)
        self.put("aidlc/specs/001-guest/inception/intent.md", "# Intent: guest\nStatus: Draft\n" + intent)
        self.put("aidlc/specs/001-guest/inception/user-stories.md", "# User stories\n\n## US-001: Pay\n**As a** buyer, **I want** to pay **so that** I get it.\n"
                 f"**Priority:** Must | **Size:** S | **Traces to:** {traces}\n\n**Acceptance criteria**\n1. Given a basket, when I pay, then I see the order.\n")
        self.put("aidlc/specs/001-guest/gates.md", "# Gate log\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n" + gate)

    def test_an_epic_and_its_feature_still_name_each_other(self):
        started = EPICS.replace("**Feature:** not started", "**Feature:** 001-guest", 1)
        both = EPICS.replace("**Feature:** not started", "**Feature:** 001-guest")
        bare = "FR-001, EP-1.1, EP-1.2"
        for case, want, code in (
                (dict(epics=started), "No findings.", 0),
                (dict(epics=started, traces=bare), "No findings.", 0),
                (dict(epics=started, traces="FR-001, shop-checkout/EP-1.1"), "WARN: shop-checkout/epics.md: the feature 001-guest never cites EP-1.2", 0),
                (dict(epics=started, traces="shop-checkout/EP-1.1, shop-checkout/EP-1.9, shop-checkout/EP-1.2"), "FAIL: shop-checkout/epics.md: the feature 001-guest cites EP-1.9", 1),
                (dict(epics=started, traces=bare + ", EP-7.1"), "the feature 001-guest cites EP-7.1", 1),
                (dict(epics=EPICS), "FAIL: shop-checkout/epics.md: the feature 001-guest was started from EP-1, but its **Feature:** field does not say so", 1),
                (dict(epics=EPICS, intent="From: Lan\n", traces="FR-001, other/EP-1.9"), "No findings.", 0),
                (dict(epics=both, traces=bare + ", EP-2.1, EP-2.2"), "WARN: shop-checkout/epics.md: EP-1, EP-2 point at one feature", 0)):
            with self.subTest(want=want, case=sorted(case)):
                self.feature(**case)
                got, out = self.check()
                self.assertIn(want, out)
                self.assertEqual(got, code, out)

    def test_roadmap_rules(self):
        self.broken([
            (M, "| 4 | 1600 |", "| 4 | |", "the score is 1600"),
            (M, "| 4 | 1600 |", "| 4 | 2000 |", "the score is 1600"),
            (M, "| 900 | 2 | 50% | 1 | 900 |", "| 3 | 2 | 50% | 2 | 1.1 |", "the score is 1.5"),
            (M, "Reach: orders per quarter\n", "", "no `Reach:` line"),
            (M, "| now | MF-1 |", "| now | MF-1, CAP-77 |", "evidence shop-checkout/CAP-77 is not defined"),
            (M, "two days, frees support", "", "is placed above shop-checkout/EP-2"),
            (M, "| 80% | 4 |", "| 90% | 4 |", "confidence '90%'"),
            (M, "| 80% | 1 | 480 | next | 001/FB-002 |", "| 80% | 1 | 480 | next | |", "confidence 80% with no evidence"),
            (M, "| 2 | 80% | 4 |", "| 7 | 80% | 4 |", "impact '7'"),
            (M, "| 80% | 4 |", "| 80% | 0 |", "effort more than 0"),
            (M, "backlog: Faster search", "backlog: Slower search", "is not a row of"),
            (M, "shop-checkout/EP-2", "shop-checkout/EP-8", "is neither"),
            (M, "| 1600 | now |", "| 1600 | later |", "shop-checkout/EP-2 comes before shop-checkout/EP-1"),
            (M, "| 1600 | now |", "| 1600 | 2027-Q1 |", "horizon '2027-q1'"),
            (M, "| 3 | shop", "| 2 | shop", "ranks run 1, 2, 3"),
        ])

    def test_an_epic_missing_from_the_roadmap_is_a_warning(self):
        self.broken([(M, "| 3 | shop-checkout/EP-2 | 900 | 2 | 50% | 1 | 900 | next | | |\n", "", "shop-checkout/EP-2 is not on the roadmap")], "WARN")

    def test_the_status_shows_the_product_level_and_the_next_step(self):
        steps = lambda: re.findall(r"Next: (.+)", self.run_script(STATUS)[1])
        agreed = EPICS.replace("Status: Draft", "Status: Approved by Lan on 2026-12-21")
        started = agreed.replace("**Feature:** not started", "**Feature:** 001-guest", 1)
        self.assertEqual(steps(), ["the Product Owner reviews shop-checkout/epics.md"])
        self.put("aidlc/product/" + E, agreed)
        self.assertEqual(steps(), ["/aidlc-new shop-checkout/EP-1"])
        self.drop(M)                                    # no roadmap: the order in epics.md decides, not the numbering
        self.put("aidlc/product/" + E, agreed.replace("1. EP-1: it tests the cause\n2. EP-2: it needs orders", "1. EP-2: first\n2. EP-1: then"))
        self.assertEqual(steps(), ["/aidlc-new shop-checkout/EP-2"])
        self.feature(epics=started)
        code, out = self.run_script(STATUS)
        self.assertEqual(code, 0, out)
        self.assertIn("2 epic(s), 1 started (EP-1 in 001-guest). Next: G1 of 001-guest (EP-1), before another epic starts", out)
        self.feature(epics=started, gate="| G1 | 2026-12-22 | approved | Lan (PO) | all | brief | |\n")
        self.assertEqual(steps(), ["/aidlc-new shop-checkout/EP-2"])
        self.drop(E)
        self.assertEqual(steps(), ["/aidlc-epics shop-checkout"])
        self.put("aidlc/product/" + D, PRD.replace("Status: Approved by Lan on 2026-12-20", "Status: Draft"))
        self.assertEqual(steps(), ["the Product Owner reviews shop-checkout/market-research.md"])
        self.put("aidlc/product/" + R, RESEARCH.replace("Status: Draft", "Status: Approved by Lan on 2026-12-19"))
        self.assertEqual(steps(), ["the Product Owner reviews shop-checkout/prd.md"])
        self.drop(D)
        self.assertEqual(steps(), ["/aidlc-prd shop-checkout, if the research says go"])

    def test_the_folder_can_be_moved_in_the_config(self):
        os.rename(os.path.join(self.tmp, "aidlc", "product"), os.path.join(self.tmp, "discovery"))
        self.assertEqual(self.check()[0], 1)
        self.put("aidlc/config.toml", '[project]\nname = "Shop"\n[product]\ndir = "discovery"\n')
        self.assertEqual(self.check()[0], 0)

    def test_the_templates_hold_every_section_and_column_the_checker_reads(self):
        """A document written from a template must be readable: the unfilled ones fail on their content, not on their shape."""
        for skill, name, rel in (("aidlc-market-research", "market-research-template.md", R),
                                 ("aidlc-product-requirements", "prd-template.md", D),
                                 ("aidlc-epic-breakdown", "epics-template.md", E), ("aidlc-roadmap-priorities", "roadmap-template.md", M)):
            with open(os.path.join(SKILLS, skill, "references", name), encoding="utf-8") as f:
                body = re.search(r"(?s)```markdown\n(.*?)\n```", f.read()).group(1)
            self.sample()
            self.put("aidlc/product/" + rel, body)
            out = self.check()[1]
            for wrong in ("no `## ` section", "can be read", "no competitor", "Traceback", "the score is"):
                self.assertNotIn(wrong, out, name)


if __name__ == "__main__":
    unittest.main()
