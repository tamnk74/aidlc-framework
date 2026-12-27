#!/usr/bin/env python3
"""Check a fast-lane change page (change.md): it is complete, small and low-risk enough, and approved as it now reads.

Usage: change_check.py --root NNN [--require-approved] [--base main] [--repo .]

FAIL: a section missing, empty or still the template's; no criterion, more than five, one not in Given/When/Then form or
      with a level other than unit, int, contract or e2e; a file with no tier, or below its tier; a Tier 3 file; more files than
      [develop] fast_max_files (10); a `Fits the fast lane` line missing or not ticked; `Flag: none` without a reason; no Agent line.
      --require-approved: no approved G1 and G2 row by a named person, or the page changed after it was approved (the rows
      hold the page's fingerprint: `page <12 hex digits>`).
      --base: a changed code file that is not on the page, or is Tier 3; a commit that changes code dated before the first approval.
A FAIL about the lane's limits means the change belongs in the feature lane, not that the limit should move (R8).
Exit 1 on any FAIL. Evidence for G1 and G2 together, and again for G3.
"""
import argparse, hashlib, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

SECTIONS = ("Story", "Acceptance criteria", "Files", "Approach", "Fits the fast lane", "Risk tier", "Flag", "Rollback", "Assumptions", "Agent")
FITS = 4
PLACEHOLDER = re.compile(r"<(what the user can do|who|what|outcome|the highest tier|why it ships whole|model id)\b[^>\n]*>|\| \.\.\. \||Given \.\.\. When")
LEAVE = "it belongs in the feature lane"


def bare(text):
    """The page without its comments and its Status line: what a person approves."""
    text = re.sub(r"(?s)<!--.*?-->", "", text)
    return "\n".join(ln.rstrip() for ln in text.splitlines() if ln.strip() and not re.match(r"(?i)^Status:", ln))


def fingerprint(text):
    return hashlib.sha256(bare(text).encode()).hexdigest()[:12]


def approval(F, gate_log):
    """(date of the first approval, last approver, fingerprint they approved), or (None, why, None).
    The last decisions say whether the page is approved; the first date says whether code came before any approval."""
    rows = S.gates(F, gate_log)
    last = {g: [r for r in rows if r["gate"] == g][-1:] for g in ("G1", "G2")}
    for g, r in last.items():
        if not r or not r[0]["decision"].startswith("approved"):
            early = r and r[0]["decision"] == S.IN_ADVANCE
            return None, f"no approved {g} row in {gate_log}: " + ("it was given in advance, which strict mode does not accept (R4)" if early else
                         "one person approves the page for both, before any code (R1, R4)"), None
        who = r[0].get("approver", "").strip()
        if not who or who.startswith("<") or D.is_ai(who):
            return None, f"{g} is approved by '{who}', not by a named person (R4)", None
    marks = {g: (re.search(r"\bpage ([0-9a-f]{12})\b", r[0].get("evidence", "")) or [None, ""])[1] for g, r in last.items()}
    if not marks["G2"] or marks["G1"] != marks["G2"]:
        return None, "the G1 and G2 rows do not both name the page they approve (`page <fingerprint>` in Evidence)", None
    first = min(r.get("date", "") for r in rows if r["gate"] == "G2" and r["decision"].startswith("approved"))
    return first, last["G2"][0].get("approver", ""), marks["G2"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--require-approved", action="store_true")
    ap.add_argument("--base", default=None)
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    st = D.settings(cfg)
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    if not D.is_fast(F):
        sys.exit(f"{os.path.relpath(F)} has no change.md: it is not in the fast lane")
    text = S.read(D.change_path(F))
    fails, warns = [], []
    body = {}
    for s in SECTIONS:
        b = D.h2(text, s)
        body[s] = re.sub(r"(?s)<!--.*?-->", "", b or "").strip()
        if b is None:
            fails.append(f"no `## {s}` section")
        elif not body[s]:
            fails.append(f"`## {s}` is empty")
        elif PLACEHOLDER.search(body[s]):
            fails.append(f"`## {s}` still holds the template's text")
    if PLACEHOLDER.search(text.splitlines()[0] if text else ""):
        fails.append("the title still holds the template's text")
    page = D.ticket(F, D.FAST_TASK)
    crit = page["criteria"]
    if not crit:
        fails.append("the Acceptance criteria table has no US-001.n rows")
    if len(crit) > 5:
        fails.append(f"{len(crit)} criteria, over the fast lane's five: {LEAVE}")
    for cid, c in crit.items():
        if not re.search(r"(?i)\bgiven\b.*\bwhen\b.*\bthen\b", c["text"]):
            fails.append(f"{cid} is not in Given / When / Then form")
        if c["level"] not in D.LEVELS:
            fails.append(f"{cid}: level '{c['level']}' is not unit, int, contract or e2e")
    rows = D.tier_rows(repo)
    files = {r.get("file", "").strip("` "): r for r in S.table_rows(body["Files"], D.FILE_CELL)}
    if body["Files"] and not files:
        fails.append("the Files table has no rows")
    if len(files) > int(st["fast_max_files"]):
        fails.append(f"{len(files)} files, over [develop] fast_max_files = {st['fast_max_files']}: {LEAVE}")
    for f, r in files.items():
        need, got = D.tier_of(f, rows), r.get("tier", "").strip()
        if need >= 3:
            fails.append(f"{f} is Tier 3 ({D.tier_reason(f, rows)}): {LEAVE}, with a threat model and a line-by-line review")
        elif not got.isdigit() or int(got) < need:
            fails.append(f"{f}: Tier {got or '?'} on the page, Tier {need} in risk-tiers.md ({D.tier_reason(f, rows)})")
    if files and not any(D.is_test(f) for f in files):
        warns.append("no test file on the page")
    ticks = re.findall(r"(?m)^\s*- \[([ xX])\]\s*(.+)$", body["Fits the fast lane"])
    for mark, line in ticks:
        if mark == " ":
            fails.append(f"not ticked: {line.strip()}: {LEAVE} unless it is true")
    if len(ticks) < FITS:
        fails.append(f"`## Fits the fast lane` has {len(ticks)} of its {FITS} lines: keep them all")
    if not page["tier"]:
        fails.append("Risk tier has no `Tier: 1|2` line")
    elif files and page["tier"] < max(D.tier_of(f, rows) for f in files):
        fails.append(f"declared Tier {page['tier']}, but its files make it Tier {max(D.tier_of(f, rows) for f in files)}")
    if not page["flag"] or re.match(r"(?i)none\b(?!\s*[:,-]\s*\S)", page["flag"]):
        fails.append("Flag: name one, or `none: <why it ships whole>`")
    if not D.field(body["Agent"], "Agent"):
        fails.append("no `Agent:` line")
    now, date = fingerprint(text), None
    if a.require_approved:
        date, who, mark = approval(F, cfg["specs"]["gate_log"])
        if not date:
            fails.append(who)
        elif mark != now:
            fails.append(f"the page changed after {who} approved it (approved {mark}, now {now}): show what changed and ask again")
    if a.base and D.is_git(repo):
        own = D.ticket_change(repo, a.base, F, D.FAST_TASK, cfg)
        for p in sorted(p for p in own["files"] if D.is_code(p)):
            if D.tier_of(p, rows) >= 3:
                fails.append(f"{p} (Tier 3) changed: {LEAVE}")
            elif p not in files:
                fails.append(f"{p} changed but is not on the page: take it out, or add it and ask for approval again")
        for c in own["commits"] if date else []:
            if c["date"] < date and any(D.is_code(p) for p in D.git(repo, "show", "--name-only", "--format=", c["sha"]).split()):
                fails.append(f"commit {c['sha']} ({c['date']}) changes code before the approval on {date}")
    print(f"{os.path.relpath(D.change_path(F))}: {len(crit)} criteria, {len(files)} file(s), Tier {page['tier'] or '?'}, page {now}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
