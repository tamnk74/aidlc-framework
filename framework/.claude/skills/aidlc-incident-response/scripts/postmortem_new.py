#!/usr/bin/env python3
"""Create blameless postmortems, maintain an index, and turn action items into task rows.

Usage:
  postmortem_new.py <dir> "Title" --severity sev1|sev2|sev3 [--date YYYY-MM-DD]
  postmortem_new.py <dir> --reindex
  postmortem_new.py <dir> --actions <tasks.md> [--pm PM-0001]   # print proposed task rows from action tables
Action table rows look like: | A-1 | action text | owner | due | type | est |
"""
import argparse, datetime, os, re, sys

TEMPLATE = """# PM-{num}: {title}

Severity: {sev}
Incident date: {date}
Status: draft
Authors: <names>

## Summary
<2-3 sentences: what happened, impact, how it was resolved>

## Impact
Users affected: <...> | Duration: <start - end, minutes> | Data impact: <none | ...> | SLO/error budget consumed: <...>

## Timeline (UTC)
| Time | Event |
|---|---|
| hh:mm | Change or trigger |
| hh:mm | Detected by <alert/user report> |
| hh:mm | Mitigation started |
| hh:mm | Resolved |

Time to detect: <min> | Time to mitigate: <min>

## Root cause and contributing factors
<The system and process conditions that allowed this. Not individuals.>

Root cause accepted by: <name> on <YYYY-MM-DD>

## AI involvement
<!-- Fill this when an agent wrote, reviewed or ran any part of the change or the response; else write "None.".
     pir_check.py requires it when a commit named in this review was written by an agent. -->
- Agent: <e.g. Claude Code attended, aidlc-coder-agent in a worktree>
- Model: <model id and version, e.g. claude-opus-5-5>
- Task source: <the command, ticket and plan, e.g. /aidlc-build 003 T-004, construction/plans/T-004.md>
- Review: <the tier it was reviewed at, by whom, the G3 row>
- What review missed: <which checklist item, test level or gate let it through, and why>
- What a human verified: <what a person checked by hand, from the review record>

## What went well
-

## What went badly
-

## Action items
| ID | Action | Owner | Due | Type | Est |
|---|---|---|---|---|---|
| A-1 | <concrete change that removes the failure class> | <name> | <date> | prevent | M |
| A-2 | <detection or alert improvement> | <name> | <date> | detect | S |

Types: prevent, detect, mitigate, process, and the learn loop's: rule (a learned review rule LR-n), skill,
instruction (the repo instruction file), eval (a fixture that tests the rule), doc (runbook, README),
backlog (an item that re-enters Analyze). Related: <defects, ADRs, runbooks, requirements/NFR changes>
"""


def entries(d):
    out = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"^(PM-\d{4})-.*\.md$", f)
        if m:
            t = open(os.path.join(d, f), encoding="utf-8").read()
            title = re.search(r"^#\s*PM-\d+:\s*(.*)$", t, re.M)
            sev = re.search(r"^Severity:\s*(\w+)", t, re.M)
            st = re.search(r"^Status:\s*(\S+)", t, re.M)
            out.append((m.group(1), title.group(1).strip() if title else f, sev.group(1) if sev else "?", st.group(1) if st else "?", f))
    return out


def reindex(d):
    rows = ["# Postmortems", "", "| ID | Title | Severity | Status |", "|---|---|---|---|"]
    rows += [f"| [{i}]({f}) | {t} | {s} | {st} |" for i, t, s, st, f in entries(d)]
    open(os.path.join(d, "README.md"), "w", encoding="utf-8").write("\n".join(rows) + "\n")


def next_task_no(tasks):
    nums = [int(m) for m in re.findall(r"\|\s*T-(\d+)\s*\|", open(tasks, encoding="utf-8").read())]
    return (max(nums) if nums else 0) + 1, max([len(m) for m in re.findall(r"\|\s*T-(\d+)\s*\|", open(tasks, encoding="utf-8").read())] or [3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("title", nargs="?")
    ap.add_argument("--severity")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--reindex", action="store_true")
    ap.add_argument("--actions")
    ap.add_argument("--pm")
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    if a.reindex:
        reindex(a.dir)
        return print("index rebuilt")
    if a.actions:
        n, width = next_task_no(a.actions)
        print("| ID | Title | Unit | Stories | NFRs | Depends | Est | Type | Refs |")
        print("|---|---|---|---|---|---|---|---|---|")
        count = 0
        for pid, title, sev, st, f in entries(a.dir):
            if a.pm and pid != a.pm:
                continue
            t = open(os.path.join(a.dir, f), encoding="utf-8").read()
            for ln in t.split("\n"):
                c = [x.strip() for x in ln.strip().strip("|").split("|")]
                if ln.strip().startswith("|") and re.match(r"^A-\d+$", c[0]) and len(c) >= 5 and not c[1].startswith("<"):
                    typ = {"prevent": "backend", "detect": "ops", "mitigate": "ops", "process": "docs"}.get(c[4].lower(), "ops")
                    est = c[5] if len(c) > 5 and c[5] else "M"
                    print(f"| T-{n:0{width}d} | {c[1]} | OPS | - | - | - | {est} | {typ} | {pid} {c[0]} |")
                    n += 1
                    count += 1
        print(f"\n{count} proposed task row(s); review owners, estimates and links before adding them to tasks.md.")
        return
    if not a.title or a.severity not in ("sev1", "sev2", "sev3"):
        sys.exit("title and --severity sev1|sev2|sev3 required")
    nums = [int(e[0].split("-")[1]) for e in entries(a.dir)]
    num = f"{(max(nums) + 1) if nums else 1:04d}"
    slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:50]
    fn = f"PM-{num}-{slug}.md"
    open(os.path.join(a.dir, fn), "w", encoding="utf-8").write(TEMPLATE.format(num=num, title=a.title, sev=a.severity, date=a.date))
    reindex(a.dir)
    print(f"created {os.path.join(a.dir, fn)} (PM-{num})")


if __name__ == "__main__":
    main()
