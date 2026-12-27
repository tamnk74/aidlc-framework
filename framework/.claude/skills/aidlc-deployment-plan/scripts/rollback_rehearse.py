#!/usr/bin/env python3
"""Rehearse the rollback: revert the release in a throwaway worktree and prove the result builds and passes.

Usage: rollback_rehearse.py --root NNN [--base v1.2.0|main] [--rc HEAD] [--cmd "<test command>"] [--verify]

In a temporary git worktree at the RC (never your checkout), it runs `git revert --no-commit base..rc`,
then checks that the revert applied without conflicts, that the reverted code tree equals the base (the
revert really undoes the release), and that the test command passes on it (default [commands] test;
node_modules is linked from your checkout). The result goes to operations/release/rollback-rehearsal.json
with the RC's commit; the worktree is removed afterwards.
--verify only reads the record: FAIL when it is missing, for another commit than the RC, or not green.
Exit 1 on any FAIL. Evidence for Gate G5: the Release Plan's rollback path has been exercised.
"""
import argparse, datetime, os, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers


def run(cmd, cwd, shell=False):
    p = subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return p.returncode, "\n".join((p.stdout + p.stderr).splitlines()[-20:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--cmd", default=None)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = os.path.abspath(a.repo or cfg.get("_repo_root", "."))
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    base = a.base or L.default_base(repo, cfg, a.rc)
    rc, b = L.sha(repo, a.rc), L.sha(repo, base)
    if not rc or not b:
        sys.exit(f"unknown ref: {a.rc if not rc else base}")
    path = L.release_dir(F, "rollback-rehearsal.json")
    empty = L.empty_release(repo, base, a.rc)
    if empty:
        print("FAIL:", empty)
        print("Result: FAIL")
        sys.exit(1)
    if a.verify:
        r = L.read_json(path)
        fails = []
        if not r:
            fails.append("no rollback rehearsal recorded (rollback_rehearse.py)")
        elif r.get("rc") != rc:
            fails.append(f"the rehearsal is for {r.get('rc', '?')[:12]}, the RC is {rc[:12]}: rehearse again")
        else:
            for k, msg in (("applied", "the revert did not apply cleanly"), ("tree_equals_base", "the reverted tree differs from the base"),
                           ("tests_pass", "the tests failed on the reverted tree")):
                if not r.get(k):
                    fails.append(msg)
        print(f"Rollback rehearsal: {('recorded ' + r['at']) if r else 'missing'}")
        for x in fails:
            print("FAIL:", x)
        print("Result:", "FAIL" if fails else "PASS")
        sys.exit(1 if fails else 0)
    cmd = a.cmd or cfg.get("commands", {}).get("test")
    if not cmd:
        sys.exit("skipped: no test command (pass --cmd or set [commands] test in aidlc/config.toml); the rehearsal needs one to prove the reverted tree works")
    tmp = tempfile.mkdtemp(prefix="aidlc-rollback-")
    wt = os.path.join(tmp, "wt")
    rec = {"rc": rc, "base": b, "base_ref": base, "command": cmd, "at": datetime.datetime.now().isoformat(timespec="seconds"),
           "applied": False, "tree_equals_base": False, "tests_pass": False}
    try:
        code, out = run(["git", "-C", repo, "worktree", "add", "--detach", "--quiet", wt, rc], repo)
        if code != 0:
            sys.exit(f"could not create the worktree: {out}")
        code, out = run(["git", "revert", "--no-commit", f"{b}..{rc}"], wt) if b != rc else (0, "nothing to revert")
        rec["applied"], rec["revert_output"] = code == 0, out
        if code == 0:
            diff = D.git(wt, "diff", "--name-only", b).split()
            code_diff = [p for p in diff if D.is_code(p)]
            rec["tree_equals_base"], rec["differs"] = not code_diff, code_diff[:20]
            if os.path.isdir(os.path.join(repo, "node_modules")) and not os.path.exists(os.path.join(wt, "node_modules")):
                os.symlink(os.path.join(repo, "node_modules"), os.path.join(wt, "node_modules"))
            code, out = run(cmd, wt, shell=True)
            rec["tests_pass"], rec["test_output"] = code == 0, out
    finally:
        subprocess.run(["git", "-C", repo, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    L.write_json(path, rec)
    for k in ("applied", "tree_equals_base", "tests_pass"):
        print(f"{'PASS' if rec[k] else 'FAIL'}  {k.replace('_', ' ')}")
    if not rec["tests_pass"] and rec.get("test_output"):
        print(rec["test_output"])
    print(f"Recorded in {os.path.relpath(path)}")
    ok = rec["applied"] and rec["tree_equals_base"] and rec["tests_pass"]
    print("Result:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
