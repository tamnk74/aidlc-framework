#!/usr/bin/env python3
"""Tests for Kestrel's route-contract check (contract_check.py) and its run by the G2 gate.

Kestrel profile test: it runs after the profile is overlaid on the framework, and reuses the Fixture of
the generic tests. Standard library only, except contract_check.py, which needs PyYAML.
"""
import os, sys, textwrap, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-workflow-status", "tests"))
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


class RouteContract(Fixture):
    def setUp(self):
        super().setUp()
        for rel, body in REPO.items():
            self.write(rel, textwrap.dedent(body))
        # what the kestrel profile writes into the config it scaffolds (install.py PROFILE_CONFIG)
        self.edit("aidlc/config.toml", "[people]", '[contract]\nchecks = ["kestrel-route-contract"]\n[people]')

    def feature(self, rel, body):
        self.write(f"aidlc/specs/001-demo/{rel}", textwrap.dedent(body))

    def contract(self, body):
        self.feature("construction/UOW-1/openapi.yaml", body)
        return self.run_script("kestrel-route-contract", "contract_check.py",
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

    # ---- the G2 gate pack runs the profile's contract check when the skill is present
    def test_g2_pack_runs_the_contract_check(self):
        self.feature("construction/design-note.md", NOTE)
        self.feature("construction/diagrams.md", DIAGRAMS)
        self.feature("construction/UOW-1/openapi.yaml", CONTRACT)
        self.feature("construction/UOW-1/spec.md", SPEC)
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001")
        self.assertIn("| kestrel-route-contract UOW-1/openapi.yaml | PASS |", out)

    def test_g2_fails_on_an_unguarded_change(self):
        self.feature("construction/design-note.md", NOTE)
        self.feature("construction/UOW-1/spec.md", SPEC)
        self.feature("construction/UOW-1/openapi.yaml",
                     textwrap.dedent(CONTRACT).replace("x-kestrel-guard: guardWrite", "x-kestrel-guard: none"))
        code, out = self.ws("aidlc_gate.py", "G2", "--root", "001")
        self.assertEqual(code, 1, out)
        self.assertIn("| kestrel-route-contract UOW-1/openapi.yaml | FAIL |", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
