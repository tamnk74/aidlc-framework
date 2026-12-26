#!/usr/bin/env python3
"""Check a feature's Requirements Brief and its stakeholder validation record (Phase 1 Analyze).

Usage: brief_check.py --root aidlc/specs/NNN-slug [--validation]

Brief (inception/requirements-brief.md, format in
.claude/skills/aidlc-requirements-brief/references/brief-template.md):
FAIL: no brief; no `Status:` line; a required section missing; a Must story or one of its acceptance
      criteria not in the brief; an open question or a risk with high likelihood or impact left out;
      an ID (FR, NFR, US, US.n, OQ, RK, DEC, TH, SRC) that the feature does not define; a Sign-off or
      `Validated` status with no approved G1 row in gates.md (R4).
WARN: a criterion in the brief not written as Given / When / Then; no data classification stated.
Validation (inception/validation.md, format in
.claude/skills/aidlc-stakeholder-validation/references/validation-template.md), checked in both modes:
FAIL: a decision with no decider or date; a decision citing a CON or OQ that does not exist; a
      contradiction marked decided by a decision that is not recorded.
WARN: no validation record; a read-back still pending; an open contradiction.
`--validation` checks only the validation record. Exit 1 on any FAIL. Evidence for Gate G1, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

SECTIONS = ("problem statement", "users", "scope", "acceptance criteria", "constraints", "decisions",
            "open questions", "risks", "readiness", "sign-off")


def blank(v):
    return not v or v.strip() in ("-", "—", "n/a", "N/A", "none", "TBD", "?") or v.strip().startswith("<")


def check_validation(F, fails, warns):
    first = lambda r: list(r.values())[0]
    path = os.path.join(F, "inception", "validation.md")
    if not os.path.isfile(path):
        warns.append("no inception/validation.md: run the human review and read-backs (aidlc-stakeholder-validation)")
        return
    text = S.read(path)
    cons = {first(r): r for r in S.contradictions(F)}
    oqs = set(S.question_ids(F))
    decs = S.decisions(F)
    dec_ids = {first(r) for r in decs}
    for r in decs:
        did = first(r)
        if blank(r.get("decided by", "")):
            fails.append(f"{did}: no decider (R4: a named person decides)")
        if not re.search(r"\d{4}-\d{2}-\d{2}", r.get("date", "")):
            fails.append(f"{did}: no date")
        conflict = r.get("conflict or question", "")
        for c in S.ids("con", conflict):
            if c not in cons:
                fails.append(f"{did}: decides {c}, which research-synthesis.md does not define")
        for q in S.ids("oq", conflict):
            if q not in oqs:
                fails.append(f"{did}: decides {q}, which requirements.md does not define")
    for cid, r in cons.items():
        st = r.get("status", "").strip().lower()
        for d in S.ids("dec", r.get("status", "")):
            if d not in dec_ids:
                fails.append(f"{cid}: marked decided by {d}, which validation.md does not record")
        if st.startswith("open") or blank(st):
            warns.append(f"{cid}: contradiction still open; decide it in validation")
    for r in S.table_rows(S.section(text, "read-backs"), r"^(?!Stakeholder$)(?!:?-+:?$)\S.*"):
        if re.match(r"(?i)^\s*pending", r.get("reply", "")) or blank(r.get("reply", "")):
            warns.append(f"read-back to {list(r.values())[0]} still pending")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--validation", action="store_true", help="check only inception/validation.md")
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    fails, warns = [], []
    check_validation(F, fails, warns)
    title = "Validation check"
    if not a.validation:
        title = "Requirements brief check"
        path = os.path.join(F, "inception", "requirements-brief.md")
        if not os.path.isfile(path):
            sys.exit(f"{path} not found: write it with the aidlc-requirements-brief skill")
        text = S.read(path)
        first = lambda r: list(r.values())[0]
        if not S.has_status_line(path):
            fails.append("no `Status:` line (Status: Draft until G1)")
        heads = [h.strip().lower() for h in re.findall(r"(?m)^##\s+(.+)$", text)]
        for sec in SECTIONS:
            if not any(h.startswith(sec) for h in heads):
                fails.append(f"section '## {sec.capitalize()}' is missing")
        stories, req = S.stories(F), S.requirements(F)
        for sid, d in stories.items():
            if d["priority"].lower() != "must":
                continue
            missing = [ac for ac in d["acs"] if not re.search(rf"(?<![\w.]){re.escape(ac)}(?!\d)", text)]
            if not re.search(rf"(?<![\w/]){sid}\b", text):
                fails.append(f"{sid} (Must) is not in the brief")
            elif missing:
                fails.append(f"{sid} (Must): criteria {', '.join(missing)} are not in the brief")
        for r in S.open_questions(F):
            if not re.search(rf"\b{re.escape(first(r))}\b", text):
                fails.append(f"open question {first(r)} is not listed (an approver must see it)")
        for r in S.risks(F):
            if "high" in (r.get("likelihood", "").lower(), r.get("impact", "").lower()) and first(r) not in text:
                fails.append(f"{first(r)} has high likelihood or impact and is not in the risk list")
        known = {
            "fr": {k for k in req if k.startswith("FR")}, "nfr": {k for k in req if k.startswith("NFR")},
            "us": set(stories), "ac": {ac for d in stories.values() for ac in d["acs"]},
            "oq": set(S.question_ids(F)), "rk": {first(r) for r in S.risks(F)},
            "dec": {first(r) for r in S.decisions(F)}, "th": {first(r) for r in S.themes(F)},
            "src": {first(r) for r in S.sources(F)},
        }
        for kind, ids in known.items():
            for i in S.ids(kind, text):
                if i not in ids:
                    fails.append(f"the brief cites {i}, which the feature does not define")
        loose = [m.group(1) for m in re.finditer(r"(?m)^\s*\d+\.\s+(US-\d+\.\d+)\s+(.+)$", text)
                 if not re.search(r"(?i)\bgiven\b.*\bwhen\b.*\bthen\b", m.group(2))]
        if loose:
            warns.append(f"criteria not written as Given / When / Then: {', '.join(loose[:8])}")
        if not re.search(r"(?i)classification", S.section(text, "constraints")):
            warns.append("Constraints do not state the data classification of what the feature touches")
        signed = S.section(text, "sign-off")
        g1 = any(r["gate"] == "G1" and r["decision"].startswith("approved") for r in S.gate_rows(F))
        if (re.search(r"(?i)\b(approved|signed)\b", "\n".join(signed.splitlines()[1:])) or
                S.doc_state(path) == "validated") and not g1:
            fails.append("the brief records a sign-off, but gates.md has no approved G1 row (R4)")

    print(f"# {title} ({os.path.relpath(F)})")
    for t, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {t}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nResult: {'FAIL' if fails else 'PASS'} ({len(fails)} error(s), {len(warns)} warning(s))")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
