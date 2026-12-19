#!/usr/bin/env python3
"""Check the release assurance evidence: full suite green on THIS release candidate, mutation re-check clean, every gap closed.

Usage: assurance_check.py --root NNN [--base v1.2.0|main] [--rc HEAD]

FAIL: no operations/release/assurance.json, or it is for another commit than the RC; a required step
      (baseline; and scans, test_int, e2e when configured in [commands] and, for the last two, when the
      range touches the [release] integration_paths / e2e_paths) not run or not green; a critical module touched with no mutation
      re-check, or a NEW survivor; a gap in operations/release/gaps.md with no test, with a failing test but
      no DEF-nnnn in qa/defects/, or with outcome other than DEF-nnnn or `kept`; a gap test that changes
      existing lines of a test file (gaps add tests; they never edit existing ones).
WARN: no critic report (operations/release/critic.md); a gap test file that does not exist yet.
Exit 1 on any FAIL. Evidence for Gate G4.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers
from assurance_run import required  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = os.path.abspath(a.repo or cfg.get("_repo_root", "."))
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    base = a.base or L.default_base(repo, cfg)
    rc = L.sha(repo, a.rc)
    fails, warns = [], []
    ev = L.read_json(L.release_dir(F, "assurance.json"))
    files = L.changed_files(repo, base, rc) if rc else []
    if not ev:
        fails.append("no assurance run recorded: run assurance_run.py on the checked-out RC")
    elif ev.get("rc") != rc:
        fails.append(f"the assurance run is for {ev.get('rc', '?')[:12]}, the RC is {rc[:12]}: run it again on this commit")
    else:
        for s in required(files, aidlc_config.load()):
            r = ev.get("steps", {}).get(s)
            if not r:
                fails.append(f"step {s} was not run on the RC")
            elif r.get("exit") != 0:
                fails.append(f"step {s} failed ({r.get('command')})")
        rows = D.tier_rows(repo)
        crit = [f for f in files if f.startswith("src/") and re.search(r"\.tsx?$", f) and not D.is_test(f)
                and D.tier_of(f, rows) >= D.settings(cfg)["critical_tier"]]
        m = ev.get("mutation")
        if crit and not m:
            fails.append(f"critical module(s) {', '.join(crit)} touched, but no mutation re-check (assurance_run.py --mutation)")
        elif m:
            if m.get("exit") not in (0, None):
                fails.append("the mutation re-check failed (score below the minimum)")
            for s in m.get("new_survivors", []):
                fails.append(f"new mutation survivor {s.get('file')}:{s.get('line')} ({s.get('op')}): write a test (a gap)")
    # gaps
    gaps = S.table_rows(S.read(L.release_dir(F, "gaps.md")), r"^RG-\d+$")
    defects = {d["id"] for d in S.defects(F)}
    for g in gaps:
        gid, test, res, out = g.get("id", ""), g.get("test", "").strip("` "), g.get("result", "").lower(), g.get("outcome", "").strip()
        if not test or test == "-":
            fails.append(f"{gid}: no test written for the gap")
            continue
        if not os.path.isfile(os.path.join(repo, test)):
            warns.append(f"{gid}: test file {test} does not exist yet")
        elif rc:
            num = D.git(repo, "diff", "--numstat", rc, "--", test).split()
            if num and num[1].isdigit() and int(num[1]) > 0:
                fails.append(f"{gid}: {test} changes {num[1]} existing line(s); a gap adds a test, it never edits one (R8)")
        defs = re.findall(r"DEF-\d+", out)
        if "fail" in res:
            if not defs:
                fails.append(f"{gid}: the test fails but no defect is filed (log it for Develop: aidlc-test-execution)")
            for d in defs:
                if defects and d not in defects:
                    fails.append(f"{gid}: {d} is not in qa/defects/")
        elif not defs and out.lower() != "kept":
            fails.append(f"{gid}: outcome must be DEF-nnnn (fails, goes to Develop) or `kept` (passes, stays as a test)")
    if not os.path.isfile(L.release_dir(F, "critic.md")):
        warns.append("no critic report (operations/release/critic.md): dispatch aidlc-release-critic-agent")
    steps = ", ".join(f"{k} {'ok' if v.get('exit') == 0 else 'FAILED'}" for k, v in (ev or {}).get("steps", {}).items())
    print(f"RC {rc[:12] if rc else '?'}: {steps or 'no steps'}; {len(gaps)} gap(s)")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
