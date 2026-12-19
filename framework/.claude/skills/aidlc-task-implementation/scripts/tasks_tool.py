#!/usr/bin/env python3
"""Work with an AI-DLC tasks.md: list ready tasks, print task context, update status.

Usage:
  tasks_tool.py next    tasks.md [--unit UOW-1]
  tasks_tool.py context tasks.md T-003 [--root aidlc/specs/NNN-slug]   (default: the folder above construction/)
  tasks_tool.py status  tasks.md T-003 todo|in-progress|done|blocked [--note "text"]
Task rows are markdown table rows starting with | T- ; optional Status and Notes columns.
"""
import argparse, glob, os, re, sys
import sys as _sys
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config  # project config: aidlc/config.toml


adr_dir = aidlc_config.adr_dir

STATUSES = {"todo", "in-progress", "done", "blocked"}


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
                j = i + 1
                while j < len(lines) and lines[j].strip().startswith("|"):
                    j += 1
                return lines, i, j  # header index, end (exclusive)
    sys.exit("No task table found (needs ID, Depends, Est columns)")


def rows(lines, h, end):
    header = [c.lower() for c in cells(lines[h])]
    out = []
    for k in range(h + 2, end):
        c = cells(lines[k])
        if re.match(r"^T-\w+", c[0]):
            r = dict(zip(header, c))
            r["_line"] = k
            out.append(r)
    return header, out


def norm_status(r):
    s = r.get("status", "").strip().lower().replace(" ", "-").replace("_", "-")
    return s if s in STATUSES else "todo"


def deps(r):
    return [x for x in re.split(r"[,\s]+", r.get("depends", "")) if x and x != "-"]


def cmd_next(a):
    lines, h, end = load(a.tasks)
    _, rs = rows(lines, h, end)
    st = {r["id"]: norm_status(r) for r in rs}
    ready, running = [], []
    for r in rs:
        if a.unit and r.get("unit") != a.unit:
            continue
        s = st[r["id"]]
        if s == "in-progress":
            running.append(r)
        elif s == "todo" and all(st.get(d) == "done" for d in deps(r)):
            ready.append(r)
    print("In progress:")
    print("\n".join(f"  {r['id']} {r.get('title')} ({r.get('est')})" for r in running) or "  none")
    print("Ready (dependencies done):")
    print("\n".join(f"  {r['id']} {r.get('title')} ({r.get('est')}, {r.get('type', '')})" for r in ready) or "  none")
    blocked = [r for r in rs if st[r["id"]] == "blocked"]
    if blocked:
        print("Blocked:")
        print("\n".join(f"  {r['id']} {r.get('title')} {r.get('notes', '')}" for r in blocked))


def snippet(text, n=40):
    ls = text.strip().split("\n")
    return "\n".join(ls[:n]) + ("\n..." if len(ls) > n else "")


def cmd_context(a):
    lines, h, end = load(a.tasks)
    _, rs = rows(lines, h, end)
    by = {r["id"]: r for r in rs}
    if a.id not in by:
        sys.exit(f"{a.id} not found")
    t = by[a.id]
    root = a.root or os.path.dirname(os.path.dirname(os.path.abspath(a.tasks)))
    print(f"# Task {t['id']}: {t.get('title')}\n")
    print(f"Unit: {t.get('unit', '-')} | Est: {t.get('est')} | Type: {t.get('type', '-')} | Status: {norm_status(t)}")
    print(f"Stories: {t.get('stories', '-')} | NFRs: {t.get('nfrs', '-')} | Refs: {t.get('refs', '-')}\n")
    print("## Dependencies")
    for d in deps(t):
        print(f"- {d} {by[d].get('title') if d in by else '(unknown)'}: {norm_status(by[d]) if d in by else '?'}")
    if not deps(t):
        print("- none")
    # stories
    sf = os.path.join(root, "inception", "user-stories.md")
    if os.path.exists(sf):
        txt = open(sf, encoding="utf-8").read()
        for sid in re.findall(r"US-\d+", t.get("stories", "")):
            m = re.search(rf"(?ms)^##\s+{sid}\b.*?(?=^##\s+US-|\Z)", txt)
            print(f"\n## {sid}\n{snippet(m.group(0), 30) if m else 'not found in user-stories.md'}")
    rf = os.path.join(root, "inception", "requirements.md")
    if os.path.exists(rf):
        rtxt = open(rf, encoding="utf-8").read().split("\n")
        for nid in re.findall(r"NFR-\d+", t.get("nfrs", "")):
            hit = [l for l in rtxt if nid in l]
            print(f"\n## {nid}\n" + ("\n".join(hit[:3]) if hit else "not found in requirements.md"))
    refs = t.get("refs", "")
    for adr in re.findall(r"ADR-\d+", refs):
        num = adr.split("-")[1].zfill(4)
        fs = glob.glob(os.path.join(adr_dir(root), f"{num}-*.md"))
        if fs:
            txt = open(fs[0], encoding="utf-8").read()
            m = re.search(r"(?ms)^##\s+Decision\s*\n(.*?)(?=^##|\Z)", txt)
            print(f"\n## {adr} ({os.path.basename(fs[0])})\n{(m.group(1).strip() if m else snippet(txt, 12))}")
    for scr in re.findall(r"SCR-\d+", refs):
        for f in glob.glob(os.path.join(root, "design", "**", f"{scr}*"), recursive=True):
            print(f"\n## {scr} file: {f}")
    for op in [x for x in re.split(r"[,\s]+", refs) if re.match(r"^[a-z][A-Za-z0-9]+$", x)]:
        for f in glob.glob(os.path.join(root, "construction", "**", "openapi.y*ml"), recursive=True):
            txt = open(f, encoding="utf-8").read().split("\n")
            for i, l in enumerate(txt):
                if re.search(rf"operationId:\s*{op}\b", l):
                    print(f"\n## operation {op} ({f}:{i + 1})\n" + "\n".join(txt[max(0, i - 3):i + 12]))
    for f in glob.glob(os.path.join(root, "construction", "**", "domain-model.md"), recursive=True):
        if t.get("unit", "") and t["unit"] in f:
            print(f"\n## domain model: {f}")


def cmd_status(a):
    if a.status not in STATUSES:
        sys.exit(f"status must be one of {sorted(STATUSES)}")
    lines, h, end = load(a.tasks)
    header, rs = rows(lines, h, end)
    if "status" not in header:  # add column
        lines[h] = fmt(cells(lines[h]) + ["Status"])
        lines[h + 1] = fmt(cells(lines[h + 1]) + ["---"])
        for r in rs:
            lines[r["_line"]] = fmt(cells(lines[r["_line"]]) + ["todo"])
        header = header + ["status"]
    idx = header.index("status")
    done = False
    for r in rs:
        if r["id"] == a.id:
            c = cells(lines[r["_line"]])
            while len(c) <= idx:
                c.append("")
            c[idx] = a.status
            if a.note:
                if "notes" not in header:
                    lines[h] = fmt(cells(lines[h]) + ["Notes"])
                    lines[h + 1] = fmt(cells(lines[h + 1]) + ["---"])
                    for rr in rs:
                        lines[rr["_line"]] = fmt(cells(lines[rr["_line"]]) + [""])
                    c.append("")
                    header.append("notes")
                    sep = cells(lines[h])
                ni = header.index("notes")
                while len(c) <= ni:
                    c.append("")
                c[ni] = a.note
            lines[r["_line"]] = fmt(c)
            done = True
    if not done:
        sys.exit(f"{a.id} not found")
    open(a.tasks, "w", encoding="utf-8").write("\n".join(lines))
    print(f"{a.id} -> {a.status}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    n = sp.add_parser("next"); n.add_argument("tasks"); n.add_argument("--unit")
    c = sp.add_parser("context"); c.add_argument("tasks"); c.add_argument("id"); c.add_argument("--root", help="feature spec folder; default: two levels above tasks.md")
    s = sp.add_parser("status"); s.add_argument("tasks"); s.add_argument("id"); s.add_argument("status"); s.add_argument("--note")
    a = ap.parse_args()
    {"next": cmd_next, "context": cmd_context, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
