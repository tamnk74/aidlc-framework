#!/usr/bin/env python3
"""Check a ticket's plan (construction/plans/T-nnn.md) and, with --base, the change against it.

Usage: plan_check.py --root aidlc/specs/NNN-slug --ticket T-003 [--require-approved] [--base main] [--repo .]

FAIL: no plan or no ticket; a required section (Approach, Files, Interfaces, Migrations, Test surface,
      Blast radius, Rollback, Agent and lane) missing or empty; a criterion of the ticket with no row in
      Test surface, or at a different level than the ticket names; a test file that neither exists nor
      is in the plan's Files; a Tier column lower than the file's tier; no Agent, model or Task source line;
      unattended work on a Tier 3 file (unattended runs stay on the safe class).
      --require-approved: no `Approved by: <name> on <YYYY-MM-DD>` line, or the name is an AI (R4).
      --base: a commit that changes code, dated before the approval (plan first, R1); a changed Tier 3
      file that is not in the plan.
WARN: a plan file that is not in the ticket; with --base, a changed code file that is not in the plan.
Exit 1 on any FAIL. The result is evidence for Gate G3, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

SECTIONS = ("Approach", "Files", "Interfaces", "Migrations", "Test surface", "Blast radius", "Rollback", "Agent and lane")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--ticket", required=True, help="T-nnn")
    ap.add_argument("--require-approved", action="store_true")
    ap.add_argument("--base", default=None, help="git ref the change is compared with")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    fails, warns = [], []
    path = D.plan_path(F, a.ticket)
    t = D.ticket(F, a.ticket)
    if not t:
        fails.append(f"{os.path.relpath(D.ticket_path(F, a.ticket))} not found: write the ticket first (aidlc-ticket-contract)")
    if not os.path.isfile(path):
        fails.append(f"{os.path.relpath(path)} not found: write the plan with aidlc-task-plan")
        for x in fails:
            print("FAIL:", x)
        print("Result: FAIL")
        sys.exit(1)
    text = S.read(path)
    body = {}
    for s in SECTIONS:
        b = D.h2(text, s)
        clean = re.sub(r"(?s)<!--.*?-->", "", b or "").strip()
        if b is None:
            fails.append(f"no `## {s}` section")
        elif not clean:
            fails.append(f"`## {s}` is empty (write `None.` when there is nothing)")
        body[s] = clean
    rows = D.tier_rows(repo)
    files = {}
    for r in S.table_rows(body["Files"], D.FILE_CELL):
        files[r.get("file", "").strip("` ")] = r
    if body["Files"] and not files:
        fails.append("the Files table has no rows")
    for f, r in files.items():
        need = D.tier_of(f, rows)
        got = r.get("tier", "").strip()
        if not got.isdigit():
            fails.append(f"{f}: no tier (it is Tier {need})")
        elif int(got) < need:
            fails.append(f"{f}: planned as Tier {got}, but risk-tiers.md makes it Tier {need} ({D.tier_reason(f, rows)})")
        if t and t["files"] and f not in t["files"]:
            warns.append(f"{f} is in the plan but not in the ticket; add it to the ticket or drop it")
    # test surface
    surface = {}
    for r in S.table_rows(body["Test surface"], r"^(\d+/)?US-\d+\.\d+$"):
        surface.setdefault(r.get("criterion", "").split("/")[-1], []).append(r)
    if t:
        for cid, c in t["criteria"].items():
            got = surface.get(cid)
            if not got:
                fails.append(f"{cid} has no row in Test surface")
                continue
            if c["level"] and not any(r.get("level", "").lower() == c["level"] for r in got):
                fails.append(f"{cid}: the ticket asks for a {c['level']} test; the plan has "
                             f"{', '.join(sorted({r.get('level', '?') for r in got}))}")
            for r in got:
                tf = r.get("test file", "").strip("` ")
                if tf and not os.path.exists(os.path.join(repo, tf)) and tf not in files:
                    fails.append(f"{cid}: test file {tf} does not exist and is not in the plan's Files")
    # agent and lane
    lane = body["Agent and lane"]
    agent = D.field(lane, "Agent")
    if not agent:
        fails.append("Agent and lane: no `Agent:` line")
    elif not re.search(r"(?i)claude-[\w.-]+|gpt-[\w.-]+|gemini-[\w.-]+|\b(human|person|by hand)\b", agent):
        fails.append("Agent and lane: the Agent line names no model id (e.g. claude-opus-5-5) and no person")
    if not D.field(lane, "Task source"):
        fails.append("Agent and lane: no `Task source:` line (the command or issue that started it)")
    unattended = bool(re.search(r"(?i)unattended|worktree.*aidlc-coder|aidlc-coder", agent))
    t3 = [f for f in files if D.tier_of(f, rows) >= 3]
    if unattended and t3:
        fails.append(f"unattended work on Tier 3 file(s) {', '.join(t3)}: run it attended (safe class is Tier 1-2)")
    # approval
    name, date = D.approval(text)
    if a.require_approved:
        if not name:
            fails.append("no `Approved by: <name> on <YYYY-MM-DD>` line: a person approves the plan before code (R1, R4)")
        elif D.is_ai(name):
            fails.append(f"approved by '{name}': an AI never approves (R4)")
    # the change against the plan
    if a.base:
        if not D.is_git(repo):
            warns.append("--base given, but this is not a git repository")
        else:
            own = D.ticket_change(repo, a.base, F, a.ticket, cfg)
            if not own["how"]:
                warns.append(D.nothing_to_review(F, a.ticket, a.base))
            changed = [p for p in own["files"] if D.is_code(p)]
            for p in changed:
                if p in files or (t and p in t["files"]):
                    continue
                if D.tier_of(p, rows) >= 3:
                    fails.append(f"{p} (Tier 3) changed but is not in the plan")
                else:
                    warns.append(f"{p} changed but is not in the plan")
            if date:
                early = [c for c in own["commits"] if c["date"] < date and
                         any(D.is_code(p) for p in D.git(repo, "show", "--name-only", "--format=", c["sha"]).split())]
                for c in early:
                    fails.append(f"commit {c['sha']} ({c['date']}) changes code before the plan was approved on {date}")
    status = f"approved by {name} on {date}" if name else "not approved"
    print(f"{os.path.relpath(path)}: {len(files)} file(s), {sum(len(v) for v in surface.values())} test row(s), {status}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
