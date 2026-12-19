#!/usr/bin/env python3
"""Evaluate the learned review rules (LR-n): their fixtures, and the code they would flag.

Usage: rule_eval.py                     check every rule's fixtures, then run the rules over the tracked files
       rule_eval.py --diff main         run the rules over the lines a diff adds (what aidlc-code-review uses)
       rule_eval.py --rule LR-3         one rule only

Fixtures live in .claude/skills/aidlc-code-review/evals/LR-n/: in bad.* every non-comment, non-blank line must
match the rule's pattern, and in good.* no line may.
FAIL: a pattern that does not compile; a pattern rule without both fixtures; a bad line the pattern misses or a
      good line it matches; a status other than proposed, active or retired; with --diff, an ACTIVE rule
      matching an added line.
WARN: with --diff, a PROPOSED rule matching an added line; without --diff, a rule that already matches
      tracked code (it would flag code nobody is changing; fix the code or narrow the rule).
Read-only. Exit 1 on any FAIL.
"""
import argparse, glob, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_develop as D, aidlc_curate as C  # shared readers

COMMENT = re.compile(r"^\s*(//|#|/\*|\*|<!--)")


def fixture_lines(path):
    return [(i, ln) for i, ln in enumerate(open(path, encoding="utf-8").read().splitlines(), 1)
            if ln.strip() and not COMMENT.match(ln)]


def added_lines(repo, base):
    """{path: [(line_no, text)]} for the lines the diff from base (plus the working tree) adds."""
    out, path, n = {}, None, 0
    diff = subprocess.run(["git", "-C", repo, "diff", "-U0", "--no-color", base], capture_output=True, text=True).stdout
    for ln in diff.splitlines():
        if ln.startswith("+++ "):
            path = ln[6:] if ln.startswith("+++ b/") else None
        elif ln.startswith("@@"):
            n = int(re.search(r"\+(\d+)", ln).group(1))
        elif path and ln.startswith("+"):
            out.setdefault(path, []).append((n, ln[1:]))
            n += 1
    return out


def tracked_lines(repo):
    out = {}
    for p in subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, text=True).stdout.split("\n"):
        if p.endswith((".ts", ".tsx", ".js", ".mjs", ".py")) and os.path.isfile(os.path.join(repo, p)):
            try:
                out[p] = list(enumerate(open(os.path.join(repo, p), encoding="utf-8").read().splitlines(), 1))
            except UnicodeDecodeError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--diff", metavar="BASE")
    ap.add_argument("--rule")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    rules = [r for r in C.learned_rules(repo) if not a.rule or r["id"] == a.rule]
    fails, warns, ok = [], [], 0
    compiled = {}
    for r in rules:
        if r["status"] not in ("proposed", "active", "retired"):
            fails.append(f"{r['id']}: status '{r['status']}' is not proposed, active or retired")
        if r["status"] == "retired" or not r["pattern"]:
            if r["enforced"] == "pattern" and r["status"] != "retired":
                fails.append(f"{r['id']}: enforced by pattern but has no pattern")
            continue
        try:
            rx = re.compile(r["pattern"])
        except re.error as e:
            fails.append(f"{r['id']}: pattern does not compile ({e})")
            continue
        compiled[r["id"]] = (rx, r)
        ev = os.path.join(repo, C.EVALS, r["id"])
        for kind in ("bad", "good"):
            files = glob.glob(os.path.join(ev, kind + ".*"))
            if not files:
                fails.append(f"{r['id']}: no {kind} fixture in {os.path.relpath(ev, repo)}/")
            for f in files:
                for i, ln in fixture_lines(f):
                    hit = bool(rx.search(ln))
                    if kind == "bad" and not hit:
                        fails.append(f"{r['id']}: {os.path.relpath(f, repo)}:{i} should match and does not")
                    elif kind == "good" and hit:
                        fails.append(f"{r['id']}: {os.path.relpath(f, repo)}:{i} should not match and does")
                    else:
                        ok += 1
    hits = []
    lines = added_lines(repo, a.diff) if a.diff else tracked_lines(repo)
    for path, rows in sorted(lines.items()):
        if path.startswith(C.EVALS):
            continue
        for rid, (rx, r) in compiled.items():
            if not C.applies(path, r["applies"]):
                continue
            for n, text in rows:
                if rx.search(text):
                    hits.append((rid, r, f"{path}:{n}"))
    for rid, r, where in hits:
        msg = f"{rid} ({r['class']}) at {where}: {r['rule']}"
        if a.diff and r["status"] == "active":
            fails.append(msg)
        else:
            warns.append(msg + ("" if a.diff else " [already in the code]"))
    scope = f"lines added since {a.diff}" if a.diff else "tracked files"
    print(f"{len(rules)} rule(s), {len(compiled)} with a pattern; {ok} fixture line(s) behave; {len(hits)} hit(s) in {scope}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
