#!/usr/bin/env python3
"""Validate and analyze an AI-DLC task breakdown.

Usage: tasks_check.py --root NNN [--csv out.csv], or tasks_check.py tasks.md [--stories user-stories.md] [--requirements requirements.md] [--csv out.csv]
Exit 1 on errors (duplicate IDs, unknown dependencies, cycles, Must story with no task).
"""
import argparse, csv, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs  # shared readers
from collections import defaultdict

HOURS = {"S": 4, "M": 8, "L": 16, "XL": 32}


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def split_list(v):
    return [x for x in re.split(r"[,\s]+", v) if x and x != "-"]


def parse(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    header, tasks = None, []
    for ln in lines:
        if not ln.strip().startswith("|"):
            continue
        c = cells(ln)
        low = [x.lower() for x in c]
        if "id" in low and "depends" in low and "est" in low:
            header = low
            continue
        if header and re.match(r"^T-\w+", c[0]):
            row = dict(zip(header, c))
            tasks.append(row)
    return tasks


def hours(est):
    e = est.strip().upper()
    if e in HOURS:
        return HOURS[e]
    m = re.match(r"^([\d.]+)\s*h?$", est.strip(), re.I)
    return float(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="?")
    ap.add_argument("--root", help="feature folder, number (003) or name; fills in the paths below")
    ap.add_argument("--stories")
    ap.add_argument("--requirements")
    ap.add_argument("--csv")
    a = ap.parse_args()
    aidlc_specs.root_defaults(ap, a, {"tasks": ("construction/tasks.md", True), "stories": ("inception/user-stories.md", False),
                                      "requirements": ("inception/requirements.md", False)})
    rows = parse(a.tasks)
    errors, warns = [], []
    if not rows:
        sys.exit("No task rows found (rows must start with | T-)")
    ids = {}
    for r in rows:
        i = r["id"]
        if i in ids:
            errors.append(f"duplicate task ID {i}")
        ids[i] = r
    deps = {i: split_list(r.get("depends", "")) for i, r in ids.items()}
    hrs = {}
    for i, r in ids.items():
        for d in deps[i]:
            if d not in ids:
                errors.append(f"{i} depends on unknown task {d}")
        h = hours(r.get("est", ""))
        if h is None:
            errors.append(f"{i} has no valid estimate ('{r.get('est', '')}')")
            h = 0
        elif h > 16:
            warns.append(f"{i} is larger than L ({r.get('est')}), split it")
        hrs[i] = h
        if not split_list(r.get("stories", "")) and not split_list(r.get("nfrs", "")) and r.get("type", "").lower() not in ("setup", "spike", "ops", "docs", "security"):
            warns.append(f"{i} traces to no story or NFR (enabler? say which tasks it unblocks)")

    # cycle detection + levels (Kahn)
    indeg = {i: sum(1 for d in deps[i] if d in ids) for i in ids}
    children = defaultdict(list)
    for i in ids:
        for d in deps[i]:
            if d in ids:
                children[d].append(i)
    level, queue, order = {}, [i for i in ids if indeg[i] == 0], []
    for i in queue:
        level[i] = 1
    while queue:
        n = queue.pop(0)
        order.append(n)
        for c in children[n]:
            level[c] = max(level.get(c, 1), level[n] + 1)
            indeg[c] -= 1
            if indeg[c] == 0:
                queue.append(c)
    if len(order) != len(ids):
        errors.append("dependency cycle among: " + ", ".join(sorted(set(ids) - set(order))))
    # critical path
    best, prev = {}, {}
    for n in order:
        base = max((best[d] for d in deps[n] if d in best), default=0)
        pd = max((d for d in deps[n] if d in best), key=lambda d: best[d], default=None)
        best[n] = base + hrs[n]
        prev[n] = pd
    crit = []
    if best and len(order) == len(ids):
        end = max(best, key=best.get)
        n = end
        while n:
            crit.append(n)
            n = prev[n]
        crit.reverse()

    # coverage
    stories_cov = {s for r in ids.values() for s in split_list(r.get("stories", ""))}
    nfr_cov = {s for r in ids.values() for s in split_list(r.get("nfrs", ""))}
    if a.stories:
        st = {}
        for p in re.split(r"(?m)^##\s+(?=US-\d+)", open(a.stories, encoding="utf-8").read())[1:]:
            sid = re.match(r"US-\d+", p).group(0)
            pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", p)
            st[sid] = pr.group(1).lower() if pr else "?"
        for s, pr in st.items():
            if s not in stories_cov:
                (errors if pr == "must" else warns).append(f"story {s} ({pr}) has no task")
        for s in stories_cov:
            if s not in st:
                warns.append(f"tasks reference unknown story {s}")
    if a.requirements:
        nfrs = set(re.findall(r"NFR-\d+", open(a.requirements, encoding="utf-8").read()))
        for n in sorted(nfrs - nfr_cov):
            warns.append(f"{n} has no task (verification/implementation missing?)")

    total = sum(hrs.values())
    out = ["# Task breakdown check", "",
           f"Tasks: {len(ids)} | Total effort: {total:g}h (~{total / 8:.1f} person-days) | Critical path: {sum(hrs[i] for i in crit):g}h",
           "", "## Bolt waves (tasks that can run in parallel at each level)", ""]
    waves = defaultdict(list)
    for i, l in level.items():
        waves[l].append(i)
    for l in sorted(waves):
        out.append(f"- Wave {l}: " + ", ".join(f"{i} ({ids[i].get('est')})" for i in waves[l]))
    out += ["", "## Critical path", "", " -> ".join(crit) if crit else "n/a", "", "## Effort by unit", ""]
    byu = defaultdict(float)
    for i, r in ids.items():
        byu[r.get("unit", "-")] += hrs[i]
    out += [f"- {u}: {h:g}h" for u, h in sorted(byu.items())]
    out += ["", "## Errors", ""] + ([f"- {e}" for e in errors] or ["- None"])
    out += ["", "## Warnings", ""] + ([f"- {w}" for w in warns] or ["- None"])
    print("\n".join(out))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID", "Title", "Unit", "Stories", "NFRs", "Depends", "Estimate", "Hours", "Type", "Wave", "Refs"])
            for i, r in ids.items():
                w.writerow([i, r.get("title", ""), r.get("unit", ""), r.get("stories", ""), r.get("nfrs", ""), r.get("depends", ""),
                            r.get("est", ""), hrs[i], r.get("type", ""), level.get(i, ""), r.get("refs", "")])
        print(f"\nCSV written to {a.csv}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
