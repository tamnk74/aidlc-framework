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

    def test_turning_strict_mode_off_asks_the_person(self):
        off = "python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py strict off"
        self.assertEqual(self.sh(off), "ask")
        self.assertEqual(self.sh(off, agent_id="a1"), "deny")
        self.each("", [off.replace(" off", " on"), off.replace(" off", "")])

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

    def agent_push(self, on=True):
        self.write("aidlc/config.local.toml", f"[guard]\nagent_push = {'true' if on else 'false'}\n")

    def test_agent_push_lets_the_main_session_push_a_work_branch(self):
        self.agent_push()
        ok = ["git push", "git push -u origin feat/x", "git push origin HEAD", "git push -q --set-upstream origin HEAD 2>&1 | tail -3",
              "git push origin feature/a bugfix/b", "git push origin hotfix/c:hotfix/c", "git push origin HEAD:refs/heads/fix/d",
              "git checkout -b hotfix/z && git push -u origin hotfix/z", "git push --dry-run origin feat/x > /dev/null", "git -C . push origin feat/x"]
        self.each("", ok)
        self.each("deny", ok[:2], agent_id="a1")

    def test_agent_push_reaches_no_shared_branch(self):
        self.agent_push()
        self.each("deny", ["git push origin main", "git push origin develop", "git push origin release/1.0", "git push origin HEAD:main",
                           "git push origin feat/x:develop", "git push origin feat/x main", "git push origin feat/x:refs/heads/main",
                           "git checkout main && git push", "git checkout develop; git push origin HEAD", "git checkout - && git push",
                           "git checkout feat/typo; git push", "git branch -m develop && git push", "git push . feat/x",
                           "git push origin refs/tags/feat/x", "git push origin tag v1", "git push origin 'refs/heads/*'", "git push origin $B",
                           "git push https://example.test/r.git feat/x", "git push ../other feat/x"])
        self.git("checkout", "-q", "main")
        self.each("deny", ["git push", "git push origin HEAD", "git push -u origin"])

    def test_agent_push_takes_only_flags_it_knows(self):
        self.agent_push()
        self.each("deny", [f"git push {f} origin feat/x" for f in (
            "-f", "-uf", "--force", "--force-with-lease", "-d", "--delete", "--del", "--mirror", "--mirr", "--prune", "--pru", "--tags", "--tag",
            "--follow-tags", "--all", "--branches", "--no-verify", "--receive-pack=x")])
        self.each("deny", ["git push origin +feat/x", "git push origin :feat/x", "git -c push.default=matching push", "git --git-dir=../o/.git push",
                           "git send-pack origin feat/x", "git subtree push --prefix d origin feat/x"])

    def test_agent_push_refuses_when_gits_own_settings_send_it_elsewhere(self):
        self.agent_push()
        for key, value, named in (("push.default", "upstream", ""), ("push.default", "matching", ""), ("remote.origin.push", "HEAD:main", ""),
                                  ("remote.origin.mirror", "true", "deny"), ("push.followTags", "true", "deny")):
            self.git("config", key, value)
            self.assertEqual((self.sh("git push"), self.sh("git push origin feat/x")), ("deny", named), key)
            self.git("config", "--unset", key)
        self.git("config", "push.default", "current")
        self.assertEqual(self.sh("git push"), "")

    def test_agent_push_allows_a_push_and_nothing_else(self):
        self.agent_push()
        self.each("deny", ["git push origin feat/x && git tag v1", "gh pr merge 12", "gh pr review 12 --approve", "gh release create v1"])
        self.assertEqual(self.call("mcp__github__merge_pull_request", {"number": 1})[0], "deny")
        self.assertEqual(self.sh("git checkout main && git merge feat/x"), "ask")

    def agent_merge(self, baseline="true", on=True):
        """A work branch with one commit, agent_merge on, and the test command committed on main. Ends on the branch."""
        self.git("checkout", "-q", "main")
        self.write("aidlc/config.toml", f'[project]\ndefault_branch = "main"\n[commands]\nbaseline = "{baseline}"\n')
        self.write(".gitignore", "aidlc/config.local.toml\n.claude/\n")
        self.git("add", "-A"); self.git("commit", "-qm", "config")
        self.git("checkout", "-q", "-B", "feat/m")
        self.write("app.txt", "work\n")
        self.git("add", "-A"); self.git("commit", "-qm", "work")
        self.write("aidlc/config.local.toml", f"[guard]\nagent_merge = {'true' if on else 'false'}\n")

    def verify(self):
        script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "verify_merge.py")
        p = subprocess.run([sys.executable, script], cwd=self.tmp, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    MERGE = "git checkout main && git merge --no-ff feat/m -m 'Merge feat/m'"

    def test_agent_merge_takes_a_branch_whose_tests_passed_on_this_commit(self):
        self.agent_merge()
        self.assertEqual(self.sh(self.MERGE), "ask")                       # not verified yet
        code, out = self.verify()
        self.assertEqual(code, 0, out)
        self.each("", [self.MERGE, "git checkout main && git merge --ff-only feat/m 2>&1 | tail -2", "git switch main && git merge feat/m"])
        self.assertEqual(self.sh(self.MERGE, agent_id="a1"), "deny")
        self.each("deny", ["git checkout main && git push", "git tag v1"])
        self.write("app.txt", "more\n")
        self.git("commit", "-qam", "after the run")
        self.assertEqual(self.sh(self.MERGE), "ask")                       # a new commit was never tested

    def test_agent_merge_allows_no_other_way_of_moving_main(self):
        self.agent_merge()
        self.assertEqual(self.verify()[0], 0)
        self.each("ask", ["git checkout main && git merge -s ours feat/m", "git checkout main && git merge -X theirs feat/m",
                          "git checkout main && git merge --squash feat/m", "git checkout main && git merge feat/m feat/x",
                          "git checkout main && git merge develop", "git commit -am x && git checkout main && git merge feat/m",
                          "git checkout -B feat/m main~1 && git checkout main && git merge feat/m", "git branch -f main feat/m",
                          "git update-ref refs/heads/main feat/m"])

    def test_agent_merge_needs_the_setting_and_solo_mode(self):
        self.agent_merge(on=False)
        self.assertEqual(self.verify()[0], 0)
        self.assertEqual(self.sh(self.MERGE), "ask")
        self.write("aidlc/config.local.toml", "[guard]\nagent_merge = true\n")
        self.assertEqual(self.sh(self.MERGE), "")
        for text in ("[gates]\nstrict = true\n", '[project]\nmode = "team"\n'):
            self.write("aidlc/config.toml", text)
            self.assertEqual(self.sh(self.MERGE), "ask", text)
            self.assertNotEqual(self.verify()[0], 0, text)

    def test_verify_records_nothing_when_the_tests_fail_or_the_branch_is_behind(self):
        self.agent_merge(baseline="false")
        code, out = self.verify()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.sh(self.MERGE), "ask")
        self.write("aidlc/config.toml", '[commands]\nbaseline = "true"\n')      # loosened on the branch: main's command counts
        self.git("commit", "-qam", "loosen")
        self.assertEqual(self.verify()[0], 1)
        self.agent_merge()
        self.write("loose.txt", "x\n")
        self.assertIn("not committed", self.verify()[1])
        os.remove(os.path.join(self.tmp, "loose.txt"))
        self.git("checkout", "-q", "main"); self.git("commit", "-qm", "moved", "--allow-empty"); self.git("checkout", "-q", "feat/m")
        self.assertIn("behind", self.verify()[1])

    def test_the_agent_cannot_write_the_record_itself(self):
        self.agent_merge()
        self.each("deny", ["touch .git/aidlc/verified/abc", "echo ok > .git/aidlc/verified/abc", "mkdir -p .git/aidlc/verified",
                           "touch $(git rev-parse --git-common-dir)/aidlc/verified/abc"])
        self.assertEqual(self.call("Write", {"file_path": os.path.join(self.tmp, ".git/aidlc/verified/abc"), "content": "x"})[0], "deny")
        self.each("", ["cat .git/aidlc/verified/abc"])

    def test_agent_push_is_personal_and_strict_or_team_mode_switches_it_off(self):
        self.write("aidlc/config.toml", "[guard]\nagent_push = true\n")
        self.assertEqual(self.sh("git push"), "deny")
        self.agent_push()
        self.assertEqual(self.sh("git push"), "")
        for text in ("[gates]\nstrict = true\n", '[project]\nmode = "team"\n'):
            self.write("aidlc/config.toml", text)
            self.assertEqual(self.sh("git push"), "deny", text)
        self.write("aidlc/config.toml", '[project]\nmode = "solo"\n')
        self.agent_push(False)
        self.assertEqual(self.sh("git push"), "deny")

    def test_agent_push_holds_in_the_worktrees_of_the_checkout_that_has_it(self):
        self.agent_push()
        self.git("add", "aidlc/config.toml")
        self.git("commit", "-qm", "config")
        tree = os.path.join(self.tmp, "tree")
        self.git("worktree", "add", "-q", "-b", "feat/y", tree)
        self.assertEqual(self.sh("git push -u origin HEAD", cwd=tree), "")
        self.assertEqual(self.sh("git push origin main", cwd=tree), "deny")

    def test_agent_push_does_not_reach_another_repository(self):
        self.agent_push()
        other = os.path.join(self.tmp, "other")
        subprocess.run(["git", "init", "-q", "-b", "feat/x", other], check=True)
        self.each("deny", ["cd other && git push origin feat/x", "git -C other push origin feat/x"])

    def test_an_agent_cannot_switch_agent_push_on_by_itself(self):
        path = os.path.join(self.tmp, "aidlc/config.local.toml")
        self.assertEqual(self.call("Write", {"file_path": path, "content": "[guard]\nagent_push = true\n"})[0], "ask")
        self.each("deny", ["echo 'agent_push = true' >> aidlc/config.local.toml"])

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
