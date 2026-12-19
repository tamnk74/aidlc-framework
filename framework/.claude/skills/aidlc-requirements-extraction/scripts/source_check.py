#!/usr/bin/env python3
"""Check a feature's source register, extracted statements and research synthesis (Phase 1 Analyze).

Usage: source_check.py --root aidlc/specs/NNN-slug

Reads inception/sources.md (SRC-nn), inception/extracted.md (EX-nnn) and, when present,
inception/research-synthesis.md (TH-n themes, CON-n contradictions). Formats:
.claude/skills/aidlc-requirements-extraction/references/templates.md
FAIL: duplicate IDs; a source with an unknown type or classification; a statement with no source or
      an unknown one; an unknown kind, stated, priority or confidence value; an implicit statement
      that names no explicit statement it follows from; a `Used by` ID the requirements do not define; a theme citing an unknown statement or
      claiming more strength than its distinct sources support; a contradiction with no owner;
      anything that looks like a secret or credential in these files or in inception/sources/.
WARN: a source no statement cites; a restricted source (it must not be read by a tool: register the
      redacted version); statements still `pending` once requirements exist; a need or requirement
      used by nothing; a `low` confidence or unconfirmed implicit statement used as an FR; a conflict
      question still pending; an open contradiction.
Exit 1 on any FAIL. The result is evidence for Gate G1, not an approval.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

KINDS = ("need", "requirement", "constraint", "pain", "decision", "metric", "risk", "question",
         "out-of-scope", "assumption")
CONFIDENCE = ("high", "medium", "low")
PRIORITY = ("must", "should", "could", "?")
TYPES = ("conversation", "email", "notes", "chat", "document", "ticket", "support", "readme", "code",
         "knowledge-hub", "incident", "defect", "feedback", "monitoring", "constraint", "research", "competitor",
         "market", "other")
CLASSES = ("public", "internal", "confidential", "restricted")
STRENGTH = {"strong": 3, "moderate": 2, "weak": 1, "hypothesis": 0}
SECRETS = [
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "a private key"),
    (r"\bAKIA[0-9A-Z]{16}\b", "an AWS access key"),
    (r"\bAIza[0-9A-Za-z_-]{35}\b", "a Google API key"),
    (r"\bgh[pousr]_[A-Za-z0-9]{30,}\b", "a GitHub token"),
    (r"\bxox[abprs]-[A-Za-z0-9-]{10,}", "a Slack token"),
    (r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}", "a JWT"),
    (r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|client[_-]?secret)\b\s*[:=]\s*(?!\[redacted\])[\"']?[^\s\"'|]{8,}",
     "a credential assignment"),
]


def blank(v):
    return not v or v.strip() in ("-", "—", "n/a", "N/A", "none", "TBD", "?") or v.strip().startswith("<")


def defined_ids(F):
    """IDs a `Used by` cell may point at, from the requirements."""
    req = S.requirements(F)
    text = S.read(os.path.join(F, "inception", "requirements.md"))
    assumptions = [list(r.values())[0] for r in S.table_rows(S.section(text, "assumptions"), r"^A-\d+$")]
    return set(req) | set(S.question_ids(F)) | {list(r.values())[0] for r in S.risks(F)} | set(assumptions)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    J = lambda *x: os.path.join(F, "inception", *x)
    if not os.path.isfile(J("sources.md")):
        sys.exit(f"{J('sources.md')} not found: register the sources with the aidlc-requirements-extraction skill")

    fails, warns = [], []
    srcs, exs, ths, cons = S.sources(F), S.extracted(F), S.themes(F), S.contradictions(F)
    first = lambda r: list(r.values())[0]
    for label, rows in (("source", srcs), ("statement", exs), ("theme", ths), ("contradiction", cons)):
        seen = set()
        for r in rows:
            if first(r) in seen:
                fails.append(f"{first(r)}: duplicate {label} ID")
            seen.add(first(r))
    src_ids = {first(r) for r in srcs}
    for r in srcs:
        sid, typ = first(r), r.get("type", "").strip().lower()
        cls = (r.get("classification") or r.get("sensitivity") or "").strip().lower()
        if typ not in TYPES:
            fails.append(f"{sid}: type '{r.get('type', '')}' is not one of {', '.join(TYPES)}")
        if cls not in CLASSES:
            fails.append(f"{sid}: classification '{cls}' is not public, internal, confidential or restricted "
                         "(classify a source before a tool reads it)")
        elif cls == "restricted":
            warns.append(f"{sid}: restricted; no tool may read it, so cite only a redacted copy or the owner's summary")
    ex_by_id = {first(r): r for r in exs}
    has_req = os.path.isfile(J("requirements.md"))
    known = defined_ids(F) if has_req else set()
    cited_src = set()

    for r in exs:
        eid, kind, conf = first(r), r.get("kind", "").strip().lower(), r.get("confidence", "").strip().lower()
        cites = S.ids("src", r.get("source", ""))
        cited_src |= set(cites)
        if not cites:
            fails.append(f"{eid}: cites no source (Source needs an SRC-nn)")
        for c in cites:
            if c not in src_ids:
                fails.append(f"{eid}: cites {c}, which is not in sources.md")
        if kind not in KINDS:
            fails.append(f"{eid}: kind '{r.get('kind', '')}' is not one of {', '.join(KINDS)}")
        if conf not in CONFIDENCE:
            fails.append(f"{eid}: confidence '{r.get('confidence', '')}' is not high, medium or low")
        stated = r.get("stated", "explicit").strip().lower()
        if not stated.startswith(("explicit", "implicit")):
            fails.append(f"{eid}: stated '{r.get('stated', '')}' is not explicit or implicit")
        elif stated.startswith("implicit") and not [x for x in S.ids("ex", r.get("stated", "")) if x in ex_by_id and x != eid]:
            fails.append(f"{eid}: implicit, but it names no explicit statement it follows from (implicit (from EX-nnn))")
        prio = r.get("priority", "?").strip().lower()
        if prio not in PRIORITY:
            fails.append(f"{eid}: priority '{r.get('priority', '')}' is not Must, Should, Could or ?")
        used = r.get("used by", "").strip()
        if has_req:
            for i in S.ids("fr", used) + S.ids("nfr", used) + S.ids("oq", used) + S.ids("rk", used) + \
                    re.findall(r"(?<![\w/])A-\d+\b", used):
                if i not in known:
                    fails.append(f"{eid}: used by {i}, which requirements.md does not define")
            for d in S.ids("ex", used):
                if d not in ex_by_id or d == eid:
                    fails.append(f"{eid}: duplicate of {d}, which is not another statement")
            if blank(used) or used.lower() == "pending":
                warns.append(f"{eid}: still pending; give it an FR, NFR, OQ or RK, or say out of scope or rejected")
            elif kind in ("need", "requirement") and not re.search(r"(?i)\b(FR|NFR|OQ|US)-\d|out of scope|rejected|duplicate", used):
                warns.append(f"{eid}: a {kind} used by nothing that delivers it ({used})")
            if (conf == "low" or stated.startswith("implicit")) and S.ids("fr", used):
                why = "low confidence" if conf == "low" else "implicit"
                warns.append(f"{eid}: {why}, yet it is the source of {', '.join(S.ids('fr', used))}; have the person confirm it")
        if kind == "question" and "conflict" in r.get("statement", "").lower() and \
                (blank(used) or used.lower() == "pending"):
            warns.append(f"{eid}: conflict not yet routed to a question or decision ({r.get('statement', '')[:60]})")

    for sid in sorted(src_ids - cited_src):
        warns.append(f"{sid}: no statement cites it (extract from it, or note why it yielded nothing)")

    for r in ths:
        tid, ev = first(r), S.ids("ex", r.get("evidence", ""))
        if not ev:
            fails.append(f"{tid}: cites no statement as evidence")
        for e in ev:
            if e not in ex_by_id:
                fails.append(f"{tid}: evidence {e} is not in extracted.md")
        distinct = {c for e in ev if e in ex_by_id for c in S.ids("src", ex_by_id[e].get("source", ""))}
        strength = r.get("strength", "").strip().lower()
        if strength not in STRENGTH:
            fails.append(f"{tid}: strength '{r.get('strength', '')}' is not one of {', '.join(STRENGTH)}")
        elif len(distinct) < STRENGTH[strength]:
            fails.append(f"{tid}: called {strength}, but its statements come from {len(distinct)} source(s)"
                         f" (needs {STRENGTH[strength]})")
    decisions = {first(r) for r in S.decisions(F)}
    for r in cons:
        cid, status = first(r), r.get("status", "").strip().lower()
        if blank(r.get("owner to decide", "")):
            fails.append(f"{cid}: no owner to decide it (R10: a question has an owner)")
        decs = S.ids("dec", r.get("status", ""))
        if decs:
            for d in decs:
                if d not in decisions:
                    fails.append(f"{cid}: decided by {d}, which validation.md does not record")
        elif status.startswith("open") or blank(status):
            warns.append(f"{cid}: contradiction still open ({r.get('topic', '')})")

    files = [J(n) for n in ("sources.md", "extracted.md", "research-synthesis.md")] + \
        glob.glob(J("sources", "**", "*"), recursive=True)
    for path in files:
        if not os.path.isfile(path):
            continue
        for n, line in enumerate(S.read(path).splitlines(), 1):
            for pat, what in SECRETS:
                if re.search(pat, line):
                    fails.append(f"{os.path.relpath(path, F)} line {n}: looks like {what}; replace it with [redacted]")

    count = lambda k: sum(1 for r in exs if r.get("kind", "").strip().lower() == k)
    used = sum(1 for r in exs if not blank(r.get("used by", "")) and r.get("used by", "").strip().lower() != "pending")
    print(f"# Source check ({os.path.relpath(F)})\n")
    print(f"{len(srcs)} sources, {len(exs)} statements (" + ", ".join(f"{count(k)} {k}" for k in KINDS if count(k)) + ")"
          + (f"; {len(ths)} themes, {len(cons)} contradictions" if os.path.isfile(J("research-synthesis.md")) else ""))
    for title, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nStatements used: {used}/{len(exs)}")
    print(f"Result: {'FAIL' if fails else 'PASS'} ({len(fails)} error(s), {len(warns)} warning(s))")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
