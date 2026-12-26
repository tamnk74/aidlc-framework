#!/usr/bin/env python3
"""Check AI-DLC test cases against acceptance criteria and NFRs, and export a CSV.

Usage:
  tc_check.py --root NNN [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]
  tc_check.py aidlc/specs/NNN-slug/qa/test-cases.md --stories aidlc/specs/NNN-slug/inception/user-stories.md \
      [--requirements aidlc/specs/NNN-slug/inception/requirements.md] [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]

test-cases.md holds a table whose rows start with "| TC-". Required columns: ID, Covers, Title,
Type, Priority, Expected. Covers lists AC IDs (US-001.2) and/or NFR IDs.
FAIL: duplicate TC IDs, unknown AC/NFR IDs, a TC that covers nothing, a TC with no expected result,
      a Must-story AC with no test case.
WARN: Should/Could AC with no test case, Must story with no negative or boundary case, NFR with no case.
Exit 1 on any FAIL.
"""
import argparse, csv, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs  # shared readers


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
                    acs.append(f"{sid}.{m.group(1)}")
                elif line.startswith("**") and acs:
                    on = False
        out[sid] = {"priority": pr.group(1) if pr else "?", "acs": acs}
    return out


def test_cases(path):
    header, rows = None, []
    for ln in open(path, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("|"):
            continue
        c = [x.strip() for x in s.strip("|").split("|")]
        if re.match(r"^TC-\d+", c[0]):
            if header:
                rows.append(dict(zip(header, c)))
        elif not set(c[0]) <= set("-: "):
            header = [x.lower() for x in c]
    return header or [], rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="?")
    ap.add_argument("--root", help="feature folder, number (003) or name; fills in the paths below")
    ap.add_argument("--stories")
    ap.add_argument("--requirements")
    ap.add_argument("--csv")
    a = ap.parse_args()
    aidlc_specs.root_defaults(ap, a, {"cases": ("qa/test-cases.md", True), "stories": ("inception/user-stories.md", True),
                                      "requirements": ("inception/requirements.md", False)})

    S = stories(a.stories)
    ac_story = {ac: sid for sid, s in S.items() for ac in s["acs"]}
    nfrs = set(re.findall(r"NFR-\d+", open(a.requirements, encoding="utf-8").read())) if a.requirements else set()
    header, rows = test_cases(a.cases)
    fails, warns = [], []

    for col in ("id", "covers", "expected"):
        if col not in header:
            fails.append(f"test-cases table has no '{col}' column (found: {', '.join(header) or 'no table'})")
    seen, covered, nfr_cov, neg = set(), {}, {}, set()
    for r in rows:
        tid = r.get("id", "")
        if tid in seen:
            fails.append(f"{tid}: duplicate ID")
        seen.add(tid)
        cov = r.get("covers", "")
        acs = re.findall(r"US-\d+\.\d+", cov)
        ns = re.findall(r"NFR-\d+", cov)
        if not acs and not ns:
            fails.append(f"{tid}: covers no acceptance criterion or NFR")
        for ac in acs:
            if ac not in ac_story:
                fails.append(f"{tid}: unknown acceptance criterion {ac}")
            covered.setdefault(ac, []).append(tid)
        for n in ns:
            if nfrs and n not in nfrs:
                fails.append(f"{tid}: unknown {n}")
            nfr_cov.setdefault(n, []).append(tid)
        if "expected" in header and not r.get("expected", "").strip("- "):
            fails.append(f"{tid}: no expected result")
        if re.search(r"negative|boundary|error|security", r.get("type", ""), re.I):
            neg |= {ac_story.get(ac) for ac in acs}

    for sid, s in sorted(S.items(), key=lambda kv: int(kv[0][3:])):
        must = s["priority"].lower().startswith("must")
        for ac in s["acs"]:
            if ac not in covered:
                (fails if must else warns).append(f"{ac} ({s['priority']}): no test case")
        if must and s["acs"] and sid not in neg:
            warns.append(f"{sid} (Must): no negative, boundary, error or security case")
    for n in sorted(nfrs - set(nfr_cov), key=lambda x: int(x[4:])):
        warns.append(f"{n}: no test case (fine only if verified another way; say how in test-plan.md)")

    n_ac = sum(len(s["acs"]) for s in S.values())
    print(f"# Test case check\n\n{len(rows)} test cases; {len(set(covered) & set(ac_story))}/{n_ac} acceptance criteria covered; "
          f"{len(set(nfr_cov) & nfrs) if nfrs else len(nfr_cov)}/{len(nfrs) or '?'} NFRs covered\n")
    for title, items in (("FAIL", fails), ("WARN", warns)):
        if items:
            print(f"## {title} ({len(items)})")
            print("\n".join(f"- {x}" for x in items) + "\n")
    if a.csv and rows:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {a.csv}")
    print(f"Result: {'FAIL' if fails else 'PASS'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
