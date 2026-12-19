#!/usr/bin/env python3
"""Tests for the Phase 5 (Curate) checkers. Run: python3 test_curate_scripts.py

Reuses the Develop fixture (demo feature, risk tiers, a server module with its test, a git repository on
demand) and adds a tiny orders-service
surface: app/server.py (a USAGE block and the route literals), package.json, a README and an
instruction file, wired to the checkers through the [docs], [instructions] and [debt] tables of
aidlc/config.toml. Logs are synthetic JSON lines written into the temp folder. Every test runs the real
script. Nothing reaches a real service. Standard library only.
"""
import json, os, sys, textwrap, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_develop_scripts import Develop  # noqa: E402

CLAUDE = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
PM = "aidlc/specs/001-demo/operations/postmortems/PM-0001-overview-500s.md"
LEARNED = ".claude/skills/aidlc-code-review/references/learned-rules.md"
SURFACE = {
    "app/server.py": """\
        USAGE = '''Usage: python app/server.py [options]

          --port <n>        port (default 8080)
          --dry-run         report only
        '''
        ROUTES = [
            ("GET", "/api/orders/:id/overview"),
            ("POST", "/api/orders/:id/cancel"),
        ]
        """,
    "package.json": json.dumps({"name": "demo", "scripts": {"start": "tsx src/server/main.ts", "test": "vitest"},
                                "dependencies": {"zod": "1"}}),
    "README.md": "# Demo\n\nStart with `pnpm start`. Options: `--port`, `--dry-run`.\n"
                 "The overview is `GET /api/orders/:id/overview`.\n",
    ".claude/CLAUDE.md": """\
        # Demo
        Run `pnpm test`. Guards live in `src/server/orders/guard.ts`; the check is `guard`.

        ## Forbidden

        - NEVER apply a change when started with `--dry-run`.

        ## Mandated

        - ALWAYS validate input with `zod`.
        """,
    "aidlc/active-memory/project.md": """\
        # Project

        ## Forbidden

        - NEVER apply a change when started with `--dry-run`.

        ## Mandated

        - ALWAYS validate input with `zod`.
        """,
}


CONFIG = """
[docs]
usage_file = "app/server.py"
usage_pattern = "(?s)USAGE = '''(.*?)'''"
route_files = ["app/server.py"]
route_prefix = "/api/"
package_manager = "pnpm"
[instructions]
flag_files = ["app/server.py"]
[debt]
sibling_test_roots = ["src/server"]
"""


def log(ts, **kw):
    return json.dumps({"ts": ts, "level": kw.pop("level", "info"), "msg": kw.pop("msg", "request"), **kw})


class Curate(Develop):
    def setUp(self):
        super().setUp()
        for rel, body in SURFACE.items():
            self.write(rel, textwrap.dedent(body))
        with open(os.path.join(self.tmp, "aidlc/config.toml"), "a", encoding="utf-8") as f:
            f.write(CONFIG)
        self.write("src/server/orders/cancel.ts",
                   "export function overview(c: string) {\n  return c; // GET /api/orders/:id/overview\n}\n")

    def curate(self, skill, script, *args):
        return self.run_script(skill, script, *args)

    def logs(self, bad=False):
        lines = []
        for m in range(0, 60, 2):
            lines.append(log(f"2026-01-10T09:{m:02d}:00.000Z", method="GET", path="/api/orders/48213/overview", status=200, ms=40))
            lines.append(log(f"2026-01-10T10:{m:02d}:00.000Z", method="GET", path="/api/orders/48213/overview",
                             status=500 if bad and m % 4 == 0 else 200, code="INTERNAL" if bad and m % 4 == 0 else None, ms=45))
        if bad:
            lines.append(log("2026-01-10T10:30:00.000Z", level="error", msg="unhandled", path="/api/orders/48213/overview",
                             error="TypeError: boom secret-customer-name\n    at overview (/Users/someone/demo/src/server/orders/cancel.ts:2:3)"))
        self.write("app.log", "\n".join(lines) + "\n")
        return os.path.join(self.tmp, "app.log")


class LogsAndTriage(Curate):
    def test_scan_flags_errors_without_leaking_values(self):
        path = self.logs(bad=True)
        base = os.path.join(self.tmp, "baseline.json")
        code, out = self.curate("aidlc-log-analysis", "log_scan.py", path, "--to", "2026-01-10T09:59:59",
                                "--baseline", base, "--save-baseline")
        self.assertEqual(code, 0, out)
        code, out = self.curate("aidlc-log-analysis", "log_scan.py", path, "--from", "2026-01-10T10:00:00",
                                "--baseline", base, "--format", "json")
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        whats = " ".join(a["what"] for a in data["anomalies"])
        self.assertIn("/api/orders/:id/overview", whats)
        self.assertIn("src/server/orders/cancel.ts:2", whats)
        for leaked in ("48213", "secret-customer-name", "/Users/someone", "boom"):
            self.assertNotIn(leaked, out)

    def test_triage_ranks_the_commit_behind_the_failing_route(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.commit(f"feat: unrelated\n\nTask: 001/T-001\n{CLAUDE}", date="2026-01-08", path="src/server/orders/guard.ts")
        self.commit(f"feat: overview change\n\nTask: 001/T-002\n{CLAUDE}", date="2026-01-09", path="src/server/orders/cancel.ts")
        code, out = self.curate("aidlc-incident-response", "incident_triage.py", "--log", self.logs(bad=True),
                                "--at", "2026-01-10T10:00", "--window", "1h", "--days", "30", "--title", "overview 500s", "--write")
        self.assertEqual(code, 0, out)
        rows = [ln for ln in out.splitlines() if ln.startswith("| `")]
        self.assertIn("overview change", rows[0])
        self.assertIn("src/server/orders/cancel.ts", rows[0])
        self.assertIn("Claude Opus 5.5", rows[0])
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "aidlc/curate/triage/2026-01-10-overview-500s.md")))
        self.assertNotIn("48213", out)


class PostIncident(Curate):
    def pm(self, ai="None.", status="draft", accepted="", action="| A-1 | Add a test for the overview | Lan | 2026-02-01 | prevent | S |",
           commit=""):
        self.write(PM, textwrap.dedent(f"""\
            # PM-0001: Overview returned 500s

            Severity: sev2
            Incident date: 2026-01-10
            Status: {status}

            ## Summary
            The overview failed after {commit or 'a change'}.

            ## Root cause and contributing factors
            A missing null check.

            {accepted}

            ## AI involvement
            {ai}

            ## Action items
            | ID | Action | Owner | Due | Type | Est |
            |---|---|---|---|---|---|
            {action}
            """))

    def pir(self):
        return self.curate("aidlc-incident-response", "pir_check.py")

    def test_agent_commit_needs_the_ai_section_and_a_learn_action(self):
        self.repo()
        self.commit(f"feat: overview change\n\nTask: 001/T-002\n{CLAUDE}")
        sha = self.git("rev-parse", "--short=9", "HEAD").stdout.strip()
        self.pm(commit=f"`{sha}`")
        code, out = self.pir()
        self.assertEqual(code, 1)
        self.assertIn("agent-written commit(s)", out)
        ai = textwrap.dedent("""\
            - Agent: Claude Code, attended
            - Model: claude-opus-5-5
            - Task source: /aidlc-build 001 T-002
            - Review: Tier 2, Minh, G3 row 2026-01-07
            - What review missed: no test for an empty context
            - What a human verified: the happy path in the running app""").replace("\n", "\n            ")
        self.pm(commit=f"`{sha}`", ai=ai)
        code, out = self.pir()
        self.assertEqual(code, 1)
        self.assertIn("no action adds a rule, skill, instruction change or eval", out)
        self.pm(commit=f"`{sha}`", ai=ai, action="| A-1 | Rule against it | Lan | 2026-02-01 | rule | S |")
        code, out = self.pir()
        self.assertEqual(code, 0, out)
        self.assertIn("names no LR-n yet", out)

    def test_done_needs_a_person_to_accept_the_root_cause_and_real_rules(self):
        self.pm(status="done", action="| A-1 | Rule | Lan | 2026-02-01 | rule | LR-9 |")
        code, out = self.pir()
        self.assertEqual(code, 1)
        self.assertIn("Root cause accepted by", out)
        self.assertIn("LR-9 is not in the learned-rules library", out)
        self.pm(status="done", accepted="Root cause accepted by: Claude on 2026-01-11",
                action="| A-1 | Add a test | Lan | 2026-02-01 | prevent | S |")
        code, out = self.pir()
        self.assertEqual(code, 1)
        self.pm(status="done", accepted="Root cause accepted by: Lan on 2026-01-11",
                action="| A-1 | Add a test | Lan | 2026-02-01 | prevent | S |")
        code, out = self.pir()
        self.assertEqual(code, 0, out)

    def test_unknown_type_and_missing_owner_fail(self):
        self.pm(action="| A-1 | Be careful | <name> | 2026-02-01 | reminder | S |")
        code, out = self.pir()
        self.assertEqual(code, 1)
        self.assertIn("type 'reminder'", out)
        self.assertIn("no owner", out)


class LearnLoop(Curate):
    def library(self, status="proposed", bad="console.log('x');\n", good="log('info', 'x');\n"):
        self.write(LEARNED, textwrap.dedent(f"""\
            | ID | Rule | Class | Source | Added | Status | Enforced by | Applies to | Pattern |
            |---|---|---|---|---|---|---|---|---|
            | LR-1 | Log through log.ts | logging | DEF-0001 | 2026-01-05 | {status} | pattern | `src/server/**/*.ts` `!**/*.test.ts` | `\\bconsole\\.(log\\|error)\\(` |
            """))
        self.write(".claude/skills/aidlc-code-review/evals/LR-1/bad.ts", "// must match\n" + bad)
        self.write(".claude/skills/aidlc-code-review/evals/LR-1/good.ts", "// must not match\n" + good)

    def eval(self, *args):
        return self.curate("aidlc-learn-loop", "rule_eval.py", *args)

    def test_fixtures_must_behave(self):
        self.library()
        code, out = self.eval()
        self.assertEqual(code, 0, out)
        self.library(good="console.error('oops');\n")
        code, out = self.eval()
        self.assertEqual(code, 1)
        self.assertIn("good.ts:2 should not match", out)

    def test_active_rule_fails_a_diff_proposed_only_warns(self):
        self.library()
        self.repo()
        self.commit("feat: debug", body="console.log('pods');\n")
        code, out = self.eval("--diff", "main")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: LR-1 (logging) at src/server/orders/cancel.ts", out)
        self.library(status="active")
        code, out = self.eval("--diff", "main")
        self.assertEqual(code, 1)
        self.assertIn("FAIL: LR-1", out)

    def test_metrics_count_recurrence_after_an_active_rule(self):
        self.library(status="active")
        for n, date, cls in ((1, "2026-01-02", "logging"), (2, "2026-01-20", "logging"),
                             (3, "2026-01-21", "validation"), (4, "2026-01-22", "validation"), (5, "2026-01-23", "")):
            self.write(f"aidlc/specs/001-demo/qa/defects/DEF-000{n}-x.md",
                       f"# DEF-000{n}: x\nStatus: open\nSeverity: Major\nDefect class: {cls or '-'}\n"
                       f"{'Escaped: yes' if n == 2 else 'Escaped: no'}\nFound in build: x | Environment: local | Date: {date}\n")
        code, out = self.curate("aidlc-learn-loop", "learn_metrics.py", "--format", "json")
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        r = data["rules"][0]
        self.assertEqual((r["before"], r["after"], r["escaped_after"]), (1, 1, 1))
        w = " ".join(data["warnings"])
        self.assertIn("LR-1 (logging) is active and the class recurred", w)
        self.assertIn("class 'validation' has 2 defects and no learned rule", w)
        self.assertIn("without a `Defect class:` line", w)


class Upkeep(Curate):
    def test_instruction_file_names_must_exist_and_copies_agree(self):
        code, out = self.curate("aidlc-instruction-review", "instruction_check.py", "--repo", self.tmp)
        self.assertEqual(code, 0, out)
        self.assertIn("no instruction review recorded", out)
        self.edit(".claude/CLAUDE.md", "Run `pnpm test`.", "Run `pnpm test:all`, then `--frobnicate`, then `guardAll`.")
        self.edit("aidlc/active-memory/project.md", "with `zod`.", "with `zod` at the route.")
        code, out = self.curate("aidlc-instruction-review", "instruction_check.py", "--repo", self.tmp)
        self.assertEqual(code, 1)
        for x in ("script `test:all`", "flag `--frobnicate`", "symbol `guardAll`", "## Mandated: in .claude/CLAUDE.md but not in project.md"):
            self.assertIn(x, out)

    def test_review_cadence(self):
        self.write("docs/aidlc/instruction-reviews.md", "| Date | Reviewer |\n|---|---|\n| 2020-01-01 | Lan |\n")
        code, out = self.curate("aidlc-instruction-review", "instruction_check.py", "--strict")
        self.assertEqual(code, 1)
        self.assertIn("last instruction review 2020-01-01", out)

    def test_docs_drift(self):
        code, out = self.curate("aidlc-living-docs", "doc_drift.py")
        self.assertEqual(code, 0, out)
        self.edit("app/server.py", "--dry-run         report only", "--dry-run         report only\n  --verbose         more logs")
        self.edit("README.md", "The overview", "`pnpm lint` first. Also `GET /api/orders/:id/gone`. The overview")
        code, out = self.curate("aidlc-living-docs", "doc_drift.py")
        self.assertEqual(code, 1)
        self.assertIn("never mentions `--verbose`", out)
        self.assertIn("`pnpm lint` is not a script", out)
        self.assertIn("/api/orders/:id/gone matches no route", out)

    def test_new_route_without_readme_change_fails(self):
        self.repo()
        self.edit("app/server.py", "/api/orders/:id/cancel\"),\n", "/api/orders/:id/cancel\"),\n    (\"GET\", \"/api/new\"),\n")
        code, out = self.curate("aidlc-living-docs", "doc_drift.py", "--base", "main")
        self.assertEqual(code, 1)
        self.assertIn("new route /api/new, and README.md did not change", out)

    def test_debt_ranks_tier_three_first(self):
        self.write("src/server/orders/untested.ts", "// TODO make this faster\nexport const y = 2;\n")
        self.write("src/server/orders/guard.ts", "// eslint-disable-next-line no-console\nexport const z = 1;\n")
        self.repo()
        code, out = self.curate("aidlc-tech-debt", "debt_scan.py", "--format", "json")
        self.assertEqual(code, 0, out)
        items = json.loads(out)["items"]
        kinds = {(i["kind"], i["where"].split(":")[0]) for i in items}
        self.assertIn(("no-test", "src/server/orders/untested.ts"), kinds)
        self.assertIn(("todo", "src/server/orders/untested.ts"), kinds)
        self.assertIn(("no-test", "src/server/orders/guard.ts"), kinds)
        self.assertEqual(items[0]["where"], "src/server/orders/guard.ts")
        self.assertEqual(items[0]["tier"], 3)


class Measures(Curate):
    def test_escape_rate_fix_time_and_agent_share(self):
        self.repo()
        self.git("checkout", "-q", "main")
        self.commit(f"feat: cancel\n\nTask: 001/T-002\n{CLAUDE}", date="2026-01-06")
        self.commit("fix: cancel twice\n\nFixes: DEF-0001\nModel: none", date="2026-01-09")
        self.write("aidlc/specs/001-demo/qa/defects/DEF-0001-x.md",
                   "# DEF-0001: x\nStatus: closed\nSeverity: Major\nDefect class: validation\nEscaped: yes\n"
                   "Found in build: x | Environment: main | Date: 2026-01-07\n")
        code, out = self.curate("aidlc-delivery-metrics", "delivery_metrics.py", "--weeks", "520", "--format", "json")
        self.assertEqual(code, 0, out)
        d = json.loads(out)
        self.assertEqual(d["bug_escape"]["escaped"], 1)
        self.assertEqual(d["defect_fix_days"]["median"], 2)
        self.assertEqual(d["agent_share"]["deploys"], 50.0)

    def test_dashboard_check_fails_on_doc_drift(self):
        code, out = self.curate("aidlc-delivery-metrics", "curate_dashboard.py", "--check")
        self.assertEqual(code, 0, out)
        self.edit("README.md", "`--port`, ", "")
        code, out = self.curate("aidlc-delivery-metrics", "curate_dashboard.py", "--check", "--write")
        self.assertEqual(code, 1)
        self.assertIn("Curate exit: NOT MET: Living docs", out)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "aidlc/curate/dashboard.md")))


if __name__ == "__main__":
    unittest.main()
