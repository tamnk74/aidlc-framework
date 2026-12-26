#!/usr/bin/env python3
"""Tests for the guard hook (.claude/hooks/aidlc_guard.py). Run: python3 test_guard.py

Each test sends the hook the JSON Claude Code sends and reads its answer. Nothing here runs the commands.
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

HOOK = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "hooks", "aidlc_guard.py"))
LOG = "aidlc/specs/001-demo/gates.md"
HEAD = "# Gate log\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n"
ROW = "| G1 | 2026-01-02 | approved | Lan (PO) | cycle 1 | brief | |\n"


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="aidlc-guard-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.write("aidlc/config.toml", '[project]\ndefault_branch = "main"\n')
        self.write(LOG, HEAD + ROW)
        self.write("docs/gates.md", "a page\n")
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "init")
        self.git("checkout", "-q", "-b", "feat/x")

    def write(self, rel, text):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", "-C", self.tmp, "-c", "user.name=T", "-c", "user.email=t@example.test", *args], check=True, capture_output=True)

    def call(self, tool, ti, **more):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti,
                           "cwd": self.tmp, "permission_mode": "default", **more}), capture_output=True, text=True, env=env)
        self.assertEqual((p.returncode, p.stderr), (0, ""), ti)
        if not p.stdout:
            return "", ""
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        return out["permissionDecision"], out["permissionDecisionReason"]

    def sh(self, command, **more):
        return self.call("Bash", {"command": command}, **more)[0]

    def each(self, want, commands, **more):
        for c in commands:
            with self.subTest(command=c):
                self.assertEqual(self.sh(c, **more), want)

    # push, pull requests, tags
    def test_pushes_are_denied_however_they_are_written(self):
        self.each("deny", ["git push", "git push origin HEAD", "git -C . push --force", "git --no-pager -c a.b=c push", "npm test && git push",
                           "npm test; (git push)", "npm test\ngit push", "GIT_TRACE=1 git push", "sudo -E git push", "timeout 30 git push",
                           "bash -c 'git push origin x'", "sh -lc \"cd a && git push\"", "eval 'git push'", "echo $(git push)", 'echo "$(git push 2>&1)"',
                           "if true; then git push; fi", "/usr/bin/git push", "git \\\n push", "bash <<EOF\ngit push\nEOF",
                           "python3 -c \"import subprocess; subprocess.run(['git', 'push'])\"", "git -c alias.p=push p",
                           "env -u A git push", "sudo -u me git push", "xargs -n 1 git push", "git subtree push --prefix d origin x", "git push&"])

    def test_text_about_a_push_is_not_a_push(self):
        self.each("", ["git commit -m 'feat: push notifications; git push later'", "echo 'run git push yourself'", "grep -rn 'git push' docs",
                       "cat > notes.md <<'EOF'\ngit push\nit's fine\nEOF", "git commit -m \"$(cat <<'EOF'\nfix: don't git push\n\nTask: 001/T-001\nEOF\n)\"",
                       "git log --oneline | head", "git stash push -m wip", "git status", "git commit -qm wip", "git fetch origin", "ls push"])

    def test_merging_or_approving_a_pull_request_is_denied(self):
        self.each("deny", ["gh pr merge 12 --squash", "gh pr review 12 --approve", "glab mr merge 3", "glab mr approve 3", "gh release create v1",
                           "gh api -X PUT repos/o/r/pulls/12/merge", "gh api repos/o/r/pulls/12/reviews -f event=APPROVE"])
        self.each("", ["gh pr create --fill", "gh pr view 12", "gh pr review 12 --comment -b hi", "gh api repos/o/r/pulls/12/reviews", "gh release list"])
        self.assertEqual(self.call("mcp__github__merge_pull_request", {"number": 1})[0], "deny")
        self.assertEqual(self.call("mcp__github__get_pull_request", {"number": 1})[0], "")

    def test_tags_are_listed_not_made(self):
        self.each("deny", ["git tag v1.0.0", "git tag -a v1 -m x", "git tag -d v1"])
        self.each("", ["git tag", "git tag --list 'v*'", "git tag -l", "git tag --sort=-creatordate"])

    # merges
    def test_a_merge_into_the_default_branch_asks_and_one_into_a_feature_branch_does_not(self):
        self.each("", ["git merge main", "git merge --abort", "git checkout main", "git branch -D old"])
        self.each("ask", ["git checkout main && git merge --ff-only feat/x", "git switch main; git merge feat/x", "git branch -f main feat/x",
                          "git update-ref refs/heads/main feat/x", "git fetch . feat/x:main", "git checkout -B main feat/x"])
        self.git("checkout", "-q", "main")
        self.each("ask", ["git merge --ff-only feat/x"])
        self.each("", ["git merge --abort", "git checkout -b feat/y && git merge feat/x"])

    # the gate log
    def test_editing_the_gate_log_asks_and_shows_the_row(self):
        path = os.path.join(self.tmp, LOG)
        g2 = "| G2 | 2026-01-03 | approved | Minh | UOW-1 | x | |"
        for tool, ti in (("Edit", {"file_path": path, "old_string": ROW, "new_string": ROW + g2}), ("Write", {"file_path": path, "content": HEAD + ROW + g2})):
            d, why = self.call(tool, ti)
            self.assertEqual(d, "ask")
            self.assertIn("records: " + g2, why)
            self.assertNotIn("Lan", why, "a row that was there already is not news")
        d, why = self.call("Edit", {"file_path": path, "old_string": ROW, "new_string": ROW.replace("Lan", "Minh")})
        self.assertIn("REMOVES OR REWRITES: | G1 | 2026-01-02 | approved | Lan", why)
        self.assertEqual(self.call("Write", {"file_path": os.path.join(self.tmp, "docs/gates.md"), "content": "x"})[0], "")
        self.assertEqual(self.call("Write", {"file_path": os.path.join(self.tmp, "src/a.py"), "content": "gates.md"})[0], "")

    def test_the_shell_reads_the_gate_log_and_never_writes_it(self):
        self.each("deny", [f"echo '{ROW.strip()}' >> {LOG}", f"cat x > {LOG}", f"echo x | tee -a {LOG}", f"sed -i 's/a/b/' {LOG}", f"cp x {LOG}",
                           f"mv x {LOG}", f"rm {LOG}", "cd aidlc/specs/001-demo && echo x >> gates.md", "echo x >> aidlc/specs/*/gates.md",
                           'F=aidlc/specs/001-demo; echo x >> "$F/gates.md"', f"git checkout HEAD -- {LOG}", f"cat >> {LOG} <<'EOF'\n{ROW}EOF",
                           f"python3 - <<'EOF'\nopen('{LOG}', 'a').write('x')\nEOF", f"python3 -c \"open('{LOG}','a')\"", f"perl -pi -e 's/a/b/' {LOG}"])
        self.each("", [f"cat {LOG}", f"grep G1 {LOG} | wc -l", f"git diff {LOG}", f"git add {LOG} && git commit -m 'docs: gates.md'", f"sed -n 1,5p {LOG}",
                       f"cp {LOG} /tmp/x", "echo x > docs/gates.md", "python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py G1 --root 001"])

    # who can be asked
    def test_a_sub_agent_and_a_mode_without_prompts_are_refused(self):
        edit = {"file_path": os.path.join(self.tmp, LOG), "old_string": "", "new_string": ROW}
        merge = "git checkout main && git merge feat/x"
        for more in ({"agent_id": "a1", "agent_type": "aidlc-coder-agent"}, {"permission_mode": "bypassPermissions"}, {"permission_mode": "dontAsk"}):
            self.assertEqual(self.call("Edit", edit, **more)[0], "deny")
            self.assertEqual(self.sh(merge, **more), "deny")
        for mode in ("acceptEdits", "auto", "plan"):
            self.assertEqual(self.call("Edit", edit, permission_mode=mode)[0], "ask")

    def test_in_strict_mode_a_row_approved_in_advance_is_refused(self):
        path = os.path.join(self.tmp, LOG)
        row = lambda who, decision="approved", notes="": f"| G2 | 2026-01-03 | {decision} | {who} | UOW-1 | x | {notes} |"
        add = lambda text: self.call("Edit", {"file_path": path, "old_string": ROW, "new_string": ROW + text})
        ahead = (row("Lan (owner), by standing delegation"), row("Lan", notes="no person read it"))
        for r in ahead:
            self.assertEqual(add(r)[0], "ask", "strict mode is off")
        self.write("aidlc/config.toml", '[project]\ndefault_branch = "main"\n[gates]\nstrict = true\n')
        for r in ahead:
            d, why = add(r)
            self.assertEqual(d, "deny")
            self.assertIn("strict mode is on", why)
        for r in (row("Minh"), row("Lan, by standing delegation", "rejected"), row("Minh (Architect), delegated by Lan (PO)")):
            self.assertEqual(add(r)[0], "ask")
        self.write(LOG, HEAD + ROW + ahead[0] + "\n")
        self.assertEqual(self.call("Edit", {"file_path": path, "old_string": ahead[0], "new_string": ahead[0] + "\n" + row("Minh")})[0], "ask",
                         "a row that was there already is not a new one")

    def test_a_branch_cannot_switch_strict_mode_off_for_the_guard(self):
        on = '[project]\ndefault_branch = "main"\n[gates]\nstrict = true\n'
        self.git("checkout", "-q", "main")
        self.write("aidlc/config.toml", on)
        self.git("add", "-A"); self.git("commit", "-qm", "strict")
        self.git("checkout", "-q", "-b", "feat/loose")
        self.write("aidlc/config.toml", on.replace("true", "false"))
        edit = {"file_path": os.path.join(self.tmp, LOG), "old_string": ROW, "new_string": ROW + "| G2 | 2026-01-03 | approved | Lan, by proxy | x | x | |"}
        self.assertEqual(self.call("Edit", edit)[0], "deny")

    # itself, and its settings
    def test_the_guard_protects_itself(self):
        for f in (".claude/hooks/aidlc_guard.py", ".claude/settings.json", ".claude/settings.local.json"):
            self.assertEqual(self.call("Write", {"file_path": os.path.join(self.tmp, f), "content": "{}"})[0], "ask")
            self.each("deny", [f"rm {f}", f"echo '{{}}' > {f}"])
        self.each("", ["cat .claude/settings.json"])

    def test_config_can_soften_push_to_ask_but_never_switch_a_rule_off(self):
        self.write("aidlc/config.toml", '[guard]\npush = "ask"\ntag = "off"\nmerge = "deny"\n')
        self.assertEqual(self.sh("git push"), "ask")
        self.assertEqual(self.sh("git tag v1"), "deny")
        self.assertEqual(self.sh("git checkout main && git merge feat/x"), "deny")

    def test_another_default_branch_and_specs_folder_are_read_from_the_config(self):
        self.write("aidlc/config.toml", '[project]\ndefault_branch = "trunk"\n[specs]\nroot = "work/specs"\ngate_log = "log.md"\n')
        self.assertEqual(self.sh("git checkout trunk && git merge feat/x"), "ask")
        self.assertEqual(self.sh("echo x >> work/specs/001/log.md"), "deny")

    def test_a_command_it_cannot_parse_is_refused_only_when_it_names_a_guarded_action(self):
        self.assertEqual(self.sh("git push 'unclosed"), "deny")
        p = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout), (1, ""))
        self.assertIn("could not check this call", p.stderr)


if __name__ == "__main__":
    unittest.main()
