#!/usr/bin/env python3
"""Check a feature's risk register and rank it (Phase 1 Analyze).

Usage: risk_check.py --root aidlc/specs/NNN-slug [--top 5]

Reads the RK-nn rows of the Risks section of inception/requirements.md. Columns: ID, Risk,
Category (optional), Likelihood, Impact, Mitigation, Owner, Status, Rests on (optional).
Format: .claude/skills/aidlc-risk-identification/references/risk-catalog.md
FAIL: duplicate IDs; an unknown category, likelihood, impact or status; no owner; no mitigation when
      likelihood or impact is high; `accepted` without a name (R4); a `Rests on` or mitigation citing
      an FR, NFR, US, OQ, EX, CON or TH that the feature does not define.
WARN: no register yet; an open blocker; a high x high risk still open.
Prints the register ranked by likelihood x impact and the top N. Exit 1 on any FAIL.
The result is evidence for Gate G1, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

SCORE = {"low": 1, "medium": 2, "high": 3}
STATUS = ("open", "mitigated", "accepted", "closed")
CATEGORIES = ("technical", "dependency", "blocker", "security", "compliance", "operational", "schedule", "people")


def blank(v):
    return not v or v.strip() in ("-", "—", "n/a", "N/A", "none", "TBD", "?") or v.strip().startswith("<")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--top", type=int, default=5)
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    if not os.path.isfile(os.path.join(F, "inception", "requirements.md")):
        sys.exit("inception/requirements.md not found: draft the requirements with aidlc-requirements-analysis first")

    first = lambda r: list(r.values())[0]
    rows, fails, warns, seen = S.risks(F), [], [], set()
    req = S.requirements(F)
    known = {
        "fr": {k for k in req if k.startswith("FR")}, "nfr": {k for k in req if k.startswith("NFR")},
        "us": set(S.stories(F)), "oq": set(S.question_ids(F)), "ex": {first(r) for r in S.extracted(F)},
        "con": {first(r) for r in S.contradictions(F)}, "th": {first(r) for r in S.themes(F)},
    }
    if not rows:
        warns.append("no risk register yet (Risks section of requirements.md, rows RK-nn)")
    ranked = []
    for r in rows:
        rid = first(r)
        if rid in seen:
            fails.append(f"{rid}: duplicate ID")
        seen.add(rid)
        lk, im = r.get("likelihood", "").strip().lower(), r.get("impact", "").strip().lower()
        st, cat = r.get("status", "").strip().lower(), r.get("category", "").strip().lower()
        for col, v in (("likelihood", lk), ("impact", im)):
            if v not in SCORE:
                fails.append(f"{rid}: {col} '{v}' is not low, medium or high")
        if "category" in r and cat not in CATEGORIES:
            fails.append(f"{rid}: category '{r.get('category', '')}' is not one of {', '.join(CATEGORIES)}")
        if blank(r.get("owner", "")):
            fails.append(f"{rid}: no owner")
        if "high" in (lk, im) and blank(r.get("mitigation", "")):
            fails.append(f"{rid}: {'likelihood' if lk == 'high' else 'impact'} is high, but there is no mitigation")
        if st.split(" ")[0].strip("(") not in STATUS:
            fails.append(f"{rid}: status '{r.get('status', '')}' is not one of {', '.join(STATUS)}")
        elif st.startswith("accepted") and not re.search(r"accepted\s*[(:,-]\s*\w", st):
            fails.append(f"{rid}: accepted, but by nobody named (R4)")
        cited = r.get("rests on", "") + " " + r.get("mitigation", "")
        for kind, ids in known.items():
            for i in S.ids(kind, cited):
                if i not in ids:
                    fails.append(f"{rid}: cites {i}, which this feature does not define")
        if cat == "blocker" and st.startswith("open"):
            warns.append(f"{rid}: open blocker ({r.get('owner', '?')} can unblock it): {r.get('risk', '')[:60]}")
        if lk == im == "high" and st.startswith("open"):
            warns.append(f"{rid}: high likelihood and high impact, still open")
        ranked.append((SCORE.get(lk, 0) * SCORE.get(im, 0), rid, r))
    ranked.sort(key=lambda x: (-x[0], x[1]))

    print(f"# Risk check ({os.path.relpath(F)})\n")
    by = lambda c: sum(1 for _, _, r in ranked if r.get("category", "").strip().lower() == c)
    print(f"{len(rows)} risks" + (": " + ", ".join(f"{by(c)} {c}" for c in CATEGORIES if by(c)) if any(by(c) for c in CATEGORIES) else ""))
    if ranked:
        print(f"\n## Top {min(a.top, len(ranked))}\n\n| Rank | ID | Score | Risk | Mitigation | Owner | Status |\n|---|---|---|---|---|---|---|")
        for n, (score, rid, r) in enumerate(ranked[:a.top], 1):
            print(f"| {n} | {rid} | {score} | {r.get('risk', '')[:80]} | {r.get('mitigation', '')[:60]} | {r.get('owner', '')} | {r.get('status', '')} |")
    for title, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nResult: {'FAIL' if fails else 'PASS'} ({len(fails)} error(s), {len(warns)} warning(s))")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
