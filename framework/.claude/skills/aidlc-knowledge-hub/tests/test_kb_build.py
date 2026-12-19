#!/usr/bin/env python3
"""Tests for kb_build.py. Run: python3 test_kb_build.py

Each test builds a tiny project in a temp folder (a config, a compose file, one NestJS service that
publishes an event, one that subscribes, a gateway route table, a frontend page, a small hub) and runs
the real script against it. Standard library only.
"""
import os, shutil, subprocess, sys, tempfile, textwrap, unittest

SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
KB = os.path.join(SKILLS, "aidlc-knowledge-hub", "scripts", "kb_build.py")

PAGE = textwrap.dedent("""\
    ---
    title: {title}
    audience: [{aud}]
    summary: {title} summary
    owner: po
    reviewed: 2026-01-01
    sources:
      - services/
    ---

    # {title}
    {body}
    """)

FILES = {
    "aidlc/config.toml": """\
        [knowledge]
        root = "aidlc/knowledge"
        [[services]]
        name = "api-gateway"
        kind = "backend"
        path = "services/api-gateway"
        port = 8080
        [[services]]
        name = "orders"
        kind = "backend"
        path = "services/orders"
        port = 3003
        [[services]]
        name = "notify"
        kind = "backend"
        path = "services/notify"
        port = 3004
        [[services]]
        name = "shop"
        kind = "frontend"
        path = "frontend/apps/shop"
        port = 3010
        """,
    "aidlc/specs/README.md": "# Specs\n",
    "docker-compose.yml": """\
        services:
          orders:
            build: ./services/orders
            environment:
              PORT: "3003"
              DATABASE_URL: postgres://orders_svc:pw@postgres:5432/orders_db # own database
              NOTIFY_URL: http://notify:3004
          notify:
            build: ./services/notify
            environment:
              DATABASE_URL: postgres://notify_svc:pw@pgbouncer:6432/notify_db
          api-gateway:
            ports:
              - "8080:8080"
          postgres:
            image: postgres:17
        """,
    "services/api-gateway/src/proxy/routes.ts": """\
        const ORDERS = process.env.ORDERS_URL ?? 'http://localhost:3003';
        export const ROUTES: Record<string, Route> = {
          orders: { target: ORDERS, auth: true, timeoutMs: 15_000, limit: { capacity: 10, perMinute: 10 } },
        };
        """,
    "services/orders/src/events/pubsub.ts": "export const ORDER_CREATED_TOPIC = 'order-created';\n",
    "services/orders/src/orders/orders.controller.ts": """\
        @Controller('orders')
        export class OrdersController {
          @Post()
          create() {}
          @Get(':id')
          one() {}
        }
        """,
    "services/orders/src/orders/orders.service.ts": "await this.outbox.enqueue(tx, ORDER_CREATED_TOPIC, {});\n",
    "services/orders/src/metrics.ts": "meter.createCounter('shoplite.orders', {});\n",
    "services/orders/src/orders/orders.spec.ts": "@Get('only-in-a-test')\n",
    "services/notify/src/events/pubsub.ts": "export const ORDER_CREATED_TOPIC = 'order-created';\n",
    "services/notify/src/sub.ts": "const SUBSCRIPTION = 'notify.order-created';\n",
    "frontend/apps/shop/app/shop/page.tsx": "export default function Page() {}\n",
    "aidlc/knowledge/README.md": PAGE.format(title="Start here", aud="all", body="See [the QA guide](roles/qa.md)."),
    "aidlc/knowledge/roles/qa.md": PAGE.format(title="QA guide", aud="qa",
                                                body="1. [Rules](../product/rules.md)\n2. [Events](../generated/events.md)"),
    "aidlc/knowledge/product/rules.md": PAGE.format(title="Rules", aud="po, qa", body="Pay once per order."),
    "aidlc/knowledge/product/journeys.md": PAGE.format(title="Journeys", aud="po", body="Order, then pay."),
}


class Hub(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kb-test-")
        for rel, body in FILES.items():
            self.write(rel, body if rel.startswith("aidlc/knowledge/") else textwrap.dedent(body))
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, body):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)

    def read(self, rel):
        with open(os.path.join(self.tmp, rel), encoding="utf-8") as f:
            return f.read()

    def kb(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")}
        p = subprocess.run([sys.executable, KB, *args], cwd=self.tmp, capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def test_build_reads_facts_from_the_code(self):
        code, out = self.kb("build")
        self.assertEqual(code, 0, out)
        services = self.read("aidlc/knowledge/generated/services.md")
        self.assertIn("| [orders](#orders) | backend | 3003 | no | orders_db | notify | - |", services)
        self.assertIn("notify_db (via pgbouncer)", services)
        self.assertIn("- `POST /orders`", services)
        self.assertIn("`shoplite_orders`", services)
        self.assertNotIn("only-in-a-test", services)  # test files are not the API
        events = self.read("aidlc/knowledge/generated/events.md")
        self.assertIn("| Pub/Sub | `order-created` | orders | notify (`notify.order-created`) |", events)
        api = self.read("aidlc/knowledge/generated/api.md")
        self.assertIn("| `/api/orders/...` | orders | required | burst 10, 10/min | 15 s |", api)
        self.assertIn("| shop | `/shop` |", self.read("aidlc/knowledge/generated/screens.md"))
        self.assertIn("[Rules](product/rules.md)", self.read("aidlc/knowledge/INDEX.md"))

    def test_build_is_repeatable_and_check_passes(self):
        self.kb("build")
        code, out = self.kb("build")
        self.assertNotIn("updated", out)
        code, out = self.kb("check")
        self.assertEqual(code, 0, out)
        self.assertIn("Result: PASS", out)

    def test_check_fails_when_code_changed_without_a_build(self):
        self.kb("build")
        self.write("services/orders/src/orders/cancel.controller.ts", "@Controller('orders')\nclass C {\n  @Post(':id/cancel')\n  x() {}\n}\n")
        code, out = self.kb("check")
        self.assertEqual(code, 1)
        self.assertIn("generated/services.md", out.split("## Errors")[0])

    def test_check_fails_on_broken_pages(self):
        self.write("aidlc/knowledge/product/bad.md", "# No front matter\n[gone](nowhere.md)\n")
        self.write("aidlc/knowledge/product/aud.md", PAGE.format(title="Aud", aud="marketing", body="x"))
        self.kb("build")
        code, out = self.kb("check")
        self.assertEqual(code, 1)
        self.assertIn("product/bad.md: no front matter", out)
        self.assertIn("audience `marketing`", out)

    def test_check_reports_a_dead_link(self):
        self.write("aidlc/knowledge/product/rules.md", PAGE.format(title="Rules", aud="po", body="[x](../missing.md)"))
        self.kb("build")
        code, out = self.kb("check")
        self.assertEqual(code, 1)
        self.assertIn("link to `../missing.md`", out)

    def test_context_follows_the_role_page_order(self):
        self.kb("build")
        code, out = self.kb("context", "--role", "qa")
        self.assertEqual(code, 0, out)
        lines = [l for l in out.splitlines() if l[:2].rstrip(".").isdigit()]
        order = [l.split("`")[1].split("aidlc/knowledge/")[1] for l in lines]
        self.assertEqual(order[:4], ["README.md", "roles/qa.md", "product/rules.md", "generated/events.md"])
        self.assertNotIn("product/journeys.md", order)  # not for QA
        code, out = self.kb("context", "--role", "po", "--topic", "once", "--full")
        self.assertIn("===== aidlc/knowledge/product/rules.md =====", out)
        self.assertIn("Pay once per order.", out)
        self.assertNotIn("journeys.md", out)  # the topic filter drops pages that don't mention it

    def test_stale_page_is_listed(self):
        self.kb("build")
        env = dict(os.environ, GIT_AUTHOR_DATE="2026-02-01T00:00:00", GIT_COMMITTER_DATE="2026-02-01T00:00:00",
                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        subprocess.run(["git", "add", "-A"], cwd=self.tmp, check=True)
        subprocess.run(["git", "commit", "-qm", "x"], cwd=self.tmp, check=True, env=env)
        code, out = self.kb("stale")
        self.assertIn("product/rules.md: reviewed 2026-01-01, sources changed 2026-02-01; owner po", out)


KESTREL = {
    "aidlc/config.toml": '[knowledge]\nroot = "aidlc/knowledge"\nprofile = "kestrel"\n',
    "aidlc/specs/README.md": "# Specs\n",
    "src/server/http/routes.ts": """\
        export function buildRoutes() {
          const routes = [
            { method: 'GET', path: '/api/session', handler: () => session },
            // Scale a Deployment: write mode, not production.
            {
              method: 'POST',
              path: '/api/ctx/:context/scale',
              handler: (ctx) => scale(parse(z.object({ replicas: z.number(), confirm: z.string() }), ctx.body)),
            },
            { method: 'POST', path: '/api/pins', handler: (ctx) => pins.add(ctx.body) },
            {
              method: 'GET',
              path: '/api/ctx/:context/events/stream',
              handler: (ctx) => { ctx.res.writeHead(200, { 'content-type': 'text/event-stream' }); },
            },
          ];
          return routes;
        }
        """,
    "src/server/http/upgrade.ts": "const SHELL_PATH = /^\\/api\\/ctx\\/([^/]+)\\/shell\\/([^/]+)\\/([^/]+)$/;\n",
    "src/server/gcp/cloudsql.ts": """\
        import { x } from './client.ts';

        // One Cloud SQL instance and its metrics.
        export const read = (gcp) => gcp.get('sqladmin', '/v1/x');
        """,
    "src/server/gcp/cloudsql.test.ts": "gcp.get('nottheapi', '/x');\n",
    "src/web/App.tsx": "import { FleetView } from './FleetView.tsx';\n",
    "src/web/FleetView.tsx": "api.fleet(); api.contexts();\n",
    "src/web/CompareView.tsx": "api.compare();\n",
    "src/server/main.ts": """\
        const token = process.env.KESTREL_TOKEN;
        const USAGE = `Usage: pnpm start [options]

          --port <n>        port (default 7420)
          --read-only       disable writes;
                            wins over --allow-writes
          -h, --help        show this help`;
        """,
    "src/server/pins.ts": "if (env.KESTREL_PINS_FILE) x();\nthrow new AppError('TOO_MANY_PINS', 400, 'x');\n",
    "src/server/errors.ts": "throw new AppError('INVALID_INPUT', 400, 'x');\n",
    "src/server/errors.test.ts": "new AppError('ONLY_IN_A_TEST', 500, 'x');\n",
}


class KestrelProfile(Hub):
    """`[knowledge] profile = "kestrel"` swaps the default generators for kb_kestrel.py's."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kb-kestrel-")
        for rel, body in KESTREL.items():
            self.write(rel, textwrap.dedent(body))
        self.write("aidlc/knowledge/README.md", PAGE.format(title="Start", aud="all", body="Hello.").replace("services/", "src/server/"))
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)

    def test_build_writes_the_kestrel_pages_only(self):
        code, out = self.kb("build")
        self.assertEqual(code, 0, out)
        gen = sorted(os.listdir(os.path.join(self.tmp, "aidlc/knowledge/generated")))
        self.assertEqual(gen, ["api.md", "cloud.md", "features.md", "runtime.md", "views.md"])

    def test_api_page_classifies_routes(self):
        self.kb("build")
        api = self.read("aidlc/knowledge/generated/api.md")
        self.assertIn("| GET | `/api/session` | read | - |", api)
        self.assertIn("| POST | `/api/ctx/:context/scale` | change (typed confirmation) | Scale a Deployment: write mode, not production. |", api)
        self.assertIn("| POST | `/api/pins` | action | - |", api)
        self.assertIn("| GET | `/api/ctx/:context/events/stream` | stream | - |", api)
        self.assertIn("Totals: action 1, change (typed confirmation) 1, read 1, stream 1 (4 routes).", api)
        self.assertIn("`/api/ctx/<...>/shell/<...>/<...>`", api)

    def test_cloud_views_and_runtime_pages(self):
        self.kb("build")
        cloud = self.read("aidlc/knowledge/generated/cloud.md")
        self.assertIn("| `cloudsql.ts` | sqladmin | One Cloud SQL instance and its metrics. |", cloud)
        self.assertNotIn("nottheapi", cloud)  # test files are not modules
        views = self.read("aidlc/knowledge/generated/views.md")
        self.assertIn("| `FleetView` | yes | `contexts`, `fleet` |", views)
        self.assertIn("| `CompareView` | inside another view | `compare` |", views)
        runtime = self.read("aidlc/knowledge/generated/runtime.md")
        self.assertIn("| `--read-only` | disable writes; wins over --allow-writes |", runtime)
        self.assertIn("| `--help` | show this help |", runtime)
        self.assertIn("| `KESTREL_PINS_FILE` | `src/server/pins.ts` |", runtime)
        self.assertIn("| `TOO_MANY_PINS` | 400 | `src/server/pins.ts` |", runtime)
        self.assertNotIn("ONLY_IN_A_TEST", runtime)

    def test_check_passes_after_build_and_fails_after_a_new_route(self):
        self.kb("build")
        code, out = self.kb("check")
        self.assertEqual(code, 0, out)
        self.write("src/server/http/routes.ts", self.read("src/server/http/routes.ts").replace(
            "const routes = [", "const routes = [\n    { method: 'GET', path: '/api/new', handler: () => 1 },"))
        code, out = self.kb("check")
        self.assertEqual(code, 1)
        self.assertIn("generated/api.md", out.split("## Errors")[0])

    def test_a_profile_name_must_be_plain(self):
        self.write("aidlc/config.toml", '[knowledge]\nroot = "aidlc/knowledge"\nprofile = "../evil"\n')
        code, out = self.kb("build")
        self.assertNotEqual(code, 0)
        self.assertIn("must be a plain name", out)

    # The Hub tests below read the default (services) layout; they do not apply to this profile.
    test_build_reads_facts_from_the_code = None
    test_build_is_repeatable_and_check_passes = None
    test_check_fails_when_code_changed_without_a_build = None
    test_check_fails_on_broken_pages = None
    test_check_reports_a_dead_link = None
    test_context_follows_the_role_page_order = None
    test_stale_page_is_listed = None


if __name__ == "__main__":
    unittest.main(verbosity=1)
