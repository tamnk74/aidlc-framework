#!/usr/bin/env python3
"""Tests for the Kestrel knowledge-hub profile (kb_kestrel.py). Run: python3 test_kb_kestrel.py

Kestrel profile test: it runs after the profile is overlaid on the framework, and reuses the Hub
fixture of test_kb_build.py. Standard library only.
"""
import os, subprocess, sys, tempfile, textwrap, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kb_build as base  # noqa: E402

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


class KestrelProfile(base.Hub):
    """`[knowledge] profile = "kestrel"` swaps the default generators for kb_kestrel.py's."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kb-kestrel-")
        for rel, body in KESTREL.items():
            self.write(rel, textwrap.dedent(body))
        self.write("aidlc/knowledge/README.md", base.PAGE.format(title="Start", aud="all", body="Hello.").replace("services/", "src/server/"))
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
