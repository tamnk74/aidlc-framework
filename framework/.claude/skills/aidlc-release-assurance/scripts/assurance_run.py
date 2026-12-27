#!/usr/bin/env python3
"""Run the full suite against the release candidate and re-check mutation on the critical modules it touches.

Usage: assurance_run.py --root NNN [--base v1.2.0|main] [--rc HEAD] [--steps baseline,test_int,e2e,scans]
                        [--mutation] [--dry-run]

The RC must be checked out (HEAD is the RC) with no modified tracked files: the result is evidence about
one commit. Steps are commands from aidlc/config.toml [commands]; `scans` is the security-scan command.
Without --steps, the required ones run: baseline always ([commands] baseline, else lint, typecheck, test and
build joined); test_int, e2e and scans when [commands] defines
them (test_int and e2e only when the range touches the [release] integration_paths / e2e_paths prefixes,
if those lists are set). A step with no command prints "skipped: <step>".
--mutation runs mutation_check.py on every critical module the range touches, writes
operations/release/mutation.json, and lists NEW survivors: ones no ticket's Develop run already recorded.
Results go to operations/release/assurance.json, keyed by the RC's commit; a re-run of one step keeps the
others when the commit is the same. It never edits code or tests. Exit 1 when a step or the re-check fails.
"""
import argparse, datetime, glob, json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers

MUTATION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-mutation-gate", "scripts", "mutation_check.py")


def required(files, cfg=None):
    """Steps the range needs. test_int and e2e run when their [commands] entry exists and the change touches
    the path prefixes in [release] integration_paths / e2e_paths (all changes when those are not set)."""
    cfg = cfg or aidlc_config.load()
    cmds, rel = cfg.get("commands", {}), cfg.get("release", {}) if isinstance(cfg.get("release"), dict) else {}
    steps = ["baseline"]
    for step, key in (("test_int", "integration_paths"), ("e2e", "e2e_paths")):
        if step not in cmds:
            print(f"skipped: {step} (no [commands] {step} in aidlc/config.toml)")
            continue
        paths = tuple(p for p in rel.get(key, []) if isinstance(p, str))
        if not paths or any(f.startswith(paths) for f in files):
            steps.append(step)
    if "scans" in cmds:
        steps.append("scans")
    else:
        print("skipped: scans (no [commands] scans in aidlc/config.toml)")
    return steps


def command(cfg, step):
    cmd = D.baseline(cfg) if step == "baseline" else cfg.get("commands", {}).get(step)
    if not cmd and step == "baseline":
        sys.exit("no [commands] baseline or test in aidlc/config.toml: set the command every change must pass (/aidlc-adopt)")
    if not cmd:
        sys.exit(f"no [commands] {step} in aidlc/config.toml")
    return cmd


def survivors_key(s, f):
    return (f, s.get("op", ""), re.sub(r"\s+", " ", s.get("after", "")).strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--steps", default="")
    ap.add_argument("--mutation", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="say what would run; run nothing")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = os.path.abspath(a.repo or cfg.get("_repo_root", "."))
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    base = a.base or L.default_base(repo, cfg, a.rc)
    rc = L.sha(repo, a.rc)
    if not rc:
        sys.exit(f"unknown ref {a.rc}")
    files = L.changed_files(repo, base, rc)
    steps = [s.strip() for s in a.steps.split(",") if s.strip()] or required(files, cfg)
    plan = [(s, command(cfg, s)) for s in steps]
    print(f"RC {rc[:12]} vs {base}: {len(files)} changed file(s); steps: {', '.join(steps)}")
    if a.dry_run:
        for s, c in plan:
            print(f"  would run {s}: {c}")
        print("Result: PASS (dry run)")
        return
    if L.sha(repo, "HEAD") != rc:
        sys.exit(f"check out the RC first: HEAD is {L.sha(repo, 'HEAD')[:12]}, the RC is {rc[:12]}")
    dirty = [l for l in D.git(repo, "status", "--porcelain", "--untracked-files=no").splitlines() if l.strip()]
    if dirty:
        sys.exit(f"{len(dirty)} modified tracked file(s): commit or stash them; assurance is about one commit")
    path = L.release_dir(F, "assurance.json")
    old = L.read_json(path) or {}
    result = old if old.get("rc") == rc else {"rc": rc, "base": base, "steps": {}}
    result["at"] = datetime.datetime.now().isoformat(timespec="seconds")
    failed = False
    for s, c in plan:
        t0 = time.time()
        # stream to a log file so a stopped run keeps what it printed (the JSON below keeps finished steps)
        log = L.release_dir(F, f"assurance-{s}.log")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "w", encoding="utf-8") as lf:
            p = subprocess.run(c, shell=True, cwd=repo, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        with open(log, encoding="utf-8", errors="replace") as lf:
            tail = "\n".join(lf.read().splitlines()[-25:])
        result["steps"][s] = {"command": c, "exit": p.returncode, "seconds": round(time.time() - t0), "tail": tail,
                              "log": os.path.relpath(log, F)}
        print(f"{'PASS' if p.returncode == 0 else 'FAIL'}  {s}: {c} ({round(time.time() - t0)}s)")
        if p.returncode != 0:
            failed = True
            print(tail)
        L.write_json(path, result)
    if a.mutation:
        out = L.release_dir(F, "mutation.json")
        p = subprocess.run([sys.executable, MUTATION, "--base", base, "--out", out], cwd=repo, capture_output=True, text=True)
        print(p.stdout.strip())
        ran = L.read_json(out) if os.path.isfile(out) else None
        known = set()
        for ev in glob.glob(os.path.join(F, "construction", "evidence", "*-mutation.json")):
            for f, r in (L.read_json(ev) or {}).get("files", {}).items():
                known |= {survivors_key(s, f) for s in r.get("survived", [])}
        new = []
        if ran and ran.get("at", "") >= result["at"][:10]:
            for f, r in ran.get("files", {}).items():
                new += [dict(s, file=f) for s in r.get("survived", []) if survivors_key(s, f) not in known]
        result["mutation"] = {"exit": p.returncode, "applies": "does not apply" not in p.stdout,
                              "new_survivors": new, "file": os.path.relpath(out, F)}
        for s in new:
            print(f"NEW SURVIVOR {s['file']}:{s['line']} ({s['op']}): {s['after'][:90]}")
        if p.returncode != 0 or new:
            failed = True
        L.write_json(path, result)
    print(f"Recorded in {os.path.relpath(path)}")
    print("Result:", "FAIL" if failed else "PASS")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
