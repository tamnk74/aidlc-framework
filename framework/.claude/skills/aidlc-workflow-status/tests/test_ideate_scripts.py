#!/usr/bin/env python3
"""Tests for the Phase 2 (Ideate) checkers. Run: python3 test_ideate_scripts.py

Reuses the demo feature of test_aidlc_scripts.py (one story with two criteria, one NFR, one unit, test
cases, a threat model) and adds a tiny Kestrel-shaped repository around it: a routes.ts, an errors.ts,
a tokens.css and the risk-tier table. Each test runs the real script, the way a person would.
Standard library only, except route_contract_check.py, which needs PyYAML like openapi_check.py.
"""
import os, sys, textwrap, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_aidlc_scripts import Fixture  # noqa: E402

REPO = {
    "src/server/http/routes.ts": """\
        export const routes = [
          { method: 'GET', path: '/api/orders', handler: () => list() },
          {
            method: 'POST', path: '/api/ctx/:context/orders/:name/cancel', handler: (ctx) => cancel(ctx),
          },
        ];
        """,
    "src/server/errors.ts": """\
        export class AppError extends Error {}
        throw new AppError('INVALID_INPUT', 400, 'bad');
        throw new AppError('NOT_FOUND', 404, 'gone');
        """,
    "src/server/kube/actions.ts": """\
        throw new AppError('WRITES_DISABLED', 403, 'off');
        throw new AppError('PRODUCTION_READ_ONLY', 403, 'prod');
        throw new AppError('CONFIRMATION_MISMATCH', 400, 'type it');
        """,
    "src/server/orders/cancel.ts": "export function cancel() {}\n",
    "src/web/OrdersView.tsx": "export function OrdersView() { return null; }\n",
    "src/web/tokens.css": """\
        :root {
          --text: #1c2026;
          --surface: #ffffff;
          --focus: #2f6fdb;
          --space-2: 8px;
        }
        .btn { padding: var(--space-2); }
        """,
    "docs/aidlc/risk-tiers.md": """\
        | Path glob | Tier | Why |
        |-----------|------|-----|
        | `*.md` | 1 | docs |
        | `src/server/kube/actions.ts` | 3 | write guards |
        """,
    "aidlc/specs/system/adr/0010-cancel-through-the-existing-route.md":
        "# ADR-0010: Cancel through the existing route\n\nStatus: accepted (2026-01-03, Minh)\n",
}

NOTE = """\
    # Design note: 001-demo
    Status: Draft

    ## Decisions

    | ID | Decision | Drives | Tier 3 | ADR needed | Status | Choice | ADR |
    |---|---|---|---|---|---|---|---|
    | D-1 | Where a cancel is handled | FR-001, NFR-001 | yes | yes | chosen | B | ADR-0010 |

    ## D-1: Where a cancel is handled

    ### Options

    | Option | Approach | Pros | Cons | Failure modes | Complexity | Verdict |
    |---|---|---|---|---|---|---|
    | A | A new cancel service | isolated | a second process | drifts from orders | High | rejected: more moving parts than FR-001 needs |
    | B | The existing cancel route | one place | route grows | owner check forgotten | Low | recommended |

    ### Against the favourite

    aidlc-design-critic-agent, 2026-01-02: verdict `holds`; the owner check (NFR-001) must stay in the route.

    ### Choice

    Chosen by: Minh on 2026-01-03. Option B. Reason: one place to guard.
    """

DIAGRAMS = """\
    # Diagrams

    ## sequence: cancel an order

    ```mermaid
    sequenceDiagram
      participant UI as src/web/OrdersView.tsx
      participant R as routes.ts
      UI->>R: POST /api/ctx/{context}/orders/{name}/cancel
      %% D-1
      R->>R: owner check (new)
    ```
    """

CONTRACT = """\
    openapi: 3.0.3
    info: {title: Orders, version: 1.0.0}
    paths:
      /api/ctx/{context}/orders/{name}/cancel:
        post:
          operationId: cancelOrder
          summary: Cancel an order
          x-story: US-001
          x-kestrel-kind: change
          x-kestrel-change: changed
          x-kestrel-zod: cancelBody
          x-kestrel-response: Order
          x-kestrel-guard: guardWrite
          x-kestrel-production: refused
          x-kestrel-errors: [WRITES_DISABLED, PRODUCTION_READ_ONLY, CONFIRMATION_MISMATCH, NOT_FOUND]
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  type: object
                  required: [confirm]
                  properties: {confirm: {type: string}}
                example: {confirm: demo-order}
          responses:
            '200':
              description: Cancelled
              content:
                application/json:
                  example: {name: demo-order, status: Cancelled}
            '404': {description: Not found}
    """

VARIANT = """\
    <!doctype html>
    <html lang="en"><head><style>
    {tokens}
    .row {{ color: var(--text); background: var(--surface); }}
    button:focus-visible {{ outline: 2px solid var(--focus); }}
    </style></head>
    <body>
      <label for="q">Filter</label><input id="q">
      <button>Cancel order</button>
      <p>Empty: no orders yet.</p><p role="status">Error: the cluster cannot be reached.</p>
    </body></html>
    """

README = """\
    # P-01: Where the cancel action lives
    Status: throwaway

    **Question:** Can a user cancel an order in under 10 seconds?

    ## Keyboard and screen-reader pass (a person fills this in)

    | Variant | Keyboard only | Screen reader | By, date |
    |---|---|---|---|
    | A | ok | ok | Lan, 2026-01-04 |
    | B | ok | ok | Lan, 2026-01-04 |
    """

SPEC = """\
    # Spec: UOW-1 Cancel end to end
    Status: Draft

    ## Goal

    A customer can cancel a recent order. Stories: US-001.

    ## Context

    | Read | Why |
    |---|---|
    | `src/server/orders/cancel.ts` | the cancel today |

    ## Files

    | File | Action | What changes |
    |---|---|---|
    | `src/server/orders/cancel.ts` | change | owner check (D-1) |
    | `src/server/orders/owner.ts` | create | the owner check |
    | `src/server/orders/owner.test.ts` | create | US-001.2 |

    ## Interfaces

    - `cancelOrder` (contract `construction/UOW-1/openapi.yaml`): POST cancel -> Order

    ## Acceptance criteria

    | ID | Criterion | Test cases | Level |
    |---|---|---|---|
    | US-001.1 | cancel in time | TC-001, TC-002 | unit |
    | US-001.2 | foreign order is 404 | TC-003 | unit |

    ## Safety rules

    - The cancel goes through `guardWrite` with the typed name.

    ## Out of scope

    - Refunds.

    ## Done when

    - `./init.sh` passes.

    ## Open questions

    None.
    """


class Ideate(Fixture):
    def setUp(self):
        super().setUp()
        for rel, body in REPO.items():
            self.write(rel, textwrap.dedent(body))
        self.tokens = textwrap.dedent(REPO["src/web/tokens.css"]).strip()

    def feature(self, rel, body):
        self.write(f"aidlc/specs/001-demo/{rel}", textwrap.dedent(body))

    # ---- design decisions
    def decisions(self):
        return self.run_script("aidlc-design-decisions", "decisions_check.py", "--root", "001")

    def test_a_chosen_decision_with_options_critic_and_adr_passes(self):
        self.feature("construction/design-note.md", NOTE)
        code, out = self.decisions()
        self.assertEqual(code, 0, out)
        self.assertIn("1 decisions: 0 open, 0 proposed, 1 chosen, 0 deferred", out)

    def test_a_choice_nobody_made_and_a_lone_option_fail(self):
        note = textwrap.dedent(NOTE).replace("Chosen by: Minh on 2026-01-03.", "We picked it.")
        note = note.replace("rejected: more moving parts than FR-001 needs", "rejected")
        note = note.replace("FR-001, NFR-001", "FR-009").replace("ADR-0010", "ADR-0099")
        self.feature("construction/design-note.md", note)
        code, out = self.decisions()
        self.assertEqual(code, 1, out)
        self.assertIn("D-1: Drives cites FR-009, which is not in the brief", out)
        self.assertIn("D-1: option A is rejected without a reason", out)
        self.assertIn("D-1: chosen, but no `Chosen by: <name> on <date>` line", out)
        self.assertIn("D-1: ADR-0099 has no file", out)

    def test_tier_3_without_a_threat_model_fails_and_open_decisions_warn(self):
        os.remove(os.path.join(self.F, "construction", "threat-model.md"))
        note = textwrap.dedent(NOTE).replace("| chosen | B |", "| proposed | B |")
        note = note.replace("| D-1 | Where", "| D-2 | Undo window | FR-001 | no | no | open | - | - |\n| D-1 | Where")
        self.feature("construction/design-note.md", note)
        code, out = self.decisions()
        self.assertEqual(code, 1, out)
        self.assertIn("D-1: Tier 3 decision but no construction/threat-model.md", out)
        self.assertIn("WARN: D-2: still open", out)

    # ---- diagrams
    def diagrams(self):
        return self.run_script("aidlc-diagrams", "diagram_check.py", os.path.join(self.F, "construction", "diagrams.md"))

    def test_a_diagram_of_real_files_and_routes_passes(self):
        self.feature("construction/design-note.md", NOTE)
        self.feature("construction/diagrams.md", DIAGRAMS)
        code, out = self.diagrams()
        self.assertEqual(code, 0, out)

    def test_invented_routes_files_and_ids_fail(self):
        self.feature("construction/design-note.md", NOTE)
        bad = textwrap.dedent(DIAGRAMS).replace("POST /api/ctx/{context}/orders/{name}/cancel", "POST /api/refunds") \
            .replace("src/web/OrdersView.tsx", "src/web/RefundsView.tsx").replace("%% D-1", "%% D-7")
        self.feature("construction/diagrams.md", bad.replace("sequenceDiagram", "sequence"))
        code, out = self.diagrams()
        self.assertEqual(code, 1, out)
        self.assertIn("is not a Mermaid diagram type", out)
        self.assertIn("route /api/refunds is not in routes.ts", out)
        self.assertIn("src/web/RefundsView.tsx does not exist", out)
        self.assertIn("D-7 is not in this feature's brief or design note", out)

    # ---- Kestrel route contract
    def contract(self, body):
        self.feature("construction/UOW-1/openapi.yaml", body)
        return self.run_script("kestrel-route-contract", "route_contract_check.py",
                               os.path.join(self.F, "construction", "UOW-1", "openapi.yaml"))

    def test_a_guarded_change_with_confirm_and_examples_passes(self):
        code, out = self.contract(CONTRACT)
        self.assertEqual(code, 0, out)

    def test_an_unguarded_change_without_confirm_fails(self):
        bad = textwrap.dedent(CONTRACT).replace("x-kestrel-guard: guardWrite", "x-kestrel-guard: none") \
            .replace("required: [confirm]", "required: []").replace("NOT_FOUND]", "ORDER_GONE]")
        code, out = self.contract(bad)
        self.assertEqual(code, 1, out)
        self.assertIn("a change runs through guardWrite, guardDelete or guardCloudWrite", out)
        self.assertIn("a change needs a required `confirm`", out)
        self.assertIn("error code ORDER_GONE is not in src/server", out)

    def test_a_third_google_write_and_a_wrong_new_mark_fail(self):
        bad = textwrap.dedent(CONTRACT).replace("x-kestrel-change: changed", "x-kestrel-change: new") \
            .replace("x-kestrel-guard: guardWrite", "x-kestrel-guard: guardCloudWrite\n      x-kestrel-google: 'write: delete-bucket'")
        code, out = self.contract(bad)
        self.assertEqual(code, 1, out)
        self.assertIn("marked new, but routes.ts already has it", out)
        self.assertIn("a new one needs the person's explicit decision", out)

    # ---- prototype
    def prototype(self, variants, readme=README):
        folder = "design/prototypes/P-01-cancel"
        self.feature(f"{folder}/README.md", readme)
        for name, body in variants.items():
            self.write(f"aidlc/specs/001-demo/{folder}/{name}", body)
        return self.run_script("aidlc-prototype", "prototype_check.py", folder, "--root", "001")

    def test_two_token_only_accessible_variants_pass(self):
        page = textwrap.dedent(VARIANT).format(tokens=self.tokens)
        code, out = self.prototype({"variant-a.html": page, "variant-b.html": page})
        self.assertEqual(code, 0, out)

    def test_invented_colours_missing_alt_and_one_variant_fail(self):
        page = textwrap.dedent(VARIANT).format(tokens=self.tokens) \
            .replace("color: var(--text)", "color: #ff0000; border-color: var(--brand)") \
            .replace("<button>Cancel order</button>", '<img src="x.png"><button></button>').replace(' lang="en"', "")
        code, out = self.prototype({"variant-a.html": page}, readme="# P-01\n")
        self.assertEqual(code, 1, out)
        for msg in ("1 variant(s)", "has no `**Question:**` line", "raw colour '#ff0000", "var(--brand) is not in",
                    "<img src=x.png> has no alt", "<button> with no text and no aria-label", "<html> has no lang"):
            self.assertIn(msg, out)

    # ---- agent-executable spec
    def spec(self, body):
        self.feature("construction/design-note.md", NOTE)
        self.feature("construction/UOW-1/openapi.yaml", CONTRACT)
        self.feature("construction/UOW-1/spec.md", body)
        return self.run_script("aidlc-agent-spec", "spec_check.py", "--root", "001", "--unit", "UOW-1")

    def test_a_complete_spec_passes(self):
        code, out = self.spec(SPEC)
        self.assertEqual(code, 0, out)

    def test_a_spec_that_needs_a_conversation_fails(self):
        bad = textwrap.dedent(SPEC).replace("| US-001.2 | foreign order is 404 | TC-003 | unit |\n", "") \
            .replace("| `src/server/orders/owner.test.ts` | create | US-001.2 |\n", "") \
            .replace("`src/server/orders/cancel.ts` | change", "`src/server/orders/refund.ts` | change") \
            .replace("## Open questions\n\nNone.", "## Open questions\n\nWho may cancel?")
        code, out = self.spec(bad)
        self.assertEqual(code, 1, out)
        for msg in ("US-001.2 (of UOW-1) is not in the spec", "needs its sibling owner.test.ts",
                    "src/server/orders/refund.ts: marked change, but it does not exist", "open questions remain"):
            self.assertIn(msg, out)

    def test_a_tier_3_file_is_flagged_for_line_review(self):
        tier3 = textwrap.dedent(SPEC).replace("| `src/server/orders/cancel.ts` | change | owner check (D-1) |",
                                             "| `src/server/kube/actions.ts` | change | owner check (D-1) |")
        self.write("src/server/kube/actions.ts", "export function guardWrite() {}\n")
        code, out = self.spec(tier3)
        self.assertIn("src/server/kube/actions.ts is Tier 3", out)

    # ---- the G2 gate pack runs the Ideate checkers
    def test_g2_pack_runs_the_ideate_checkers(self):
        self.feature("construction/diagrams.md", DIAGRAMS)
        self.spec(SPEC)
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001")
        self.assertEqual(code, 0, out)
        for row in ("| Design decisions chosen, challenged, recorded | PASS |",
                    "| Diagrams name only what exists or is new | PASS |",
                    "| Safety contract UOW-1/openapi.yaml | PASS |",
                    "| Spec UOW-1 buildable without a conversation | PASS |"):
            self.assertIn(row, out)

    def test_g2_fails_on_an_unchosen_decision_and_an_unguarded_change(self):
        self.spec(SPEC)
        self.feature("construction/design-note.md", textwrap.dedent(NOTE).replace("Chosen by: Minh on 2026-01-03.", ""))
        self.feature("construction/UOW-1/openapi.yaml",
                     textwrap.dedent(CONTRACT).replace("x-kestrel-guard: guardWrite", "x-kestrel-guard: none"))
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001")
        self.assertEqual(code, 1, out)
        self.assertIn("| Design decisions chosen, challenged, recorded | FAIL |", out)
        self.assertIn("| Safety contract UOW-1/openapi.yaml | FAIL |", out)

    def test_g2_warns_when_the_design_note_and_spec_are_missing(self):
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001", "--scope", "UOW-1")
        self.assertIn("| Design decisions chosen, challenged, recorded | WARN |", out)
        self.assertIn("| Spec UOW-1 buildable without a conversation | WARN |", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
