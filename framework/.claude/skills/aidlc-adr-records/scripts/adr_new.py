#!/usr/bin/env python3
"""Create a numbered ADR and rebuild the index.

Usage:
  adr_new.py <adr_dir> "Title" [--status proposed] [--supersedes N]
  adr_new.py <adr_dir> --reindex

The number is the next one free in every worktree and branch, not only in this folder.
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config

TEMPLATE = """# ADR-{num}: {title}

Status: {status}
Date: {date}
Supersedes: {sup}
Related: <requirement IDs, units, other ADRs>

## Context
<What problem forces a decision? Cite the NFRs/stories that drive it.>

## Options considered
1. <Option A> - pro: ... / con: ...
2. <Option B> - pro: ... / con: ...

## Decision
We will <chosen option>, because <main reason>.

## Consequences
- Positive: ...
- Negative / trade-offs accepted: ...
- Follow-ups (tasks, risks to monitor): ...
"""


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60]


def entries(d):
    out = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"^(\d{4})-.*\.md$", f)
        if not m:
            continue
        t = open(os.path.join(d, f), encoding="utf-8").read()
        title = re.search(r"^#\s*ADR-\d+:\s*(.*)$", t, re.M)
        status = re.search(r"^Status:\s*(.*)$", t, re.M)
        out.append((m.group(1), title.group(1).strip() if title else f, status.group(1).strip() if status else "?", f))
    return out


def reindex(d):
    rows = ["# Architecture decision records", "", "| ADR | Title | Status |", "|---|---|---|"]
    rows += [f"| [{n}]({f}) | {t} | {s} |" for n, t, s, f in entries(d)]
    open(os.path.join(d, "README.md"), "w", encoding="utf-8").write("\n".join(rows) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("title", nargs="?")
    ap.add_argument("--status", default="proposed")
    ap.add_argument("--supersedes")
    ap.add_argument("--reindex", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    if a.reindex:
        reindex(a.dir)
        print("index rebuilt")
        return
    if not a.title:
        sys.exit("title required")
    cfg = aidlc_config.load(a.dir)
    num = aidlc_config.next_number(os.path.relpath(os.path.realpath(a.dir), os.path.realpath(cfg["_repo_root"])), 4, cfg)
    sup = "-"
    if a.supersedes:
        old = f"{int(a.supersedes):04d}"
        for n, t, s, f in entries(a.dir):
            if n == old:
                p = os.path.join(a.dir, f)
                txt = re.sub(r"^Status:.*$", f"Status: Superseded by ADR-{num}", open(p, encoding="utf-8").read(), flags=re.M)
                open(p, "w", encoding="utf-8").write(txt)
                sup = f"ADR-{old}"
        if sup == "-":
            sys.exit(f"ADR-{old} not found")
    fn = f"{num}-{slug(a.title)}.md"
    open(os.path.join(a.dir, fn), "w", encoding="utf-8").write(
        TEMPLATE.format(num=num, title=a.title, status=a.status, date=datetime.date.today().isoformat(), sup=sup))
    reindex(a.dir)
    print(f"created {os.path.join(a.dir, fn)}")


if __name__ == "__main__":
    main()
