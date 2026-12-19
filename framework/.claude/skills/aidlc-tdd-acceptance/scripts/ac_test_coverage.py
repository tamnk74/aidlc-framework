#!/usr/bin/env python3
"""Report which AI-DLC acceptance criteria have tests (found by ID in test files).

Usage: ac_test_coverage.py --stories user-stories.md --tests tests_dir [--tasks tasks.md --task T-003 | --story US-001]
Criterion IDs look like US-001.2 (also matched as US_001_2). Exit 1 if any criterion in scope is untested.
"""
import argparse, os, re, sys

TEST_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rb", ".cs", ".php", ".rs", ".feature", ".swift")


def stories(path):
    out = {}
    for p in re.split(r"(?m)^##\s+(?=US-\d+)", open(path, encoding="utf-8").read())[1:]:
        sid = re.match(r"US-\d+", p).group(0)
        pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", p)
        acs, on = [], False
        for line in p.splitlines():
            if re.search(r"acceptance criteria", line, re.I):
                on = True
                continue
            if on:
                m = re.match(r"^\s*(\d+)\.\s+(.+)", line)
                if m:
                    acs.append((f"{sid}.{m.group(1)}", m.group(2).strip()))
                elif line.startswith("**") and acs:
                    on = False
        out[sid] = {"priority": pr.group(1) if pr else "?", "acs": acs}
    return out


def task_stories(path, tid):
    lines = open(path, encoding="utf-8").read().splitlines()
    header = None
    for ln in lines:
        if ln.strip().startswith("|"):
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            low = [x.lower() for x in c]
            if "id" in low and "depends" in low:
                header = low
            elif header and c[0] == tid:
                return re.findall(r"US-\d+", dict(zip(header, c)).get("stories", ""))
    sys.exit(f"task {tid} not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stories", required=True)
    ap.add_argument("--tests", required=True)
    ap.add_argument("--tasks")
    ap.add_argument("--task")
    ap.add_argument("--story", action="append")
    a = ap.parse_args()
    st = stories(a.stories)
    scope = a.story or (task_stories(a.tasks, a.task) if a.tasks and a.task else list(st))
    found = {}
    pat = re.compile(r"US[-_ ]?(\d+)[.\-_ ](\d+)")
    for root, _, files in os.walk(a.tests):
        if any(p in root for p in ("node_modules", ".git", "__pycache__")):
            continue
        for f in files:
            if f.endswith(TEST_EXT):
                p = os.path.join(root, f)
                for i, line in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
                    for m in pat.finditer(line):
                        ac = f"US-{int(m.group(1)):03d}.{int(m.group(2))}"
                        found.setdefault(ac, set()).add(f"{os.path.relpath(p, a.tests)}:{i}")
    miss, tot = [], 0
    print("# Acceptance criteria test coverage\n")
    for sid in scope:
        if sid not in st:
            print(f"- {sid}: not found in stories file")
            continue
        print(f"## {sid} ({st[sid]['priority']})")
        for ac, text in st[sid]["acs"]:
            tot += 1
            refs = sorted(found.get(ac, []))
            if refs:
                print(f"- [x] {ac} {text[:70]} -> {', '.join(refs[:3])}")
            else:
                print(f"- [ ] {ac} {text[:70]} -> NO TEST")
                miss.append(ac)
    known = {ac for s in st.values() for ac, _ in s["acs"]}
    unknown = sorted(set(found) - known)
    if unknown:
        print("\nTests referencing unknown criteria: " + ", ".join(unknown))
    print(f"\nCovered {tot - len(miss)}/{tot} criteria in scope.")
    sys.exit(1 if miss else 0)


if __name__ == "__main__":
    main()
