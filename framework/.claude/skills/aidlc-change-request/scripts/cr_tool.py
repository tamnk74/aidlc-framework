#!/usr/bin/env python3
"""Change requests after Spec Freeze (rule R3): log one, see its impact, track it to verified.

Usage:
  cr_tool.py impact --root aidlc/specs/NNN-slug --ids US-004.2 NFR-003      # before writing the CR
  cr_tool.py new    --root aidlc/specs/NNN-slug "What changes" --driver "Why" --ids US-004.2 [--contract]
  cr_tool.py status --root aidlc/specs/NNN-slug CR-002 approved --by "Lan (PO)" [--note "text"]
  cr_tool.py list   --root aidlc/specs/NNN-slug
  cr_tool.py check  --root aidlc/specs/NNN-slug          # exit 1 on a broken row or work left undone

The log is inception/change-requests.md, one row per CR:
  | CR | Date | Change | Driver | Affects | Status | Approved by | Notes |
Status moves proposed -> approved | rejected -> built -> verified. `approved` and `rejected` need
--by with the person's name: the tool records a decision, it never makes one (R4).
`check` lists, for each approved or built CR, the test cases whose last result is older than the CR:
those results no longer prove the changed spec.
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_trace  # shared readers and the impact view

STATUSES = ("proposed", "approved", "rejected", "built", "verified")
HEADER = """# Change requests
Changes to acceptance criteria, contracts or screens after Gate G2 (framework rule R3). The Product
Owner approves each one, plus the Architect when a contract changes.

| CR | Date | Change | Driver | Affects | Status | Approved by | Notes |
|---|---|---|---|---|---|---|---|
"""
ANY_ID = "|".join(S.ID[k] for k in ("ac", "us", "nfr", "fr", "tc", "scr", "tm"))


def log_path(F):
    return os.path.join(F, "inception", "change-requests.md")


def state(row):
    """First known status word in the cell: `approved, built` counts as built (the furthest one)."""
    words = [w for w in re.findall(r"[a-z]+", row.get("status", "").lower()) if w in STATUSES]
    return max(words, key=STATUSES.index) if words else ""


def cited(row):
    text = row.get("affects", "") + " " + row.get("change", "")
    out = []
    for kind in ("ac", "us", "nfr", "fr", "scr", "tm"):
        out += [i for i in S.ids(kind, text) if i not in out]
    return out


def affected_cases(F, id_list):
    out = []
    for i in id_list:
        for tc in aidlc_trace.impact(F, i)["structured"]["test cases"]:
            if tc not in out:
                out.append(tc)
    return out


def cmd_impact(F, a):
    for i in a.ids:
        print(aidlc_trace.impact_md(aidlc_trace.impact(F, i)) + "\n")
    print("## Checks to run again after the change\n")
    kinds = {re.match(r"[A-Z]+", i).group(0) for i in a.ids}
    print("- `tc_check.py` (test cases still cover every criterion)\n- `tasks_check.py` (a task builds the change)")
    if os.path.isdir(os.path.join(F, "design")) and kinds & {"US", "SCR"}:
        print("- `design_trace.py` (screens still show every criterion)")
    if a.contract:
        print("- `openapi_check.py` per changed contract; the Architect co-approves (R3)")
    if os.path.isfile(os.path.join(F, "construction", "threat-model.md")):
        print("- `threat_check.py` (a changed flow can open a threat)")
    print("- `aidlc_trace.py --strict`, then `aidlc_status.py` for anything it marks stale")


def cmd_new(F, a):
    path = log_path(F)
    if not os.path.isfile(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        S.write(path, HEADER)
    rows = S.change_requests(F)
    num = max([int(r["cr"].split("-")[1]) for r in rows], default=0) + 1
    cases = affected_cases(F, a.ids)
    tasks = sorted({t.split()[0] for i in a.ids for t in aidlc_trace.impact(F, i)["structured"]["tasks"]})
    affects = "; ".join(x for x in (
        ", ".join(a.ids), f"test cases {', '.join(cases)}" if cases else "", f"tasks {', '.join(tasks)}" if tasks else "",
        "contract (Architect co-approves)" if a.contract else "") if x) or "-"
    clean = lambda s: s.replace("|", "/").replace("\n", " ").strip()
    row = f"| CR-{num:03d} | {datetime.date.today().isoformat()} | {clean(a.change)} | {clean(a.driver)} | {affects} | proposed | - | |\n"
    text = S.read(path)
    S.write(path, text + ("" if text.endswith("\n") else "\n") + row)
    who = "the Product Owner and the Architect" if a.contract else "the Product Owner"
    print(f"added CR-{num:03d} as proposed to {os.path.relpath(path)}\nWaiting for {who}. Nothing changes in the spec until then.")


def cmd_status(F, a):
    if a.status in ("approved", "rejected") and not a.by:
        sys.exit(f"{a.status} needs --by \"<name (role)>\": a person decides a change request (R4)")
    path, done, out = log_path(F), False, []
    for ln in S.read(path).splitlines():
        c = S.cells(ln) if ln.strip().startswith("|") else []
        if c and c[0] == a.cr and len(c) >= 8:
            if a.status in ("built", "verified") and state({"status": c[5]}) not in ("approved", "built"):
                sys.exit(f"{a.cr} is '{c[5]}': it must be approved before it is {a.status}")
            c[5] = a.status
            if a.by:
                c[6] = f"{a.by}, {datetime.date.today().isoformat()}"
            if a.note:
                c[7] = (c[7] + " " if c[7] else "") + a.note.replace("|", "/")
            ln, done = "| " + " | ".join(c) + " |", True
        out.append(ln)
    if not done:
        sys.exit(f"{a.cr} not found in {path}")
    S.write(path, "\n".join(out) + "\n")
    print(f"{a.cr} is now {a.status}" + (f" (by {a.by})" if a.by else ""))


def cmd_list(F, a):
    rows = S.change_requests(F)
    print("| CR | Date | Status | Approved by | Change |\n|---|---|---|---|---|")
    for r in rows:
        print(f"| {r.get('cr')} | {r.get('date')} | {r.get('status')} | {r.get('approved by')} | {r.get('change', '')[:100]} |")
    print(f"\n{len(rows)} change request(s); " + ", ".join(f"{sum(1 for r in rows if state(r) == s)} {s}" for s in STATUSES))


def cmd_check(F, a):
    rows, res = S.change_requests(F), S.results(F)
    fails, todo, seen = [], [], set()
    g2 = [r for r in S.gate_rows(F) if r["gate"] == "G2" and r["decision"].startswith("approved")]
    for r in rows:
        cr, st = r.get("cr", ""), state(r)
        if cr in seen:
            fails.append(f"{cr}: duplicate ID")
        seen.add(cr)
        if not st:
            fails.append(f"{cr}: status '{r.get('status', '')}' has none of {', '.join(STATUSES)}")
        by = r.get("approved by", "").strip()
        if st in ("approved", "built", "verified", "rejected") and (not by or by in ("-", "?", "TBD") or by.startswith("<")):
            fails.append(f"{cr}: {st}, but nobody is named in Approved by (R4)")
        if not re.match(r"\d{4}-\d{2}-\d{2}$", r.get("date", "")):
            fails.append(f"{cr}: date '{r.get('date', '')}' is not YYYY-MM-DD")
        if st == "proposed":
            todo.append(f"{cr}: waiting for a decision")
        if st in ("approved", "built"):
            old = [tc for tc in affected_cases(F, cited(r))
                   if tc in res and res[tc].get("date", "") < r.get("date", "") and res[tc].get("result", "").upper() == "PASS"]
            if st == "approved":
                todo.append(f"{cr}: approved, not built yet")
            if old:
                todo.append(f"{cr}: {len(old)} test case(s) passed before the change and need a new run: {', '.join(old[:12])}"
                            + (" ..." if len(old) > 12 else ""))
            elif st == "built":
                todo.append(f"{cr}: built; QA verifies it, then `cr_tool.py status {cr} verified`")
    print(f"# Change request check ({os.path.basename(os.path.normpath(F))})\n")
    print(f"{len(rows)} change request(s)" + ("" if g2 or not rows else "; note: no approved G2 yet, so the spec is not frozen and "
                                               "a plain edit by the owner would do"))
    for title, items in (("Failures", fails), ("Still to do", todo)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nResult: {'FAIL' if fails else ('OPEN' if todo else 'PASS')}")
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("impact", "new", "status", "list", "check"):
        p = sp.add_parser(name)
        p.add_argument("--root", required=True, help="feature folder, number (003) or name")
        if name == "new":
            p.add_argument("change")
            p.add_argument("--driver", required=True)
        if name in ("impact", "new"):
            p.add_argument("--ids", nargs="+", required=True, help="the IDs that change: US-004.2, NFR-003, SCR-002 ...")
            p.add_argument("--contract", action="store_true", help="an API contract changes: the Architect co-approves")
        if name == "status":
            p.add_argument("cr")
            p.add_argument("status", choices=STATUSES)
            p.add_argument("--by")
            p.add_argument("--note")
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    for i in getattr(a, "ids", []):
        if not re.fullmatch(ANY_ID, i):
            sys.exit(f"'{i}' is not an ID this tool knows (US-004, US-004.2, NFR-003, FR-001, TC-018, SCR-002, TM-001)")
    {"impact": cmd_impact, "new": cmd_new, "status": cmd_status, "list": cmd_list, "check": cmd_check}[a.cmd](F, a)


if __name__ == "__main__":
    main()
