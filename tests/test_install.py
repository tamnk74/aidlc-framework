"""install.py end to end, on throwaway projects in a temp dir.

Each test copies the package to its own temp dir, so a test can change "the package" (to simulate a new release)
without touching the real one. Run: python3 tests/test_install.py
"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = "aidlc/.framework-manifest.json"
CMD = ".claude/commands/aidlc-adr.md"
# no network for the installer: Python obeys the proxy, Node.js's fetch does not, so there it is replaced
OFFLINE = {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
           "NODE_OPTIONS": "--import \"data:text/javascript,globalThis.fetch = async () => { throw new Error('offline') }\""}


def run(args, cwd, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError(f"{args} exited {p.returncode}:\n{p.stdout}\n{p.stderr}")
    return p


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="aidlc-install-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.pkg = os.path.join(self.tmp, "pkg")
        top = lambda d, names: {".git", "tests", "runbook"} & set(names) if d == PKG else set()
        shutil.copytree(PKG, self.pkg, ignore=lambda d, n: top(d, n) | {x for x in n if x == "__pycache__"})
        with open(os.path.join(self.pkg, "VERSION"), "w", encoding="utf-8") as f:
            f.write("0.1.0\n")        # the tests compare versions: the checkout's own number moves with each release
        self.proj = os.path.join(self.tmp, "shop")
        os.makedirs(os.path.join(self.proj, "src"))
        self.write("package.json", json.dumps({"name": "shop", "description": "A small shop.",
                                               "scripts": {"build": "tsc", "test": "vitest run", "lint": "eslint ."}}))
        self.write("pnpm-lock.yaml", "")
        self.write("src/index.ts", "export const x = 1;\n")
        run(["git", "init", "-q", "-b", "main"], self.proj)
        run(["git", "-c", "user.name=T", "-c", "user.email=t@example.test", "add", "-A"], self.proj)
        run(["git", "-c", "user.name=T", "-c", "user.email=t@example.test", "commit", "-qm", "init"], self.proj)
        was = os.environ.get("AIDLC_RELEASES")        # `status` asks GitHub for the releases: never from a test
        self.addCleanup(lambda: os.environ.pop("AIDLC_RELEASES", None) if was is None else os.environ.__setitem__("AIDLC_RELEASES", was))
        self.released("v0.1.0")

    # helpers
    def released(self, *tags):
        """The tags GitHub would list, as its API answers."""
        path = os.path.join(self.tmp, "tags.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump([{"ref": f"refs/tags/{t}"} for t in tags], f)
        os.environ["AIDLC_RELEASES"] = path

    def installed_as(self, number):
        """Install a package that calls itself `number`."""
        self.write("VERSION", number + "\n", root=self.pkg)
        self.inst("install", self.proj, "--force")
        return self.inst("status", self.proj).stdout

    def write(self, rel, text, root=None):
        p = os.path.join(root or self.proj, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, rel, root=None):
        with open(os.path.join(root or self.proj, rel), encoding="utf-8") as f:
            return f.read()

    def exists(self, rel):
        return os.path.exists(os.path.join(self.proj, rel))

    def inst(self, *args, check=True):
        local = ["--local"] if args[0] in ("install", "upgrade") else []      # these tests try the package at hand, not the latest release
        return run([sys.executable, os.path.join(self.pkg, "install.py"), *args, *local], self.tmp, check)

    def release(self, rel, extra):
        """Simulate a new package version that changes one framework file."""
        p = os.path.join(self.pkg, "framework", rel)
        with open(p, "a", encoding="utf-8") as f:
            f.write(extra)

    def archive(self, top="aidlc-framework-main", extra=()):
        """The package as GitHub serves it: a .tar.gz with one top folder."""
        import io, tarfile
        path = os.path.join(self.tmp, "pkg.tar.gz")
        with tarfile.open(path, "w:gz") as tar:
            tar.add(self.pkg, arcname=top)
            for name, text in extra:
                info = tarfile.TarInfo(name)
                info.size = len(text)
                tar.addfile(info, io.BytesIO(text))
        return path

    def scratch(self):
        d = os.path.join(self.tmp, "scratch")
        os.makedirs(d, exist_ok=True)
        return d


class Installer(Project):
    def test_install_writes_the_framework_scaffolds_the_project_and_passes_its_own_checks(self):
        out = self.inst("install", self.proj, "--ci").stdout
        self.assertIn("ok   config", out)
        self.assertIn("ok   framework", out)
        m = json.loads(self.read(MANIFEST))
        self.assertEqual(m["profile"], "generic")
        self.assertIn(CMD, m["files"])
        self.assertTrue(self.exists(".claude/skills/aidlc-workflow-status/SKILL.md"))
        cfg = self.read("aidlc/config.toml")
        self.assertIn('name = "shop"', cfg)
        self.assertIn("pnpm build", cfg)
        self.assertNotIn("{{", cfg, "every template placeholder is filled")
        self.assertIn("aidlc-framework:begin", self.read(".claude/CLAUDE.md"))
        self.assertIn(".github/workflows", self.read("docs/aidlc/risk-tiers.md"))
        self.assertTrue(self.exists(".github/workflows/aidlc.yml"))
        self.assertIn("__pycache__/", self.read(".gitignore"))

    def test_install_writes_the_mode_and_its_review_source(self):
        for args, mode, source in (((), "solo", "record"), (("--mode", "solo"), "solo", "record"), (("--mode", "team"), "team", "pull_request")):
            shutil.rmtree(os.path.join(self.proj, "aidlc"), ignore_errors=True)
            out = self.inst("install", self.proj, "--force", *args).stdout
            text = self.read("aidlc/config.toml")
            self.assertIn(f'mode = "{mode}"', text)
            self.assertIn(f'source = "{source}"', text)
            self.assertEqual("team mode reads G3 from a GitHub pull request" in out, mode == "team")      # this project has no GitHub remote

    def test_a_bun_project_without_a_lockfile_or_with_the_new_one_is_run_with_bun(self):
        for scripts, lock, pm in (({"test": "bun test", "lint": "bun build x.js"}, "", "bun"), ({"test": "vitest run"}, "bun.lock", "bun"),
                                  ({"test": "vitest run"}, "", "npm"), ({"test": "bun test"}, "package-lock.json", "npm")):
            shutil.rmtree(os.path.join(self.proj, "aidlc"), ignore_errors=True)
            for f in ("bun.lock", "package-lock.json", "pnpm-lock.yaml"):
                if self.exists(f):
                    os.remove(os.path.join(self.proj, f))
            if lock:
                self.write(lock, "{}\n")
            self.write("package.json", json.dumps({"name": "shop", "scripts": scripts}))
            self.inst("install", self.proj, "--force")
            self.assertIn(f'test = "{"bun run test" if pm == "bun" else "npm test"}"', self.read("aidlc/config.toml"), (scripts, lock))

    def test_a_work_branch_is_not_taken_for_the_default_branch(self):
        for args in (("init", "-q"), ("checkout", "-q", "-B", "feature/arena"),
                     ("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "a", "--allow-empty")):
            subprocess.run(["git", "-C", self.proj, *args], check=True, capture_output=True)
        subprocess.run(["git", "-C", self.proj, "branch", "-q", "-D", "main", "master"], capture_output=True)
        out = self.inst("install", self.proj, "--force").stdout
        self.assertIn('default_branch = "main"', self.read("aidlc/config.toml"))
        self.assertIn("feature/arena", out)

    def test_a_second_install_is_refused(self):
        self.inst("install", self.proj)
        p = self.inst("install", self.proj, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already has the framework installed", p.stderr)

    def test_install_keeps_a_project_file_that_differs_and_keeps_an_existing_claude_md(self):
        self.write(CMD, "my own adr command\n")
        self.write(".claude/CLAUDE.md", "# Shop\n\nOur rules.\n")
        out = self.inst("install", self.proj).stdout
        self.assertIn(f"CONFLICT {CMD}", out)
        self.assertEqual(self.read(CMD), "my own adr command\n")
        claude = self.read(".claude/CLAUDE.md")
        self.assertTrue(claude.startswith("# Shop\n\nOur rules."), "the user's text stays first and unchanged")
        self.assertIn("aidlc-framework:begin", claude)

    def test_the_knowledge_hub_builds_and_checks_in_the_installed_project(self):
        self.inst("install", self.proj)
        kb = [sys.executable, ".claude/skills/aidlc-knowledge-hub/scripts/kb_build.py"]
        run(kb + ["build"], self.proj)
        self.assertIn("PASS", run(kb + ["check"], self.proj).stdout)

    def test_the_living_docs_check_leaves_installed_framework_docs_to_adopt(self):
        self.inst("install", self.proj)
        out = run([sys.executable, ".claude/skills/aidlc-living-docs/scripts/doc_drift.py"], self.proj).stdout
        self.assertNotIn("docs/aidlc/COMMANDS.md", out)

    def test_upgrade_replaces_untouched_files_and_keeps_edited_ones_with_a_new_copy_once(self):
        self.inst("install", self.proj)
        self.write(CMD, self.read(CMD) + "my note\n")
        gate = ".claude/commands/aidlc-gate.md"
        self.release(CMD, "<!-- v2 adr -->\n")
        self.release(gate, "<!-- v2 gate -->\n")
        out = self.inst("upgrade", self.proj).stdout
        self.assertIn(f"KEPT     {CMD}: you edited it", out)
        self.assertIn("my note", self.read(CMD))
        self.assertIn("v2 adr", self.read(CMD + ".new"))
        self.assertIn("v2 gate", self.read(gate), "an untouched file takes the new version")
        status = self.inst("status", self.proj).stdout
        self.assertIn("1 edited by you", status)
        self.assertIn("1 .new file(s) to merge", status)
        os.remove(os.path.join(self.proj, CMD + ".new"))   # the user merged it
        again = self.inst("upgrade", self.proj).stdout
        self.assertFalse(self.exists(CMD + ".new"), "the same package change is offered once, not every upgrade")
        self.assertIn("no newer version", again)

    def test_compiled_files_are_never_shipped_and_an_upgrade_forgets_old_ones(self):
        cache = "framework/.claude/skills/aidlc-workflow-status/scripts/__pycache__/aidlc_specs.cpython-311.pyc"
        self.write(cache, "x", root=self.pkg)
        self.inst("install", self.proj)
        self.assertNotIn(".pyc", self.read(MANIFEST))
        m = json.loads(self.read(MANIFEST))
        m["files"][cache[len("framework/"):]] = "0" * 64          # as an earlier version wrote it
        self.write(MANIFEST, json.dumps(m))
        self.inst("upgrade", self.proj)
        self.assertNotIn(".pyc", self.read(MANIFEST))

    def test_upgrade_dry_run_changes_nothing(self):
        self.inst("install", self.proj)
        before = self.read(MANIFEST)
        self.release(CMD, "<!-- v2 -->\n")
        out = self.inst("upgrade", self.proj, "--dry-run").stdout
        self.assertIn("would be updated", out)
        self.assertNotIn("v2", self.read(CMD))
        self.assertEqual(self.read(MANIFEST), before)

    def test_upgrade_says_which_version_it_came_from(self):
        old = self.read("VERSION", self.pkg).strip()
        self.inst("install", self.proj)
        self.write("VERSION", "9.9.9\n", self.pkg)
        for args in (("--dry-run",), ()):
            self.assertIn(f"framework {old} -> 9.9.9 (", self.inst("upgrade", self.proj, *args).stdout, args or "a real upgrade")
        self.assertEqual(json.loads(self.read(MANIFEST))["version"], "9.9.9")

    def test_upgrade_never_overwrites_a_project_file_at_a_path_the_package_newly_ships(self):
        self.inst("install", self.proj)
        self.write(".claude/commands/aidlc-shiny.md", "mine\n")
        self.write("framework/.claude/commands/aidlc-shiny.md", "the package's\n", root=self.pkg)
        out = self.inst("upgrade", self.proj).stdout
        self.assertIn("it was already yours", out)
        self.assertEqual(self.read(".claude/commands/aidlc-shiny.md"), "mine\n")
        self.assertEqual(self.read(".claude/commands/aidlc-shiny.md.new"), "the package's\n")

    def test_upgrade_removes_files_the_package_dropped_unless_edited_and_respects_deletions(self):
        self.inst("install", self.proj)
        gone = ".claude/commands/aidlc-gate.md"
        os.remove(os.path.join(self.pkg, "framework", gone))
        os.remove(os.path.join(self.proj, CMD))             # the user does not want this command
        out = self.inst("upgrade", self.proj).stdout
        self.assertIn(f"removed  {gone}", out)
        self.assertFalse(self.exists(gone))
        self.assertFalse(self.exists(CMD), "a file you deleted stays deleted")
        self.inst("upgrade", self.proj, "--restore")
        self.assertTrue(self.exists(CMD), "--restore brings it back")

    def test_uninstall_removes_what_it_installed_and_keeps_project_files(self):
        self.write(".claude/CLAUDE.md", "# Shop\n")
        self.inst("install", self.proj)
        run([sys.executable, ".claude/skills/aidlc-workflow-status/scripts/aidlc_status.py"], self.proj)  # writes .pyc
        self.write(CMD, "edited\n")
        self.release(CMD, "<!-- v2 -->\n")
        self.inst("upgrade", self.proj)
        out = self.inst("uninstall", self.proj, "--keep-modified").stdout
        self.assertIn("kept 1 you edited", out)
        self.assertEqual(self.read(CMD), "edited\n")
        self.assertFalse(self.exists(CMD + ".new"))
        self.assertFalse(self.exists(MANIFEST))
        self.assertFalse(self.exists(".claude/skills/aidlc-workflow-status"), "no __pycache__ left behind")
        self.assertEqual(self.read(".claude/CLAUDE.md"), "# Shop\n", "the managed block is gone, the user's text stays")
        self.assertTrue(self.exists("aidlc/config.toml"), "project files are the user's")

    def test_a_profile_adds_files_over_the_core_and_appends_to_the_scaffolded_config(self):
        self.write("profiles/acme/.claude/skills/acme-check/SKILL.md", "---\nname: acme-check\ndescription: x\n---\n", root=self.pkg)
        self.write("profiles/acme/config.append.toml", "[contract]\nchecks = [\"acme-check\"]\n", root=self.pkg)
        self.assertIn("acme", self.inst("list").stdout)
        self.inst("install", self.proj, "--profile", "acme")
        self.assertTrue(self.exists(".claude/skills/acme-check/SKILL.md"))
        self.assertFalse(self.exists("config.append.toml"), "the config fragment is not installed as a file")
        self.assertIn('checks = ["acme-check"]', self.read("aidlc/config.toml"))
        self.assertEqual(json.loads(self.read(MANIFEST))["profile"], "acme")
        self.write("profiles/acme/.claude/skills/acme-check/extra.md", "new\n", root=self.pkg)
        self.assertIn("new      .claude/skills/acme-check/extra.md", self.inst("upgrade", self.proj).stdout)

    def test_an_unknown_profile_is_refused(self):
        p = self.inst("install", self.proj, "--profile", "nope", check=False)
        self.assertNotEqual(p.returncode, 0)

    # without a clone
    def alone(self, *args, piped=True, env=None, bin_=None):
        """Run install.py with no package beside it: piped into python, or saved to a folder of its own."""
        base = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "AIDLC_REPO", "AIDLC_ARCHIVE")}
        base.update({"TMPDIR": self.scratch(), **(env or {})})
        if bin_:
            base["PATH"] = bin_ + os.pathsep + base["PATH"]
        src = os.path.join(self.pkg, "install.py")
        if piped:
            with open(src, "rb") as f:
                return subprocess.run([sys.executable, "-", *args], cwd=self.proj, stdin=f, capture_output=True, text=True, env=base)
        os.makedirs(os.path.join(self.tmp, "dl"), exist_ok=True)
        shutil.copy(src, os.path.join(self.tmp, "dl", "aidlc-install.py"))
        return subprocess.run([sys.executable, os.path.join(self.tmp, "dl", "aidlc-install.py"), *args], cwd=self.proj, capture_output=True, text=True, env=base)

    def test_install_upgrade_and_uninstall_work_with_nothing_but_the_script(self):
        env = {"AIDLC_ARCHIVE": self.archive()}
        p = self.alone("install", ".", "--ci", env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("ok   framework", p.stdout)
        self.assertTrue(self.exists(".claude/skills/aidlc-workflow-status/SKILL.md"))
        self.assertTrue(self.exists(".github/workflows/aidlc.yml"))
        self.assertFalse([f for f in json.loads(self.read(MANIFEST))["files"] if f.endswith(".pyc")])
        self.assertEqual(os.listdir(self.scratch()), [], "the download is deleted")
        self.release(CMD, "<!-- v2 -->\n")
        p = self.alone("upgrade", ".", piped=False, env={"AIDLC_ARCHIVE": self.archive()})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("v2", self.read(CMD))
        self.assertIn("from tamnk74/aidlc-framework@v9", self.alone("install", ".", "--force", "--ref", "v9", env=env).stdout + self.inst("status", self.proj).stdout)
        self.assertEqual(self.alone("uninstall", ".", env=env).returncode, 0)
        self.assertFalse(self.exists(MANIFEST))

    def test_a_failure_leaves_the_project_untouched_and_passes_on_its_exit_code(self):
        before = sorted(os.listdir(self.proj))
        bad = os.path.join(self.tmp, "bad.tar.gz")
        with open(bad, "w") as f:
            f.write('{"message": "Not Found"}')
        self.assertIn("not a usable archive", self.alone("install", ".", env={"AIDLC_ARCHIVE": bad}).stderr)
        shutil.rmtree(os.path.join(self.pkg, "framework"))
        self.assertIn("does not hold the framework", self.alone("install", ".", env={"AIDLC_ARCHIVE": self.archive()}).stderr)
        for ref in ("", "../x", "a b", "-x"):
            self.assertNotEqual(self.alone("install", ".", f"--ref={ref}").returncode, 0, ref)
        self.assertEqual(sorted(os.listdir(self.proj)), before)
        self.assertEqual(os.listdir(self.scratch()), [])

    def test_an_archive_cannot_write_outside_its_folder(self):
        bad = [("top/framework/../../../../escaped.txt", b"x"), ("top/framework/.claude/../../../escaped.txt", b"x"), ("top/other/file.txt", b"x")]
        p = self.alone("install", ".", env={"AIDLC_ARCHIVE": self.archive(top="top", extra=bad)})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        found = [os.path.join(d, f) for d, _, fs in os.walk(self.tmp) for f in fs if f == "escaped.txt"]
        self.assertEqual(found, [])

    def test_the_token_is_sent_to_github_and_not_to_where_it_redirects(self):
        import http.server, threading
        seen = []

        class Server(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers.get("Authorization")))
                self.send_response(302 if self.path == "/a" else 200)
                if self.path == "/a":
                    self.send_header("Location", "/b")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), Server)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        run([sys.executable, "-c", f"import install; assert install.get('http://127.0.0.1:{srv.server_port}/a', 'tok') == b'ok'"], self.pkg)
        self.assertEqual(seen, [("/a", "Bearer tok"), ("/b", None)])

    def test_a_private_repository_is_read_through_gh_and_a_refusal_says_what_was_tried(self):
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        offline = {**OFFLINE, "AIDLC_REPO": "me/fork"}
        def gh(body):
            with open(os.path.join(bin_, "gh"), "w") as f:
                f.write("#!/bin/sh\n" + body)
            os.chmod(os.path.join(bin_, "gh"), 0o755)
        gh(f'echo "$@" > {self.tmp}/gh.log\ncat {self.archive()}\n')
        p = self.alone("install", ".", "--ref", "feat/x", env=offline, bin_=bin_)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(os.path.join(self.tmp, "gh.log")) as f:
            self.assertEqual(f.read().strip(), "api repos/me/fork/tarball/feat/x")
        gh('echo "gh: Not Found (HTTP 404)" >&2\nexit 1\n')
        p = self.alone("upgrade", ".", "--ref", "feat/x", env={**offline, "GH_TOKEN": "secret-token"}, bin_=bin_)
        self.assertEqual(p.returncode, 1)
        for part in ("without signing in:", "with GH_TOKEN / GITHUB_TOKEN:", "with gh: gh: Not Found (HTTP 404)", "gh auth login"):
            self.assertIn(part, p.stderr)
        self.assertNotIn("secret-token", p.stdout + p.stderr)

    # status: the latest release
    def test_status_compares_with_the_latest_release_and_not_with_the_package(self):
        self.released("v0.2.0", "v0.1.0")
        self.installed_as("0.2.0")
        self.write("VERSION", "0.3.0-dev\n", root=self.pkg)        # the package, as `main` is between releases
        out = self.inst("status", self.proj).stdout
        self.assertIn("latest release is v0.2.0  (current)", out)
        self.released("v0.2.0", "v0.10.0", "v0.9.0", "nightly", "v1.0.0-rc.1")
        self.assertIn("latest release is v0.10.0  -> run `upgrade --ref v0.10.0`", self.inst("status", self.proj).stdout)

    def test_status_places_an_unreleased_copy_before_its_release_and_after_the_one_before(self):
        self.released("v0.2.0")
        self.assertIn("latest release is v0.2.0  (yours is newer: not released yet)", self.installed_as("0.3.0-dev"))
        self.released("v0.3.0")
        self.assertIn("-> run `upgrade --ref v0.3.0`", self.inst("status", self.proj).stdout)

    def test_status_alone_downloads_no_package_and_with_a_ref_compares_with_that_version(self):
        self.released("v0.1.0")
        self.installed_as("0.2.0")
        p = self.alone("status", ".", env=OFFLINE)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("Fetching", p.stdout)
        self.assertIn("latest release is v0.1.0", p.stdout)
        p = self.alone("status", ".", "--ref", "v0.2.0", env={"AIDLC_ARCHIVE": self.archive()})
        self.assertIn("package is 0.2.0  (current)", p.stdout)
        self.write("VERSION", "0.4.0\n", root=self.pkg)
        p = self.alone("status", ".", "--ref", "v0.4.0", env={"AIDLC_ARCHIVE": self.archive()})
        self.assertIn("package is 0.4.0  -> run `upgrade --ref v0.4.0`", p.stdout)

    def test_status_reads_the_releases_of_a_private_repository_and_says_when_it_cannot(self):
        self.installed_as("0.2.0")
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        offline = {**OFFLINE, "AIDLC_REPO": "me/fork", "AIDLC_RELEASES": ""}
        def gh(body):
            with open(os.path.join(bin_, "gh"), "w") as f:
                f.write("#!/bin/sh\n" + body)
            os.chmod(os.path.join(bin_, "gh"), 0o755)
        gh(f"""echo "$@" > {self.tmp}/gh.log\necho '[{{"ref": "refs/tags/v0.2.0"}}]'\n""")
        self.assertIn("latest release is v0.2.0  (current)", self.alone("status", ".", env=offline, bin_=bin_).stdout)
        with open(os.path.join(self.tmp, "gh.log")) as f:
            self.assertEqual(f.read().strip(), "api repos/me/fork/git/matching-refs/tags/v")
        gh('echo "gh: Not Found (HTTP 404)" >&2\nexit 1\n')
        p = self.alone("status", ".", env={**offline, "GH_TOKEN": "secret-token"}, bin_=bin_)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for part in ("installed 0.2.0", "the latest release could not be read", "with gh: gh: Not Found (HTTP 404)", "framework files:"):
            self.assertIn(part, p.stdout)
        self.assertNotIn("secret-token", p.stdout + p.stderr)

    # install and upgrade: the latest release
    def published(self, number, mark):
        """What GitHub serves for the release `number`, through a `gh` that stands in for it. Returns how to run against it."""
        self.write("VERSION", number + "\n", root=self.pkg)
        self.release(CMD, mark)
        served = shutil.move(self.archive(), os.path.join(self.tmp, "served.tar.gz"))
        bin_ = os.path.join(self.tmp, "bin")
        self.write("gh", f'#!/bin/sh\necho "$@" >> "{self.tmp}/gh.log"\ncat "{served}"\n', bin_)
        os.chmod(os.path.join(bin_, "gh"), 0o755)
        env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "AIDLC_REPO", "AIDLC_ARCHIVE")}
        env.update({**OFFLINE, "TMPDIR": self.scratch(),
                    "PATH": bin_ + os.pathsep + os.environ["PATH"]})
        return env

    def clone(self, env, *args):
        """install.py run from a clone, as it is, with nothing added."""
        return subprocess.run([sys.executable, os.path.join(self.pkg, "install.py"), *args], cwd=self.tmp, capture_output=True, text=True, env=env)

    def test_upgrade_without_a_ref_installs_the_latest_release_and_not_the_clone(self):
        self.inst("install", self.proj)
        env = self.published("0.3.0", "<!-- released -->\n")
        self.released("v0.2.0", "v0.3.0")
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        self.write("VERSION", "0.4.0-dev\n", root=self.pkg)
        self.release(CMD, "<!-- unreleased -->\n")
        p = self.clone(env, "upgrade", self.proj)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("released", self.read(CMD))
        self.assertNotIn("unreleased", self.read(CMD))
        self.assertEqual(json.loads(self.read(MANIFEST))["from"], "tamnk74/aidlc-framework@v0.3.0")
        self.assertIn("tarball/v0.3.0", self.read("gh.log", self.tmp))
        p = self.clone(env, "upgrade", self.proj, "--local")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("unreleased", self.read(CMD))

    def test_install_without_a_ref_installs_the_latest_release_and_not_the_clone(self):
        env = self.published("0.3.0", "<!-- released -->\n")
        self.released("v0.2.0", "v0.3.0")
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        self.write("VERSION", "0.4.0-dev\n", root=self.pkg)
        self.release(CMD, "<!-- unreleased -->\n")
        p = self.clone(env, "install", "--name", "Corner Shop", self.proj)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("unreleased", self.read(CMD))
        self.assertEqual(json.loads(self.read(MANIFEST))["from"], "tamnk74/aidlc-framework@v0.3.0")
        self.assertIn("tarball/v0.3.0", self.read("gh.log", self.tmp))
        p = self.clone(env, "install", self.proj, "--force", "--local")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("unreleased", self.read(CMD))
        p = self.clone(env, "install", self.proj)                    # installed already: the usual answer, not "newer"
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("already has the framework installed", p.stderr)
        p = self.clone(env, "install", "--name", "Corner Shop", self.proj, "--force")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("has 0.4.0-dev, which is newer than the latest release v0.3.0", p.stderr)
        self.assertIn("unreleased", self.read(CMD))

    def test_install_writes_nothing_when_the_release_is_not_known_or_lacks_the_profile(self):
        self.write("profiles/acme/.claude/skills/acme-check/SKILL.md", "---\nname: acme-check\ndescription: x\n---\n", root=self.pkg)
        clone = os.path.join(self.tmp, "clone")
        shutil.copytree(self.pkg, clone)
        shutil.rmtree(os.path.join(self.pkg, "profiles"))            # the release never had it
        env = self.published("0.3.0", "<!-- released -->\n")
        shutil.rmtree(self.pkg)
        shutil.move(clone, self.pkg)
        before = sorted(os.listdir(self.proj))
        self.released("nightly")                                     # no vX.Y.Z tag
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        p = self.clone(env, "install", self.proj)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        for part in ("could not find the latest release", "nothing was changed", "--ref", "--local"):
            self.assertIn(part, p.stderr)
        self.released("v0.3.0")
        p = self.clone(env, "install", self.proj, "--profile", "acme")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("no profile 'acme'", p.stderr)
        self.assertIn("install --local", p.stderr)
        self.assertEqual(sorted(os.listdir(self.proj)), before)

    def test_upgrade_does_not_move_a_project_back_from_a_newer_version(self):
        self.installed_as("0.4.0-dev")
        env = self.published("0.3.0", "<!-- released -->\n")
        self.released("v0.3.0")
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        p = self.clone(env, "upgrade", self.proj)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("has 0.4.0-dev, which is newer than the latest release v0.3.0", p.stderr)
        self.assertNotIn("released", self.read(CMD))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "gh.log")), "nothing was downloaded")
        self.assertEqual(self.clone(env, "upgrade", self.proj, "--ref", "v0.3.0").returncode, 0)

    def test_upgrade_changes_nothing_when_the_latest_release_is_not_known(self):
        self.inst("install", self.proj)
        before = self.read(MANIFEST)
        env = self.published("0.3.0", "<!-- released -->\n")
        self.released("nightly")                                     # no vX.Y.Z tag
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        p = self.clone(env, "upgrade", self.proj)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        for part in ("could not find the latest release", "nothing was changed", "--ref", "--local"):
            self.assertIn(part, p.stderr)
        self.assertEqual(self.read(MANIFEST), before)

    def test_a_package_without_the_projects_profile_removes_none_of_its_files(self):
        self.write("profiles/acme/.claude/skills/acme-check/SKILL.md", "---\nname: acme-check\ndescription: x\n---\n", root=self.pkg)
        self.inst("install", self.proj, "--profile", "acme")
        shutil.rmtree(os.path.join(self.pkg, "profiles"))            # a release, or another clone, that never had it
        env = self.published("0.3.0", "<!-- released -->\n")
        self.released("v0.3.0")
        env["AIDLC_RELEASES"] = os.environ["AIDLC_RELEASES"]
        for args in ((), ("--ref", "v0.3.0"), ("--local",)):
            p = self.clone(env, "upgrade", self.proj, *args)
            self.assertEqual(p.returncode, 1, f"{args}: {p.stdout}{p.stderr}")
            self.assertIn("no profile 'acme'", p.stderr)
            self.assertTrue(self.exists(".claude/skills/acme-check/SKILL.md"), args)
            self.assertNotIn("released", self.read(CMD))

    def test_local_means_the_package_beside_the_installer(self):
        self.inst("install", self.proj)
        env = {"AIDLC_ARCHIVE": self.archive()}
        p = self.alone("upgrade", ".", "--local", env=env)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("--local", p.stderr)
        p = self.inst("upgrade", self.proj, "--ref", "v9", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("--local", p.stderr)

    # the guard hook
    SETTINGS = ".claude/settings.json"

    def guard_entries(self):
        return [e for e in json.loads(self.read(self.SETTINGS)).get("hooks", {}).get("PreToolUse", []) if "aidlc_guard.py" in json.dumps(e)]

    def test_the_guard_is_added_to_your_settings_once_works_as_registered_and_leaves_cleanly(self):
        mine = {"permissions": {"allow": ["Bash(ls)"]}, "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]}]}}
        self.write(self.SETTINGS, json.dumps(mine))
        self.inst("install", self.proj)
        self.inst("upgrade", self.proj)
        self.assertEqual(len(self.guard_entries()), 1)
        self.assertEqual(json.loads(self.read(self.SETTINGS))["permissions"], mine["permissions"])
        self.assertIn("guard: active", self.inst("status", self.proj).stdout)
        import re
        entry = self.guard_entries()[0]
        for tool, hit in (("Bash", True), ("Edit", True), ("Write", True), ("mcp__github__merge_pull_request", True), ("Read", False), ("TodoWrite", False)):
            self.assertEqual(bool(re.search(entry["matcher"], tool)), hit, tool)

        def hook():
            return subprocess.run(["sh", "-c", entry["hooks"][0]["command"]], cwd=self.tmp, capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": self.proj},
                                  input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": self.proj}))
        self.assertEqual(json.loads(hook().stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        os.remove(os.path.join(self.proj, ".claude/hooks/aidlc_guard.py"))
        self.assertEqual((hook().returncode, hook().stdout), (0, ""), "a missing file must not block every tool call")
        doctor = run([sys.executable, ".claude/skills/aidlc-workflow-status/scripts/aidlc_doctor.py", "--scope", "framework"], self.proj, check=False)
        self.assertEqual(doctor.returncode, 1)
        self.assertIn("nothing is guarded", doctor.stdout)
        self.inst("uninstall", self.proj)
        self.assertEqual(json.loads(self.read(self.SETTINGS)), mine)

    def test_the_guard_arrives_with_an_upgrade_and_stays_out_when_you_take_it_out(self):
        self.inst("install", self.proj)
        m = json.loads(self.read(MANIFEST))                    # as a version before the guard left it
        del m["guard"], m["files"][".claude/hooks/aidlc_guard.py"]
        self.write(MANIFEST, json.dumps(m))
        os.remove(os.path.join(self.proj, self.SETTINGS))
        os.remove(os.path.join(self.proj, ".claude/hooks/aidlc_guard.py"))
        self.assertIn("would add the guard", self.inst("upgrade", self.proj, "--dry-run").stdout)
        self.assertFalse(self.exists(self.SETTINGS))
        self.inst("upgrade", self.proj)
        self.assertEqual(len(self.guard_entries()), 1)
        self.write(self.SETTINGS, "{}")
        self.assertIn("kept out", self.inst("upgrade", self.proj).stdout)
        self.assertEqual(self.guard_entries(), [])
        self.assertIn("guard: NOT active", self.inst("status", self.proj).stdout)
        self.inst("upgrade", self.proj, "--restore")
        self.assertEqual(len(self.guard_entries()), 1)

    def test_settings_we_cannot_read_are_left_alone_and_said_so(self):
        self.write(self.SETTINGS, "{ // mine\n}")
        self.assertIn("the guard is NOT active", self.inst("install", self.proj).stdout)
        self.assertEqual(self.read(self.SETTINGS), "{ // mine\n}")

    def test_the_commit_check_is_added_when_asked_works_from_any_folder_and_leaves_cleanly(self):
        hook = os.path.join(self.proj, ".git/hooks/commit-msg")
        self.inst("install", self.proj)
        self.assertFalse(os.path.exists(hook))
        self.assertIn("commit check: off", self.inst("status", self.proj).stdout)
        self.assertIn("commit check on", self.inst("upgrade", self.proj, "--commit-hook").stdout)
        self.assertIn("commit check: on", self.inst("status", self.proj).stdout)
        self.write("src/index.ts", "export const x = 2;\n")
        commit = ["git", "-C", self.proj, "-c", "user.name=T", "-c", "user.email=t@example.test", "commit", "-aqm", "feat: x"]
        self.assertIn("names no task or defect", run(commit, self.tmp).stderr)          # warns, and commits
        self.write("aidlc/config.toml", self.read("aidlc/config.toml").replace('lane = "warn"', 'lane = "fail"'))
        self.write("src/index.ts", "export const x = 3;\n")
        self.assertEqual(run(commit, self.tmp, check=False).returncode, 1)
        self.inst("uninstall", self.proj)
        self.assertFalse(os.path.exists(hook))

    def commit(self, msg="feat: x", env=None, root=None):
        root = root or self.proj
        with open(os.path.join(root, "src/index.ts"), "a", encoding="utf-8") as f:
            f.write("export const y = 1;\n")
        run(["git", "-C", root, "add", "-A"], self.tmp)
        return subprocess.run(["git", "-C", root, "-c", "user.name=T", "-c", "user.email=t@example.test", "commit", "-qm", msg],
                              cwd=self.tmp, capture_output=True, text=True, env=env)

    def test_a_new_project_starts_with_strict_mode_off_and_the_commit_check_follows_it(self):
        self.inst("install", self.proj, "--commit-hook")
        where = lambda: run([sys.executable, os.path.join(self.proj, ".claude/skills/aidlc-workflow-status/scripts/aidlc_config.py"), "strict"],
                            self.proj).stdout.strip()
        self.assertEqual(where(), "off")
        self.assertEqual(self.commit().returncode, 0)
        self.write("aidlc/config.toml", self.read("aidlc/config.toml").replace("strict = false", "strict = true"))
        self.assertEqual(where(), "on (set in aidlc/config.toml)")
        r = self.commit()
        self.assertEqual(r.returncode, 1)
        self.assertIn("Refused: strict mode is on", r.stderr)
        self.assertEqual(self.commit("docs: only words\n\nTask: 001/T-404").returncode, 1, "a task that does not exist is no lane")

    def test_the_commit_check_never_blocks_without_python(self):
        self.inst("install", self.proj, "--commit-hook")
        self.write("aidlc/config.toml", self.read("aidlc/config.toml").replace('lane = "warn"', 'lane = "fail"'))
        bare = os.path.join(self.tmp, "bin")
        os.makedirs(bare)
        for tool in ("git", "sh"):
            os.symlink(shutil.which(tool), os.path.join(bare, tool))
        self.assertEqual(self.commit(env={**os.environ, "PATH": bare}).returncode, 0)
        with open(os.path.join(bare, "python3"), "w") as f:
            f.write("#!/bin/sh\nexit 1\n")                       # a shim that is there and does not work
        os.chmod(os.path.join(bare, "python3"), 0o755)
        self.assertEqual(self.commit(env={**os.environ, "PATH": bare}).returncode, 0)
        self.assertEqual(self.commit().returncode, 1)

    def test_a_hook_we_cannot_read_breaks_no_command(self):
        hook = os.path.join(self.proj, ".git/hooks/commit-msg")
        with open(hook, "wb") as f:
            f.write(b"#!/bin/sh\n# caf\xe9\nexit 0\n")
        self.assertIn("add this line to it", self.inst("install", self.proj, "--commit-hook").stdout)
        self.inst("status", self.proj)
        self.inst("uninstall", self.proj)
        self.assertTrue(os.path.exists(hook))

    def test_a_hooks_folder_of_your_choice_is_not_written_to(self):
        for where in ("/dev/null", os.path.join(self.tmp, "shared"), ".husky/_"):
            with self.subTest(where=where):
                run(["git", "config", "core.hooksPath", where], self.proj)
                out = self.inst("install", self.proj, "--commit-hook", "--force").stdout
                self.assertIn("add this line to " + (".husky/commit-msg" if "husky" in where else "it"), out)
                self.assertTrue(self.exists(MANIFEST))
                self.assertFalse(os.path.exists(os.path.join(self.tmp, "shared")))
                self.assertIn("commit check: off", self.inst("status", self.proj).stdout)
        self.write(".husky/commit-msg", [ln for ln in out.splitlines() if "aidlc_commit_msg.py" in ln and "f=" in ln][0].split(": ", 2)[-1])
        self.assertIn("commit check: on", self.inst("status", self.proj).stdout)

    def test_a_project_in_a_subfolder_is_checked_with_its_own_paths(self):
        mono = os.path.join(self.tmp, "mono")
        proj = os.path.join(mono, "apps", "my shop")
        shutil.copytree(os.path.join(self.proj, "src"), os.path.join(proj, "src"))
        run(["git", "init", "-q", "-b", "main"], mono)
        self.inst("install", proj, "--commit-hook")
        self.assertIn("names no task or defect", self.commit(root=proj).stderr)

    def test_a_commit_hook_of_your_own_is_left_alone(self):
        self.write(".git/hooks/commit-msg", "#!/bin/sh\nexit 0\n")
        self.assertIn("add this line to it", self.inst("install", self.proj, "--commit-hook").stdout)
        self.assertEqual(self.read(".git/hooks/commit-msg"), "#!/bin/sh\nexit 0\n")
        self.inst("uninstall", self.proj)
        self.assertTrue(self.exists(".git/hooks/commit-msg"))

    def test_no_guard_leaves_settings_out(self):
        self.assertIn("the guard is not active", self.inst("install", self.proj, "--no-guard").stdout)
        self.inst("upgrade", self.proj)
        self.assertFalse(self.exists(self.SETTINGS))

    # what a team meets on day one, per stack
    STACKS = {
        "node": {"package.json": json.dumps({"name": "n", "scripts": {"build": "tsc", "test": "vitest run", "lint": "eslint ."}})},
        "python": {"pyproject.toml": '[project]\nname = "p"\n[tool.ruff]\n'},
        "go": {"go.mod": "module example.test/g\n"},
        "rust": {"Cargo.toml": '[package]\nname = "r"\n'},
        "maven": {"pom.xml": "<project/>\n"},
    }

    def project(self, stack):
        self.proj = os.path.join(self.tmp, stack)
        os.makedirs(self.proj)
        for rel, text in self.STACKS[stack].items():
            self.write(rel, text)
        git = ["git", "-c", "user.name=T", "-c", "user.email=t@example.test"]
        run(["git", "init", "-q", "-b", "main"], self.proj)
        run(git + ["add", "-A"], self.proj)
        run(git + ["commit", "-qm", "init"], self.proj)
        self.inst("install", self.proj, "--ci")

    def script(self, path, *args, check=True):
        return run([sys.executable, f".claude/skills/{path}", *args], self.proj, check)

    def test_every_step_of_the_installed_ci_workflow_passes_on_a_new_project(self):
        for stack in self.STACKS:
            with self.subTest(stack=stack):
                self.project(stack)
                steps = re.findall(r"python3 (\.claude/skills/\S+\.py)([^\n]*)", self.read(".github/workflows/aidlc.yml"))
                self.assertGreaterEqual(len(steps), 5)
                for path, args in steps:
                    args = args.replace("origin/${{ github.base_ref }}", "main").replace("$GITHUB_STEP_SUMMARY", os.path.join(self.tmp, "summary.md"))
                    run(["bash", "-eo", "pipefail", "-c", f'"{sys.executable}" {path}{args}'], self.proj)

    def test_a_ci_step_with_a_pipe_can_still_fail(self):
        self.project("node")
        for step in self.read(".github/workflows/aidlc.yml").split("      - name: ")[1:]:
            if re.search(r"run: .*\| tee", step):
                self.assertIn("shell: bash", step, "GitHub's default shell has no pipefail")

    def test_g4_has_a_baseline_to_run_on_a_new_project(self):
        for stack, want in (("node", "npm run lint && npm test && npm run build"), ("python", "ruff check . && python3 -m pytest")):
            with self.subTest(stack=stack):
                self.project(stack)
                self.assertIn(f'baseline = "{want}"', self.read("aidlc/config.toml"))
                self.script("aidlc-workflow-status/scripts/aidlc_config.py", "new-feature", "demo", "--title", "Demo")
                out = self.script("aidlc-release-assurance/scripts/assurance_run.py", "--root", "001", "--dry-run").stdout
                self.assertIn(f"would run baseline: {want}", out)

    def test_adopt_reports_empty_safety_rules_and_a_missing_baseline_as_to_do(self):
        self.project("node")
        scan = lambda: {r["item"]: r for r in json.loads(self.script("aidlc-adopt/scripts/adopt_scan.py", "--format", "json").stdout)["items"]}
        self.assertEqual(scan()["safety rules"]["state"], "todo", "the scaffold has the headings, not the rules")
        self.assertEqual(scan()["commands"]["state"], "check")
        text = self.read(".claude/CLAUDE.md")
        text = text.replace("## Forbidden\n", "## Forbidden\n\n- NEVER log a credential.\n")
        self.write(".claude/CLAUDE.md", text)
        self.assertEqual(scan()["safety rules"]["state"], "todo", "Mandated is still empty")
        self.write(".claude/CLAUDE.md", text.replace("## Mandated\n", "## Mandated\n\n- ALWAYS validate input.\n"))
        self.assertEqual(scan()["safety rules"]["state"], "check")
        self.write("aidlc/config.toml", "\n".join(ln for ln in self.read("aidlc/config.toml").splitlines()
                                                 if not ln.startswith(("baseline =", "test ="))))
        self.assertIn("baseline", scan()["commands"]["detail"])
        self.assertEqual(scan()["commands"]["state"], "todo")

    def test_adopt_names_the_policy_decisions_nobody_made(self):
        self.project("node")
        scan = lambda: {r["item"]: r for r in json.loads(self.script("aidlc-adopt/scripts/adopt_scan.py", "--format", "json").stdout)["items"]}["policy"]
        self.assertEqual(scan()["state"], "check")
        self.assertIn("10 of 10 decisions rest on the framework's default: Policy owner;", scan()["detail"])
        text = self.read("docs/aidlc/policy.md")
        row = "| 1 | Policy owner | The Product Owner in `[people]` (default) | |"
        self.assertIn(row, text)
        self.write("docs/aidlc/policy.md", text.replace(row, "| 1 | Policy owner | Lan | Lan, 2026-01-05 |"))
        self.assertIn("9 of 10 decisions", scan()["detail"])
        self.assertNotIn("Policy owner", scan()["detail"])
        os.remove(os.path.join(self.proj, "docs/aidlc/policy.md"))
        self.assertIn("no docs/aidlc/policy.md, so the framework's defaults hold", scan()["detail"])

    def test_the_policy_and_its_template_list_the_same_decisions(self):
        def decisions(*path):
            with open(os.path.join(PKG, *path), encoding="utf-8") as f:
                return re.findall(r"(?m)^\| (\d+) \| ([^|]+?) \|", f.read())
        self.assertEqual(len(decisions("templates", "policy.md")), 10)
        self.assertEqual(decisions("templates", "policy.md"),
                         decisions("framework", ".claude", "skills", "aidlc-workflow-status", "references", "policy.md"))

    def test_the_doctor_notices_a_rule_explained_in_other_words_or_not_at_all(self):
        self.project("node")
        doctor, page = "aidlc-workflow-status/scripts/aidlc_doctor.py", ".claude/skills/aidlc-workflow-status/references/rules.md"
        self.script(doctor, "--scope", "framework")
        text = self.read(page)
        quote = re.search(r"(?m)^## R4 .+\n\n(> .+)$", text).group(1)
        for changed, said in ((text.replace(quote, quote + " Usually."), "rules.md quotes R4 differently from framework.md"),
                              (re.sub(r"(?ms)^## R4 .+?(?=^## R5 )", "", text), "rules.md has no section `## R4 ")):
            self.write(page, changed)
            p = self.script(doctor, "--scope", "framework", check=False)
            self.assertEqual(p.returncode, 1)
            self.assertIn(said, p.stdout)

    def test_the_principles_page_quotes_each_principle_as_the_rulebook_words_it(self):
        refs = os.path.join(PKG, "framework", ".claude", "skills", "aidlc-workflow-status", "references")
        with open(os.path.join(refs, "framework.md"), encoding="utf-8") as f:
            rulebook = f.read().split("## 1. Principles", 1)[1].split("\n## ", 1)[0]
        with open(os.path.join(refs, "principles.md"), encoding="utf-8") as f:
            page = f.read()
        stated = re.findall(r"(?ms)^\d\. \*\*(.+?)\.\*\* (.+?)(?=^\d\. |\Z)", rulebook)
        self.assertEqual(len(stated), 6)
        for title, wording in stated:
            said = re.search(rf"(?m)^### {re.escape(title)}\n\n> (.+)$", page)
            self.assertTrue(said, f"principles.md has no section `### {title}`")
            self.assertEqual(said.group(1).strip(), " ".join(wording.split()), title)

    def test_the_doctor_checks_the_names_cited_by_the_maturity_and_capability_pages(self):
        self.project("node")
        doctor, refs = "aidlc-workflow-status/scripts/aidlc_doctor.py", ".claude/skills/aidlc-workflow-status/references"
        self.script(doctor, "--scope", "framework")
        for page, wrong, said in (("maturity.md", "`no_such_check.py`", "maturity.md cites the script no_such_check.py"),
                                  ("capabilities.md", "`aidlc-no-such-skill`", "capabilities.md names `aidlc-no-such-skill`")):
            text = self.read(f"{refs}/{page}")
            self.write(f"{refs}/{page}", text + wrong + "\n")
            p = self.script(doctor, "--scope", "framework", check=False)
            self.assertEqual(p.returncode, 1)
            self.assertIn(said, p.stdout)
            self.write(f"{refs}/{page}", text)

    def test_g3_reads_pull_requests_on_github_and_records_elsewhere(self):
        for remote, want in (("git@github.com-me:o/r.git", "pull_request"), ("https://gitlab.example.test/o/r.git", "record"), ("", "record")):
            with self.subTest(remote=remote):
                proj = os.path.join(self.tmp, "r" + str(len(remote)))
                os.makedirs(proj)
                run(["git", "init", "-q", "-b", "main"], proj)
                if remote:
                    run(["git", "remote", "add", "origin", remote], proj)
                self.inst("install", proj)
                with open(os.path.join(proj, "aidlc/config.toml"), encoding="utf-8") as f:
                    self.assertIn(f'[review]\nsource = "{want}"', f.read())

    def test_every_documented_command_is_installed_and_the_doctor_notices_one_that_is_not(self):
        self.project("node")
        self.assertTrue(self.exists(".claude/commands/aidlc.md"))
        doctor = "aidlc-workflow-status/scripts/aidlc_doctor.py"
        self.script(doctor, "--scope", "framework")
        os.remove(os.path.join(self.proj, ".claude/commands/aidlc.md"))
        p = self.script(doctor, "--scope", "framework", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("docs/aidlc/COMMANDS.md tells people to type /aidlc,", p.stdout)


NODE = os.environ.get("NODE") or shutil.which("node") or ""
NODE_IS = tuple(map(int, re.findall(r"\d+", run([NODE, "--version"], PKG).stdout)[:2])) if NODE else (0, 0)


@unittest.skipIf(NODE_IS < (22, 13), "needs Node.js 22.13 or newer")
class NodeVersion(Project):
    """A project with the Node.js scripts. A `python3` first on the PATH notes every call, so a script that needs it is found out."""
    WS = ".claude/skills/aidlc-workflow-status/scripts/"

    def setUp(self):
        super().setUp()
        bin_ = os.path.join(self.tmp, "nopython")
        self.asked = os.path.join(self.tmp, "python-was-asked")
        for name in ("python3", "python"):
            self.write(name, f'#!/bin/sh\necho "$0 $@" >> "{self.asked}"\nexit 99\n', bin_)
            os.chmod(os.path.join(bin_, name), 0o755)
        was = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", was)
        os.environ["PATH"] = os.pathsep.join([bin_, os.path.dirname(NODE), was])

    def node(self, *args, check=True):
        local = ["--local"] if args[0] in ("install", "upgrade") else []
        return run([NODE, os.path.join(self.pkg, "install.mjs"), *args, *local], self.tmp, check)

    def files(self, root=None):
        root = root or self.proj
        return sorted(os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs if f"{os.sep}.git{os.sep}" not in d + os.sep)

    def no_python(self):
        self.assertFalse(os.path.exists(self.asked), os.path.exists(self.asked) and open(self.asked).read())

    def test_a_project_gets_only_node_scripts_and_never_asks_for_python(self):
        out = self.node("install", self.proj, "--ci", "--commit-hook").stdout
        self.assertIn("ok   config", out)
        self.assertIn("ok   framework", out)
        self.assertEqual([f for f in self.files() if f.endswith((".py", ".pyc")) or "/tests/" in f], [])
        self.assertIn("node scripts", self.node("status", self.proj).stdout)
        texts = [f for f in self.files() if f.endswith((".md", ".toml", ".yml", ".json"))]
        calls = [f"{f}: {ln.strip()[:120]}" for f in texts for ln in self.read(f).splitlines() if re.search(r"\bpython3? [^|`]*(\.claude|\$[A-Z])|setup-python", ln)]
        self.assertEqual(calls, [])
        for s in ("aidlc_status", "aidlc_doctor", "aidlc_config"):
            run([NODE, self.WS + s + ".mjs", *(["validate"] if s == "aidlc_config" else [])], self.proj)
        steps = re.findall(r"node (\.claude/skills/\S+\.mjs)", self.read(".github/workflows/aidlc.yml"))
        self.assertTrue(steps)
        self.assertEqual([s for s in steps if not self.exists(s)], [])
        self.node("upgrade", self.proj)
        self.no_python()

    def test_the_guard_and_the_commit_check_run_on_node(self):
        self.node("install", self.proj, "--commit-hook")
        hook = json.loads(self.read(".claude/settings.json"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        call = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": self.proj}
        p = subprocess.run(["sh", "-c", hook], input=json.dumps(call), capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": self.proj})
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"], "deny", p.stdout + p.stderr)
        self.write("src/index.ts", "export const x = 2;\n")
        run(["git", "add", "-A"], self.proj)
        p = run(["git", "-c", "user.name=T", "-c", "user.email=t@example.test", "commit", "-m", "feat: two"], self.proj)
        self.assertIn("product code (Tier", p.stderr)
        self.no_python()

    def test_an_upgrade_switches_a_project_and_back(self):
        self.inst("install", self.proj, "--ci", "--commit-hook", "--runtime", "python")
        run(["git", "add", ".github"], self.proj)
        doctor, guard = self.WS + "aidlc_doctor", ".claude/hooks/aidlc_guard"
        cfg = json.loads(self.read(".claude/settings.json"))
        cfg["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] = 7
        self.write(".claude/settings.json", json.dumps(cfg))
        self.write(self.WS + "aidlc_run.py", self.read(self.WS + "aidlc_run.py") + "# mine\n")
        os.remove(os.path.join(self.proj, self.WS + "aidlc_curate.py"))
        self.assertIn("would change from python3 to node", self.inst("upgrade", self.proj, "--runtime", "node", "--dry-run").stdout)
        self.assertTrue(self.exists(doctor + ".py"))
        out = self.inst("upgrade", self.proj, "--runtime", "node").stdout
        self.assertIn("changed from python3 to node", out)
        self.assertIn("still run the old scripts: .github/workflows/aidlc.yml\n", out)
        self.assertIn("aidlc_run.py: no longer in the framework, but you edited it; kept", out)
        self.assertTrue(self.exists(doctor + ".mjs") and self.exists(guard + ".mjs"))
        self.assertFalse(self.exists(doctor + ".py") or self.exists(guard + ".py"))
        self.assertFalse(self.exists(self.WS + "aidlc_curate.mjs"), "a script you deleted stays deleted")
        hook = json.loads(self.read(".claude/settings.json"))["hooks"]["PreToolUse"]
        self.assertEqual(len(hook), 1)
        self.assertEqual((hook[0]["hooks"][0]["timeout"], "node \"$CLAUDE" in hook[0]["hooks"][0]["command"]), (7, True))
        self.assertIn('node "$f"', self.read(".git/hooks/commit-msg"))
        self.assertIn("commit check: on", self.node("status", self.proj).stdout)
        self.assertNotIn("changed from", self.inst("upgrade", self.proj).stdout, "an upgrade keeps what the project has")
        self.assertTrue(self.exists(doctor + ".mjs"))
        self.node("upgrade", self.proj, "--runtime", "python")
        self.assertTrue(self.exists(doctor + ".py"))
        self.assertEqual([f for f in self.files() if f.endswith(".mjs")], [])
        self.assertIn('python3 "$f"', self.read(".git/hooks/commit-msg"))

    def test_both_installers_write_the_same_project(self):
        for runtime in ("python", "node"):
            both = []
            for start in ([sys.executable, os.path.join(self.pkg, "install.py")], [NODE, os.path.join(self.pkg, "install.mjs")]):
                proj = os.path.join(self.tmp, f"{runtime}{len(both)}", "shop")
                shutil.copytree(self.proj, proj)
                subprocess.run([*start, "install", proj, "--ci", "--runtime", runtime, "--local"], capture_output=True, text=True, check=True)
                both.append({f: open(os.path.join(proj, f), "rb").read() for f in self.files(proj) if "__pycache__" not in f and f != MANIFEST})
                both[-1]["checksums"] = json.loads(self.read(MANIFEST, proj))["files"]
            self.assertEqual(sorted(both[0]), sorted(both[1]))
            self.assertEqual([f for f in both[0] if both[0][f] != both[1][f]], [])

    def test_it_installs_with_nothing_but_the_script(self):
        env = {**{k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "AIDLC_REPO")}, "AIDLC_ARCHIVE": self.archive(), "TMPDIR": self.scratch()}
        with open(os.path.join(self.pkg, "install.mjs"), "rb") as f:
            p = subprocess.run([NODE, "-", "install", "."], cwd=self.proj, stdin=f, capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("ok   framework", p.stdout)
        self.assertEqual(os.listdir(self.scratch()), [], "the download is deleted")
        self.no_python()

    def test_the_token_stays_with_github_on_node_too(self):
        import http.server, threading
        seen = []

        class Server(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers.get("Authorization")))
                self.send_response(302 if self.path == "/a" else 200)
                if self.path == "/a":
                    self.send_header("Location", "/b")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), Server)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        script = f"const $ = (await import('./node/{self.WS}aidlc_rt.mjs')).default, r = $.std.urllib.request; const q = r.Request('http://127.0.0.1:{srv.server_port}/a'); " \
                 "q.add_unredirected_header('Authorization', 'Bearer tok'); process.stdout.write(r.urlopen(q).read())"
        self.assertEqual(run([NODE, "--input-type=module", "-e", script], self.pkg).stdout, "ok")
        self.assertEqual(seen, [("/a", "Bearer tok"), ("/b", None)])


class NodeFiles(unittest.TestCase):
    def test_the_node_scripts_are_what_the_python_scripts_give(self):
        p = run([sys.executable, os.path.join(PKG, "tools", "to_node.py"), "--check"], PKG, check=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


class InstalledFramework(unittest.TestCase):
    """The framework's own suites, run from an installed copy (they expect a project around them)."""

    def test_every_suite_passes_in_an_installed_project_for_each_profile(self):
        for profile in ["generic"] + sorted(os.listdir(os.path.join(PKG, "profiles")) if os.path.isdir(os.path.join(PKG, "profiles")) else []):
            args = () if profile == "generic" else ("--profile", profile)
            with self.subTest(profile=profile):
                tmp = tempfile.mkdtemp(prefix="aidlc-suites-")
                self.addCleanup(shutil.rmtree, tmp)
                proj = os.path.join(tmp, "shop")
                os.makedirs(proj)
                with open(os.path.join(proj, "package.json"), "w", encoding="utf-8") as f:
                    f.write(json.dumps({"name": "shop", "scripts": {"test": "vitest run"}}))
                run(["git", "init", "-q", "-b", "main"], proj)
                run([sys.executable, os.path.join(PKG, "install.py"), "install", proj, *args, "--local"], tmp)
                suites = sorted(glob_tests(proj))
                self.assertTrue(suites, "no test suites were installed")
                for t in suites:
                    p = run([sys.executable, t], proj, check=False)
                    self.assertEqual(p.returncode, 0, f"{profile}: {os.path.relpath(t, proj)}\n{p.stdout}\n{p.stderr}"[-3000:])


def glob_tests(proj):
    for d, _dirs, files in os.walk(os.path.join(proj, ".claude", "skills")):
        if os.path.basename(d) == "tests":
            for f in files:
                if f.startswith("test_") and f.endswith(".py"):
                    yield os.path.join(d, f)


class Generic(unittest.TestCase):
    def test_the_repository_names_no_product(self):
        """Nothing in the package is specific to one product, stack or port (this test file holds the patterns)."""
        import re
        bad = re.compile("kes" + "trel|KES" + "TREL_|\\b742[01]\\b|guard(?:Write|Delete|CloudWrite)|\\bk3s\\b|kubeconfig|\\bGKE\\b|kubectl|Kubernetes|"
                         "gcloud|Google Cloud|Cloud Run|Cloud SQL", re.I)
        hits = []
        for d, dirs, files in os.walk(PKG):
            dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", "node_modules", "dist", ".astro", "generated")]
            for f in files:
                p = os.path.join(d, f)
                if os.path.relpath(p, PKG) == os.path.join("tests", "test_install.py") or f == "learned-rules.md":
                    continue
                try:
                    with open(p, encoding="utf-8") as fh:
                        text = fh.read()
                except UnicodeDecodeError:
                    continue
                for i, ln in enumerate(text.splitlines(), 1):
                    if bad.search(ln):
                        hits.append(f"{os.path.relpath(p, PKG)}:{i}: {ln.strip()[:100]}")
        self.assertEqual(hits, [], "\n".join(hits[:20]))

    def test_no_instruction_or_template_assumes_the_first_products_tooling(self):
        import re
        bad = re.compile(r"\./init\.sh|\bgcp-|/gcp/|server/kube|\bcluster-(read|write)\b|`pnpm (start|e2e|test)")
        hits = []
        for d, _dirs, files in os.walk(os.path.join(PKG, "framework")):
            for f in files:
                if f.endswith(".md"):
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        hits += [f"{f}:{i}: {ln.strip()[:100]}" for i, ln in enumerate(fh, 1) if bad.search(ln)]
        self.assertEqual(hits, [], "\n".join(hits[:20]))


if __name__ == "__main__":
    unittest.main()
