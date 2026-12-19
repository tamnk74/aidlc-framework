#!/usr/bin/env python3
"""Kestrel profile tests: the checks whose behaviour the Kestrel overlay adds. Run (in an installed project that
has the profile): python3 test_kestrel_scripts.py

The overlay replaces three scripts: log_scan.py (folds routes through routes.ts, so context and object names
never reach a report), doc_drift.py (README against USAGE in src/server/main.ts, routes.ts and KESTREL_* names)
and smoke.py (the token header, the Host guard and --expect-read-only of a running Kestrel). Each test here is the
one the generic suite used to hold, with its assertions unchanged. The smoke test talks to a stand-in HTTP
server in this process; nothing reaches a real Kestrel, cluster or Google Cloud. Standard library only.
"""
import http.server, json, os, sys, textwrap, threading, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_develop_scripts import Develop  # noqa: E402
from test_launch_scripts import Launch, R  # noqa: E402

CLAUDE = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
SURFACE = {
    "src/server/http/routes.ts": """\
        import { overview } from '../orders/cancel.ts';
        export const routes = [
          {
            method: 'GET',
            path: '/api/ctx/:context/overview',
            handler: ({ params }) => overview(params.context),
          },
          {
            method: 'POST',
            path: '/api/ctx/:context/orders/:name/cancel',
            handler: () => 1,
          },
        ];
        """,
    "src/server/main.ts": """\
        const USAGE = `Usage: pnpm start [options]

          --port <n>        port (default 7420)
          --read-only       disable writes
        `;
        """,
    "package.json": json.dumps({"name": "demo", "scripts": {"start": "tsx src/server/main.ts", "test": "vitest"},
                                "dependencies": {"zod": "1"}}),
    "README.md": "# Demo\n\nStart with `pnpm start`. Options: `--port`, `--read-only`.\n"
                 "The overview is `GET /api/ctx/:context/overview`.\n",
    ".claude/CLAUDE.md": """\
        # Demo
        Run `pnpm test`. Guards live in `src/server/orders/guard.ts`; the check is `guard`.

        ## Forbidden

        - NEVER allow a write when started with `--read-only`.

        ## Mandated

        - ALWAYS validate input with `zod`.
        """,
    "aidlc/active-memory/project.md": """\
        # Project

        ## Forbidden

        - NEVER allow a write when started with `--read-only`.

        ## Mandated

        - ALWAYS validate input with `zod`.
        """,
}


def log(ts, **kw):
    return json.dumps({"ts": ts, "level": kw.pop("level", "info"), "msg": kw.pop("msg", "request"), **kw})




class Curate(Develop):
    def setUp(self):
        super().setUp()
        for rel, body in SURFACE.items():
            self.write(rel, textwrap.dedent(body))
        with open(os.path.join(self.tmp, "aidlc/config.toml"), "a", encoding="utf-8") as f:
            f.write("\n[instructions]\nflag_files = [\"src/server/main.ts\"]\n")
        self.write("src/server/orders/cancel.ts", "export function overview(c: string) {\n  return c;\n}\n")

    def curate(self, skill, script, *args):
        return self.run_script(skill, script, *args)

    def logs(self, bad=False):
        lines = []
        for m in range(0, 60, 2):
            lines.append(log(f"2026-01-10T09:{m:02d}:00.000Z", method="GET", path="/api/ctx/staging-eu/overview", status=200, ms=40))
            lines.append(log(f"2026-01-10T10:{m:02d}:00.000Z", method="GET", path="/api/ctx/staging-eu/overview",
                             status=500 if bad and m % 4 == 0 else 200, code="INTERNAL" if bad and m % 4 == 0 else None, ms=45))
        if bad:
            lines.append(log("2026-01-10T10:30:00.000Z", level="error", msg="unhandled", path="/api/ctx/staging-eu/overview",
                             error="TypeError: boom secret-cluster-name\n    at overview (/Users/someone/demo/src/server/orders/cancel.ts:2:3)"))
        self.write("kestrel.log", "\n".join(lines) + "\n")
        return os.path.join(self.tmp, "kestrel.log")


class KestrelLogs(Curate):
    def test_scan_flags_errors_without_leaking_values(self):
        code, out = self.curate("aidlc-log-analysis", "log_scan.py", self.logs(bad=True), "--format", "json")
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        whats = " ".join(a["what"] for a in data["anomalies"])
        self.assertIn("/api/ctx/:context/overview", whats)
        self.assertIn("src/server/orders/cancel.ts:2", whats)
        for leaked in ("staging-eu", "secret-cluster-name", "/Users/someone", "boom"):
            self.assertNotIn(leaked, out)


class KestrelDocs(Curate):
    def test_docs_drift(self):
        code, out = self.curate("aidlc-living-docs", "doc_drift.py")
        self.assertEqual(code, 0, out)
        self.edit("src/server/main.ts", "--read-only       disable writes", "--read-only       disable writes\n  --verbose         more logs")
        self.edit("README.md", "The overview", "`pnpm lint` first. Also `GET /api/ctx/:context/gone`. The overview")
        code, out = self.curate("aidlc-living-docs", "doc_drift.py")
        self.assertEqual(code, 1)
        self.assertIn("never mentions `--verbose`", out)
        self.assertIn("`pnpm lint` is not a script", out)
        self.assertIn("/api/ctx/:context/gone matches no route", out)

    def test_new_route_without_readme_change_fails(self):
        self.repo()
        self.edit("src/server/http/routes.ts", "];", "  { method: 'GET', path: '/api/new', handler: () => 1 },\n];")
        code, out = self.curate("aidlc-living-docs", "doc_drift.py", "--base", "main")
        self.assertEqual(code, 1)
        self.assertIn("new route GET /api/new, and README.md did not change", out)

    def test_dashboard_check_fails_on_doc_drift(self):
        code, out = self.curate("aidlc-delivery-metrics", "curate_dashboard.py", "--check")
        self.assertEqual(code, 0, out)
        self.edit("README.md", "`--port`, ", "")
        code, out = self.curate("aidlc-delivery-metrics", "curate_dashboard.py", "--check", "--write")
        self.assertEqual(code, 1)
        self.assertIn("Curate exit: NOT MET: Living docs", out)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "aidlc/curate/dashboard.md")))


class FakeKestrel(http.server.BaseHTTPRequestHandler):
    leak = False

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return self.send(403, '{"code":"BAD_HOST"}')
        if self.path == "/":
            return self.send(200, "<html></html>", "text/html")
        if self.headers.get("X-Kestrel-Token") != "t0k3n":
            return self.send(403, '{"code":"BAD_TOKEN"}')
        if self.path == "/api/session":
            return self.send(200, '{"version":"0.1.0","writesEnabled":false}')
        body = '{"contexts":[]' + (',"x":"-----BEGIN PRIVATE KEY-----"' if FakeKestrel.leak else "") + "}"
        return self.send(200, body)


class KestrelSmoke(Launch):
    def setUp(self):
        super().setUp()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeKestrel)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        FakeKestrel.leak = False
        super().tearDown()

    def smoke(self, *args, token="t0k3n"):
        os.environ["KESTREL_SMOKE_TOKEN"] = token
        try:
            return self.skill("aidlc-release-validation", "smoke.py", "--url", self.url, *args)
        finally:
            del os.environ["KESTREL_SMOKE_TOKEN"]

    def test_guards_and_routes_pass_and_are_recorded(self):
        code, out = self.smoke("--expect-read-only", "--root", "001", "--ring", "preview", "--record")
        self.assertEqual(code, 0, out)
        rec = json.load(open(os.path.join(self.tmp, R + "validation-preview.json")))
        self.assertTrue(rec["passed"])
        self.assertNotIn("t0k3n", json.dumps(rec))

    def test_wrong_token_leak_and_remote_url_fail(self):
        code, out = self.smoke(token="nope")
        self.assertEqual(code, 1)
        self.assertIn("FAIL  Session answers", out)
        FakeKestrel.leak = True
        code, out = self.smoke()
        self.assertIn("the response contains a private key", out)
        code, out = self.skill("aidlc-release-validation", "smoke.py", "--url", "http://example.com:7420")
        self.assertIn("only talks to a local Kestrel", out)
        code, out = self.skill("aidlc-release-validation", "smoke.py", "--url", self.url + "/#token=abc")
        self.assertIn("do not pass the token in --url", out)


if __name__ == "__main__":
    unittest.main()
