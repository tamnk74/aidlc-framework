#!/usr/bin/env python3
"""Tests for biz_mine.py and biz_check.py. Run: python3 test_business_knowledge.py

Uses the polyglot repository of the aidlc-repo-knowledge tests, adds business-shaped code (a refusal,
limits, a role check, a cron job, tests and a Gherkin scenario), then checks hub pages written the way
the skill tells the AI to write them. Standard library only.
"""
import os, shutil, subprocess, sys, tempfile, textwrap, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "aidlc-repo-knowledge", "tests")))
import biz_mine as M  # noqa: E402
from test_repo_knowledge import FILES, FAKE_SECRET, make_repo  # noqa: E402

EXTRA = {
    "api/orders.js": """\
        const express = require('express');
        const MAX_ITEMS_PER_ORDER = 20;
        const REFUND_WINDOW_DAYS = 30;
        function cancel(order, user) {
          if (order.status === 'SHIPPED') throw new Error('An order cannot be cancelled after it has shipped');
          if (user.role === 'admin') return force(order);
          if (!order.email) throw new Error("email can't be blank here");
        }
        cron.schedule('0 3 * * *', purgeAbandonedCarts);
        const schema = z.object({ qty: z.number().int().min(1).max(20) });
        """,
    "api/orders.test.js": "it('rejects an order with more than 20 items', () => {});\n",
    "e2e/checkout.feature": "Feature: Checkout\n  Scenario: A gold customer gets free shipping\n",
    "py/tests/test_refunds.py": "def test_refund_is_refused_after_thirty_days():\n    pass\n",
}

PAGE = """\
---
title: {title}
audience: [po, designer]
summary: s
owner: po
status: draft
---

# {title}

{body}
"""


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(textwrap.dedent(text))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "shop")
        os.makedirs(self.repo)
        make_repo(self.repo, dict(FILES, **EXTRA))
        self.hub = os.path.join(self.repo, "aidlc", "knowledge")

    def tearDown(self):
        shutil.rmtree(self.tmp)


class Mine(Base):
    def test_every_category_finds_its_evidence(self):
        got = M.mine(self.repo, self.hub, limit=0)
        texts = {c: " | ".join(i["text"] for i in v["items"]) for c, v in got.items()}
        self.assertIn("An order cannot be cancelled after it has shipped", texts["refusals"])
        self.assertIn("email can't be blank here", texts["refusals"])   # an apostrophe inside double quotes
        self.assertIn("MAX_ITEMS_PER_ORDER = 20", texts["constants"])
        self.assertIn("REFUND_WINDOW_DAYS = 30", texts["constants"])
        self.assertIn("user.role === 'admin'", texts["permissions"])
        self.assertIn("0 3 * * *", texts["schedules"])
        self.assertIn(".min(1).max(20)", texts["validations"])
        self.assertIn("rejects an order with more than 20 items", texts["behaviours"])
        self.assertIn("refund is refused after thirty days", texts["behaviours"])
        self.assertIn("Scenario: A gold customer gets free shipping", texts["behaviours"])
        self.assertIn("OrderStatus: PENDING → PAID → SHIPPED → CANCELLED", texts["lifecycles"])
        self.assertIn("amount > 0", texts["constraints"])
        self.assertIn("Order", texts["vocabulary"])

    def test_items_carry_a_line_that_holds_them(self):
        got = M.mine(self.repo, self.hub, limit=0)
        item = next(i for i in got["refusals"]["items"] if "cancelled" in i["text"])
        with open(os.path.join(self.repo, item["file"])) as f:
            self.assertIn("cannot be cancelled", f.read().splitlines()[item["line"] - 1])

    def test_no_secret_and_no_test_refusals(self):
        got = M.mine(self.repo, self.hub, limit=0)
        self.assertNotIn(FAKE_SECRET, str(got))
        self.assertFalse(any(i["file"].endswith(".test.js") for i in got["refusals"]["items"]))

    def test_database_comments_and_enums(self):
        sys.path.insert(0, os.path.join(SCRIPTS, "..", "..", "aidlc-repo-knowledge", "scripts"))
        import db_schema as D
        dump = os.path.join(self.tmp, "s.sql")
        write(self.tmp, "s.sql", "CREATE TABLE loyalty (id int PRIMARY KEY, points int);\n"
                                 "COMMENT ON COLUMN loyalty.points IS 'Points expire after a year';\n"
                                 "CREATE TYPE member_status AS ENUM ('active','lapsed');\n")
        D.write_snapshot(self.hub, "main", D.from_dump(dump), "dump")
        got = M.mine(self.repo, self.hub, limit=0)
        self.assertIn("loyalty.points: Points expire after a year", str(got["constraints"]))
        self.assertIn("member_status: active → lapsed", str(got["lifecycles"]))


class Check(Base):
    def run_check(self, *extra):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "biz_check.py"), "--repo", self.repo, "--hub", self.hub, *extra],
                              capture_output=True, text=True)

    def rules(self, rows):
        write(self.hub, "product/business-rules.md", PAGE.format(title="Business rules", body=
              "| ID | Rule | Why | Evidence | Confidence |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n"))

    def test_good_pages_pass_and_report_questions(self):
        self.rules(["| BR-01 | An order cannot be cancelled once it has shipped. | The parcel is already with the carrier. | `api/orders.js:5` | confirmed |",
                    "| BR-02 | An order holds at most 20 items. | unknown | `api/orders.js:2`, `api/orders.test.js:1` | inferred |"])
        write(self.hub, "product/glossary.md", PAGE.format(title="Glossary", body=
              "| Term | Meaning | In the system |\n|---|---|---|\n| Order | What a customer buys in one checkout. | `Order`, `orders` |\n"
              "| Invoice | The bill for an order. | `invoices`, `db/migrations/001_init.sql` |\n"))
        r = self.run_check()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("BR-02 (product/business-rules.md): why?", r.stdout)
        self.assertIn("| Business rules | 2 |", r.stdout)

    def test_evidence_must_resolve(self):
        self.rules(["| BR-01 | x | y | `api/orders.js:999` | confirmed |", "| BR-02 | x | y | `api/gone.js:1` | inferred |",
                    "| BR-03 | x | y | | inferred |"])
        r = self.run_check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("has 11 lines, not 999", r.stdout)
        self.assertIn("`api/gone.js` does not exist", r.stdout)
        self.assertIn("BR-03 has no evidence", r.stdout)

    def test_confidence_rules(self):
        self.rules(["| BR-01 | x | y | `README.md` | confirmed |", "| BR-02 | x | y | `README.md` | sure |",
                    "| BR-03 | x | y | | owner |"])
        r = self.run_check()
        self.assertIn("BR-01 is `confirmed` but cites no code line", r.stdout)
        self.assertIn("BR-02 confidence `sure`", r.stdout)
        self.assertNotIn("BR-03 has no evidence", r.stdout)

    def test_duplicate_ids_and_glossary_targets(self):
        self.rules(["| BR-01 | x | y | `api/orders.js:2` | inferred |"])
        write(self.hub, "product/more.md", PAGE.format(title="More", body="| ID | Rule | Why | Evidence | Confidence |\n|---|---|---|---|---|\n"
                                                        "| BR-01 | z | y | `api/orders.js:3` | inferred |\n\n"
                                                        "| Term | Meaning | In the system |\n|---|---|---|\n| Wishlist | x | `Wishlist` |\n"))
        r = self.run_check()
        self.assertIn("BR-01 is also defined in", r.stdout)
        self.assertIn("glossary term `Wishlist` points at `Wishlist`", r.stdout)

    def test_draft_cannot_claim_review_and_no_secrets(self):
        write(self.hub, "product/overview.md", PAGE.format(title="Overview", body="Shop. api_key = 'abcdefghijk'").replace("status: draft", "status: draft\nreviewed: 2026-12-22"))
        r = self.run_check()
        self.assertIn("only a person's review sets `reviewed`", r.stdout)
        self.assertIn("looks like a credential", r.stdout)

    def test_coverage_and_plain_language_warnings(self):
        write(self.hub, "product/overview.md", PAGE.format(title="Overview", body="Customers place an order; we call createOrder in order_service.\n"))
        r = self.run_check()
        self.assertEqual(r.returncode, 0)
        self.assertIn("code words in plain-language prose: createOrder, order_service", r.stdout)
        self.assertIn("lifecycle `OrderStatus` is not explained", r.stdout)
        self.assertEqual(self.run_check("--strict").returncode, 1)


class CheckFromRealPages(Base):
    """Cases found by running the check on a real project's hub."""

    def run_check(self, *extra):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "biz_check.py"), "--repo", self.repo, "--hub", self.hub, *extra],
                              capture_output=True, text=True)

    def test_an_address_is_not_a_file_reference(self):
        write(self.hub, "product/overview.md", PAGE.format(title="Overview", body="It listens on `127.0.0.1:8080`.\n"))
        self.assertNotIn("points nowhere", self.run_check().stdout)

    def test_outside_glossary_prose_is_not_checked_but_its_column_is(self):
        write(self.repo, "docs/glossary.md", "# Glossary\nEach feature's `inception/glossary.md` adds terms.\n\n"
                                             "| Term | Meaning | In the system |\n|---|---|---|\n| Wish | x | `Wishlist` |\n")
        r = self.run_check("--glossary", os.path.join(self.repo, "docs/glossary.md"))
        self.assertNotIn("inception/glossary.md", r.stdout)
        self.assertIn("glossary term `Wish` points at `Wishlist`", r.stdout)

    def test_a_lifecycle_is_explained_when_every_state_is_described(self):
        write(self.hub, "product/lifecycles.md", PAGE.format(title="Statuses", body=
              "```mermaid\nstateDiagram-v2\n```\n\n| Status | Meaning |\n|---|---|\n| PENDING | waiting |\n| PAID | paid |\n"
              "| SHIPPED | sent |\n| CANCELLED | stopped |\n"))
        r = self.run_check()
        self.assertNotIn("lifecycle `OrderStatus` is not explained", r.stdout)
        self.assertNotIn("stateDiagram", r.stdout)   # a diagram is not prose


if __name__ == "__main__":
    unittest.main(verbosity=1)
