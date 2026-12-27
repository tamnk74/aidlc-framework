#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-deployment-plan/scripts/rollback_rehearse.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, os, shutil, subprocess, sys, tempfile } = $.std;
const __doc__ = `Rehearse the rollback: revert the release in a throwaway worktree and prove the result builds and passes.

Usage: rollback_rehearse.mjs --root NNN [--base v1.2.0|main] [--rc HEAD] [--cmd "<test command>"] [--verify]

In a temporary git worktree at the RC (never your checkout), it runs \`git revert --no-commit base..rc\`,
then checks that the revert applied without conflicts, that the reverted code tree equals the base (the
revert really undoes the release), and that the test command passes on it (default [commands] test;
node_modules is linked from your checkout). The result goes to operations/release/rollback-rehearsal.json
with the RC's commit; the worktree is removed afterwards.
--verify only reads the record: FAIL when it is missing, for another commit than the RC, or not green.
Exit 1 on any FAIL. Evidence for Gate G5: the Release Plan's rollback path has been exercised.
`;

// shared readers
export function run(cmd, cwd, shell = false) {
  const p = subprocess.run(cmd, { cwd: cwd, shell: shell, capture_output: true, text: true, stdin: subprocess.DEVNULL });
  return $.tuple([p.returncode, $.join("\n", $.slice($.splitlines($.plus(p.stdout, p.stderr)), -20))]);
}

export function main() {
  let r, fails, code, out, diff, code_diff, $$1, $$2, $$3, $$4, $$5, $$6;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--cmd", { default: null });
  ap.add_argument("--verify", { action: "store_true" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = os.path.abspath($.or(a.repo, () => $.get(cfg, "_repo_root", ".")));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const base = $.or(a.base, () => L.default_base(repo, cfg, a.rc));
  const [rc, b] = [L.sha(repo, a.rc), L.sha(repo, base)];
  if (!$.T(rc) || !$.T(b)) {
    sys.exit(`unknown ref: ${$.str((!$.T(rc) ? a.rc : base))}`);
  }
  const path = L.release_dir(F, "rollback-rehearsal.json");
  const empty = L.empty_release(repo, base, a.rc);
  if ($.T(empty)) {
    $.print("FAIL:", empty);
    $.print("Result: FAIL");
    sys.exit(1);
  }
  if ($.T(a.verify)) {
    r = L.read_json(path);
    fails = [];
    if (!$.T(r)) {
      $.append(fails, "no rollback rehearsal recorded (rollback_rehearse.mjs)");
    } else if (!$.eq($.get(r, "rc"), rc)) {
      $.append(fails, `the rehearsal is for ${$.str($.slice($.get(r, "rc", "?"), null, 12))}, the RC is ${$.str($.slice(rc, null, 12))}: rehearse again`);
    } else {
      for (const [k, msg] of $.iter($.tuple([
        $.tuple(["applied", "the revert did not apply cleanly"]), $.tuple(["tree_equals_base", "the reverted tree differs from the base"]),
        $.tuple(["tests_pass", "the tests failed on the reverted tree"]),
      ]))) {
        if (!$.T($.get(r, k))) {
          $.append(fails, msg);
        }
      }
    }
    $.print(`Rollback rehearsal: ${($.T(r) ? $.plus("recorded ", $.at(r, "at")) : "missing")}`);
    for (const x of $.iter(fails)) {
      $.print("FAIL:", x);
    }
    $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
    sys.exit((fails.length > 0 ? 1 : 0));
  }
  const cmd = $.or(a.cmd, () => $.get($.get(cfg, "commands", $.dict()), "test"));
  if (!$.T(cmd)) {
    sys.exit("skipped: no test command (pass --cmd or set [commands] test in aidlc/config.toml); the rehearsal needs one to prove the reverted tree works");
  }
  const tmp = tempfile.mkdtemp({ prefix: "aidlc-rollback-" });
  const wt = os.path.join(tmp, "wt");
  const rec = $.dict({
    rc: rc, base: b, base_ref: base, command: cmd, at: datetime.datetime.now().isoformat({ timespec: "seconds" }),
    applied: false, tree_equals_base: false, tests_pass: false,
  });
  try {
    [code, out] = $.unpack(run(["git", "-C", repo, "worktree", "add", "--detach", "--quiet", wt, rc], repo), 2);
    if (!$.eq(code, 0)) {
      sys.exit(`could not create the worktree: ${$.str(out)}`);
    }
    [code, out] = $.unpack((!$.eq(b, rc) ? run(["git", "revert", "--no-commit", `${$.str(b)}..${$.str(rc)}`], wt) : $.tuple([0, "nothing to revert"])), 2);
    [$$2, $$1] = [$.eq(code, 0), out];
    $.put(rec, "applied", $$2);
    $.put(rec, "revert_output", $$1);
    if ($.eq(code, 0)) {
      diff = $.split(D.git(wt, "diff", "--name-only", b));
      code_diff = diff.filter((p) => $.T(D.is_code(p)));
      [$$4, $$3] = [!(code_diff.length > 0), $.slice(code_diff, null, 20)];
      $.put(rec, "tree_equals_base", $$4);
      $.put(rec, "differs", $$3);
      if (os.path.isdir(os.path.join(repo, "node_modules")) && !os.path.exists(os.path.join(wt, "node_modules"))) {
        os.symlink(os.path.join(repo, "node_modules"), os.path.join(wt, "node_modules"));
      }
      [code, out] = $.unpack(run(cmd, wt, true), 2);
      [$$6, $$5] = [$.eq(code, 0), out];
      $.put(rec, "tests_pass", $$6);
      $.put(rec, "test_output", $$5);
    }
  } finally {
    subprocess.run(["git", "-C", repo, "worktree", "remove", "--force", wt], { capture_output: true });
    shutil.rmtree(tmp, { ignore_errors: true });
  }
  L.write_json(path, rec);
  for (const k of $.iter($.tuple(["applied", "tree_equals_base", "tests_pass"]))) {
    $.print(`${($.T($.at(rec, k)) ? "PASS" : "FAIL")}  ${$.replace(k, "_", " ")}`);
  }
  if (!$.T($.at(rec, "tests_pass")) && $.T($.get(rec, "test_output"))) {
    $.print($.at(rec, "test_output"));
  }
  $.print(`Recorded in ${os.path.relpath(path)}`);
  const ok = $.and($.at(rec, "applied"), () => $.and($.at(rec, "tree_equals_base"), () => $.at(rec, "tests_pass")));
  $.print("Result:", ($.T(ok) ? "PASS" : "FAIL"));
  sys.exit(($.T(ok) ? 0 : 1));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
