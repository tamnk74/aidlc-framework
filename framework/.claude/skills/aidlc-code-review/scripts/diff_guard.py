#!/usr/bin/env python3
"""Scan a git change for common problems before review or PR.

Usage: diff_guard.py [--repo PATH] [--base REF] [--commits SHA ...]
  without --base: uncommitted changes (staged + unstaged) plus untracked files
  with --base:    commits since the merge base with REF (git diff REF...HEAD) plus uncommitted changes
  with --commits: what each of these commits added, e.g. a ticket that is already merged
Exit 1 on blockers (secrets, private keys, conflict markers, committed .env). It says so when there was nothing to scan.
"""
import argparse, re, subprocess, sys

SECRETS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "GitHub token"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"sk-[A-Za-z0-9]{32,}"), "API secret key"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*['\"][^'\"\s$%{<]{8,}['\"]"), "hard-coded credential"),
]
DEBUG = [
    (re.compile(r"\bconsole\.(log|debug)\("), "console.log"),
    (re.compile(r"\bdebugger\b\s*;?"), "debugger statement"),
    (re.compile(r"\b(import pdb|pdb\.set_trace\(|breakpoint\(\))"), "python debugger"),
    (re.compile(r"System\.out\.print"), "System.out.print"),
    (re.compile(r"\bbinding\.pry\b"), "binding.pry"),
]
TODO = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b(?!.*\bT-\w+)")
CONFLICT = re.compile(r"^(<<<<<<< |>>>>>>> |=======$)")
SRC = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rb", ".cs", ".php", ".rs", ".swift")
IS_TEST = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|[._-](test|spec)\.|_test\.|Test\.java$|Tests?\.cs$")


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def added_lines(diff):
    f, ln = None, 0
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            f = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            ln = int(m.group(1)) - 1 if m else 0
        elif line.startswith("+") and not line.startswith("+++"):
            ln += 1
            if f:
                yield f, ln, line[1:]
        elif not line.startswith("-") and not line.startswith("\\"):
            ln += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--base")
    ap.add_argument("--commits", nargs="*", default=[])
    a = ap.parse_args()
    git(a.repo, "rev-parse", "--is-inside-work-tree")
    if a.base:
        known = lambda r: subprocess.run(["git", "-C", a.repo, "rev-parse", "-q", "--verify", r + "^{commit}"], capture_output=True).returncode == 0
        ref = next((r for r in (a.base, "origin/" + a.base) if known(r)), "")
        if not ref:
            sys.exit(f"cannot compare with '{a.base}': no commit named {a.base} or origin/{a.base} here. Fetch it, or pass --base <ref>")
        a.base = ref
    changed, items = set(), []
    diffs = [git(a.repo, "diff", "HEAD", "--unified=0")] + [git(a.repo, "show", "--format=", "--unified=0", c) for c in a.commits]
    if a.base:
        diffs.append(git(a.repo, "diff", f"{a.base}...HEAD", "--unified=0"))
    for d in diffs:
        items += list(added_lines(d))
    for f in git(a.repo, "ls-files", "--others", "--exclude-standard").split("\n"):
        if f.strip():
            try:
                for i, l in enumerate(open(f"{a.repo}/{f}", encoding="utf-8", errors="ignore").read().split("\n"), 1):
                    items.append((f, i, l))
            except OSError:
                pass
    names = git(a.repo, "diff", "HEAD", "--name-only").split("\n") + git(a.repo, "ls-files", "--others", "--exclude-standard").split("\n")
    if a.base:
        names += git(a.repo, "diff", f"{a.base}...HEAD", "--name-only").split("\n")
    for c in a.commits:
        names += git(a.repo, "show", "--format=", "--name-only", c).split("\n")
    changed = {n for n in names if n.strip()}

    blockers, warns, seen = [], [], set()
    for f, ln, text in items:
        key = (f, ln, text)
        if key in seen:
            continue
        seen.add(key)
        if CONFLICT.match(text):
            blockers.append(f"{f}:{ln} merge conflict marker")
        for rx, label in SECRETS:
            if rx.search(text):
                blockers.append(f"{f}:{ln} possible {label}")
        if not IS_TEST.search(f) and f.endswith(SRC):
            for rx, label in DEBUG:
                if rx.search(text):
                    warns.append(f"{f}:{ln} debug leftover ({label})")
        if TODO.search(text):
            warns.append(f"{f}:{ln} TODO/FIXME without a task ID, use TODO(T-xxx)")
    for n in changed:
        if re.search(r"(^|/)\.env(\.|$)", n) and not n.endswith((".example", ".sample", ".template")):
            blockers.append(f"{n} environment file in the change")
    src = [n for n in changed if n.endswith(SRC) and not IS_TEST.search(n)]
    tests = [n for n in changed if IS_TEST.search(n)]
    if src and not tests:
        warns.append(f"{len(src)} source file(s) changed but no test files changed")

    print("# Diff guard\n")
    if not changed:
        print("Nothing to scan: no uncommitted work" + (f", and no commit since {a.base}" if a.base else "; pass --base REF for the commits of a branch") + "\n")
    print(f"Files in change: {len(changed)} | source: {len(src)} | tests: {len(tests)}\n")
    print("## Blockers")
    print("\n".join(f"- {b}" for b in dict.fromkeys(blockers)) or "- None")
    print("\n## Warnings")
    print("\n".join(f"- {w}" for w in dict.fromkeys(warns)) or "- None")
    sys.exit(1 if blockers else 0)


if __name__ == "__main__":
    main()
