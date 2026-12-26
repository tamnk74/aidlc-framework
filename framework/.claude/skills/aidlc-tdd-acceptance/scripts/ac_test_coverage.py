#!/usr/bin/env python3
"""Report which AI-DLC acceptance criteria have tests (found by ID in test files).

Usage: ac_test_coverage.py --stories aidlc/specs/NNN-slug/inception/user-stories.md --tests DIR [DIR ...] [--tasks tasks.md --task T-003 | --story US-001]
Criterion IDs look like US-001.2 (also matched as US_001_2). IDs repeat across features: `025/US-001.2`, or a
`(025)` above it, says whose it is; one that names no feature counts, with a warning. Exit 1 if any criterion in scope is untested, or none can be read.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs as S  # shared readers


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
    ap.add_argument("--tests", required=True, nargs="+")
    ap.add_argument("--tasks")
    ap.add_argument("--task")
    ap.add_argument("--story", action="append")
    a = ap.parse_args()
    S.need_folders(ap, a.tests)
    st = S.stories_in(a.stories)
    scope = a.story or (task_stories(a.tasks, a.task) if a.tasks and a.task else list(st))
    feature = os.path.dirname(os.path.dirname(os.path.abspath(a.stories)))
    weak = set()
    found = S.code_tests(a.tests, feature if re.match(r"\d{3}-", os.path.basename(feature)) else None, weak=weak)
    miss, tot = [], 0
    print("# Acceptance criteria test coverage\n")
    for sid in scope:
        if sid not in st:
            print(f"- {sid}: not found in stories file")
            continue
        print(f"## {sid} ({st[sid]['priority'] or '?'})")
        for ac, text in st[sid]["acs"].items():
            tot += 1
            refs = found.get(ac, [])
            if refs:
                print(f"- [x] {ac} {text[:70]} -> {', '.join(refs[:3])}" + (" (names no feature)" if ac in weak else ""))
            else:
                print(f"- [ ] {ac} {text[:70]} -> NO TEST")
                miss.append(ac)
    known = {ac for s in st.values() for ac in s["acs"]}
    unknown = sorted(set(found) - known)
    if unknown:
        print("\nTests referencing unknown criteria: " + ", ".join(unknown))
    unsure = sorted(weak & known)
    if unsure:
        print("\nWarning, tests that name no feature may belong to another one: " + ", ".join(unsure))
    print(f"\nCovered {tot - len(miss)}/{tot} criteria in scope.")
    if not tot:  # nothing read is not nothing missing
        print(f"FAIL: no criterion in scope could be read from {a.stories}")
    sys.exit(1 if miss or not tot else 0)


if __name__ == "__main__":
    main()
