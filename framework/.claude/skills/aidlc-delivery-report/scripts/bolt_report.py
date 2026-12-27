#!/usr/bin/env python3
"""Progress report for an AI-DLC tasks.md, optionally setting a task's status.

Usage: bolt_report.py tasks.md [--set T-003 done|in-progress|blocked|todo [--note "text"]]
Reads optional Status and Notes columns (status defaults to todo). Est: S=4h, M=8h, L=16h, XL=32h or a number.
"""
import argparse, os, re, sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs as S  # shared readers

HOURS = {"S": 4, "M": 8, "L": 16, "XL": 32}
STATUSES = ["todo", "in-progress", "done", "blocked"]


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def fmt(cs):
    return "| " + " | ".join(cs) + " |"


def load(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    for i, ln in enumerate(lines):
        if ln.strip().startswith("|"):
            low = [c.lower() for c in cells(ln)]
            if "id" in low and "depends" in low and "est" in low:
                return lines, i
    sys.exit("No task table found")


def table(lines, h):
    header = [c.lower() for c in cells(lines[h])]
    rs, k = [], h + 2
    while k < len(lines) and lines[k].strip().startswith("|"):
        c = cells(lines[k])
        if re.match(r"^T-\w+", c[0]):
            r = dict(zip(header, c))
            r["_line"] = k
            rs.append(r)
        k += 1
    return header, rs, k


def hrs(e):
    e = e.strip().upper()
    if e in HOURS:
        return HOURS[e]
    m = re.match(r"^([\d.]+)", e)
    return float(m.group(1)) if m else 0


def st(r):
    s = S.task_status(r.get("status"))
    return s if s in STATUSES else "todo"


def set_status(path, tid, status, note):
    if status not in STATUSES:
        sys.exit(f"status must be one of {STATUSES}")
    lines, h = load(path)
    header, rs, _ = table(lines, h)
    if "status" not in header:
        lines[h] = fmt(cells(lines[h]) + ["Status"])
        lines[h + 1] = fmt(cells(lines[h + 1]) + ["---"])
        for r in rs:
            lines[r["_line"]] = fmt(cells(lines[r["_line"]]) + ["todo"])
        header.append("status")
    if note and "notes" not in header:
        lines[h] = fmt(cells(lines[h]) + ["Notes"])
        lines[h + 1] = fmt(cells(lines[h + 1]) + ["---"])
        for r in rs:
            lines[r["_line"]] = fmt(cells(lines[r["_line"]]) + [""])
        header.append("notes")
    hit = False
    for r in rs:
        if r["id"] == tid:
            c = cells(lines[r["_line"]])
            while len(c) < len(header):
                c.append("")
            c[header.index("status")] = status
            if note:
                c[header.index("notes")] = note
            lines[r["_line"]] = fmt(c)
            hit = True
    if not hit:
        sys.exit(f"{tid} not found")
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    print(f"{tid} -> {status}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks")
    ap.add_argument("--set", nargs=2, metavar=("ID", "STATUS"))
    ap.add_argument("--note")
    a = ap.parse_args()
    if a.set:
        set_status(a.tasks, a.set[0], a.set[1], a.note)
    lines, h = load(a.tasks)
    _, rs, _ = table(lines, h)
    by = {r["id"]: r for r in rs}
    total = sum(hrs(r["est"]) for r in rs)
    done = sum(hrs(r["est"]) for r in rs if st(r) == "done")
    counts = defaultdict(int)
    for r in rs:
        counts[st(r)] += 1
    pct = (100 * done / total) if total else 0
    print("# Bolt progress\n")
    print(f"Tasks: {len(rs)} | done {counts['done']}, in progress {counts['in-progress']}, blocked {counts['blocked']}, todo {counts['todo']}")
    print(f"Effort: {done:g}h done of {total:g}h ({pct:.0f}%), {total - done:g}h remaining (~{(total - done) / 8:.1f} person-days)\n")
    print("## By unit")
    units = defaultdict(lambda: [0, 0])
    for r in rs:
        u = r.get("unit", "-")
        units[u][1] += hrs(r["est"])
        if st(r) == "done":
            units[u][0] += hrs(r["est"])
    for u, (d, t) in sorted(units.items()):
        print(f"- {u}: {d:g}/{t:g}h ({(100 * d / t) if t else 0:.0f}%)")
    print("\n## Blocked")
    bl = [r for r in rs if st(r) == "blocked"]
    print("\n".join(f"- {r['id']} {r.get('title')}: {r.get('notes', '') or 'no note'}" for r in bl) or "- None")
    print("\n## In progress")
    ip = [r for r in rs if st(r) == "in-progress"]
    print("\n".join(f"- {r['id']} {r.get('title')} ({r.get('est')})" for r in ip) or "- None")
    print("\n## Ready next (dependencies done)")
    ready = []
    for r in rs:
        if st(r) == "todo":
            ds = [x for x in re.split(r"[,\s]+", r.get("depends", "")) if x and x != "-"]
            if all(d in by and st(by[d]) == "done" for d in ds):
                ready.append(r)
    print("\n".join(f"- {r['id']} {r.get('title')} ({r.get('est')})" for r in ready) or "- None")


if __name__ == "__main__":
    main()
