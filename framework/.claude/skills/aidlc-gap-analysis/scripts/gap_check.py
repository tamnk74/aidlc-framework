#!/usr/bin/env python3
"""Lint a feature's Phase 1 requirements and gaps, and measure ambiguity (Phase 1 Analyze).

Usage: gap_check.py --root aidlc/specs/NNN-slug [--max-ambiguity 10]

Reads inception/requirements.md (FR, NFR, Open questions OQ-n, Assumptions A-n, risk IDs RK-nn),
inception/gap-analysis.md (GAP-nn) when present, and every other inception/*.md for cited IDs.
Formats: .claude/skills/aidlc-gap-analysis/references/gap-lenses.md (the risk register itself is
checked by risk_check.py in aidlc-risk-identification)
FAIL: no requirements; an FR with no Source; a Source citing an EX, SRC or OQ that does not exist;
      an ID (FR, NFR, US, UOW, OQ, RK, EX, SRC, TH, CON, GAP) cited in inception/ but defined nowhere,
      once the file that defines that kind exists (DEC too, once validation.md exists); a gap with an
      unknown severity or status, a route to an unknown ID, a high gap still open or unrouted, or an
      `accepted` gap without a name.
WARN: vague words with no number in an FR or NFR; an NFR with no number; TBD cells; ambiguity
      (open questions / requirements) at or above the target; no gap analysis yet; assumptions not
      yet validated.
Exit 1 on any FAIL. The result is evidence for Gate G1, not an approval.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

LEVELS = ("low", "medium", "high")
GAP_STATUS = ("open", "routed", "closed", "accepted")
VAGUE = ["fast", "quick", "quickly", "slow", "easy", "easily", "simple", "intuitive", "user-friendly", "friendly",
         "seamless", "seamlessly", "robust", "scalable", "efficient", "flexible", "secure", "reliable", "appropriate",
         "appropriately", "adequate", "reasonable", "as needed", "as appropriate", "if possible", "etc", "and/or",
         "minimal", "optimal", "modern", "better", "improved", "enhanced", "some", "several", "many", "few", "large",
         "small", "real-time", "instant", "instantly", "tbd"]


def blank(v):
    return not v or v.strip() in ("-", "—", "n/a", "N/A", "none", "TBD", "?") or v.strip().startswith("<")


def named(status):
    """`accepted (Lan, 2026-01-02)` names someone; bare `accepted` does not."""
    return bool(re.search(r"accepted\s*[(:,-]\s*\w", status, re.I))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--max-ambiguity", type=float, default=10.0, help="target in percent (default 10)")
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    J = lambda *x: os.path.join(F, "inception", *x)
    req_path = J("requirements.md")
    if not os.path.isfile(req_path):
        sys.exit(f"{req_path} not found: draft the requirements with aidlc-requirements-analysis first")

    fails, warns = [], []
    first = lambda r: list(r.values())[0]
    req = S.requirements(F)
    if not req:
        fails.append("requirements.md has no FR or NFR rows")
    req_text = S.read(req_path)
    fr_rows = S.table_rows(S.section(req_text, "functional requirements"), r"^FR-\d+$")
    srcs, exs = {first(r) for r in S.sources(F)}, {first(r) for r in S.extracted(F)}
    oqs = set(S.question_ids(F))
    assumptions = {first(r) for r in S.table_rows(S.section(req_text, "assumptions"), r"^A-\d+$")}
    risks, gaps = S.risks(F), S.gaps(F)

    # 1. requirements text
    for r in fr_rows:
        fid, src = first(r), r.get("source", "")
        if "source" in r and blank(src):
            fails.append(f"{fid}: no Source (cite the intent, a question, or the statements it came from)")
        for kind, known, where in (("ex", exs, "extracted.md"), ("src", srcs, "sources.md"), ("oq", oqs, "Open questions")):
            for i in S.ids(kind, src):
                if i not in known:
                    fails.append(f"{fid}: Source cites {i}, which is not in {where}")
    for rid, d in req.items():
        text = d["text"]
        hits = [w for w in VAGUE if re.search(rf"(?i)(?<![\w-]){re.escape(w)}(?![\w-])", text)]
        if hits and not re.search(r"\d", text):
            warns.append(f"{rid}: vague without a number ({', '.join(hits[:4])}): {text[:70]}")
        if rid.startswith("NFR") and not re.search(r"\d", text):
            warns.append(f"{rid}: no number or check to measure it against")
    tbd = len(re.findall(r"(?i)\bTBD\b", req_text))
    if tbd:
        warns.append(f"requirements.md: {tbd} TBD cell(s); each is a question or an assumption")

    # 2. dangling IDs across inception/
    defined = {
        "fr": ({k for k in req if k.startswith("FR")}, "requirements.md"),
        "nfr": ({k for k in req if k.startswith("NFR")}, "requirements.md"),
        "us": (set(S.stories(F)), "user-stories.md"),
        "uow": (set(S.units(F)), "units-of-work.md"),
        "oq": (oqs, "requirements.md"),
        "rk": ({first(r) for r in risks}, "requirements.md"),
        "ex": (exs, "extracted.md"),
        "src": (srcs, "sources.md"),
        "th": ({first(r) for r in S.themes(F)}, "research-synthesis.md"),
        "con": ({first(r) for r in S.contradictions(F)}, "research-synthesis.md"),
        "gap": ({first(r) for r in gaps}, "gap-analysis.md"),
        "dec": ({first(r) for r in S.decisions(F)}, "validation.md"),
    }
    for path in sorted(glob.glob(J("*.md"))):
        text = S.read(path)
        for kind, (known, home) in defined.items():
            if not os.path.isfile(J(home)):
                continue
            for i in S.ids(kind, text):
                if i not in known:
                    fails.append(f"{os.path.basename(path)} cites {i}, which {home} does not define")

    # 4. gaps
    if not os.path.isfile(J("gap-analysis.md")):
        warns.append("no gap-analysis.md yet: walk the lenses with the aidlc-gap-analysis skill")
    arows = S.table_rows(S.section(req_text, "assumptions"), r"^A-\d+$")
    unvalidated = [first(r) for r in arows if "validated" in r and not re.search(r"(?i)^(yes|validated|confirmed)", r["validated"].strip())]
    if unvalidated:
        warns.append(f"assumptions not yet validated: {', '.join(unvalidated)} (confirm with the owner, or keep them as accepted risks)")
    targets = {"fr": defined["fr"][0], "nfr": defined["nfr"][0], "oq": oqs, "rk": defined["rk"][0]}
    for r in gaps:
        gid, sev, st, route = first(r), r.get("severity", "").strip().lower(), r.get("status", "").strip().lower(), r.get("route", "")
        if sev not in LEVELS:
            fails.append(f"{gid}: severity '{r.get('severity', '')}' is not low, medium or high")
        if st.split(" ")[0].strip("(") not in GAP_STATUS:
            fails.append(f"{gid}: status '{r.get('status', '')}' is not one of {', '.join(GAP_STATUS)}")
        elif st.startswith("accepted") and not named(st):
            fails.append(f"{gid}: accepted, but by nobody named (R4)")
        for kind, known in targets.items():
            for i in S.ids(kind, route):
                if i not in known:
                    fails.append(f"{gid}: routed to {i}, which requirements.md does not define")
        for i in re.findall(r"(?<![\w/])A-\d+\b", route):
            if i not in assumptions:
                fails.append(f"{gid}: routed to {i}, which is not in Assumptions")
        if sev == "high" and (st.startswith("open") or blank(route)):
            fails.append(f"{gid}: high gap still open ({r.get('gap', '')[:60]})")

    # 5. ambiguity
    n_req, n_oq = len(req), len(S.open_questions(F))
    amb = 100.0 * n_oq / n_req if n_req else 0.0
    if n_req and amb >= a.max_ambiguity:
        warns.append(f"ambiguity {amb:.0f}% is at or above the {a.max_ambiguity:.0f}% target: answer questions, or record which the PO accepts as open")

    sev = lambda s: sum(1 for r in gaps if r.get("severity", "").strip().lower() == s)
    print(f"# Gap check ({os.path.relpath(F)})\n")
    print(f"{sum(k.startswith('FR') for k in req)} FR, {sum(k.startswith('NFR') for k in req)} NFR; "
          f"{len(assumptions)} assumptions; {len(gaps)} gaps ({sev('high')} high, {sev('medium')} medium, {sev('low')} low)")
    for title, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nAmbiguity: {n_oq} open questions / {n_req} requirements = {amb:.0f}% (target under {a.max_ambiguity:.0f}%)")
    print(f"Result: {'FAIL' if fails else 'PASS'} ({len(fails)} error(s), {len(warns)} warning(s))")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
