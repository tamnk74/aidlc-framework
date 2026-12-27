#!/usr/bin/env python3
"""Check AI-DLC test cases against acceptance criteria and NFRs, and export a CSV.

Usage:
  tc_check.py --root NNN [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]
  tc_check.py aidlc/specs/NNN-slug/qa/test-cases.md --stories aidlc/specs/NNN-slug/inception/user-stories.md \
      [--requirements aidlc/specs/NNN-slug/inception/requirements.md] [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]

test-cases.md holds a table whose rows start with "| TC-". Required columns: ID, Covers, Title,
Type, Priority, Expected. Covers (or Proves) lists AC IDs (US-001.2) and/or NFR IDs.
FAIL: duplicate TC IDs, unknown AC/NFR IDs, a TC that covers nothing, a TC with no expected result,
      a Must-story AC with no test case (a story with no priority counts as Must); no criterion that can be read.
WARN: Should/Could AC with no test case, Must story with no negative or boundary case, NFR with no case; no "Often missed" table
      (references/often-missed.md), or a situation in it with neither a known test case nor a reason (`none: ...`).
Exit 1 on any FAIL.
"""
import argparse, csv, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs as S  # shared readers


def situations():
    """The names in the first column of often-missed.md."""
    text = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "often-missed.md"))
    return re.findall(r"(?m)^\| \*\*(.+?)\*\* \|", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="?")
    ap.add_argument("--root", help="feature folder, number (003) or name; fills in the paths below")
    ap.add_argument("--stories")
    ap.add_argument("--requirements")
    ap.add_argument("--csv")
    a = ap.parse_args()
    S.root_defaults(ap, a, {"cases": ("qa/test-cases.md", True), "stories": ("inception/user-stories.md", True),
                            "requirements": ("inception/requirements.md", False)})

    stories = S.stories_in(a.stories)
    ac_story = {ac: sid for sid, s in stories.items() for ac in s["acs"]}
    nfrs = set(re.findall(r"NFR-\d+", open(a.requirements, encoding="utf-8").read())) if a.requirements else set()
    rows = S.test_case_rows(a.cases)
    header = list(dict.fromkeys(k for r in rows for k in r))
    fails, warns = [], []
    if not ac_story:
        fails.append(f"{a.stories}: no acceptance criterion can be read (a numbered list under **Acceptance criteria**, or items starting US-001.1)")

    for col in ("id", "covers", "expected"):
        if col not in header and not (col == "covers" and "proves" in header):
            fails.append(f"test-cases table has no '{col}' column (found: {', '.join(header) or 'no table'})")
    seen, covered, nfr_cov, neg = set(), {}, {}, set()
    for r in rows:
        tid = r.get("id", "")
        if tid in seen:
            fails.append(f"{tid}: duplicate ID")
        seen.add(tid)
        cov = S.covered(r)
        acs = [x for x in cov if x.startswith("US-")]
        ns = [x for x in cov if x.startswith("NFR-")]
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

    for sid, s in sorted(stories.items(), key=lambda kv: int(kv[0][3:])):
        must = S.is_must(s)
        for ac in s["acs"]:
            if ac not in covered:
                (fails if must else warns).append(f"{ac} ({s['priority']}): no test case")
        if must and s["acs"] and sid not in neg:
            warns.append(f"{sid} (Must): no negative, boundary, error or security case")
    for n in sorted(nfrs - set(nfr_cov), key=lambda x: int(x[4:])):
        warns.append(f"{n}: no test case (fine only if verified another way; say how in test-plan.md)")

    asked = situations()
    said = {r.get("situation", "").strip("* ").lower(): next((v for k, v in r.items() if k.startswith("cases")), "")
            for r in S.table_rows(S.section(S.read(a.cases), "often missed"), r"^(?!Situation$)[A-Z*]")}
    if not said:
        warns.append(f"no \"Often missed\" table: say for each of {len(asked)} situations which case covers it, or why none does (references/often-missed.md)")
    else:
        bare = [s for s in asked if not re.match(r"(?i)none\s*:\s*\S", said.get(s.lower(), "")) and not set(re.findall(r"TC-\d+", said.get(s.lower(), ""))) & seen]
        if bare:
            warns.append(f"often missed, with no case and no reason: {', '.join(bare)}")

    n_ac = sum(len(s["acs"]) for s in stories.values())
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
