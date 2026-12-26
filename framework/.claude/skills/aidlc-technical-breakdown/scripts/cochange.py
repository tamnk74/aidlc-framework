#!/usr/bin/env python3
"""List the files that change in the same commit most often: coupling the imports do not show.

Usage: cochange.py [PATH ...] [--since "12 months ago"] [--top 15] [--max-files 30] [--repo .]

PATH limits the pairs to those with at least one file under it. Commits that touch more than --max-files files (a rename,
a format run) say nothing about coupling and are left out, and so are merges and the first commit. The share is of the commits of the rarer file: 80% means that
four times out of five, changing it meant changing the other one too.
Exit 1 when there is no history to read. It judges nothing: a pair is a question to ask, not a fault.
"""
import argparse, collections, itertools, subprocess, sys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="*")
    ap.add_argument("--since", default="12 months ago")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--max-files", type=int, default=30)
    ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    p = subprocess.run(["git", "-C", a.repo, "-c", "core.quotepath=off", "log", f"--since={a.since}", "--min-parents=1", "--max-parents=1",
                        "--format=%x1e", "--name-only"], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"git log failed: {p.stderr.strip()[:200]}")
    commits = [sorted(set(c.split("\n")) - {""}) for c in p.stdout.split("\x1e")]
    big = sum(len(c) > a.max_files for c in commits)
    commits = [c for c in commits if 0 < len(c) <= a.max_files]
    under = [x.strip("/").removeprefix("./") for x in a.path if x.strip("/") not in ("", ".")]
    ours = lambda f: not under or any(f == u or f.startswith(u + "/") for u in under)
    alone, pairs = collections.Counter(), collections.Counter()
    for c in commits:
        alone.update(c)
        pairs.update(x for x in itertools.combinations(c, 2) if ours(x[0]) or ours(x[1]))
    if not any(ours(f) for f in alone):
        sys.exit(f"no commit since {a.since} touches {', '.join(a.path) or 'anything'}: nothing to read")
    print(f"{len(commits)} commits since {a.since}" + (f"; {big} with more than {a.max_files} files left out" if big else ""))
    seen = [(n, x) for x, n in pairs.most_common() if n > 1][:a.top]
    for n, (x, y) in seen:
        print(f"{n:4}x {n * 100 // min(alone[x], alone[y]):3}%  {x}  +  {y}")
    if not seen:
        print("No two files changed together more than once.")


if __name__ == "__main__":
    main()
