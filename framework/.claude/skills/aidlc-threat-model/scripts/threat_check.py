#!/usr/bin/env python3
"""Check a feature's threat model: every threat has a control, a proof and a status.

Usage: threat_check.py --root aidlc/specs/NNN-slug [--file construction/threat-model.md]

Reads the table whose rows start with `| TM-`. Columns: ID, Threat, STRIDE, Component, Risk,
Mitigation, Verified by, Owner, Status.
FAIL: duplicate IDs, unknown status or risk, a `mitigated` row with no Verified by, a Verified by
      ID (TC-nnn, T-nnn) that does not exist in the feature, an `accepted` row with no owner,
      a High risk still `open`.
WARN: a STRIDE category with no row and no "not applicable" note, a Medium risk still `open`,
      a mitigation whose test case last FAILED.
Exit 1 on any FAIL. The result is evidence for Gates G2 and G5, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

STATUSES = ("open", "mitigated", "accepted", "transferred")
RISKS = ("high", "medium", "low")
STRIDE = {"S": "spoofing", "T": "tampering", "R": "repudiation", "I": "information disclosure",
          "D": "denial of service", "E": "elevation of privilege"}


def letters(cell):
    """STRIDE letters from a cell written as `S, T`, `ST` or full words."""
    found = {k for k, word in STRIDE.items() if word in cell.lower()}
    return found | {c for c in re.sub(r"[^A-Z]", "", cell if len(cell) <= 12 else "") if c in STRIDE}


def blank(v):
    return not v or v.strip() in ("-", "—", "n/a", "N/A", "none", "TBD", "?") or v.strip().startswith("<")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--file", default=os.path.join("construction", "threat-model.md"))
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, a.file)
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: write it with the aidlc-threat-model skill")
    text = S.read(path)
    rows = S.table_rows(text, r"^TM-\d+$")
    if not rows:
        sys.exit("No threat rows found (rows must start with | TM-)")
    tcs, tasks, res = {t["id"] for t in S.test_cases(F)}, {t["id"] for t in S.tasks(F)}, S.results(F)
    fails, warns, seen, covered = [], [], set(), set()
    for r in rows:
        tid, status, risk = r.get("id", ""), r.get("status", "").lower(), r.get("risk", "").lower()
        if tid in seen:
            fails.append(f"{tid}: duplicate ID")
        seen.add(tid)
        covered |= letters(r.get("stride", ""))
        if not letters(r.get("stride", "")):
            fails.append(f"{tid}: STRIDE cell names no category")
        if status not in STATUSES:
            fails.append(f"{tid}: status '{r.get('status', '')}' is not one of {', '.join(STATUSES)}")
        if risk not in RISKS:
            fails.append(f"{tid}: risk '{r.get('risk', '')}' is not High, Medium or Low")
        proof = S.ids("tc", r.get("verified by", "")) + S.ids("task", r.get("verified by", ""))
        for pid in proof:
            if pid not in tcs and pid not in tasks:
                fails.append(f"{tid}: Verified by {pid}, which is not in this feature's test cases or tasks")
            elif res.get(pid, {}).get("result", "").upper() == "FAIL":
                warns.append(f"{tid}: its test case {pid} last FAILED")
        if status == "mitigated":
            if blank(r.get("mitigation", "")):
                fails.append(f"{tid}: mitigated, but the Mitigation cell is empty")
            if not proof:
                fails.append(f"{tid}: mitigated, but nothing proves it (Verified by needs a TC or T id)")
        if status == "accepted" and blank(r.get("owner", "")):
            fails.append(f"{tid}: accepted, but no owner is named (R4: a person accepts a risk)")
        if status == "open" and risk == "high":
            fails.append(f"{tid}: High risk still open")
        if status == "open" and risk == "medium":
            warns.append(f"{tid}: Medium risk still open")
    na = "\n".join(l for l in text.splitlines() if re.search(r"(?i)not applicable", l))
    for k, word in STRIDE.items():
        if k not in covered and not re.search(rf"(?i)not applicable[^\n]*\b({k}\b|{word})", na):
            warns.append(f"no threat considers {word} ({k}); add a row or a 'not applicable' reason")

    by = lambda key, val: sum(1 for r in rows if r.get(key, "").lower() == val)
    print(f"# Threat model check ({os.path.relpath(path)})\n")
    print(f"{len(rows)} threats: " + ", ".join(f"{by('status', s)} {s}" for s in STATUSES) + "; "
          + ", ".join(f"{by('risk', r)} {r}" for r in RISKS))
    print(f"Document status: {S.doc_state(path)}")
    for title, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nResult: {'FAIL' if fails else 'PASS'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
